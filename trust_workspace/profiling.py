"""Profile immutable tabular snapshots. Supports out-of-core DuckDB execution for Big Data."""
from formats import EXTENSIONS, LIMIT as MAX_FILE, MAX_COLUMNS, MAX_FILES, MIB, TOTAL_LIMIT as MAX_TOTAL, prepare
import csv
import hashlib
import math
import os
import re
import sqlite3
import zipfile
from pathlib import Path

csv.field_size_limit(4 * MIB)
OLIST_KEYS = {"customers": ["customer_id"], "orders": ["order_id"],
              "products": ["product_id"], "sellers": ["seller_id"],
              "order_items": ["order_id", "order_item_id"],
              "order_payments": ["order_id", "payment_sequential"]}
OLIST_REFS = {"orders": {"customer_id": "customers"},
              "order_items": {"order_id": "orders", "product_id": "products", "seller_id": "sellers"},
              "order_payments": {"order_id": "orders"}, "order_reviews": {"order_id": "orders"}}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


_RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL",
                   *[f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)]}


def explain_name_error(name, extensions):
    if not isinstance(name, str) or not name.strip():
        return "Tên tệp trống hoặc không hợp lệ."
    if "/" in name or "\\" in name:
        return f"Tệp '{name}' nằm trong thư mục con. Hãy nén trực tiếp các tệp bảng ở cấp gốc ZIP (không nén cả thư mục cha)."
    if len(name) > 160:
        return f"Tên tệp '{name}' dài {len(name)} ký tự (tối đa 160 ký tự)."
    if not re.fullmatch(r"[\w .()-]+\.[A-Za-z0-9]+", name):
        return f"Tên tệp '{name}' chứa ký tự đặc biệt không hợp lệ hoặc thiếu phần mở rộng."
    if name.split(".")[0].upper() in _RESERVED_NAMES:
        return f"Tên tệp '{name}' trùng tên thiết bị hệ thống không được phép."
    ext = Path(name).suffix.lower()
    if ext not in extensions:
        return f"Tệp '{name}' có định dạng '{ext or 'không có'}' chưa hỗ trợ (chỉ hỗ trợ: {', '.join(sorted(extensions))})."
    return None


def valid_name(name, extensions):
    return explain_name_error(name, extensions) is None


def expand(files, folder, *, documentation=None):
    outputs = []
    seen = set()
    total = 0
    for source in files:
        if source.suffix.lower() in EXTENSIONS:
            candidates = [(source.name, source.stat().st_size, None)]
        else:
            candidates = []
        archive = None
        try:
            if source.suffix.lower() == ".zip":
                try:
                    archive = zipfile.ZipFile(source)
                except zipfile.BadZipFile:
                    raise ValueError(f"Tệp '{source.name}' không phải là tệp ZIP hợp lệ hoặc đã bị hỏng.")
                if len(archive.infolist()) > MAX_FILES:
                    raise ValueError(f"Tệp ZIP '{source.name}' chứa {len(archive.infolist())} mục, vượt giới hạn tối đa {MAX_FILES} mục.")
                candidates = [(i.filename, i.file_size, i) for i in archive.infolist()]
            for name, size, member in candidates:
                in_zip = f" trong '{source.name}'" if member is not None else ""
                if member is not None and valid_name(name, {".md"}):
                    if documentation is not None:
                        documentation.append(dict(name=name,archive=source.name))
                    continue
                err = explain_name_error(name, EXTENSIONS)
                if err:
                    raise ValueError(err.rstrip(".") + f"{in_zip}.")
                if name.casefold() in seen:
                    raise ValueError(f"Trùng tên tệp '{name}'{in_zip} (tên bảng không phân biệt hoa/thường phải là duy nhất).")
                if size <= 0:
                    raise ValueError(f"Tệp '{name}'{in_zip} bị rỗng (0 byte).")
                if size > MAX_FILE:
                    raise ValueError(f"Tệp '{name}'{in_zip} nặng {size / MIB:.1f} MiB, vượt giới hạn {MAX_FILE // (1024**3)} GiB.")
                total += size
                if total > MAX_TOTAL:
                    raise ValueError(f"Tổng dung lượng dữ liệu vượt giới hạn {MAX_TOTAL // (1024**3)} GiB tại '{name}'{in_zip}.")
                if len(outputs) >= MAX_FILES:
                    raise ValueError(f"Vượt giới hạn tối đa {MAX_FILES} bảng (dư tại '{name}'{in_zip}).")
                seen.add(name.casefold())
                if member is None:
                    outputs.append(source)
                else:
                    path = folder / name
                    written = 0
                    with archive.open(member) as src, path.open("xb") as dst:
                        while block := src.read(MIB):
                            written += len(block)
                            if written > size:
                                raise ValueError(f"Tệp '{name}'{in_zip} có kích thước giải nén lớn hơn khai báo trong header ZIP.")
                            dst.write(block)
                    outputs.append(path)
        finally:
            if archive:
                archive.close()
    if not outputs:
        raise ValueError("Không tìm thấy bảng dữ liệu hợp lệ nào (hỗ trợ CSV, TSV, Parquet, Excel, JSON/JSONL).")
    return outputs


def ident(s):
    return '"' + s.replace('"', '""') + '"'


def ol_name(name):
    match = re.fullmatch(r"olist_(\w+)_dataset\.(?:csv|tsv|jsonl?|parquet)", name.casefold())
    return match.group(1) if match else ""


PROFILE_FORMAT = 1


def profile(files, work, engine=None, *, prepared=None, previous=None):
    engine = engine or os.getenv("PROFILE_ENGINE", "duckdb")
    if engine == "duckdb":
        import duckdb
        tmp_dir = work / "duckdb_tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        threads = max(1, int(os.getenv("DUCKDB_THREADS", str(min(8, os.cpu_count() or 4)))))
        memory_limit = os.getenv("DUCKDB_MEMORY_LIMIT", "2GB")
        db = duckdb.connect(str(work / "profile.duckdb"))
        db.execute(f"SET threads={threads}")
        db.execute("SET memory_limit=?", [memory_limit])
        db.execute("SET temp_directory=?", [str(tmp_dir)])
        db.execute("SET preserve_insertion_order=false")
    elif engine == "sqlite":
        db = sqlite3.connect(work / "profile.sqlite")
        def nonnegative(value):
            try:
                x=float(value)
                return math.isfinite(x) and x>=0
            except (ValueError,TypeError,OverflowError):
                return False
        db.create_function("valid_nonnegative",1,nonnegative,deterministic=True)
    else:
        raise ValueError("Engine không hợp lệ.")
    engine_version = duckdb.__version__ if engine == "duckdb" else sqlite3.sqlite_version
    ruleset = [PROFILE_FORMAT, engine, engine_version]
    prior_tables = {}
    if previous and previous.get("profiling_ruleset") == ruleset:
        prior_tables = {(t["name"], t["source_file"], t["sheet"], t["sha256"], t.get("reader")): t
                        for t in previous["tables"]}
    try:
        result = _profile(db, prepared or prepare(files, work/"tables", native_duckdb=(engine=="duckdb")),
                          engine, prior_tables)
        result["profiling_ruleset"] = ruleset
        return result
    finally:
        db.close()


def _validate_cols(cols, name):
    if not cols:
        raise ValueError(f"{name}: tệp rỗng hoặc thiếu dòng tiêu đề (header).")
    if len(cols) > MAX_COLUMNS:
        raise ValueError(f"{name}: có {len(cols)} cột, vượt giới hạn tối đa {MAX_COLUMNS} cột.")
    seen = set()
    for idx, c in enumerate(cols, 1):
        if not c.strip():
            raise ValueError(f"{name}: tên cột thứ {idx} bị trống.")
        if len(c) > 128:
            raise ValueError(f"{name}: tên cột thứ {idx} ('{c[:32]}…') dài {len(c)} ký tự, vượt tối đa 128.")
        if any(ord(x) < 32 for x in c):
            raise ValueError(f"{name}: tên cột '{c}' chứa ký tự điều khiển không hợp lệ.")
        cf = c.casefold()
        if cf in seen:
            raise ValueError(f"{name}: trùng tên cột '{c}' (tên cột phải là duy nhất).")
        seen.add(cf)


def _load_table(db, path, table_name, tab, engine):
    ext = path.suffix.lower()
    try:
        if engine == "duckdb" and ext == ".parquet":
            desc = db.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(path)]).fetchall()
            cols = [r[0] for r in desc]
            _validate_cols(cols, table_name)
            for col_name, dtype, *_ in desc:
                upper = str(dtype).upper()
                if any(k in upper for k in ("STRUCT", "LIST", "MAP", "ARRAY", "BLOB", "UNION")) or upper.endswith("[]"):
                    raise ValueError(f"{table_name}: cột '{col_name}' có kiểu '{dtype}' không phải kiểu vô hướng.")
            qcols = [ident(c) for c in cols]
            select_expr = ", ".join(f"CAST({q} AS VARCHAR) AS {q}" for q in qcols)
            db.execute(f"CREATE TABLE {tab} AS SELECT {select_expr} FROM read_parquet(?)", [str(path)])
        else:
            with path.open(encoding="utf-8-sig", newline="") as stream:
                delim = "\t" if ext == ".tsv" else ","
                reader = csv.reader(stream, delimiter=delim, strict=True)
                cols = next(reader, [])
                _validate_cols(cols, table_name)
                qcols = [ident(c) for c in cols]
                if engine == "duckdb":
                    db.execute(f"CREATE TABLE {tab} AS SELECT * FROM read_csv(?, header=true, "
                               "delim=?, quote='\"', escape='\"', all_varchar=true, "
                               "strict_mode=true, sample_size=-1, parallel=true)", [str(path), delim])
                    actual = [c[0] for c in db.execute(f"SELECT * FROM {tab} LIMIT 0").description]
                    if actual != cols:
                        raise ValueError(f"{table_name}: tên cột sau khi đọc ({len(actual)} cột) khác với dòng header ({len(cols)} cột).")
                else:
                    db.execute(f"CREATE TABLE {tab} (" + ",".join(q + " TEXT" for q in qcols) + ")")
                    def rows():
                        for row in reader:
                            if not row:
                                continue
                            if len(row) != len(cols):
                                raise ValueError(f"{table_name}: dòng {reader.line_num} có {len(row)} cột, khác với header ({len(cols)} cột).")
                            yield row
                    db.executemany(f"INSERT INTO {tab} VALUES (" + ",".join("?" for c in cols) + ")", rows())
    except ValueError:
        raise
    except UnicodeDecodeError as e:
        raise ValueError(f"{table_name}: lỗi mã hóa UTF-8 tại byte {e.start} (cần lưu tệp ở chuẩn UTF-8).")
    except csv.Error as e:
        raise ValueError(f"{table_name}: lỗi cấu trúc CSV/TSV ({e}).")
    except Exception as e:
        raise ValueError(f"{table_name}: lỗi khi đọc dữ liệu — {e}")
    return cols, qcols


def _profile(db, files, engine, prior_tables):
    tables = []
    loaded = set()
    digests = {}
    for index, (path, raw_file, table_name, sheet) in enumerate(files):
        tab = f"t{index}"
        if raw_file not in digests:
            digests[raw_file] = sha(raw_file)
        reader = path.suffix.lower()
        old = prior_tables.get((table_name, raw_file.name, sheet, digests[raw_file], reader))
        if old is not None:
            # Relationship and source evidence belong to this run, even when table statistics can be reused.
            tables.append({k: v for k, v in old.items() if k not in ("refs", "source_evidence")}
                          | {"refs": [], "statistics_reused": True})
            continue
        cols, qcols = _load_table(db, path, table_name, tab, engine)
        loaded.add(index)
        keys_sql = ", ".join(qcols)
        n, distinct_rows = db.execute(
            f"SELECT COALESCE(SUM(row_count), 0), COUNT(*) FROM "
            f"(SELECT COUNT(*) AS row_count FROM {tab} GROUP BY {keys_sql}) grouped"
        ).fetchone()
        col_stats = []
        batch_size = 16 if engine == "duckdb" else 8
        for start in range(0, len(qcols), batch_size):
            batch = qcols[start:start + batch_size]
            exprs = []
            for q in batch:
                norm = f"NULLIF(TRIM({q}), '')"
                exprs.append(f"COUNT({norm}), COUNT(DISTINCT {norm}), MIN({norm}), MAX({norm})")
            row_vals = db.execute(f"SELECT {', '.join(exprs)} FROM {tab}").fetchone()
            for idx_b in range(len(batch)):
                col_stats.append(row_vals[idx_b * 4:(idx_b + 1) * 4])
        columns = []
        for col, q, (present, unique, sample, max_val) in zip(cols, qcols, col_stats):
            norm = f"NULLIF(TRIM({q}), '')"
            hint = "text"
            if sample and not re.search(r"(_id|code|zip|prefix)", col, re.I):
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}([ T].*)?", sample):
                    hint = "date/time"
                elif re.fullmatch(r"-?\d+(\.\d+)?", sample):
                    hint = "numeric"
            singleton = present if unique==present else db.execute(
                f"SELECT COUNT(*) FROM (SELECT {norm} FROM {tab} WHERE {norm} IS NOT NULL "
                f"GROUP BY {norm} HAVING COUNT(*)=1) singles").fetchone()[0]
            entry=dict(name=col, missing=n-present, unique=unique, singleton=singleton, suggested_type=hint)
            if hint=="date/time":
                entry["observed_min"],entry["observed_max"]=sample,max_val
            columns.append(entry)
        domain = ol_name(table_name)
        keys = OLIST_KEYS.get(domain, [])
        keys = keys if set(keys) <= set(cols) else []
        key_good = None
        if len(keys) == 1:
            key_good = next(column["singleton"] for column in columns if column["name"] == keys[0])
        elif keys:
            expr = ", ".join(f"NULLIF(TRIM({ident(c)}),'')" for c in keys)
            where = " AND ".join(f"NULLIF(TRIM({ident(c)}),'') IS NOT NULL" for c in keys)
            key_good = db.execute(f"SELECT COUNT(*) FROM (SELECT {expr} FROM {tab} WHERE {where} "
                                  f"GROUP BY {expr} HAVING COUNT(*)=1) k").fetchone()[0]
        validity = []
        if domain == "order_reviews" and "review_score" in cols:
            good = db.execute(f"SELECT COUNT(*) FROM {tab} WHERE TRIM(review_score) IN ('1','2','3','4','5')").fetchone()[0]
            validity.append(dict(label="review_score trong khoảng 1–5", passed=good, total=n))
        numeric={"order_items":["price","freight_value"],"order_payments":["payment_value"],
                 "products":["product_weight_g","product_length_cm","product_height_cm","product_width_cm"]}
        for col in numeric.get(domain,[]):
            if col not in cols:
                continue
            q=ident(col)
            num=f"TRY_CAST({q} AS DOUBLE)"
            rule=f"isfinite({num}) AND {num}>=0" if engine=="duckdb" else f"valid_nonnegative({q})"
            total,good=db.execute(f"SELECT COUNT(*), COUNT(CASE WHEN {rule} THEN 1 END) FROM {tab} "
                                  f"WHERE NULLIF(TRIM({q}),'') IS NOT NULL").fetchone()
            validity.append(dict(label=f"{col} ≥ 0",passed=good,total=total))
        tables.append(dict(name=table_name, source_file=raw_file.name, sheet=sheet, rows=n, columns=columns, sha256=digests[raw_file], bytes=raw_file.stat().st_size,
                           reader=reader, statistics_reused=False,
                           duplicate_rows=n-distinct_rows, key_columns=keys, key_passed=key_good,
                           validity=validity, refs=[]))
    targets = {ol_name(t["name"]): i for i,t in enumerate(tables) if ol_name(t["name"])}
    potential = {}
    for j,t in enumerate(tables):
        for c in t["columns"]:
            if t["rows"] and c["name"].endswith("_id") and c["singleton"]==t["rows"]:
                potential.setdefault(c["name"],[]).append(j)
    for i,t in enumerate(tables):
        cols = {c["name"] for c in t["columns"]}
        candidates = [(c,targets[target],"olist") for c,target in OLIST_REFS.get(ol_name(t["name"]),{}).items()
                      if target in targets and c in cols]
        if not ol_name(t["name"]):
            for c in t["columns"]:
                parents=potential.get(c["name"],[])
                if c["unique"] < t["rows"]-c["missing"] and len(parents)==1 and parents[0]!=i:
                    candidates.append((c["name"],parents[0],"inferred"))
        for col,j,origin in candidates:
            if col not in {c["name"] for c in tables[j]["columns"]}:
                continue
            for table_index in (i, j):
                if table_index not in loaded:
                    sql_table = f"t{table_index}"
                    path, _, name, _ = files[table_index]
                    _load_table(db, path, name, sql_table, engine)
                    loaded.add(table_index)
            key = ident(col)
            ix=ident(f"ix_{j}_{col}")
            db.execute(f"CREATE INDEX IF NOT EXISTS {ix} ON t{j} ({key})")
            total, good = db.execute(f"SELECT COUNT(*), COUNT(p.{key}) FROM t{i} c LEFT JOIN "
                                     f"(SELECT DISTINCT {key} FROM t{j} WHERE TRIM({key})<>'') p "
                                     f"ON c.{key}=p.{key} WHERE TRIM(c.{key})<>''").fetchone()
            t["refs"].append(dict(column=col, parent=tables[j]["name"], passed=good, total=total,origin=origin))
    return dict(engine=engine, tables=tables)

