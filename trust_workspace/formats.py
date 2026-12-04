"""Bounded conversion to tabular CSV for the shared profiler. Raw files stay immutable."""
import csv
import json
import zipfile
from pathlib import Path

EXTENSIONS={".csv",".tsv",".parquet",".xlsx",".json",".jsonl"}
LIMIT=192*1024**2


def json_rows(path, field):
    def records():
        with path.open(encoding="utf-8-sig") as f:
            if path.suffix.lower()==".jsonl":
                for line in f:
                    if line.strip():
                        yield json.loads(line)
            else:
                if path.stat().st_size>16*1024**2:
                    raise ValueError("JSON vượt 16 MiB. Dùng JSONL cho bảng lớn.")
                data=json.load(f)
                if isinstance(data,dict) and field:
                    data=data.get(field)
                if not isinstance(data,list):
                    raise ValueError("JSON cần mảng bản ghi hoặc tên trường chứa mảng.")
                yield from data
    cols={}
    for row in records():
        if not isinstance(row,dict) or any(isinstance(x,(list,dict)) for x in row.values()):
            raise ValueError("JSON cần các bản ghi có giá trị vô hướng.")
        cols.update(dict.fromkeys(row))
        if len(cols)>128:
            raise ValueError("Bảng vượt 128 cột.")
    yield list(cols)
    for row in records():
        yield [row.get(c) for c in cols]


def prepare(files,folder,sheets=(),field=""):
    folder.mkdir(parents=True,exist_ok=True)
    tables=[]; used=set(); size=0; selected=set()
    def add(src,name,rows=None,sheet=None):
        nonlocal size
        if len(tables)>=32 or name.casefold() in used:
            raise ValueError("Quá 32 bảng hoặc trùng tên bảng.")
        used.add(name.casefold())
        path=src
        if rows is not None:
            path=folder/f"table-{len(tables)}.csv"
            with path.open("w",encoding="utf-8",newline="") as f:
                writer=csv.writer(f)
                until_check=0
                for row in rows:
                    if len(row)>128:
                        raise ValueError("Bảng vượt 128 cột.")
                    until_check+=writer.writerow(row)
                    if until_check>=64*1024:
                        length=f.tell()
                        if length>LIMIT or size+length>640*1024**2:
                            raise ValueError("Bảng sau chuyển đổi vượt giới hạn.")
                        until_check=0
        length=path.stat().st_size
        if length>LIMIT:
            raise ValueError("Bảng vượt 192 MiB.")
        size+=length
        if size>640*1024**2:
            raise ValueError("Tổng bảng vượt giới hạn.")
        tables.append((path,src,name,sheet))
    for src in files:
        ext=src.suffix.lower()
        if ext==".csv":
            add(src,src.name)
        elif ext==".tsv":
            with src.open(encoding="utf-8-sig",newline="") as f:
                add(src,src.name,csv.reader(f,delimiter="\t",strict=True))
        elif ext in (".json",".jsonl"):
            add(src,src.name,json_rows(src,field))
        elif ext==".xlsx":
            from openpyxl import load_workbook
            with zipfile.ZipFile(src) as z:
                if len(z.infolist())>1500 or sum(x.file_size for x in z.infolist())>LIMIT:
                    raise ValueError("Workbook vượt giới hạn giải nén.")
            book=load_workbook(src,read_only=True,data_only=True,keep_links=False)
            try:
                for ws in book.worksheets:
                    if sheets and ws.title not in sheets:
                        continue
                    selected.add(ws.title)
                    add(src,src.name+" :: "+ws.title,ws.values,ws.title)
            finally:
                book.close()
        elif ext==".parquet":
            import duckdb
            with duckdb.connect(config={"memory_limit":"512MB","threads":"2"}) as db:
                cursor=db.execute("SELECT * FROM read_parquet(?)",[str(src)])
                def rows():
                    yield [x[0] for x in cursor.description]
                    while batch:=cursor.fetchmany(2048):
                        for row in batch:
                            if any(isinstance(x,(dict,list,bytes)) for x in row):
                                raise ValueError("Parquet cần cột vô hướng.")
                            yield row
                add(src,src.name,rows())
        else:
            raise ValueError("Định dạng chưa hỗ trợ.")
    if set(sheets)-selected or not tables:
        raise ValueError("Không tìm thấy sheet hoặc bảng được chọn.")
    return tables

