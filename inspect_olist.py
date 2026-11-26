"""Read-only inspection of the three Olist files before Spark configuration."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

FILES = {
    "olist_orders_dataset.csv": ("order_id",),
    "olist_customers_dataset.csv": ("customer_id",),
    "olist_order_items_dataset.csv": ("order_id", "order_item_id"),
}


def inspect(path, keys):
    with path.open("rb") as binary:
        digest = hashlib.file_digest(binary, "sha256").hexdigest()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        if not reader.fieldnames or not set(keys).issubset(reader.fieldnames):
            raise ValueError(f"Missing expected columns in {path.name}")
        seen, rows, missing, duplicates = set(), 0, 0, 0
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Malformed row in {path.name}")
            rows += 1
            key = tuple(row[k] for k in keys)
            if any(not value.strip() for value in key):
                missing += 1
            elif key in seen:
                duplicates += 1
            else:
                seen.add(key)
        return {"file": path.name, "bytes": path.stat().st_size, "sha256": digest,
                "columns": reader.fieldnames, "rows": rows, "key": keys,
                "missing_key_rows": missing, "duplicate_key_rows": duplicates}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps([inspect(args.directory / name, keys) for name, keys in FILES.items()], ensure_ascii=False, indent=2))
