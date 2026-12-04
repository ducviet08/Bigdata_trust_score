"""Exercise the running local HTTP service plus its independent worker on seven Olist CSVs."""
import argparse
import json
import time
import urllib.request
from pathlib import Path
from uuid import uuid4


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw_dir",type=Path);p.add_argument("--url",default="http://127.0.0.1:8080")
    args=p.parse_args()
    def request(path,data=None,method=None):
        binary=isinstance(data,bytes)
        payload=data if binary else (json.dumps(data).encode() if data is not None else None)
        req=urllib.request.Request(args.url+path,data=payload,method=method,headers={
            "Content-Type":"application/octet-stream" if binary else "application/json","X-Trust-Client":"workspace"})
        with urllib.request.urlopen(req,timeout=180) as response:
            return json.load(response)
    def wait(base):
        deadline=time.monotonic()+1200
        while time.monotonic()<deadline:
            record=request(base)
            if record["state"]=="ready":
                return record
            if record["state"]=="failed":
                raise RuntimeError(record["error"])
            time.sleep(1)
        raise TimeoutError("Worker chưa hoàn tất.")
    files=sorted(args.raw_dir.glob("olist_*_dataset.csv"))
    assert len(files)==7,"Cần bảy CSV Olist trong thư mục đầu vào."
    v=request("/api/versions",{"title":"Olist · kiểm chứng doanh thu",
              "files":[dict(name=f.name,size=f.stat().st_size) for f in files]})
    base="/api/versions/"+v["id"]
    for i,f in enumerate(files):
        session=request(base+f"/files/{i}/session",{})
        assert not session["direct"],"Công cụ kiểm thử dành cho local."
        request(session["url"],f.read_bytes(),"PUT")
    request(base+"/runs/profile",{"request_id":uuid4().hex})
    ready=wait(base)
    data=request(base+"/results/profile")
    tables={t["name"]:t for t in data["tables"]}
    assert sum(t["rows"] for t in tables.values())==1547756
    assert tables["olist_geolocation_dataset.csv"]["duplicate_rows"]==261831
    form={"purpose":"Phân tích doanh thu","freshness":"static","tables":{}}
    for name,t in tables.items():
        form["tables"][name]=dict(required=t["key_columns"],key="@olist" if t["key_columns"] else "",
                                 check_refs=bool(t["refs"]),check_validity=bool(t["validity"]),
                                 weight=2 if name in ("olist_orders_dataset.csv","olist_order_items_dataset.csv",
                                                      "olist_order_payments_dataset.csv") else 1)
    request(base+"/runs/score",{"profile":ready["profile"],"request_id":uuid4().hex,"form":form})
    wait(base);result=request(base+"/results/latest")
    assert len(result["tables"])==7 and len(result["dataset"]["dimensions"])==9
    assert 0<result["dataset"]["coverage"]<100
    print(json.dumps({"version":v["id"],"tables":len(tables),"rows":1547756,"engine":data["engine"],
                      "score":result["dataset"]["score"],"coverage":result["dataset"]["coverage"],
                      "status":result["status"]},indent=2))


if __name__=="__main__":
    main()

