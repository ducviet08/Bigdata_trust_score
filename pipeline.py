from pathlib import Path
import hashlib
import json
from datetime import datetime, timezone
from evidence import assess
from pyspark.sql import functions as F
from pyspark.sql import SparkSession
from scoring import composite, evaluate
import yaml

ASSETS = {
    "customers": (["customer_id"], ["customer_id", "customer_unique_id"]),
    "orders": (["order_id"], ["order_id", "customer_id", "order_status", "order_purchase_timestamp"]),
    "order_items": (["order_id", "order_item_id"], ["order_id", "order_item_id", "product_id", "seller_id"]),
}

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

def run(asset, scenario, seed, evidence, config=None, weights=None):
    spark = SparkSession.builder.master("local[2]").appName("DataTrust").config("spark.ui.enabled","false").getOrCreate()
    policy = yaml.safe_load(Path("policy.yaml").read_text(encoding="utf8"))
    if config:
        policy["domain"]=config["domain"]
    if weights:
        for code,value in weights.items():
            policy["dimensions"][code]["weight"]=value
    hashes = {}
    def read(name):
        filename=config["filename"] if config and name==asset else "olist_" + name + "_dataset.csv"
        if Path(filename).name != filename or Path(filename).suffix.lower() not in (".csv",".parquet"):
            raise ValueError("Tên file không hợp lệ")
        path = Path("/olist") / filename
        hashes[name] = digest(path)
        if path.suffix.lower()==".parquet":
            return spark.read.parquet(str(path))
        return spark.read.option("header",True).option("mode","FAILFAST").csv(str(path))
    df = read(asset)
    keys, fields = (config["keys"],config["required"]) if config else ASSETS[asset]
    if not keys or not fields or not set(keys+fields).issubset(df.columns):
        raise ValueError("Kiểm tra tên cột khóa và cột bắt buộc")
    filename=config["filename"] if config else "olist_"+asset+"_dataset.csv"
    snapshot=Path("/olist/catalog-snapshot.json")
    meta=json.loads(snapshot.read_text(encoding="utf-8-sig")).get(filename) if snapshot.exists() else None
    if meta and meta["sha256"]!=hashes[asset]:
        raise ValueError("File đã thay đổi. Hãy đồng bộ lại metadata.")
    evidence=dict(evidence)
    if meta:
        for code, record in (meta.get("controls") or {}).items():
            if code in ("SEC.protection_controls","ACC.policy_alignment"):
                evidence[code]=dict(assess(code,record,datetime.now(timezone.utc)),method="AUTOMATED")
        for code,ref in [("LIN.source",meta["uri"]),("LIN.destination",meta["table"]),("PRO.source_identification",meta["uri"])]:
            evidence[code]=dict(status="VALID",score=1,scope="DATASET_COPY",method="AUTOMATED",reference=ref,generation=meta["generation"],observed_at=meta["observed_at"])
        if meta.get("description"):
            evidence.setdefault("DOC.table",dict(status="VALID",score=1,reference=meta["table"],detail=meta["description"]))
        schema = meta.get("schema") or []
        if schema:
            described = sum(bool((col.get("description") or "").strip()) for col in schema)
            evidence.setdefault("DOC.columns",dict(status="VALID",score=described/len(schema),
                numerator=described,denominator=len(schema),scope="PLATFORM",reference=meta["table"],
                method="AUTOMATED",observed_at=meta["observed_at"]))
        for field,code in [("owner","OWN.owner"),("steward","OWN.steward")]:
            value=(meta.get("labels") or {}).get(field)
            if value:
                evidence.setdefault(code,dict(status="VALID",score=1,detail=value,
                    method="AUTOMATED",scope="PLATFORM",reference=meta["table"],observed_at=meta["observed_at"]))
    selector = F.pmod(F.xxhash64(*keys, F.lit(seed)), F.lit(10)) == 0
    affected = 0
    if scenario != "Gốc":
        selected = df.filter(selector)
        affected = selected.count()
        if scenario == "Trùng khóa":
            df = df.unionByName(selected)
        else:
            df = df.withColumn(keys[0], F.when(selector, F.lit(None)).otherwise(F.col(keys[0])))
    def present(col):
        return F.coalesce(F.length(F.trim(F.col(col))) > 0, F.lit(False))
    n = df.count()
    if not n:
        raise ValueError("Bảng rỗng")
    complete = df.select(F.sum(sum(present(c).cast("long") for c in fields))).first()[0]
    qualified = df.dropna(subset=keys)
    for k in keys:
        qualified = qualified.where(present(k))
    key_rows = qualified.count()
    unique = qualified.select(*keys).distinct().count()
    rules = []
    def ratio(name, num, den):
        return dict(name=name, status="VALID" if den else "MISSING", score=num/den if den else 0, numerator=num, denominator=den, weight=1)
    if not config and asset != "customers":
        key, parent = ("customer_id","customers") if asset == "orders" else ("order_id","orders")
        child = df.where(present(key))
        if (Path("/olist") / ("olist_" + parent + "_dataset.csv")).exists():
            matched = child.join(read(parent).select(key).distinct(), key, "left_semi").count()
            rules.append(ratio("Khóa ngoại " + key, matched, child.count()))
        else:
            rules.append(ratio("Thiếu bảng " + parent,0,0))
    conditions = {"orders":[("order_purchase_timestamp", F.to_timestamp("order_purchase_timestamp").isNotNull())],
                  "customers":[("customer_state",F.col("customer_state").rlike("^[A-Z]{2}$"))],
                  "order_items":[(c,F.col(c).cast("decimal(18,4)") >= 0) for c in ("price","freight_value")]}
    checks=conditions.get(asset,[]) if not config else [(c,F.col(c).cast("decimal(38,8)")>=0) for c in config["nonnegative"]]
    for col, condition in checks:
        eligible = df.where(present(col))
        rules.append(ratio(col,eligible.where(condition).count(),eligible.count()))
    results = {"DQ":{"DQ.completeness":ratio("Điền đủ trường",complete,n*len(fields)),
                     "DQ.uniqueness":ratio("Khóa duy nhất",unique,key_rows),
                     "DQ.validity":dict(composite(rules),rules=rules) if rules else dict(status="MISSING",score=0,reason="Chưa cấu hình quy tắc hợp lệ")}}
    for code, entry in evidence.items():
        dim = code.split(".")[0]
        results.setdefault(dim,{})[code] = entry
    severe = any(e["status"]=="VALID" and e.get("evidence",{}).get("confirmed_severe_violation") is True for d in ("SEC","ACC") for e in results.get(d,{}).values())
    scored = evaluate(policy["dimensions"],results,severe=severe,
                      minimum_coverage=policy["scoring"]["minimum_coverage"],
                      suitable=policy["recommendation"]["suitable_score"],
                      caution=policy["recommendation"]["caution_score"])
    for row in scored["dimensions"]:
        code=row["code"]
        for check in policy["dimensions"][code]["checks"]:
            results.setdefault(code,{}).setdefault(check["code"],dict(status="MISSING",score=0,reason="Chưa có bằng chứng phù hợp"))
        row["name"]=policy["dimensions"][code]["name"]
        weight=policy["dimensions"][code]["weight"]
        row["loss_missing"]=weight*(100-row["coverage"])
        row["loss_observed"]=max(0,row["lost_points"]-row["loss_missing"])
    return dict(scored,asset=asset,scenario=scenario,seed=seed,affected=affected,rows=n,hashes=hashes,
                checks=results,policy=policy,catalog=meta,asset_config=config)
