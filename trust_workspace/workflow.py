import hashlib
import json
import logging
import os
import re
import tempfile
import time
import uuid
from pathlib import Path

from industry import PROFILES
from retail import assess
from formats import EXTENSIONS,prepare
from sources import validate_url,verify
from run_metrics import RunMetrics
from model import evaluate, validate, validate_domain, validate_new_rating_levels
from profiling import MAX_FILE, MAX_FILES, MAX_TOTAL, MIB, expand, explain_name_error, profile, sha, valid_name


class Conflict(ValueError):
    pass


def uid():
    return uuid.uuid4().hex


def raw(id,name):
    return f"raw/{id}/{name}"


def _validate_options(title,source_url="",sheets=None,json_field="",comparison_key=""):
    source_url=validate_url(source_url)
    sheets=[] if sheets is None else sheets
    if not isinstance(sheets,list) or len(sheets)>32 or any(not isinstance(x,str) or len(x)>31 for x in sheets):
        raise ValueError("Danh sách sheet không hợp lệ.")
    if any(not isinstance(x,str) or len(x)>128 for x in (json_field,comparison_key)):
        raise ValueError("Tên trường không hợp lệ.")
    if not isinstance(title,str) or not 1<=len(title.strip())<=120:
        raise ValueError("Cần tên bộ dữ liệu hợp lệ.")
    return title.strip(),source_url,sheets,json_field,comparison_key


def _validate_manifest(manifest):
    if not isinstance(manifest,list) or not 1<=len(manifest)<=MAX_FILES:
        raise ValueError(f"Cần 1–{MAX_FILES} tệp (hiện có {len(manifest) if isinstance(manifest,list) else 0}).")
    files=[]; names=set()
    for f in manifest:
        if not isinstance(f,dict):
            raise ValueError("Manifest không hợp lệ.")
        name,size=f.get("name"),f.get("size")
        err=explain_name_error(name,EXTENSIONS|{".zip"})
        if err:
            raise ValueError(err)
        if name.casefold() in names:
            raise ValueError(f"Trùng tên tệp '{name}' trong danh sách nộp.")
        if type(size)!=int or size<=0:
            raise ValueError(f"Tệp '{name}' bị rỗng (0 byte) hoặc kích thước không hợp lệ.")
        if size>MAX_FILE:
            raise ValueError(f"Tệp '{name}' nặng {size/MIB:.1f} MiB, vượt giới hạn {MAX_FILE//(1024**3)} GiB mỗi tệp.")
        files.append(dict(name=name,size=size)); names.add(name.casefold())
    if sum(f["size"] for f in files)>MAX_TOTAL:
        raise ValueError(f"Tổng dữ liệu vượt giới hạn {MAX_TOTAL // (1024**3)} GiB.")
    return files


def create(store,title,manifest,source_url="",sheets=None,json_field="",comparison_key="",*,domain=None,domain_description="",industry_code=None,relative_paths=None):
    title,source_url,sheets,json_field,comparison_key=_validate_options(title,source_url,sheets,json_field,comparison_key)
    if industry_code is not None:
        if not industry_code:
            raise ValueError("INDUSTRY_REQUIRED")
        if not isinstance(industry_code,str) or industry_code not in PROFILES or domain:
            raise ValueError("INVALID_INDUSTRY")
        if not manifest:
            raise ValueError("FILES_REQUIRED")
    files=_validate_manifest(manifest)
    dataset=hashlib.sha256(title.casefold().encode()).hexdigest()
    v=dict(id=uid(),source_url=source_url,sheets=sheets,json_field=json_field,comparison_key=comparison_key,dataset=dataset,title=title,files=files,created=time.time(),state="uploading",job=None,
           profile=None,latest=None,history=[],error=None)
    if domain is not None or domain_description != "":
        v["domain"],v["domain_description"]=validate_domain(domain,domain_description)
    if industry_code:
        paths = relative_paths if relative_paths is not None else [f["name"] for f in files]
        if not isinstance(paths,list) or len(paths)!=len(files) or any(
                not isinstance(p,str) or len(p)>512 or ".." in p.split("/") or p.startswith("/") for p in paths):
            raise ValueError("Đường dẫn tương đối không hợp lệ")
        v.update(industry_code=industry_code,relative_paths=paths,selection_source="USER",profile_version="2.3")
    store.create(v)
    return v


def update_input(store,id,title,manifest=None,source_url="",sheets=None,json_field="",comparison_key="",*,domain=None,domain_description=""):
    title,source_url,sheets,json_field,comparison_key=_validate_options(title,source_url,sheets,json_field,comparison_key)
    files=_validate_manifest(manifest) if manifest is not None else None
    if store.get(id).get("industry_code"):
        raise Conflict("Hãy tạo phiên bản mới để thay đổi đầu vào.")
    domain_settings = None
    if domain is not None or domain_description != "":
        domain_settings=validate_domain(domain,domain_description)
    dataset=hashlib.sha256(title.casefold().encode()).hexdigest()
    def edit(v):
        if v["state"] in ("queued","running") and v.get("job") and time.time()-v["job"]["updated"]<7200:
            raise Conflict("Phiên bản đang có một job.")
        v.update(title=title,dataset=dataset,source_url=source_url,sheets=sheets,json_field=json_field,comparison_key=comparison_key,error=None)
        if domain_settings is not None:
            v["domain"],v["domain_description"]=domain_settings
        if files is not None:
            v["files"]=files
            v["state"]="uploading"
            v["profile"]=None
            return True
        if v["state"]=="failed":
            v["state"]="ready"
        return False
    replace_files=store.mutate(id,edit)
    if replace_files:
        store.delete_prefix(f"raw/{id}/")
    return store.get(id)


def delete_history(store,id,run_id):
    def remove(v):
        if v["state"] in ("queued","running") and v.get("job") and time.time()-v["job"]["updated"]<7200:
            raise Conflict("Phiên bản đang có một job.")
        idx=next((i for i,h in enumerate(v["history"]) if h["id"]==run_id),None)
        if idx is None:
            raise KeyError(run_id)
        removed=v["history"].pop(idx)
        if v["latest"]==removed["key"]:
            v["latest"]=next((h["key"] for h in reversed(v["history"]) if h["kind"]=="score"),None)
        if v["profile"]==removed["key"]:
            v["profile"]=next((h["key"] for h in reversed(v["history"]) if h["kind"]=="profile"),None)
        return removed["key"]
    key=store.mutate(id,remove)
    store.delete(key)
    return store.get(id)


def delete_version(store,id):
    v=store.get(id)
    if v["state"] in ("queued","running") and v.get("job") and time.time()-v["job"]["updated"]<7200:
        raise Conflict("Phiên bản đang có một job.")
    store.delete_version(id)


def item(store,id,index):
    v=store.get(id)
    if v["state"]!="uploading":
        raise Conflict("Phiên bản đã đóng upload.")
    if not 0<=index<len(v["files"]):
        raise ValueError("Tệp ngoài manifest.")
    return v["files"][index]


def queue(store,id,kind,request_id,form=None,expected_profile=None,*,upload_seconds=None):
    if kind not in ("profile","score") or not isinstance(request_id,str) or not re.fullmatch("[a-f0-9]{32}",request_id):
        raise ValueError("Mã lần chạy không hợp lệ.")
    v=store.get(id)
    previous_score_key = v.get("latest")
    reused_legacy = False
    if kind=="profile":
        if upload_seconds is not None and (type(upload_seconds) not in (int,float) or not 0 <= upload_seconds <= 86400):
            raise ValueError("Thời gian tải lên không hợp lệ.")
        for f in v["files"]:
            if store.blob_size(raw(id,f["name"]))!=f["size"]:
                raise Conflict("Chưa nhận đủ tệp theo manifest.")
        fp=None
        if v.get("industry_code"):
            if form is None and v["profile"]:
                form=store.read_json(v["profile"]).get("options")
            if form is not None and (not isinstance(form,dict) or set(form)-{"mapping","evidence"} or
                    any(not isinstance(x,dict) for x in form.values())):
                raise ValueError("Cấu hình đánh giá không hợp lệ")
            fp=form
    else:
        if v.get("industry_code"):
            raise ValueError("Dùng lần chạy profile để đánh giá lại theo ngành.")
        if not v["profile"] or expected_profile!=v["profile"]:
            raise Conflict("Kết quả profiling đã thay đổi. Hãy tải lại biểu mẫu.")
        fp=validate(form,store.read_json(v["profile"]))
        if not (v["job"] and v["job"]["id"] == request_id) and not any(
                entry["id"] == request_id for entry in v["history"]):
            previous = store.read_json(previous_score_key).get("evidence", {}) if previous_score_key else {}
            reused_legacy = validate_new_rating_levels(fp["label_ratings"], previous)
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
        if v.get("industry_code") and v["profile"] != expected_profile:
            raise Conflict("Hãy tải lại kết quả mới nhất.")
        if kind=="score" and v["profile"]!=expected_profile:
            raise Conflict("Kết quả profiling đã thay đổi.")
        if reused_legacy and v.get("latest") != previous_score_key:
            raise Conflict("Điểm đã lưu thay đổi. Hãy tải lại biểu mẫu.")
        if kind=="score" and v.get("domain") and (v["domain"],v["domain_description"])!=(fp["domain"],fp["domain_description"]):
            raise Conflict("Lĩnh vực đánh giá đã thay đổi. Hãy tải lại biểu mẫu.")
        if v["state"] in ("queued","running") and time.time()-v["job"]["updated"]<7200:
            raise Conflict("Phiên bản đang có một job.")
        v.update(state="queued",error=None,job=dict(id=request_id,kind=kind,updated=time.time(),
                 signature=signature,form=form_key,profile=v["profile"],lease=None))
        if kind=="profile" and upload_seconds is not None:
            v["job"]["upload_seconds"] = round(upload_seconds, 6)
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
                with RunMetrics(folder) as metrics:
                    paths=[]; manifest=[]
                    with metrics.stage("fetch_and_hash"):
                        for f in v["files"]:
                            path=incoming/f["name"]; store.fetch(raw(id,f["name"]),path)
                            if path.stat().st_size!=f["size"]:
                                raise ValueError("Tệp thay đổi so với manifest.")
                            paths.append(path); manifest.append({**f,"sha256":sha(path)})
                    documents=[]
                    with metrics.stage("expand"):
                        files=expand(paths,expanded,documentation=documents)
                    sheets=v.get("sheets",[]); field=v.get("json_field","")
                    engine=os.getenv("PROFILE_ENGINE","duckdb")
                    compare_content = bool(v.get("source_url") and v.get("comparison_key"))
                    parquet = (engine == "duckdb" and os.getenv("JSON_TABLE_FORMAT") == "parquet"
                               and not compare_content)
                    with metrics.stage("prepare"):
                        prepared=prepare(files,folder/"tables",sheets,field,native_duckdb=(engine=="duckdb"),
                                         json_parquet=parquet)
                    if v.get("industry_code"):
                        with metrics.stage("industry"):
                            options=store.read_json(job["form"]) if job["form"] else {}
                            data=assess(prepared,folder,v,options,job["updated"])
                            data["relative_paths"]=v["relative_paths"]
                    else:
                        with metrics.stage("profile"):
                            previous_key=store.previous_result(v, "profile")
                            previous=None
                            if previous_key:
                                try:
                                    previous=store.read_json(previous_key)
                                except Exception:
                                    logging.warning("Previous profile unavailable; recomputing statistics.", exc_info=True)
                            if previous and previous.get("json_field") != field:
                                previous=None
                            data=profile(files,folder,engine=engine,prepared=prepared,previous=previous)
                        with metrics.stage("verify_source"):
                            data["source_verification"]=verify(v.get("source_url",""),prepared,folder/"reference",v.get("comparison_key",""),sheets,field)
                        evidence={r["name"]:r for r in data["source_verification"]["files"]}
                        for table in data["tables"]:
                            table["source_evidence"]=evidence.get(table["name"],{})
                    data.update(manifest=manifest,documentation_files=documents,version=id,run=run_id,observed_at=time.time(),
                                json_field=field, storage_controls=store.observed_controls(),
                                storage_backend="gcs" if store.cloud else "local")
                data["performance"] = metrics.report()
                if "upload_seconds" in job:
                    data["performance"]["upload_seconds"] = job["upload_seconds"]
        else:
            with RunMetrics() as metrics, metrics.stage("score"):
                form=store.read_json(job["form"])
                data=evaluate(store.read_json(job["profile"]),form)
            data["performance"] = metrics.report()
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
            if "final_status" in data:
                record.update(score=data["published_score"],coverage=data["coverage"],status=data["final_status"])
            if job["kind"]=="score":
                record.update(score=data["dataset"]["score"],coverage=data["dataset"]["coverage"],status=data["status"])
            v["history"]=(v["history"]+[record])[-100:]
            v.update(state="ready",error=None)
        store.mutate(id,commit)
        return True
    except Exception as exc:
        logging.exception("Job failed: %s",run_id)
        message=str(exc)[:800] if isinstance(exc,(ValueError,UnicodeError)) else f"Không đọc được dữ liệu hoặc worker gặp lỗi ({type(exc).__name__}: {str(exc)[:300]})."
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
                form.get("domain_description",""),
                form.get("manual_weights"),sorted(automatic_rules))
    comparable=policy(prior)==policy(current)
    a,b=prior["dataset"],current["dataset"]
    delta=round(b["score"]-a["score"],2) if comparable and None not in (a["score"],b["score"]) else None
    coverage=round(b["coverage"]-a["coverage"],2)
    changes = []
    if comparable:
        groups = [("table", prior.get("tables", {}), current.get("tables", {}))]
        for section in ("automatic", "manual"):
            groups.append((section, prior.get(section, {}).get("dimensions", {}),
                           current.get(section, {}).get("dimensions", {})))
        for scope, before_items, after_items in groups:
            for key in sorted(before_items.keys() & after_items.keys()):
                before, after = before_items[key], after_items[key]
                scores = [before["score"], after["score"]]
                coverages = [before["coverage"], after["coverage"]]
                if scores[0] != scores[1] or coverages[0] != coverages[1]:
                    changes.append(dict(scope=scope, label=after.get("label", key),
                                        scores=scores, coverages=coverages))
    return dict(previous_run=prior["run"],comparable=comparable,delta=delta,coverage_delta=coverage,
                changes=changes,
                alert=comparable and (coverage<=-10 or (delta is not None and delta<=-5 and abs(coverage)<.01)))

