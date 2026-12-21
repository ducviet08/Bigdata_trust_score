"""Versioned model for automatic checks and user ratings."""
import math
import re
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone

VERSION = "8.7"
WEIGHTS = {"quality":30,"lineage":10,"provenance":10,"freshness":10,"security":10,
           "access":10,"ownership":5,"documentation":5,"incidents":10}
LABELS = dict(zip(WEIGHTS, ["Chất lượng","Lineage","Nguồn gốc","Độ mới","Bảo mật",
                            "Tuân thủ truy cập","Chủ sở hữu","Tài liệu","Lịch sử sự cố"]))
AUTOMATIC = ("quality","documentation","provenance","lineage")
MANUAL = tuple(key for key in WEIGHTS if key not in AUTOMATIC)
QUALITY_WEIGHTS = {
    "Completeness": 0.30,
    "Validity": 0.25,
    "Uniqueness": 0.20,
    "Referential integrity": 0.15,
    "Business consistency": 0.10,
}
LINEAGE_WEIGHTS = {
    "Manifest gắn với phiên bản và lần profiling": 0.25,
    "Liên kết đầu vào tới bảng profiled": 0.50,
    "Bước xử lý có run và phiên bản": 0.25,
}
PROVENANCE_WEIGHTS = {
    "Nguồn được xác minh": 0.30,
    "Snapshot nguồn có định danh": 0.30,
    "Nội dung khớp bản tham chiếu": 0.40,
}
OWNERSHIP_WEIGHTS = {
    "Đơn vị phát hành": 0.50,
    "Chủ sở hữu và kênh liên hệ": 0.30,
    "Xác nhận chủ sở hữu còn hiệu lực": 0.20,
}
DOCUMENTATION_ITEMS = {
    "purpose": "Mục đích và phạm vi sử dụng",
    "column_meaning": "Ý nghĩa các cột",
    "units": "Đơn vị đo hoặc định dạng",
    "keys": "Khóa và quan hệ giữa bảng",
    "constraints": "Quy tắc, giới hạn và giả định",
}
METADATA_LABELS = {
    "freshness":{"last_updated":"Thời điểm cập nhật của nguồn","date_range":"Khoảng ngày trong dữ liệu"},
    "security":{"uniform_access":"Uniform access trên GCS"},
    "access":{"bucket_iam":"Quyền công khai trên bucket","license":"Giấy phép dữ liệu"},
    "ownership":{"publisher":"Đơn vị phát hành","owner_contact":"Chủ sở hữu và kênh liên hệ"},
    "incidents":{"incident_tables":"Bảng liên quan đến sự cố"},
}
DOMAINS = {
    "healthcare":dict(label="Y tế",weights=dict(zip(WEIGHTS,(25,10,10,10,15,15,5,5,5),strict=True)),
                      description="Ưu tiên chất lượng dữ liệu, bảo mật và quyền truy cập phù hợp vì dữ liệu có thể ảnh hưởng đến chăm sóc và chứa thông tin sức khỏe nhạy cảm."),
    "finance":dict(label="Tài chính / ngân hàng",weights=dict(zip(WEIGHTS,(25,15,10,15,10,10,5,5,5),strict=True)),
                   description="Ưu tiên chất lượng, lineage và freshness để dữ liệu rủi ro có thể được tổng hợp, truy vết và cung cấp kịp thời."),
    "public_data":dict(label="Dữ liệu công",weights=dict(zip(WEIGHTS,(25,10,20,15,5,5,10,5,5),strict=True)),
                       description="Giữ nguyên baseline hiện tại của domain này."),
    "research":dict(label="Nghiên cứu",weights=dict(zip(WEIGHTS,(30,15,20,5,5,5,5,10,5),strict=True)),
                    description="Giữ nguyên baseline hiện tại của domain này."),
    "commerce":dict(label="Thương mại / bán lẻ",weights=dict(zip(WEIGHTS,(25,10,10,15,10,10,5,5,10),strict=True)),
                    description="Ưu tiên chất lượng thông tin sản phẩm/giao dịch và freshness của giá, tồn kho, đơn hàng; vẫn giữ trọng số cho access, security và sự cố."),
    "iot":dict(label="IoT / cảm biến",weights=dict(zip(WEIGHTS,(30,10,5,25,5,5,5,5,10),strict=True)),
               description="Giữ nguyên baseline hiện tại của domain này."),
    "other":dict(label="Khác (mô tả thêm)",weights=dict(WEIGHTS),
                 description="Dùng baseline trung tính hiện tại; mô tả domain để người đọc hiểu bối cảnh. Baseline này chưa được hiệu chỉnh cho ngành cụ thể."),
}
DEFAULT_DOMAIN = DOMAINS["other"]
FIELDS = {"source","snapshot","owner","contact","owner_review","source_verified","upstream",
          "security","access","docs","freshness","fresh_date_columns","fresh_window_days","fresh_due","fresh_ontime","fresh_valid_days","fresh_decay","incident_log",
          "minor","medium","severe","open_minor","open_medium","open_severe","incident_window_days","incident_as_of","incident_records","tables","purpose","license_review","owner_reviewed_at","documentation_review",
          "ratings","manual_weights","domain","domain_description","label_ratings"}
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
    if out["freshness"] not in ("unknown","static","periodic","age"):
        raise ValueError("Loại cập nhật không hợp lệ.")
    incident_register_enabled=("incident_window_days" in form and "incident_records" in form)
    for k,default in (("fresh_window_days",90),("fresh_due",0),("fresh_ontime",0),
                      ("incident_window_days",90),
                      ("minor",0),("medium",0),("severe",0),
                      ("open_minor",0),("open_medium",0),("open_severe",0)):
        x = form.get(k,default)
        if type(x) is not int or not 0<=x<=10000000:
            raise ValueError("Các số đếm phải là số nguyên không âm.")
        out[k] = x
    if out["fresh_window_days"]<1:
        raise ValueError("Cửa sổ freshness phải dài ít nhất một ngày.")
    if out["incident_window_days"]<1:
        raise ValueError("Cửa sổ sự cố phải dài ít nhất một ngày.")
    if out["incident_window_days"]>36500:
        raise ValueError("Cửa sổ sự cố không được vượt quá 36.500 ngày.")
    incident_as_of=form.get("incident_as_of",datetime.now(timezone.utc).date().isoformat())
    if not isinstance(incident_as_of,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",incident_as_of):
        raise ValueError("Ngày chốt sổ sự cố phải theo định dạng YYYY-MM-DD.")
    try:
        incident_end=date.fromisoformat(incident_as_of)
    except ValueError:
        raise ValueError("Ngày chốt sổ sự cố không hợp lệ.")
    if incident_end>datetime.now(timezone.utc).date():
        raise ValueError("Ngày chốt sổ sự cố không thể nằm trong tương lai.")
    out["incident_as_of"]=incident_as_of
    records=form.get("incident_records",[])
    if not isinstance(records,list) or len(records)>10000:
        raise ValueError("Sổ sự cố phải là danh sách tối đa 10.000 bản ghi.")
    normalized_records=[]; seen_ids=set()
    for item in records:
        if not isinstance(item,dict) or set(item)!={"id","severity","status","occurred_at","known_at","scope"}:
            raise ValueError("Bản ghi sự cố không đúng cấu trúc.")
        incident_id=item["id"]
        if not isinstance(incident_id,str) or not incident_id.strip() or len(incident_id)>200:
            raise ValueError("Mỗi sự cố cần ID không rỗng, tối đa 200 ký tự.")
        normalized_id=incident_id.strip()
        if normalized_id.casefold() in seen_ids:
            raise ValueError("Sổ sự cố có ID trùng lặp.")
        seen_ids.add(normalized_id.casefold())
        if item["severity"] not in ("minor","medium","severe") or item["status"] not in ("open","closed"):
            raise ValueError("Mức độ hoặc trạng thái sự cố không hợp lệ.")
        parsed_dates={}
        for date_key in ("occurred_at","known_at"):
            value=item[date_key]
            if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
                raise ValueError("Ngày sự cố phải theo định dạng YYYY-MM-DD.")
            try:
                parsed_dates[date_key]=date.fromisoformat(value)
            except ValueError:
                raise ValueError("Ngày sự cố không hợp lệ.")
            if parsed_dates[date_key]>datetime.now(timezone.utc).date():
                raise ValueError("Ngày sự cố không thể nằm trong tương lai.")
        if parsed_dates["known_at"]<parsed_dates["occurred_at"]:
            raise ValueError("Ngày ghi nhận sự cố không thể trước ngày xảy ra.")
        scope=item["scope"]
        if not isinstance(scope,str) or len(scope)>500:
            raise ValueError("Phạm vi sự cố không hợp lệ.")
        normalized_records.append(dict(id=normalized_id,severity=item["severity"],status=item["status"],
                                       occurred_at=item["occurred_at"],known_at=item["known_at"],scope=scope.strip()))
    out["incident_records"]=normalized_records
    out["incident_register_enabled"]=incident_register_enabled
    for k,default in (("fresh_valid_days",365),("fresh_decay",1.0)):
        x=form.get(k,default)
        if type(x) not in (int,float) or not math.isfinite(x) or x<=0 or x>10000000:
            raise ValueError("Thời hạn hữu ích và hệ số suy giảm phải là số dương hữu hạn.")
        out[k]=float(x)
    date_columns=form.get("fresh_date_columns",[])
    if not isinstance(date_columns,list) or len(date_columns)>256:
        raise ValueError("Danh sách cột ngày cho Freshness không hợp lệ.")
    available={(table["name"],column["name"])
               for table in profile.get("tables",[]) for column in table.get("columns",[])
               if column.get("observed_max") is not None and column.get("suggested_type")=="date/time"}
    out["fresh_date_columns"]=[]
    for item in date_columns:
        if (not isinstance(item,dict) or set(item)!={"table","column"} or
                not isinstance(item["table"],str) or not isinstance(item["column"],str) or
                (item["table"],item["column"]) not in available):
            raise ValueError("Cột Freshness phải là cột ngày/giờ đã được profile.")
        if item not in out["fresh_date_columns"]:
            out["fresh_date_columns"].append(item)
    reviewed_at=form.get("owner_reviewed_at","")
    if not isinstance(reviewed_at,str) or len(reviewed_at)>10:
        raise ValueError("Ngày xác nhận chủ sở hữu không hợp lệ.")
    if reviewed_at:
        try:
            parsed_review_date=date.fromisoformat(reviewed_at)
        except ValueError:
            raise ValueError("Ngày xác nhận chủ sở hữu phải theo định dạng YYYY-MM-DD.")
        if parsed_review_date>datetime.now(timezone.utc).date():
            raise ValueError("Ngày xác nhận chủ sở hữu không thể nằm trong tương lai.")
    elif out["owner_review"]["state"] in ("pass","fail"):
        raise ValueError("Cần ngày xác nhận khi có kết luận về chủ sở hữu.")
    out["owner_reviewed_at"]=reviewed_at
    documentation_review=form.get("documentation_review")
    if documentation_review is not None:
        if not isinstance(documentation_review,dict) or set(documentation_review)!=set(DOCUMENTATION_ITEMS):
            raise ValueError("Checklist Documentation phải có đúng các mục được định nghĩa.")
        normalized={}
        for key,item in documentation_review.items():
            if not isinstance(item,dict) or set(item)!={"state","ref"}:
                raise ValueError("Bằng chứng checklist Documentation không hợp lệ.")
            state,ref=item["state"],item["ref"]
            if state not in ("unknown","pass","fail","not_applicable") or not isinstance(ref,str) or len(ref)>1000:
                raise ValueError("Trạng thái hoặc tham chiếu checklist Documentation không hợp lệ.")
            if state!="unknown" and not ref.strip():
                raise ValueError("Mỗi mục Documentation đã kết luận cần tham chiếu tài liệu hoặc lý do không áp dụng.")
            normalized[key]=dict(state=state,ref=ref.strip())
        out["documentation_review"]=normalized
    else:
        out["documentation_review"]=None
    license_review=form.get("license_review")
    if license_review is not None:
        if not isinstance(license_review,dict) or set(license_review)!={"state","ref"}:
            raise ValueError("Kết quả rà soát giấy phép không hợp lệ.")
        state,ref=license_review["state"],license_review["ref"]
        if state not in ("unknown","pass","fail","not_applicable") or not isinstance(ref,str) or len(ref)>1000:
            raise ValueError("Trạng thái hoặc tham chiếu rà soát giấy phép không hợp lệ.")
        if state!="unknown" and not ref.strip():
            raise ValueError("Cần tham chiếu cho kết luận rà soát giấy phép.")
        out["license_review"]=dict(state=state,ref=ref.strip())
    else:
        out["license_review"]=None
    if out["fresh_ontime"]>out["fresh_due"] or any(out["open_"+k]>out[k] for k in ("minor","medium","severe")):
        raise ValueError("Số trường hợp con vượt quá tổng.")
    ratings = form.get("ratings", {})
    if not isinstance(ratings, dict) or set(ratings) - WEIGHTS.keys():
        raise ValueError("Tiêu chí tự đánh giá không hợp lệ.")
    out["ratings"] = {}
    for key, rating in ratings.items():
        if (type(rating) not in (int, float) or not 0 <= rating <= 100):
            raise ValueError(f"{LABELS[key]}: điểm tự đánh giá phải nằm trong khoảng 0–100.")
        if key in MANUAL:
            out["ratings"][key] = rating
    domain = form.get("domain")
    if not isinstance(domain,str) or domain not in DOMAINS:
        raise ValueError("Lĩnh vực đánh giá không hợp lệ.")
    domain_description=form.get("domain_description","")
    if not isinstance(domain_description,str) or len(domain_description)>1000:
        raise ValueError("Mô tả lĩnh vực không hợp lệ hoặc quá dài.")
    domain_description=domain_description.strip()
    if domain=="other" and not domain_description:
        raise ValueError("Hãy mô tả lĩnh vực khi chọn ‘Khác’.")
    out["domain"] = domain
    out["domain_description"] = domain_description if domain=="other" else ""
    weights = DOMAINS[domain]["weights"]
    out["manual_weights"] = {key:weights[key] for key in MANUAL}
    submitted = form.get("label_ratings")
    if submitted is None:
        # Earlier clients supplied one rating per criterion.
        submitted = {key:dict.fromkeys(METADATA_LABELS[key],rating) for key,rating in out["ratings"].items()}
    out["label_ratings"] = validate_label_ratings(submitted)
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


def validate_label_ratings(submitted):
    if not isinstance(submitted,dict) or submitted.keys()-METADATA_LABELS.keys():
        raise ValueError("Tiêu chí đánh giá theo nhãn metadata không hợp lệ.")
    for criterion,ratings in submitted.items():
        labels=METADATA_LABELS[criterion]
        if not isinstance(ratings,dict) or ratings.keys()-labels.keys():
            raise ValueError(f"{LABELS[criterion]}: nhãn metadata không hợp lệ.")
        for key,rating in ratings.items():
            if type(rating) not in (int,float) or not 0<=rating<=100:
                raise ValueError(f"{labels[key]}: điểm phải nằm trong khoảng 0–100.")
    return submitted


def check(label,score=None,weight=1,detail="",na=False,scope="dataset"):
    return dict(label=label,score=score,weight=weight,detail=detail,na=na,scope=scope)


def ratio(n,d):
    return 100*n/d if d else None


def quality_metrics(t, config=None):
    config = config or {}
    n=t["rows"]
    columns=t["columns"]
    by_name={column["name"]:column for column in columns}
    required=config.get("required",[])
    if required:
        required_cols=[by_name[name] for name in required if name in by_name]
        expected=n*len(required_cols)
        missing=sum(column["missing"] for column in required_cols)
        completeness=check("Completeness",ratio(expected-missing,expected),
                           detail=f"{expected-missing}/{expected} ô bắt buộc có giá trị; cột: {', '.join(required)}",
                           scope=t["name"])
    else:
        completeness=check("Completeness",None,detail="Chưa khai báo cột bắt buộc trong contract",
                           scope=t["name"])

    validity=t["validity"]
    if config.get("check_validity",False):
        passed=sum(rule["passed"] for rule in validity)
        total=sum(rule["total"] for rule in validity)
        validity_check=check("Validity",ratio(passed,total),
                             detail=(f"{passed}/{total} lượt kiểm tra hợp lệ" if total else
                                     "Đã bật kiểm tra nhưng chưa có rule validity khả dụng"),
                             scope=t["name"])
    else:
        validity_check=check("Validity",None,detail="Không bật trong policy của bảng",na=True,scope=t["name"])

    key=config.get("key","")
    if key=="@olist":
        key_cols=t.get("key_columns",[])
        good=t.get("key_passed")
    elif key:
        key_cols=[key]
        good=by_name.get(key,{}).get("singleton")
    else:
        key_cols=[]
        good=None
    uniqueness=check("Uniqueness",ratio(good,n) if good is not None else None,
                     detail=(f"{good}/{n} dòng có khóa đầy đủ và xuất hiện đúng một lần ({', '.join(key_cols)})"
                             if good is not None else "Chưa khai báo khóa được xác nhận"),
                     na=not key_cols,scope=t["name"])

    refs=t["refs"]
    if config.get("check_refs",False):
        passed=sum(ref["passed"] for ref in refs)
        total=sum(ref["total"] for ref in refs)
        ref_check=check("Referential integrity",ratio(passed,total),
                         detail=(f"{passed}/{total} tham chiếu khớp" if total else
                                 "Đã bật kiểm tra nhưng chưa có quan hệ tham chiếu khả dụng"),
                         scope=t["name"])
    else:
        ref_check=check("Referential integrity",None,detail="Không bật trong policy của bảng",na=True,scope=t["name"])

    consistency=check("Business consistency",None,
                      detail="Chưa có rule nghiệp vụ được khai báo và xác nhận",na=True,scope=t["name"])
    return [completeness,validity_check,uniqueness,ref_check,consistency]


def summarize(groups, weights=WEIGHTS):
    dims={}; scored=covered=applicable=0.0
    complete=True
    group_weight=sum(weights[key] for key in groups)
    for key,rs in groups.items():
        w=weights[key]
        active_rules=[r for r in rs if not r["na"]]
        active=sum(r["weight"] for r in active_rules)
        measured=[r for r in active_rules if r["score"] is not None]
        have=sum(r["weight"] for r in measured)
        points=sum(r["weight"]*r["score"] for r in measured)
        if active:
            applicable+=w; covered+=w*have/active; scored+=w*points/active
        complete=complete and len(measured)==len(active_rules)
        dims[key]=dict(label=LABELS[key],weight=round(100*w/group_weight,2),score=round(points/have,2) if have else None,
                       coverage=round(100*have/active,2) if active else None,rules=rs)
    return dict(score=round(scored/covered,2) if covered else None,
                coverage=round(100*covered/applicable,2) if applicable else 0,
                complete=bool(covered) and complete,dimensions=dims)


def equal_label_weights(groups):
    result={}
    for key,rules in groups.items():
        counts=Counter(rule["label"] for rule in rules if not rule["na"])
        result[key]=[
            ({**rule,"weight":(QUALITY_WEIGHTS[rule["label"]] if key=="quality" else
                                LINEAGE_WEIGHTS[rule["label"]] if key=="lineage" else
                                PROVENANCE_WEIGHTS[rule["label"]] if key=="provenance" and
                                rule["label"] in PROVENANCE_WEIGHTS else 1)/counts[rule["label"]]}
             if not rule["na"] else rule)
            for rule in rules
        ]
    return result


def automatic_evaluation(profile, weights=WEIGHTS, table_configs=None, documentation_review=None):
    groups={key:[] for key in AUTOMATIC}
    tables={}
    manifest=profile.get("manifest",[])
    linked=bool(profile.get("version") and profile.get("run") and manifest and
                all(item.get("sha256") for item in manifest))
    groups["lineage"]=[check("Manifest gắn với phiên bản và lần profiling",
                             100 if linked else None,detail=f"{len(manifest)} tệp trong manifest")]
    lineage=profile.get("lineage")
    if lineage:
        manifest_names={item.get("name") for item in manifest}
        links=lineage.get("source_links",[])
        profile_tables=profile.get("tables",[])
        manifest_digests={item.get("name"):item.get("sha256") for item in manifest}
        table_digests={table.get("name"):table.get("sha256") for table in profile_tables}
        linked_outputs={edge.get("table") for edge in links
                        if edge.get("input") in manifest_names and
                        edge.get("input_sha256")==manifest_digests.get(edge.get("input")) and
                        edge.get("table_sha256")==table_digests.get(edge.get("table"))}
        table_names=set(table_digests)
        linked_tables=len(linked_outputs & table_names)
        groups["lineage"].append(check("Liên kết đầu vào tới bảng profiled",ratio(linked_tables,len(profile_tables)),
                                      detail=f"{linked_tables}/{len(profile_tables)} bảng có liên kết tới tệp đầu vào trong manifest"))
        required_steps=("expand","prepare","profile")
        activities={step.get("name"):step for step in lineage.get("activities",[])}
        def valid_activity(name):
            step=activities.get(name,{})
            return bool(step.get("status")=="completed" and
                        step.get("run")==profile.get("run") and
                        step.get("version")==profile.get("version") and
                        step.get("inputs") and step.get("outputs"))
        expanded=activities.get("expand",{})
        prepared=activities.get("prepare",{})
        profiled=activities.get("profile",{})
        valid_steps={
            "expand": valid_activity("expand") and set(expanded.get("inputs",[]))==manifest_names,
            "prepare": valid_activity("prepare") and set(prepared.get("inputs",[]))==set(expanded.get("outputs",[])),
            "profile": valid_activity("profile") and set(profiled.get("inputs",[]))==set(prepared.get("outputs",[])) and
                       set(profiled.get("outputs",[]))==table_names,
        }
        complete_steps=sum(valid_steps[name] for name in required_steps)
        groups["lineage"].append(check("Bước xử lý có run và phiên bản",ratio(complete_steps,len(required_steps)),
                                      detail=f"{complete_steps}/{len(required_steps)} bước có bằng chứng liên kết đầu vào/đầu ra"))
    else:
        groups["lineage"].extend((
            check("Liên kết đầu vào tới bảng profiled",None,detail="Không có trong profile đã tạo trước model 8.1",na=True,scope="dataset"),
            check("Bước xử lý có run và phiên bản",None,detail="Không có trong profile đã tạo trước model 8.1",na=True,scope="dataset"),
        ))

    source=profile.get("source_verification",{})
    source_url=source.get("url")
    source_description=source.get("metadata",{}).get("subtitle")
    documents=profile.get("documentation_files",[])
    document_detail=", ".join(item["name"] for item in documents)
    groups["documentation"].append(check("Có tệp tài liệu hoặc mô tả ở nguồn",
                                          100 if documents or source_description else 0,
                                          detail=document_detail or source_description or "Chưa ghi nhận tài liệu hoặc mô tả"))
    if documentation_review:
        for key,label in DOCUMENTATION_ITEMS.items():
            item=documentation_review[key]
            score={"pass":100,"fail":0,"unknown":None,"not_applicable":None}[item["state"]]
            groups["documentation"].append(check("Checklist tài liệu đã đối chiếu",score,
                                                   detail=f"{label}: {item['state']}; tham chiếu/lý do: {item['ref'] or 'chưa có'}",
                                                   na=item["state"]=="not_applicable"))
    provenance_v2=bool(profile.get("provenance_policy"))
    if provenance_v2:
        source_state=source.get("state")
        if source_state in ("compared","metadata_only") and source_url:
            source_score=100
            source_detail=f"Nguồn được xác minh qua trạng thái {source_state}: {source_url}"
        elif source_state=="no_source":
            source_score=0
            source_detail="Không khai báo nguồn bên ngoài"
        else:
            source_score=None
            source_detail=f"Nguồn chưa xác minh; trạng thái {source_state or 'không có'}"
        groups["provenance"].append(check("Nguồn được xác minh",source_score,detail=source_detail))

        source_files={item.get("name"):item for item in source.get("files",[])}
        has_snapshot=bool(source.get("metadata",{}).get("version"))
        identified=sum(1 for table in profile.get("tables",[])
                       if source_files.get(table["name"],{}).get("expected_sha"))
        if has_snapshot:
            snapshot_score=100
            snapshot_detail=f"Có ID phiên bản nguồn {source['metadata']['version']}"
        elif source_state=="compared":
            snapshot_score=ratio(identified,len(profile.get("tables",[])))
            snapshot_detail=f"{identified}/{len(profile.get('tables',[]))} bảng có định danh bản tham chiếu bằng SHA-256"
        elif source_state=="no_source":
            snapshot_score=0
            snapshot_detail="Không có định danh snapshot nguồn"
        else:
            snapshot_score=None
            snapshot_detail="Chưa xác minh được ID phiên bản hoặc checksum tham chiếu"
        groups["provenance"].append(check("Snapshot nguồn có định danh",snapshot_score,
                                          detail=snapshot_detail))
    else:
        groups["provenance"].append(check("Có URL nguồn được ghi nhận",100 if source_url else 0,
                                        detail=source_url or "Chưa cung cấp URL nguồn"))

    for t in profile["tables"]:
        name=t["name"]
        q=quality_metrics(t,(table_configs or {}).get(name,{}))
        groups["quality"].extend(q)

        columns=t["columns"]
        described=sum(bool(c.get("name") and c.get("suggested_type")) for c in columns)
        schema=check("Cột có tên và kiểu gợi ý",ratio(described,len(columns)),
                     detail=f"{described}/{len(columns)} cột",scope=name)
        groups["documentation"].append(schema)

        digest=t.get("source_evidence",{}).get("expected_sha")
        if provenance_v2:
            evidence=t.get("source_evidence",{})
            status=evidence.get("status")
            if source.get("state")=="no_source":
                content_score=0
                content_detail="Không có bản tham chiếu nguồn để đối chiếu"
            elif source.get("state")=="compared":
                if digest and t.get("sha256")==digest:
                    content_score=100
                    content_detail="SHA-256 khớp bản tham chiếu"
                elif evidence.get("table_comparison")=="equivalent":
                    content_score=100
                    content_detail="Checksum khác nhưng nội dung tương đương theo khóa"
                elif status in ("different","missing_reference"):
                    content_score=0
                    content_detail="Nội dung không khớp hoặc không có tệp tương ứng trong bản tham chiếu"
                else:
                    content_score=None
                    content_detail="Chưa có kết luận đối chiếu nội dung"
            else:
                content_score=None
                content_detail="Nguồn tham chiếu chưa tải/đối chiếu được"
            content=check("Nội dung khớp bản tham chiếu",content_score,
                          detail=content_detail,scope=name)
            groups["provenance"].append(content)
            provenance_table_checks=[content]
        else:
            fingerprint=check("Có SHA-256 của tệp gốc",100 if t.get("sha256") else 0,scope=name)
            reference=check("Khớp SHA-256 tham chiếu",100*int(t["sha256"]==digest) if digest else None,
                            detail=digest or "Chưa đối chiếu nguồn",na=not (source_url or digest),scope=name)
            groups["provenance"].extend((fingerprint,reference))
            provenance_table_checks=[fingerprint,reference]
        table_groups={"quality":q,"documentation":[schema],"provenance":provenance_table_checks}
        tables[name]=summarize(table_groups,weights)

    return summarize(equal_label_weights(groups),weights),tables


def freshness_metrics(label_ratings, form, profile):
    mode=form.get("freshness","unknown")
    ratings=label_ratings.get("freshness",{})
    if mode=="periodic":
        due=form.get("fresh_due",0)
        ontime=form.get("fresh_ontime",0)
        window=form.get("fresh_window_days",90)
        return [check("Kỳ cập nhật đúng hạn",ratio(ontime,due),
                      detail=f"{ontime}/{due} kỳ đến đúng hạn trong {window} ngày" if due else
                             "Chưa khai báo kỳ dự kiến trong cửa sổ đánh giá")]
    if mode=="age":
        selected={(item["table"],item["column"]) for item in form.get("fresh_date_columns",[])}
        checks=[]
        for table in profile.get("tables",[]):
            for column in table.get("columns",[]):
                if (table.get("name"),column.get("name")) not in selected:
                    continue
                value=column.get("observed_max")
                try:
                    parsed=datetime.fromisoformat(str(value).replace("Z","+00:00"))
                    latest=parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
                except (TypeError,ValueError):
                    checks.append(check("Mức tuổi dữ liệu trong ngưỡng hữu ích",None,
                                        detail="observed_max không phải timestamp ISO hợp lệ",
                                        scope=f'{table["name"]} / {column["name"]}'))
                    continue
                observed_at=profile.get("observed_at",time.time())
                try:
                    reference=datetime.fromtimestamp(float(observed_at),tz=timezone.utc)
                except (TypeError,ValueError,OverflowError,OSError):
                    checks.append(check("Mức tuổi dữ liệu trong ngưỡng hữu ích",None,
                                        detail="Thời điểm profiling không hợp lệ",
                                        scope=f'{table["name"]} / {column["name"]}'))
                    continue
                age_days=max(0,(reference-latest).total_seconds()/86400)
                useful_days=form["fresh_valid_days"]
                decay=form["fresh_decay"]
                score=100*max(0,1-age_days/useful_days)**decay
                checks.append(check("Mức tuổi dữ liệu trong ngưỡng hữu ích",score,
                                    detail=f"Tuổi {age_days:.2f} ngày; thời hạn {useful_days:g} ngày; hệ số {decay:g}",
                                    scope=f'{table["name"]} / {column["name"]}'))
        if not selected:
            return [check("Mức tuổi dữ liệu trong ngưỡng hữu ích",None,
                          detail="Chưa chọn cột ngày/giờ đại diện cho tuổi dữ liệu")]
        return checks
    if mode=="static":
        return [check("Khoảng thời gian phù hợp mục đích",None,na=True,
                      detail="Snapshot tĩnh không đánh giá theo lịch cập nhật"),
                check("Khoảng ngày đáp ứng mục đích",ratings.get("date_range"),
                      detail="Rating người dùng về phạm vi thời gian cần cho mục đích")]
    return [check(label,ratings.get(name)) for name,label in METADATA_LABELS["freshness"].items()]


def incident_metrics(form):
    coverage=form["incident_log"]
    if coverage["state"]!="pass":
        return check("Điểm từ incident register",None,
                     detail=("Sổ chưa được xác nhận bao phủ trọn cửa sổ; không kết luận rằng không có sự cố"
                             if coverage["state"]=="fail" else "Chưa xác nhận độ bao phủ của sổ sự cố"))
    end=date.fromisoformat(form["incident_as_of"])
    start=end-timedelta(days=form["incident_window_days"]-1)
    penalties={"minor":5,"medium":15,"severe":30}
    selected=[item for item in form["incident_records"]
              if start<=date.fromisoformat(item["occurred_at"])<=end and
              date.fromisoformat(item["known_at"])<=end]
    penalty=sum(penalties[item["severity"]]*(1.5 if item["status"]=="open" else 1) for item in selected)
    score=max(0,100-penalty)
    ids=[item["id"] for item in selected]
    id_detail=", ".join(ids[:100])+(f", … (+{len(ids)-100})" if len(ids)>100 else "")
    return check("Điểm từ incident register",score,
                 detail=(f"{len(selected)} sự cố duy nhất trong {start.isoformat()}–{end.isoformat()}; "
                         f"tổng phạt {penalty:g}; IDs: {id_detail or 'không có'}; "
                         f"cửa sổ được xác nhận; tham chiếu: {coverage['ref']}"))


def manual_evaluation(label_ratings, weights, form=None, profile=None):
    groups={key:[check(label,label_ratings.get(key,{}).get(name))
                 for name,label in METADATA_LABELS[key].items()] for key in MANUAL}
    if form is not None:
        groups["freshness"]=freshness_metrics(label_ratings,form,profile or {})
        incident=incident_metrics(form)
        if form.get("incident_register_enabled") and form["incident_log"]["state"] in ("pass","fail"):
            groups["incidents"]=[incident]
        else:
            groups["incidents"]=[check("Bảng liên quan đến sự cố",
                                        label_ratings.get("incidents",{}).get("incident_tables"))]
        review=form.get("license_review")
        if review:
            state,ref=review["state"],review["ref"]
            if state=="pass":
                score=100; detail=f"Rà soát đạt; tham chiếu: {ref}"
            elif state=="fail":
                score=0; detail=f"Rà soát không đạt; tham chiếu: {ref}"
            elif state=="not_applicable":
                score=None; detail=f"Được xác nhận không áp dụng; tham chiếu: {ref}"
            else:
                score=label_ratings.get("access",{}).get("license")
                detail="Chưa có kết luận có tham chiếu" if score is None else "Dùng rating thủ công chưa có tham chiếu"
            groups["access"]=[groups["access"][0],check("Giấy phép dữ liệu",score,detail=detail,
                                                            na=state=="not_applicable")]
        owner_review=form.get("owner_review",{"state":"unknown","ref":""})
        owner_state=owner_review.get("state","unknown")
        reviewed_at=form.get("owner_reviewed_at","")
        if owner_state=="fail":
            review_score=0
            review_detail=f"Xác nhận không đạt ngày {reviewed_at}; tham chiếu: {owner_review.get('ref','')}"
        elif owner_state=="pass" and reviewed_at:
            age_days=(datetime.now(timezone.utc).date()-date.fromisoformat(reviewed_at)).days
            review_score=100 if age_days<=365 else 0
            review_detail=(f"Xác nhận còn hiệu lực, {age_days} ngày; tham chiếu: {owner_review.get('ref','')}"
                           if age_days<=365 else
                           f"Xác nhận quá hạn, {age_days} ngày > 365 ngày; tham chiếu: {owner_review.get('ref','')}")
        else:
            review_score=None
            review_detail="Chưa có xác nhận chủ sở hữu còn hiệu lực"
        groups["ownership"]=[
            check("Đơn vị phát hành",label_ratings.get("ownership",{}).get("publisher"),weight=OWNERSHIP_WEIGHTS["Đơn vị phát hành"]),
            check("Chủ sở hữu và kênh liên hệ",label_ratings.get("ownership",{}).get("owner_contact"),
                  weight=OWNERSHIP_WEIGHTS["Chủ sở hữu và kênh liên hệ"]),
            check("Xác nhận chủ sở hữu còn hiệu lực",review_score,
                  weight=OWNERSHIP_WEIGHTS["Xác nhận chủ sở hữu còn hiệu lực"],detail=review_detail),
        ]
    return summarize(groups,weights)


def preview(profile):
    table_configs={}
    for table in profile.get("tables",[]):
        table_configs[table["name"]]={
            "required":[column["name"] for column in table["columns"]],
            "key":"@olist" if table.get("key_columns") else "",
            "check_validity":bool(table.get("validity")),
            "check_refs":bool(table.get("refs")),
        }
    automatic,_=automatic_evaluation(profile,table_configs=table_configs)
    groups={key:dim["rules"] for key,dim in automatic["dimensions"].items()}
    def preset(domain,auto):
        return dict(**domain,automatic_share=sum(domain["weights"][key] for key in AUTOMATIC),
                    preview=dict(score=auto["score"],coverage=auto["coverage"]))

    domains={}
    for key,domain in DOMAINS.items():
        domains[key]=preset(domain,summarize(groups,domain["weights"]))
    return dict(scoring_model=VERSION,automatic=automatic,domain_automatic=automatic,
                default_domain=preset(DEFAULT_DOMAIN,automatic),domains=domains,
                criterion_labels=LABELS,metadata_labels=METADATA_LABELS,
                manual_criteria=manual_evaluation({},WEIGHTS)["dimensions"])


def evaluate(profile,form):
    f=validate(form,profile)
    domain=DOMAINS[f["domain"]]
    weights=domain["weights"]
    automatic_share=sum(weights[key] for key in AUTOMATIC)
    manual_share=100-automatic_share
    automatic,tables=automatic_evaluation(profile,weights,f["tables"],f["documentation_review"])
    manual=manual_evaluation(f["label_ratings"],weights,f,profile)
    blockers=[]
    for t in profile["tables"]:
        key=f["tables"][t["name"]]["key"]
        if not key:
            continue
        passed=t["key_passed"] if key=="@olist" else next(c["singleton"] for c in t["columns"] if c["name"]==key)
        if passed is not None and passed<t["rows"]:
            blockers.append(f'{t["name"]}: có dòng thiếu hoặc trùng khóa đã xác nhận.')

    ready=automatic["complete"] and manual["complete"]
    dataset=dict(score=round((automatic["score"]*automatic_share+manual["score"]*manual_share)/100,2) if ready else None,
                 coverage=round((automatic["coverage"]*automatic_share+manual["coverage"]*manual_share)/100,2),
                 dimensions={key:dict(label=LABELS[key],automatic=automatic["dimensions"].get(key),
                                      manual=manual["dimensions"].get(key)) for key in WEIGHTS})
    return dict(model=VERSION,purpose=f["purpose"],dataset=dataset,automatic=automatic,manual=manual,
                weighting=dict(domain=f["domain"],label=domain["label"],description=domain["description"],
                               domain_description=f["domain_description"],
                               automatic_share=automatic_share,manual_share=manual_share,
                               criteria=weights),
                tables=tables,blockers=blockers,
                status="blocked" if blockers else "assessed" if ready else "provisional")
