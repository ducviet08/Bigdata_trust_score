"""Local Trust Portal API. Persist results in the same PostgreSQL volume as the original UI."""
import csv
import html
import io
import json
import math
import os
import re
import threading
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Literal

import psycopg2
from psycopg2.extras import Json
import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from evidence import assess
from pipeline import ASSETS, run
from scoring import evaluate

app = FastAPI(title="Enterprise Data Trust Portal", version="1.0")
DATA = Path("/olist")
BASE = yaml.safe_load(Path("policy.yaml").read_text(encoding="utf8"))
DEFAULT = {code: spec["weight"] for code, spec in BASE["dimensions"].items()}
TRANSPORT = dict(DQ=.35, LIN=.08, PRO=.12, FRE=.12, SEC=.08, ACC=.08, OWN=.05, DOC=.07, INC=.05)
TAXI = dict(domain="transport", filename="yellow_tripdata_2024-01.parquet",
            keys=["VendorID","tpep_pickup_datetime","tpep_dropoff_datetime","PULocationID","DOLocationID"],
            required=["VendorID","tpep_pickup_datetime","tpep_dropoff_datetime","trip_distance"],
            nonnegative=["trip_distance"])
LOCK = threading.Lock()
NAMES = {c["code"] for dim in BASE["dimensions"].values() for c in dim["checks"]}

def query(sql, args=(), fetch=True):
    with closing(psycopg2.connect(
        host=os.environ.get("PGHOST", "db"),
        user=os.environ.get("PGUSER", "postgres"),
        dbname=os.environ.get("PGDATABASE", "postgres"),
    )) as conn:
        with conn, conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall() if fetch else None

@app.on_event("startup")
def initialize():
    query("""CREATE TABLE IF NOT EXISTS evaluations(id uuid PRIMARY KEY, created_at timestamptz DEFAULT now(), asset text NOT NULL, result jsonb NOT NULL);
             CREATE TABLE IF NOT EXISTS registered_assets(name text PRIMARY KEY, config jsonb NOT NULL);
             CREATE TABLE IF NOT EXISTS domain_policies(domain text PRIMARY KEY, weights jsonb NOT NULL);
             CREATE TABLE IF NOT EXISTS policy_versions(id bigserial PRIMARY KEY, domain text NOT NULL, weights jsonb NOT NULL, created_at timestamptz DEFAULT now());
             CREATE INDEX IF NOT EXISTS evaluation_asset_date ON evaluations(asset,created_at DESC);
             INSERT INTO policy_versions(domain,weights) SELECT domain,weights FROM domain_policies d
             WHERE NOT EXISTS(SELECT 1 FROM policy_versions p WHERE p.domain=d.domain)""", fetch=False)
    for domain, weights in [(BASE["domain"],DEFAULT),("transport",TRANSPORT)]:
        query("INSERT INTO policy_versions(domain,weights) SELECT %s,%s WHERE NOT EXISTS(SELECT 1 FROM policy_versions WHERE domain=%s)",
              (domain,Json(weights),domain),False)
    if (DATA / TAXI["filename"]).is_file():
        query("INSERT INTO registered_assets VALUES (%s,%s) ON CONFLICT DO NOTHING",("nyc_yellow_taxi",Json(TAXI)),False)

def registry():
    assets = {name: dict(filename="olist_"+name+"_dataset.csv",domain=BASE["domain"],keys=keys,required=required,nonnegative=[])
              for name,(keys,required) in ASSETS.items()}
    assets.update(query("SELECT name,config FROM registered_assets ORDER BY name"))
    return assets

def asset_config(name):
    config = registry().get(name)
    if not config:
        raise HTTPException(404, "Không tìm thấy tài sản")
    return config

@app.get("/api/policies")
def policies():
    return [dict(id=i,domain=d,weights=w,created_at=t) for i,d,w,t in query(
        "SELECT id,domain,weights,created_at FROM policy_versions ORDER BY id DESC")]

class Policy(BaseModel):
    domain: str
    weights: Dict[str,float]

@app.post("/api/policies", status_code=201)
def save_policy(p: Policy):
    if not p.domain.strip() or set(p.weights)!=set(DEFAULT) or not all(math.isfinite(x) and x>=0 for x in p.weights.values()) or not math.isclose(sum(p.weights.values()),1,abs_tol=1e-9):
        raise HTTPException(422,"Cần đủ 9 trọng số không âm với tổng bằng 1")
    return query("INSERT INTO policy_versions(domain,weights) VALUES(%s,%s) RETURNING id",(p.domain.strip(),Json(p.weights)))[0][0]

@app.get("/api/files")
def files():
    return sorted(p.name for p in DATA.iterdir() if p.is_file() and p.suffix.lower() in (".csv",".parquet"))

class Asset(BaseModel):
    name: str
    filename: str
    domain: str
    keys: List[str]
    required: List[str]
    nonnegative: List[str] = Field(default_factory=list)

@app.post("/api/assets",status_code=201)
def register(p: Asset):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",p.name) or p.name in ASSETS or p.filename not in files() or not p.keys or not p.required or p.domain not in {v["domain"] for v in policies()}:
        raise HTTPException(422,"Kiểm tra tên tài sản, tệp, lĩnh vực và cột bắt buộc")
    cfg=p.dict(exclude={"name"})
    if not query("INSERT INTO registered_assets VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING name",(p.name,Json(cfg))):
        raise HTTPException(409,"Tên tài sản đã tồn tại")
    return cfg

@app.get("/api/history")
def history():
    rows=query("""SELECT id,asset,created_at,result->>'scenario',result->'score',result->'coverage',result->'rows',
                  result->'affected',result->'severe_alert',result->'policy',result->'hashes'
                  FROM evaluations ORDER BY created_at,id""")
    prior={}
    out=[]
    for i,a,t,s,score,cov,n,affected,severe,policy,hashes in rows:
        key=(a,json.dumps(policy,sort_keys=True))
        prev=prior.get(key)
        comparable=prev and (s=="Gốc" or prev[1]==hashes)
        delta=score-prev[0]["score"] if comparable else None
        alerts=[]
        if severe: alerts.append("Vi phạm nghiêm trọng")
        if comparable:
            if -delta>=policy["alerts"]["score_drop_points"]: alerts.append("Suy giảm điểm")
            if prev[0]["coverage"]-cov>=policy["alerts"]["coverage_drop_points"]: alerts.append("Suy giảm bằng chứng")
        row=dict(id=str(i),asset=a,created_at=t,scenario=s,score=score,coverage=cov,rows=n,affected=affected,
                 delta=delta,alerts=alerts,version=policy["version"])
        if s=="Gốc": prior[key]=(row,hashes)
        out.append(row)
    return out[::-1]

@app.get("/api/assets")
def assets():
    return registry()

@app.get("/api/incidents")
def incidents():
    # A register can recur in many snapshots. Keep its latest recorded observation per asset.
    rows=query("""SELECT DISTINCT ON (asset) asset, created_at,
               result #> '{checks,INC,INC.incident_risk,evidence}'
               FROM evaluations WHERE result->>'scenario'='Gốc'
               AND result #> '{checks,INC,INC.incident_risk,evidence}' IS NOT NULL
               ORDER BY asset,created_at DESC,id DESC""")
    return [dict(asset=a,observed_at=t,reference=r.get("reference"),complete=r.get("register_complete",False),
                 incidents=r.get("incidents",[])) for a,t,r in rows]

@app.get("/api/lineage")
def lineage():
    snap=DATA/"catalog-snapshot.json"
    meta=json.loads(snap.read_text(encoding="utf-8-sig")) if snap.exists() else {}
    return [dict(asset=a,source=m["uri"],destination=m["table"],observed_at=m["observed_at"])
            for a,c in registry().items() for m in [meta.get(c["filename"])] if m]

class Evaluation(BaseModel):
    asset: str
    scenario: Literal["Gốc","Trùng khóa","Thiếu khóa"]="Gốc"
    seed: int=19
    evidence: dict=Field(default_factory=dict)

@app.post("/api/evaluations",status_code=201)
def evaluate_asset(p: Evaluation):
    cfg=asset_config(p.asset)
    if not LOCK.acquire(blocking=False):
        raise HTTPException(409,"Đang chấm một tài sản khác")
    try:
        version,weights=query("SELECT id,weights FROM policy_versions WHERE domain=%s ORDER BY id DESC LIMIT 1",(cfg["domain"],))[0]
        sidecar=DATA/(cfg["filename"]+".evidence.json")
        records=json.loads(sidecar.read_text(encoding="utf-8-sig")) if sidecar.is_file() else {}
        records.update(p.evidence)
        if any(k not in NAMES or k.startswith("DQ.") for k in records):
            raise ValueError("Mã bằng chứng không hợp lệ")
        now=datetime.now(timezone.utc)
        measurements={k:assess(k,r,now) for k,r in records.items()}
        result=run(p.asset,p.scenario,p.seed,measurements,None if p.asset in ASSETS else cfg,weights)
        result["policy"]["version"]=f"{BASE['version']}/v{version}"
        result["policy"]["policy_code"]=cfg["domain"]
        ident=str(uuid.uuid4())
        query("INSERT INTO evaluations(id,asset,result) VALUES(%s,%s,%s)",(ident,p.asset,Json(result)),False)
        return {"id":ident}
    except (ValueError,TypeError,KeyError,FileNotFoundError) as e:
        raise HTTPException(422,str(e)) from e
    finally:
        LOCK.release()

@app.get("/api/evaluations/{ident}")
def detail(ident: uuid.UUID):
    rows=query("SELECT result FROM evaluations WHERE id=%s",(str(ident),))
    if not rows: raise HTTPException(404,"Không tìm thấy kết quả")
    return rows[0][0]

@app.get("/api/evaluations/{ident}/compare")
def compare(ident: uuid.UUID):
    r=detail(ident)
    dims=r["policy"]["dimensions"]
    alt={c:dict(spec,weight=1/len(dims)) for c,spec in dims.items()}
    equal=evaluate(alt,r["checks"],severe=r["severe_alert"])
    return dict(weighted=r["score"],equal=equal["score"])

@app.get("/api/evaluations/{ident}/csv")
def export(ident: uuid.UUID):
    r=detail(ident)
    stream=io.StringIO()
    writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for row in r["dimensions"] for k in row)))
    writer.writeheader()
    writer.writerows(r["dimensions"])
    return Response("\ufeff"+stream.getvalue(),media_type="text/csv",headers={"Content-Disposition":f'attachment; filename="trust-{ident}.csv"'})

@app.get("/api/evaluations/{ident}/report")
def report(ident: uuid.UUID):
    r=detail(ident)
    body=html.escape(json.dumps(r,ensure_ascii=False,indent=2))
    return Response('<!doctype html><meta charset=utf-8><title>Trust Report</title><h1>Trust Report</h1><pre>'+body+'</pre>',
                    media_type="text/html",headers={"Content-Disposition":f'attachment; filename="trust-{ident}.html"'})

app.mount("/static",StaticFiles(directory="static"),name="static")
@app.get("/")
def home():
    return FileResponse("static/index.html")
