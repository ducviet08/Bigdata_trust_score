"""Versioned model for automatic checks and user ratings."""
import math
import re
from collections import Counter

VERSION = "8.2"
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
          "security","access","docs","freshness","fresh_due","fresh_ontime","incident_log",
          "minor","medium","severe","open_minor","open_medium","open_severe","tables","purpose",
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
    if out["freshness"] not in ("unknown","static","periodic"):
        raise ValueError("Loại cập nhật không hợp lệ.")
    for k in ("fresh_due","fresh_ontime","minor","medium","severe","open_minor","open_medium","open_severe"):
        x = form.get(k,0)
        if type(x) is not int or not 0<=x<=10000000:
            raise ValueError("Các số đếm phải là số nguyên không âm.")
        out[k] = x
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


def automatic_evaluation(profile, weights=WEIGHTS, table_configs=None):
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


def manual_evaluation(label_ratings, weights):
    return summarize({key:[check(label,label_ratings.get(key,{}).get(name))
                           for name,label in METADATA_LABELS[key].items()] for key in MANUAL},weights)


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
    automatic,tables=automatic_evaluation(profile,weights,f["tables"])
    manual=manual_evaluation(f["label_ratings"],weights)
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
