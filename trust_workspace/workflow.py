import hashlib
import json
import logging
import os
import re
import tempfile
import time
import uuid
from pathlib import Path

from formats import EXTENSIONS,prepare
from sources import validate_url,verify
from model import evaluate, validate
from profiling import MAX_FILE, MAX_FILES, MAX_TOTAL, expand, profile, sha, valid_name


class Conflict(ValueError):
    pass


def uid():
    return uuid.uuid4().hex


def raw(id,name):
    return f"raw/{id}/{name}"


def create(store,title,manifest,source_url="",sheets=None,json_field="",comparison_key=""):
    source_url=validate_url(source_url)
    sheets=[] if sheets is None else sheets
    if not isinstance(sheets,list) or len(sheets)>32 or any(not isinstance(x,str) or len(x)>31 for x in sheets):
        raise ValueError("Danh sách sheet không hợp lệ.")
    if any(not isinstance(x,str) or len(x)>128 for x in (json_field,comparison_key)):
        raise ValueError("Tên trường không hợp lệ.")
    if not isinstance(title,str) or not 1<=len(title.strip())<=120 or not isinstance(manifest,list) or not 1<=len(manifest)<=MAX_FILES:
        raise ValueError("Cần tên bộ dữ liệu và 1–32 tệp.")
    files=[]; names=set()
    for f in manifest:
        if not isinstance(f,dict):
            raise ValueError("Manifest không hợp lệ.")
        name,size=f.get("name"),f.get("size")
        if not valid_name(name,EXTENSIONS|{".zip"}) or name.casefold() in names or type(size)!=int or not 0<size<=MAX_FILE:
            raise ValueError("Tên, kích thước hoặc định dạng tệp không hợp lệ.")
        files.append(dict(name=name,size=size)); names.add(name.casefold())
    if sum(f["size"] for f in files)>MAX_TOTAL:
        raise ValueError("Tổng dữ liệu vượt 640 MiB.")
    dataset=hashlib.sha256(title.strip().casefold().encode()).hexdigest()
    v=dict(id=uid(),source_url=source_url,sheets=sheets,json_field=json_field,comparison_key=comparison_key,dataset=dataset,title=title.strip(),files=files,created=time.time(),state="uploading",job=None,
           profile=None,latest=None,history=[],error=None)
    store.create(v)
    return v


def item(store,id,index):
    v=store.get(id)
    if v["state"]!="uploading":
        raise Conflict("Phiên bản đã đóng upload.")
    if not 0<=index<len(v["files"]):
        raise ValueError("Tệp ngoài manifest.")
    return v["files"][index]


def queue(store,id,kind,request_id,form=None,expected_profile=None):
    if kind not in ("profile","score") or not isinstance(request_id,str) or not re.fullmatch("[a-f0-9]{32}",request_id):
        raise ValueError("Mã lần chạy không hợp lệ.")
    v=store.get(id)
    if kind=="profile":
        for f in v["files"]:
            if store.blob_size(raw(id,f["name"]))!=f["size"]:
                raise Conflict("Chưa nhận đủ tệp theo manifest.")
        fp=None
    else:
        if not v["profile"] or expected_profile!=v["profile"]:
            raise Conflict("Kết quả profiling đã thay đổi. Hãy tải lại biểu mẫu.")
        fp=validate(form,store.read_json(v["profile"]))
    payload=json.dumps(fp,sort_keys=True,ensure_ascii=False).encode()
    signature=hashlib.sha256(payload).hexdigest()
    form_key=None
    if fp:
        form_key=f"forms/{id}/{signature}.json"
        if store.blob_size(form_key) is None:
            try:
                store.put_json(form_key,fp)
            except Exception:
                if store.blob_size(form_key) is None:
                    raise
    def mark(v):
        if v["job"] and v["job"]["id"]==request_id:
            if v["job"]["signature"]!=signature or v["job"]["kind"]!=kind:
                raise Conflict("Mã yêu cầu đã dùng cho nội dung khác.")
            return False
        if any(x["id"]==request_id for x in v["history"]):
            return False
        if kind=="score" and v["profile"]!=expected_profile:
            raise Conflict("Kết quả profiling đã thay đổi.")
        if v["state"] in ("queued","running") and time.time()-v["job"]["updated"]<7200:
            raise Conflict("Phiên bản đang có một job.")
        v.update(state="queued",error=None,job=dict(id=request_id,kind=kind,updated=time.time(),
                 signature=signature,form=form_key,profile=v["profile"],lease=None))
        return True
    new=store.mutate(id,mark)
    if new and store.cloud:
        try:
            from google.cloud import run_v2
            run_v2.JobsClient().run_job(request={"name":os.environ["WORKER_JOB"],"overrides":{
                "container_overrides":[{"args":["worker.py",id,request_id]}]}})
        except Exception:
            # Ignore a late transport error if the worker already claimed the job.
            def failed(v):
                if v["state"]=="queued" and v["job"]["id"]==request_id:
                    v.update(state="failed",error="Không thể xác nhận yêu cầu chạy Cloud Run Job. Hãy chạy lại.")
            store.mutate(id,failed)
            raise
    return store.get(id)


def execute(store,id,run_id):
    lease=uid()
    def claim(v):
        j=v["job"]
        if not j or j["id"]!=run_id or (v["state"]!="queued" and not (
            v["state"]=="running" and time.time()-j["updated"]>=7200)):
            return None
        j.update(lease=lease,updated=time.time()); v["state"]="running"
        return dict(j)
    job=store.mutate(id,claim)
    if job is None:
        return False
    v=store.get(id)
    try:
        if job["kind"]=="profile":
            with tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp); incoming=folder/"input"; expanded=folder/"expanded"
                incoming.mkdir(); expanded.mkdir()
                paths=[]; manifest=[]
                for f in v["files"]:
                    path=incoming/f["name"]; store.fetch(raw(id,f["name"]),path)
                    if path.stat().st_size!=f["size"]:
                        raise ValueError("Tệp thay đổi so với manifest.")
                    paths.append(path); manifest.append({**f,"sha256":sha(path)})
                documents=[]
                files=expand(paths,expanded,documentation=documents)
                sheets=v.get("sheets",[]); field=v.get("json_field","")
                prepared=prepare(files,folder/"tables",sheets,field)
                data=profile(files,folder,prepared=prepared)
                data["source_verification"]=verify(v.get("source_url",""),prepared,folder/"reference",v.get("comparison_key",""),sheets,field)
                evidence={r["name"]:r for r in data["source_verification"]["files"]}
                for table in data["tables"]:
                    table["source_evidence"]=evidence.get(table["name"],{})
                data.update(manifest=manifest,documentation_files=documents,version=id,run=run_id,observed_at=time.time(),
                            storage_controls=store.observed_controls(),storage_backend="gcs" if store.cloud else "local")
        else:
            form=store.read_json(job["form"])
            data=evaluate(store.read_json(job["profile"]),form)
            data.update(version=id,run=run_id,observed_at=time.time(),profile=job["profile"],evidence=form)
            previous=store.previous_score(v)
            if previous:
                prior=store.read_json(previous)
                data["comparison"]=compare(prior,data)
        key=f"results/{id}/{run_id}/{lease}.json"
        store.put_json(key,data)
        def commit(v):
            if v["job"]["lease"]!=lease:
                return
            if job["kind"]=="profile":
                v["profile"]=key
            else:
                v["latest"]=key
            record=dict(id=run_id,kind=job["kind"],key=key,at=time.time())
            if job["kind"]=="score":
                record.update(score=data["dataset"]["score"],coverage=data["dataset"]["coverage"],status=data["status"])
            v["history"]=(v["history"]+[record])[-100:]
            v.update(state="ready",error=None)
        store.mutate(id,commit)
        return True
    except Exception as exc:
        logging.exception("Job failed: %s",run_id)
        message=str(exc)[:400] if isinstance(exc,(ValueError,UnicodeError)) else "Không đọc được dữ liệu hoặc worker gặp lỗi. Kiểm tra CSV/ZIP và nhật ký job."
        def fail(v):
            if v["job"]["lease"]==lease:
                v.update(state="failed",error=message)
        store.mutate(id,fail)
        return False


def compare(prior,current):
    def policy(data):
        form=data["evidence"]
        tables={name:{k:value for k,value in cfg.items() if k!="expected_sha"}
                for name,cfg in form["tables"].items()}
        automatic_rules=tuple((key,rule["label"],rule["scope"])
                              for key,dimension in data.get("automatic",{}).get("dimensions",{}).items()
                              for rule in dimension["rules"] if not rule["na"])
        return (data["model"],form["purpose"],form["freshness"],tables,form.get("domain",""),
                form.get("manual_weights"),sorted(automatic_rules))
    comparable=policy(prior)==policy(current)
    a,b=prior["dataset"],current["dataset"]
    delta=round(b["score"]-a["score"],2) if comparable and None not in (a["score"],b["score"]) else None
    coverage=round(b["coverage"]-a["coverage"],2)
    return dict(previous_run=prior["run"],comparable=comparable,delta=delta,coverage_delta=coverage,
                alert=comparable and (coverage<=-10 or (delta is not None and delta<=-5 and abs(coverage)<.01)))

