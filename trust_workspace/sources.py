"""Public HTTPS sources only. Requests send no application or user credentials."""
from contextlib import closing
import csv
import hashlib
import json
import os
import re
import sqlite3
import time
import urllib.request
from pathlib import Path
from urllib.parse import unquote,urlsplit

from formats import EXTENSIONS,prepare
from profiling import MAX_FILE,expand,sha,valid_name


def validate_url(url):
    if not isinstance(url,str) or len(url)>2048 or any(ord(c)<33 for c in url) or "\\" in url:
        raise ValueError("URL nguồn không hợp lệ.")
    if url:
        p=urlsplit(url)
        if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443) or p.query or p.fragment:
            raise ValueError("Dùng URL HTTPS công khai, không có thông tin đăng nhập, query hoặc fragment.")
    return url


def download(url,target,allowed,limit):
    def check(address):
        p=urlsplit(address)
        if p.scheme!="https" or p.hostname not in allowed or p.username or p.password or p.port not in (None,443):
            raise ValueError("Máy chủ nguồn chưa được phép.")
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            check(newurl)
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    check(url)
    end=time.monotonic()+90
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),Redirect())
    with opener.open(url,timeout=10) as response,target.open("xb") as f:
        while chunk:=response.read(256*1024):
            if f.tell()+len(chunk)>limit or time.monotonic()>end:
                raise ValueError("Nguồn vượt giới hạn tải.")
            f.write(chunk)


def signature(path,key,db):
    """Canonical string comparison on unique keys; column and row order may differ."""
    db.execute("DROP TABLE IF EXISTS records")
    db.execute("CREATE TABLE records(k TEXT PRIMARY KEY, h BLOB)")
    with path.open(encoding="utf-8-sig",newline="") as f:
        rows=csv.reader(f,strict=True)
        cols=next(rows,[])
        if key not in cols or len(set(cols))!=len(cols):
            return None
        order=sorted(range(len(cols)),key=cols.__getitem__)
        i=cols.index(key)
        try:
            for row in rows:
                if len(row)!=len(cols) or not row[i].strip():
                    return None
                digest=hashlib.sha256(json.dumps([row[j] for j in order],ensure_ascii=False).encode()).digest()
                db.execute("INSERT INTO records VALUES(?,?)",(row[i],digest))
        except sqlite3.IntegrityError:
            return None
    result=hashlib.sha256(json.dumps(sorted(cols)).encode())
    for (digest,) in db.execute("SELECT h FROM records ORDER BY k"):
        result.update(digest)
    return result.hexdigest()


def verify(url,local,folder,key="",sheets=(),field=""):
    report=dict(url=url,state="no_source" if not url else "reference_only",files=[],metadata={},observed_at=time.time())
    if not url:
        return report
    p=urlsplit(url)
    allowed={x.strip().lower() for x in os.getenv("SOURCE_HOSTS","raw.githubusercontent.com").split(",") if x.strip()}
    folder.mkdir()
    try:
        if p.hostname in ("kaggle.com","www.kaggle.com"):
            m=re.fullmatch(r"/datasets/([\w-]+)/([\w-]+)(?:/versions/(\d+))?/?",p.path)
            if not m:
                return report
            slug="/".join(m.groups()[:2]); allowed={"www.kaggle.com","kaggle.com","api.kaggle.com","storage.googleapis.com"}
            meta=folder/"metadata.json"
            download("https://www.kaggle.com/api/v1/datasets/view/"+slug,meta,allowed,2*1024**2)
            obj=json.loads(meta.read_bytes())
            version=m[3] or obj.get("currentVersionNumber") or obj.get("versionNumber")
            report.update(state="metadata_only",metadata={k:obj[k] for k in ("title","subtitle","ownerName","ownerRef","ref","licenseName","lastUpdated","currentVersionNumber") if k in obj})
            if not version or not str(version).isdigit():
                return report
            report["metadata"]["version"]=int(version)
            report["metadata"]["dataset_id"]=slug
            file=folder/"reference.zip"
            download("https://www.kaggle.com/api/v1/datasets/download/"+slug+"?datasetVersionNumber="+str(version),file,allowed,MAX_FILE)
        else:
            filename=unquote(p.path.rsplit("/",1)[-1])
            if p.hostname not in allowed or not valid_name(filename,EXTENSIONS|{".zip"}):
                return report
            file=folder/filename
            download(url,file,allowed,MAX_FILE)
        extracted=folder/"expanded"; extracted.mkdir()
        refs=prepare(expand([file],extracted),folder/"tables",sheets,field)
        report["state"]="compared"
        matched=set()
        with closing(sqlite3.connect(folder/"comparison.db")) as db:
            for path,raw,name,sheet in local:
                exact=[r for r in refs if r[2]==name]
                related=exact or [r for r in refs if Path(r[1]).stem==raw.stem and r[3]==sheet]
                rec=dict(name=name,status="missing_reference")
                if len(related)==1:
                    other,orig,othername,_=related[0];matched.add(othername)
                    rec.update(reference=othername,expected_sha=sha(orig),status="matched" if sha(orig)==sha(raw) else "different")
                    if rec["status"]=="different" and key:
                        a=signature(path,key,db);b=signature(other,key,db)
                        rec["table_comparison"]="unavailable" if not a or not b else "equivalent" if a==b else "different"
                        rec["key"]=key
                report["files"].append(rec)
        report["reference_only_files"]=[r[2] for r in refs if r[2] not in matched]
    except Exception as exc:
        report.update(state="metadata_only" if report["metadata"] else "unavailable",error=type(exc).__name__,files=[])
    return report

