"""Exercise the running React/FastAPI deployment and persist real evaluation results."""
import json
from urllib.request import Request, urlopen

URL = "http://127.0.0.1:8501"

def read(path, body=None):
    payload = json.dumps(body).encode() if body is not None else None
    req = Request(URL + path, data=payload, headers={"Content-Type":"application/json"})
    with urlopen(req, timeout=420) as response:
        return response.read()

def api(path, body=None):
    return json.loads(read("/api/" + path, body))

def main():
    assert b"/static/portal.js" in read("/")
    assert len(read("/static/portal.js")) > 10000
    assets = api("assets")
    jobs = [(a,"Gốc") for a in ("customers","orders","order_items","nyc_yellow_taxi") if a in assets]
    jobs += [("orders","Trùng khóa"),("orders","Thiếu khóa")]
    scores={}
    for asset,scenario in jobs:
        result_id=api("evaluations",{"asset":asset,"scenario":scenario})["id"]
        path="evaluations/"+result_id
        r=api(path)
        assert len(r["dimensions"])==9 and r["rows"]>0
        assert api(path+"/compare")["weighted"]==r["score"]
        assert b"coverage" in read("/api/"+path+"/csv") and b"Trust Report" in read("/api/"+path+"/report")
        if scenario=="Gốc":
            scores[asset]=r["score"]
        else:
            assert r["affected"]>0 and r["score"]<scores[asset]
        print(asset,scenario,r["rows"],round(r["score"],3),round(r["coverage"],3),flush=True)
    assert api("history") and api("policies")
    print("Catalog edges:",len(api("lineage")),flush=True)

if __name__=="__main__":
    main()
