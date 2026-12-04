"""Versioned rule model. Missing evidence affects coverage; measured failures affect score."""
import math
import re

VERSION = "1.1"
WEIGHTS = {"quality":30,"lineage":10,"provenance":10,"freshness":10,"security":10,
           "access":10,"ownership":5,"documentation":5,"incidents":10}
LABELS = dict(zip(WEIGHTS, ["Chất lượng","Lineage","Nguồn gốc","Độ mới","Bảo mật",
                            "Tuân thủ truy cập","Chủ sở hữu","Tài liệu","Lịch sử sự cố"]))
FIELDS = {"source","snapshot","owner","contact","owner_review","source_verified","upstream",
          "security","access","docs","freshness","fresh_due","fresh_ontime","incident_log",
          "minor","medium","severe","open_minor","open_medium","open_severe","tables","purpose"}
ATTEST = ("owner_review","source_verified","upstream","security","access","docs","incident_log")


def validate(form, profile):
    if not isinstance(form,dict) or set(form)-FIELDS:
        raise ValueError("Biểu mẫu có trường không hợp lệ.")
    out = {}
    for key in ("source","snapshot","owner","contact","purpose"):
        value = form.get(key,"")
        if not isinstance(value,str) or len(value)>1000:
            raise ValueError("Giá trị văn bản quá dài.")
        out[key] = value.strip()
    for key in ATTEST:
        value = form.get(key,{})
        if not isinstance(value,dict):
            raise ValueError("Bằng chứng không hợp lệ.")
        state, ref = value.get("state","unknown"),value.get("ref","")
        if state not in ("unknown","pass","fail") or not isinstance(ref,str) or len(ref)>1000 or (state!="unknown" and not ref.strip()):
            raise ValueError(f"{LABELS.get(key,key)}: cần tham chiếu cho kết luận đạt hoặc vi phạm.")
        out[key] = dict(state=state,ref=ref.strip())
    out["freshness"] = form.get("freshness","unknown")
    if out["freshness"] not in ("unknown","static","periodic"):
        raise ValueError("Loại cập nhật không hợp lệ.")
    for k in ("fresh_due","fresh_ontime","minor","medium","severe","open_minor","open_medium","open_severe"):
        x = form.get(k,0)
        if type(x) is not int or not 0<=x<=10000000:
            raise ValueError("Các số đếm phải là số nguyên không âm.")
        out[k] = x
    if out["fresh_ontime"]>out["fresh_due"] or any(out["open_"+k]>out[k] for k in ("minor","medium","severe")):
        raise ValueError("Số trường hợp con vượt quá tổng.")
    configs = form.get("tables",{})
    known = {t["name"] for t in profile["tables"]}
    if not isinstance(configs,dict) or set(configs)-known:
        raise ValueError("Tên bảng không thuộc phiên bản này.")
    out["tables"]={}
    for t in profile["tables"]:
        c = configs.get(t["name"],{})
        if not isinstance(c,dict):
            raise ValueError("Cấu hình bảng không hợp lệ.")
        cols = {x["name"] for x in t["columns"]}
        required=c.get("required",[])
        pk=c.get("key","")
        if not isinstance(required,list) or any(not isinstance(x,str) or x not in cols for x in required) or len(set(required))!=len(required):
            raise ValueError("Danh sách cột bắt buộc không hợp lệ.")
        if pk not in ("","@olist") and pk not in cols or pk=="@olist" and not t["key_columns"]:
            raise ValueError("Khóa không tồn tại.")
        digest=c.get("expected_sha","")
        if not isinstance(digest,str) or digest and not re.fullmatch("[0-9a-fA-F]{64}",digest):
            raise ValueError("SHA-256 tham chiếu phải gồm 64 ký tự hex.")
        weight=c.get("weight",1)
        if type(weight) not in (int,float) or not math.isfinite(weight) or not 0<weight<=100:
            raise ValueError("Trọng số bảng phải trong khoảng (0, 100].")
        for flag in ("check_refs","check_validity"):
            if type(c.get(flag,False)) is not bool:
                raise ValueError("Quy tắc không hợp lệ.")
        out["tables"][t["name"]]=dict(required=required,key=pk,expected_sha=digest.lower(),weight=weight,
                                     check_refs=c.get("check_refs",False),check_validity=c.get("check_validity",False))
    return out


def check(label,score=None,weight=1,detail="",na=False,scope="dataset"):
    return dict(label=label,score=score,weight=weight,detail=detail,na=na,scope=scope)


def ratio(n,d):
    return 100*n/d if d else None


def att(form,k,label,weight=1):
    x=form[k]
    return dict(verification="Khai báo có tham chiếu" if x["state"]!="unknown" else "Chưa xác minh", **check(label,{"pass":100,"fail":0,"unknown":None}[x["state"]],weight,x["ref"]))


def common(f):
    freshness = check("Các kỳ cập nhật đúng hạn",ratio(f["fresh_ontime"],f["fresh_due"]) if f["freshness"]=="periodic" else None,
                      detail=f'{f["fresh_ontime"]}/{f["fresh_due"]} kỳ theo khai báo',na=f["freshness"]=="static")
    risk=sum(p*(f[k]+.5*f["open_"+k]) for k,p in (("minor",5),("medium",15),("severe",30)))
    incidents=f["incident_log"]
    return {
        "lineage":[check("Manifest và lần profiling đầu vào → đầu ra",100,1,"Worker ghi theo phiên bản"),
                   att(f,"upstream","Lineage trước bước tiếp nhận")],
        "provenance":[att(f,"source_verified","Xác minh đơn vị phát hành",.4),
                      check("Định danh snapshot nguồn",100 if f["snapshot"] and f["source"] else None,.3,f["snapshot"])],
        "freshness":[freshness],"security":[att(f,"security","Kiểm soát bảo mật được đối chiếu")],
        "access":[att(f,"access","Quyền thực tế khớp chính sách")],
        "ownership":[check("Có owner",100 if f["owner"] else None,.5,f["owner"]),
                     check("Có kênh liên hệ",100 if f["contact"] else None,.3,f["contact"]),
                     att(f,"owner_review","Xác nhận trách nhiệm còn hiệu lực",.2)],
        "documentation":[att(f,"docs","Tài liệu và schema đã đối chiếu")],
        "incidents":[check("Sự cố 90 ngày theo sổ đã xác nhận",max(0,100-risk) if incidents["state"]=="pass" else None,
                           detail=incidents["ref"])]}


def metrics(t,c):
    n=t["rows"]
    columns={x["name"]:x for x in t["columns"]}
    required=c["required"]
    total=n*len(required)
    missing=sum(columns[x]["missing"] for x in required)
    rules=[check("Ô bắt buộc có giá trị",ratio(total-missing,total),.30,
                 f"{missing}/{total} ô thiếu",scope=t["name"])]
    v=t["validity"]
    vg=sum(x["passed"] for x in v); vt=sum(x["total"] for x in v)
    rules.append(check("Miền giá trị hợp lệ",ratio(vg,vt) if c["check_validity"] else None,.25,
                       f"{vt-vg}/{vt} vi phạm" if v else "Chưa có quy tắc miền",scope=t["name"]))
    pk=c["key"]
    if pk=="@olist":
        good=t["key_passed"]
    elif pk:
        good=columns[pk]["singleton"]
    else:
        good=None
    rules.append(check("Dòng có khóa hợp lệ và duy nhất",ratio(good,n) if good is not None else None,.20,
                       f"{n-good}/{n} dòng lỗi" if good is not None else "Chưa xác nhận khóa",scope=t["name"]))
    refs=t["refs"]
    good_fk=sum(x["passed"] for x in refs); total_fk=sum(x["total"] for x in refs)
    rules.append(check("Toàn vẹn tham chiếu",ratio(good_fk,total_fk) if c["check_refs"] else None,.25,
                       f"{total_fk-good_fk}/{total_fk} tham chiếu lỗi" if refs else "Chưa có liên kết đã đo",scope=t["name"]))
    auto=t.get("source_evidence",{}).get("expected_sha")
    digest=auto or c["expected_sha"]
    h=check("Khớp SHA-256 tham chiếu",100*int(t["sha256"]==digest) if digest else None,.3,
            digest or "Chưa có manifest đối chiếu",scope=t["name"])
    h["verification"]="Đối chiếu nguồn tự động" if auto else "So với mã người dùng nhập" if digest else "Chưa xác minh"
    blocked=bool(pk and good is not None and good<n)
    return rules,h,blocked


def summarize(groups):
    dims={}; scored=covered=applicable=0
    for key,w in WEIGHTS.items():
        rs=groups[key]; total=sum(r["weight"] for r in rs)
        active=sum(r["weight"] for r in rs if not r["na"])
        measured=[r for r in rs if not r["na"] and r["score"] is not None]
        have=sum(r["weight"] for r in measured)
        points=sum(r["weight"]*r["score"] for r in measured)
        applicable+=w*active/total; covered+=w*have/total; scored+=w*points/total
        dims[key]=dict(label=LABELS[key],score=round(points/have,2) if have else None,
                       coverage=round(100*have/active,2) if active else None,rules=rs)
    verified_points=verified_weight=0.0
    for key,rules in groups.items():
        total_weight=sum(r["weight"] for r in rules)
        for index,r in enumerate(rules):
            automatic=(key=="quality" or (key=="lineage" and index==0) or
                       (key in ("security","access") and index==1) or r.get("verification")=="Đối chiếu nguồn tự động")
            if r["score"] is not None and not r["na"] and automatic:
                weight=WEIGHTS[key]*r["weight"]/total_weight
                verified_weight+=weight
                verified_points+=weight*r["score"]
    return dict(verified_score=round(verified_points/verified_weight,2) if verified_weight else None,
                verified_coverage=round(100*verified_weight/applicable,2) if applicable else None,score=round(scored/covered,2) if covered else None,
                coverage=round(100*covered/applicable,2) if applicable else None,dimensions=dims)


def evaluate(profile,form):
    f=validate(form,profile)
    base=common(f); all_q=[]; hashes=[]; tables={}; blockers=[]
    controls=profile.get("storage_controls",{})
    for dimension,key,label in (("security","uniform_access","Bucket bật uniform access"),
                                ("access","no_public_binding","IAM trực tiếp trên bucket không cấp quyền công khai")):
        observed=controls.get(key)
        base[dimension].append(check(label,None if observed is None else 100*int(observed),
                                     detail="Cấu hình bucket tại lúc profiling" if observed is not None else "Chưa quan sát được"))
    weight_sum=sum(c["weight"] for c in f["tables"].values())
    for t in profile["tables"]:
        name=t["name"]; cfg=f["tables"][name]; share=cfg["weight"]/weight_sum
        q,h,blocked=metrics(t,cfg)
        groups={**base,"quality":q,"provenance":base["provenance"]+[h]}
        tables[name]=summarize(groups)
        if blocked:
            blockers.append(f'{name}: có dòng thiếu hoặc trùng khóa đã xác nhận.')
        all_q.extend({**r,"weight":r["weight"]*share} for r in q)
        hashes.append({**h,"weight":h["weight"]*share})
    ds=summarize({**base,"quality":all_q,"provenance":base["provenance"]+hashes})
    return dict(model=VERSION,purpose=f["purpose"],dataset=ds,tables=tables,blockers=blockers,
                status="blocked" if blockers else "provisional" if ds["coverage"]<100 else "assessed")

