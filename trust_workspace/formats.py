"""Bounded conversion and native pass-through for the shared profiler. Raw files stay immutable."""
import csv
import json
import os
import zipfile
from pathlib import Path

EXTENSIONS={".csv",".tsv",".parquet",".xlsx",".json",".jsonl"}
MIB=1024**2
GIB=1024**3
MAX_FILES=int(os.getenv("MAX_FILES","64"))
MAX_COLUMNS=int(os.getenv("MAX_COLUMNS","256"))
LIMIT=int(os.getenv("MAX_FILE_BYTES",str(10*GIB)))
TOTAL_LIMIT=int(os.getenv("MAX_TOTAL_BYTES",str(50*GIB)))
JSON_LIMIT=int(os.getenv("MAX_JSON_BYTES",str(128*MIB)))
EXCEL_UNZIP_LIMIT=int(os.getenv("MAX_EXCEL_UNZIP_BYTES",str(512*MIB)))
JSON_DEPTH_LIMIT=int(os.getenv("MAX_JSON_DEPTH","32"))
JSON_CELL_LIMIT=int(os.getenv("MAX_JSON_CELL_BYTES",str(4*MIB)))


def _flatten_json_record(row, filename, record_number):
    """Flatten objects to dotted paths; keep arrays as compact JSON text."""
    flat={}
    def walk(value, path, depth):
        if depth>JSON_DEPTH_LIMIT:
            raise ValueError(f"{filename}: bản ghi thứ {record_number} vượt độ sâu JSON tối đa {JSON_DEPTH_LIMIT}.")
        if isinstance(value,dict) and value:
            for key,child in value.items():
                # Escape path separators so a literal key such as `a.b` cannot
                # silently collide with the nested path a -> b.
                part=str(key).replace("\\", "\\\\").replace(".", "\\.")
                walk(child, f"{path}.{part}" if path else part, depth+1)
            return
        if isinstance(value,list) or isinstance(value,dict):
            value=json.dumps(value,ensure_ascii=False,separators=(",",":"))
        elif value is not None and not isinstance(value,(str,int,float,bool)):
            raise ValueError(f"{filename}: bản ghi thứ {record_number} có giá trị JSON không hỗ trợ tại '{path}'.")
        if path in flat:
            raise ValueError(f"{filename}: bản ghi thứ {record_number} có tên cột lồng nhau bị trùng '{path}'.")
        if len(path)>128:
            raise ValueError(f"{filename}: tên cột sau khi làm phẳng vượt 128 ký tự tại '{path[:40]}…'.")
        if isinstance(value,str) and len(value.encode("utf-8"))>JSON_CELL_LIMIT:
            raise ValueError(f"{filename}: giá trị '{path}' ở bản ghi thứ {record_number} vượt {JSON_CELL_LIMIT//MIB} MiB.")
        flat[path]=value
    walk(row,"",0)
    return flat


def json_rows(path, field):
    def records():
        try:
            with path.open(encoding="utf-8-sig") as f:
                if path.suffix.lower()==".jsonl":
                    for lineno,line in enumerate(f,1):
                        if line.strip():
                            try:
                                yield lineno,json.loads(line)
                            except json.JSONDecodeError as e:
                                raise ValueError(f"{path.name}: lỗi cú pháp JSONL tại dòng {lineno}, cột {e.colno} ({e.msg}).")
                else:
                    if path.stat().st_size>JSON_LIMIT:
                        raise ValueError(f"{path.name}: JSON dạng mảng vượt giới hạn {JSON_LIMIT//MIB} MiB. Hãy dùng JSONL cho bảng lớn.")
                    try:
                        data=json.load(f)
                    except json.JSONDecodeError as e:
                        raise ValueError(f"{path.name}: lỗi cú pháp JSON tại dòng {e.lineno}, cột {e.colno} ({e.msg}).")
                    if isinstance(data,dict) and field:
                        if field not in data:
                            raise ValueError(f"{path.name}: không tìm thấy trường '{field}' trong object JSON gốc.")
                        data=data.get(field)
                    if not isinstance(data,list):
                        raise ValueError(f"{path.name}: JSON cần mảng bản ghi" + (f" tại trường '{field}'." if field else " hoặc hãy khai báo tên trường chứa mảng."))
                    for idx,item in enumerate(data,1):
                        yield idx,item
        except UnicodeDecodeError as e:
            raise ValueError(f"{path.name}: lỗi mã hóa UTF-8 tại byte {e.start} (cần tệp UTF-8).")
    cols={}
    for idx,row in records():
        if not isinstance(row,dict):
            raise ValueError(f"{path.name}: bản ghi thứ {idx} không phải object JSON.")
        cols.update(_flatten_json_record(row,path.name,idx))
        if len(cols)>MAX_COLUMNS:
            raise ValueError(f"{path.name}: bảng có hơn {MAX_COLUMNS} cột.")
    if not cols:
        raise ValueError(f"{path.name}: tệp JSON/JSONL không có dữ liệu.")
    yield list(cols)
    for idx,row in records():
        flat = _flatten_json_record(row, path.name, idx)
        yield [flat.get(column) for column in cols]


def write_parquet_rows(path, rows):
    import duckdb

    cols = next(rows)
    names = [f"c{i}" for i in range(len(cols))]
    if len({col.casefold() for col in cols}) != len(cols) or any(not col.strip() for col in cols):
        raise ValueError("Tên cột Parquet JSON phải khác nhau và không được để trống.")
    quoted = ['"' + col.replace('"', '""') + '"' for col in cols]
    fields = ", ".join(f"{name} AS {col}" for name, col in zip(names, quoted))
    staging = path.with_suffix(".duckdb")
    try:
        with duckdb.connect(str(staging)) as db:
            db.execute("SET memory_limit=?", [os.getenv("DUCKDB_MEMORY_LIMIT", "2GB")])
            db.execute("CREATE TABLE input (" + ", ".join(name + " VARCHAR" for name in names) + ")")
            insert = "INSERT INTO input SELECT " + ", ".join("unnest(?::VARCHAR[])" for _ in names)
            batch = [[] for _ in names]
            batch_bytes = 0
            for values in rows:
                for target, value in zip(batch, values):
                    # Match the default DuckDB CSV reader: empty fields become NULL.
                    value = None if value in (None, "") else str(value)
                    target.append(value)
                    batch_bytes += len(value.encode("utf-8")) if value is not None else 1
                if batch_bytes >= 8 * MIB or len(batch[0]) >= 4096:
                    db.execute(insert, batch)
                    wal = staging.with_suffix(".duckdb.wal")
                    if staging.stat().st_size + (wal.stat().st_size if wal.exists() else 0) > LIMIT:
                        raise ValueError("Dữ liệu trung gian Parquet vượt giới hạn kích thước.")
                    batch = [[] for _ in names]
                    batch_bytes = 0
            if batch[0]:
                db.execute(insert, batch)
            db.sql(f"SELECT {fields} FROM input").write_parquet(str(path))
    finally:
        staging.unlink(missing_ok=True)
        staging.with_suffix(".duckdb.wal").unlink(missing_ok=True)


def prepare(files,folder,sheets=(),field="",native_duckdb=False, *, json_parquet=False):
    folder.mkdir(parents=True,exist_ok=True)
    tables=[]; used=set(); size=0; selected=set()
    def add(src,name,rows=None,sheet=None,*,use_parquet=False):
        nonlocal size
        if len(tables)>=MAX_FILES or name.casefold() in used:
            raise ValueError(f"Quá {MAX_FILES} bảng hoặc trùng tên bảng.")
        used.add(name.casefold())
        path=src
        if use_parquet:
            path = folder / f"table-{len(tables)}.parquet"
            write_parquet_rows(path, rows)
        elif rows is not None:
            path=folder/f"table-{len(tables)}.csv"
            with path.open("w",encoding="utf-8",newline="") as f:
                writer=csv.writer(f)
                until_check=0
                for row in rows:
                    if len(row)>MAX_COLUMNS:
                        raise ValueError(f"Bảng vượt {MAX_COLUMNS} cột.")
                    until_check+=writer.writerow(row)
                    if until_check>=256*1024:
                        length=f.tell()
                        if length>LIMIT or size+length>TOTAL_LIMIT:
                            raise ValueError("Bảng sau chuyển đổi vượt giới hạn.")
                        until_check=0
        length=path.stat().st_size
        if length>LIMIT:
            raise ValueError("Bảng vượt giới hạn kích thước tệp.")
        size+=length
        if size>TOTAL_LIMIT:
            raise ValueError("Tổng bảng vượt giới hạn.")
        tables.append((path,src,name,sheet))
    for src in files:
        ext=src.suffix.lower()
        if ext==".csv":
            add(src,src.name)
        elif ext==".tsv":
            if native_duckdb:
                add(src,src.name)
            else:
                def tsv_rows():
                    try:
                        with src.open(encoding="utf-8-sig",newline="") as f:
                            reader=csv.reader(f,delimiter="\t",strict=True)
                            yield from reader
                    except UnicodeDecodeError as e:
                        raise ValueError(f"{src.name}: lỗi mã hóa UTF-8 tại byte {e.start} (cần tệp UTF-8).")
                    except csv.Error as e:
                        raise ValueError(f"{src.name}: lỗi định dạng TSV ({e}).")
                add(src,src.name,tsv_rows())
        elif ext in (".json",".jsonl"):
            add(src,src.name,json_rows(src,field),use_parquet=native_duckdb and json_parquet)
        elif ext==".xlsx":
            from openpyxl import load_workbook
            try:
                with zipfile.ZipFile(src) as z:
                    if len(z.infolist())>1500 or sum(x.file_size for x in z.infolist())>EXCEL_UNZIP_LIMIT:
                        raise ValueError(f"{src.name}: workbook vượt giới hạn giải nén ({EXCEL_UNZIP_LIMIT//MIB} MiB).")
            except zipfile.BadZipFile:
                raise ValueError(f"{src.name}: không phải tệp Excel (.xlsx) hợp lệ hoặc tệp bị hỏng.")
            try:
                book=load_workbook(src,read_only=True,data_only=True,keep_links=False)
            except Exception as e:
                raise ValueError(f"{src.name}: không đọc được tệp Excel ({e}).")
            try:
                for ws in book.worksheets:
                    if sheets and ws.title not in sheets:
                        continue
                    selected.add(ws.title)
                    add(src,src.name+" :: "+ws.title,ws.values,ws.title)
            finally:
                book.close()
        elif ext==".parquet":
            if native_duckdb:
                add(src,src.name)
            else:
                import duckdb
                threads=os.getenv("DUCKDB_THREADS",str(min(8,os.cpu_count() or 4)))
                mem=os.getenv("DUCKDB_MEMORY_LIMIT","2GB")
                with duckdb.connect(config={"memory_limit":mem,"threads":threads}) as db:
                    cursor=db.execute("SELECT * FROM read_parquet(?)",[str(src)])
                    def rows():
                        yield [x[0] for x in cursor.description]
                        while batch:=cursor.fetchmany(8192):
                            for row in batch:
                                for col_desc,val in zip(cursor.description,row):
                                    if isinstance(val,(dict,list,bytes)):
                                        raise ValueError(f"{src.name}: cột '{col_desc[0]}' chứa kiểu phức tạp/nhị phân (chỉ hỗ trợ cột vô hướng).")
                                yield row
                    add(src,src.name,rows())
        else:
            raise ValueError(f"{src.name}: định dạng '{ext}' chưa được hỗ trợ.")
    missing_sheets=sorted(set(sheets)-selected)
    if missing_sheets:
        raise ValueError(f"Không tìm thấy sheet đã khai báo trong tệp Excel: {', '.join(missing_sheets)}.")
    if not tables:
        raise ValueError("Không tìm thấy bảng dữ liệu nào để phân tích.")
    return tables

