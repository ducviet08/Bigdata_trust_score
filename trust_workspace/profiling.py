"""Profile immutable CSV snapshots. All identifiers originate from validated headers."""
from formats import EXTENSIONS,prepare
import csv
import hashlib
import math
import os
import re
import sqlite3
import zipfile
from pathlib import Path

MIB = 1024 * 1024
MAX_FILES = 32
MAX_COLUMNS = 128
MAX_FILE = 192 * MIB
MAX_TOTAL = 640 * MIB
csv.field_size_limit(2 * MIB)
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


def valid_name(name, extensions):
    return (isinstance(name, str) and len(name) <= 160 and
            re.fullmatch(r"[\w .()-]+\.[A-Za-z0-9]+", name) and
            name.split(".")[0].upper() not in {"CON", "PRN", "AUX", "NUL",
            *[f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)]} and
            Path(name).suffix.lower() in extensions)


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
                archive = zipfile.ZipFile(source)
                if len(archive.infolist()) > MAX_FILES:
                    raise ValueError("ZIP vượt giới hạn số mục.")
                candidates = [(i.filename, i.file_size, i) for i in archive.infolist()]
            for name, size, member in candidates:
                if member is not None and valid_name(name, {".md"}):
                    if documentation is not None:
                        documentation.append(dict(name=name,archive=source.name))
                    continue
                total += size
                if (not valid_name(name, EXTENSIONS) or name.casefold() in seen or
                    size <= 0 or size > MAX_FILE or total > MAX_TOTAL or len(outputs) >= MAX_FILES):
                    raise ValueError("Cần tệp bảng ở gốc ZIP, tên riêng biệt và trong giới hạn kích thước.")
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
                                raise ValueError("Kích thước ZIP không hợp lệ.")
                            dst.write(block)
                    outputs.append(path)
        finally:
            if archive:
                archive.close()
    if not outputs:
        raise ValueError("Không có bảng dữ liệu.")
    return outputs


def ident(s):
    return '"' + s.replace('"', '""') + '"'


def ol_name(name):
    match = re.fullmatch(r"olist_(\w+)_dataset\.(?:csv|tsv|jsonl?|parquet)", name.casefold())
    return match.group(1) if match else ""


def profile(files, work, engine=None, *, prepared=None):
    engine = engine or os.getenv("PROFILE_ENGINE", "duckdb")
    if engine == "duckdb":
        import duckdb
        db = duckdb.connect(str(work / "profile.duckdb"))
        db.execute("SET threads=2")
        db.execute("SET memory_limit='768MB'")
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
    try:
        return _profile(db, prepared or prepare(files, work/"tables"), engine)
    finally:
        db.close()


def _profile(db, files, engine):
    tables = []
    for index, (path,raw_file,table_name,sheet) in enumerate(files):
        tab = f"t{index}"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            cols = next(reader, [])
            if not 0 < len(cols) <= MAX_COLUMNS or len({c.casefold() for c in cols}) != len(cols) or any(
                    not c.strip() or len(c) > 128 or any(ord(x) < 32 for x in c) for c in cols):
                raise ValueError(f"{path.name}: header trống, quá dài hoặc trùng tên.")
            qcols = [ident(c) for c in cols]
            if engine == "duckdb":
                db.execute(f"CREATE TABLE {tab} AS SELECT * FROM read_csv(?, header=true, "
                           "delim=',', quote='\"', escape='\"', all_varchar=true, "
                           "strict_mode=true, sample_size=-1, parallel=false)", [str(path)])
                actual = [c[0] for c in db.execute(f"SELECT * FROM {tab} LIMIT 0").description]
                if actual != cols:
                    raise ValueError(f"{path.name}: tên cột sau khi đọc khác header.")
            else:
                db.execute(f"CREATE TABLE {tab} (" + ",".join(q + " TEXT" for q in qcols) + ")")
                def rows():
                    for row in reader:
                        if not row:
                            continue
                        if len(row) != len(cols):
                            raise ValueError(f"{path.name}: sai số cột tại dòng {reader.line_num}.")
                        yield row
                db.executemany(f"INSERT INTO {tab} VALUES (" + ",".join("?" for c in cols) + ")", rows())
        n = db.execute(f"SELECT COUNT(*) FROM {tab}").fetchone()[0]
        columns = []
        for col, q in zip(cols, qcols):
            norm = f"NULLIF(TRIM({q}), '')"
            present, unique, sample = db.execute(
                f"SELECT COUNT({norm}), COUNT(DISTINCT {norm}), MIN({norm}) FROM {tab}").fetchone()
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
                entry["observed_min"],entry["observed_max"]=db.execute(
                    f"SELECT MIN({norm}), MAX({norm}) FROM {tab}").fetchone()
            columns.append(entry)
        domain = ol_name(table_name)
        keys = OLIST_KEYS.get(domain, [])
        keys = keys if set(keys) <= set(cols) else []
        key_good = None
        if keys:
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
        distinct_rows = db.execute(f"SELECT COUNT(*) FROM (SELECT DISTINCT * FROM {tab}) d").fetchone()[0]
        tables.append(dict(name=table_name, source_file=raw_file.name, sheet=sheet, rows=n, columns=columns, sha256=sha(raw_file), bytes=raw_file.stat().st_size,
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
            key = ident(col)
            ix=ident(f"ix_{j}_{col}")
            db.execute(f"CREATE INDEX IF NOT EXISTS {ix} ON t{j} ({key})")
            total, good = db.execute(f"SELECT COUNT(*), COUNT(p.{key}) FROM t{i} c LEFT JOIN "
                                     f"(SELECT DISTINCT {key} FROM t{j} WHERE TRIM({key})<>'') p "
                                     f"ON c.{key}=p.{key} WHERE TRIM(c.{key})<>''").fetchone()
            t["refs"].append(dict(column=col, parent=tables[j]["name"], passed=good, total=total,origin=origin))
    return dict(engine=engine, tables=tables)

