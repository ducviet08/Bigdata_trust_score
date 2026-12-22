"""Map input tables and measure the retail contract across a whole snapshot."""
import unicodedata
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
import json

from industry import SPEC, aggregate, counts
from profiling import ident, _load_table

FIELDS = ("order_id","line_id","product_id","qty","price","total","currency")
ALIASES = {**SPEC["example_BL_aliases"], "Mã đơn hàng":"order_id", "Số lượng":"qty",
           "Mã sản phẩm":"product_id", "Loại tiền":"currency", "Mã dòng":"line_id"}


def norm(text):
    return " ".join(unicodedata.normalize("NFC", text).lower().split())


def mapping(name, columns, industry, overrides):
    signature = SPEC["table_signatures"][industry]
    aliases = {norm(k):v for k,v in ALIASES.items()} if industry=="BL" else {}
    fields = FIELDS if industry=="BL" else signature["anchors"]
    chosen = overrides.get(name, {})
    matches = {}
    ambiguous = []
    for field in fields:
        candidates = [col for col in columns if aliases.get(norm(col), norm(col)) == field]
        if field in chosen:
            if chosen[field] not in columns:
                raise ValueError("Cột xác nhận không tồn tại: "+field)
            candidates = [chosen[field]]
        if len(candidates)==1:
            matches[field] = candidates[0]
        elif candidates:
            ambiguous.append(field)
    if len(set(matches.values())) != len(matches):
        raise ValueError("Một cột được gán nhiều nghĩa")
    role = chosen.get("role")
    foreign = any(set(sig["anchors"]) <= {norm(c) for c in columns}
                  for key,sig in SPEC["table_signatures"].items() if key!=industry)
    if not role:
        if set(signature["anchors"]) <= matches.keys() and industry!="TC":
            role = signature["roles"][0]
        elif foreign:
            role = "outside"
        elif industry=="BL" and set(matches)=={"product_id"} and not ambiguous and len(columns)==1:
            role = "products"
        else:
            role = "unknown"
    if role not in [*signature["roles"], "unknown","outside"] + (["products"] if industry=="BL" else []):
        raise ValueError("Vai trò sai ngành")
    needs = ["product_id"] if role=="products" else fields
    missing = [k for k in needs if k not in matches]
    status = "MATCHED"
    if role=="outside":
        status="OUT_OF_SCOPE"
    elif ambiguous:
        status="AMBIGUOUS"
    elif role=="unknown":
        status="NEEDS_CONFIRMATION"
    elif missing:
        status="SCHEMA_MISSING"
    return dict(name=name, columns=columns, role=role, mapping=matches, ambiguous=ambiguous,
                missing=missing, status=status, confirmed=list(chosen))


def retail(db, sales, catalogs, tables):
    db.execute("CREATE VIEW sales AS "+" UNION ALL ".join(sales))
    if catalogs:
        db.execute("CREATE VIEW catalog AS "+" UNION ALL ".join(catalogs))
    reference = "NULL::BOOLEAN"
    if catalogs:
        db.execute("""CREATE TABLE products AS SELECT product_id,count(*) AS copies FROM catalog
                    WHERE product_id IS NOT NULL GROUP BY product_id""")
        reference = """CASE WHEN product_id IN (SELECT product_id FROM products WHERE copies>1)
                        THEN NULL ELSE product_id IN (SELECT product_id FROM products) END"""
    db.execute(f"""CREATE TABLE measured AS
        WITH typed AS (SELECT *, try_cast(qty AS DECIMAL(18,6)) AS units,
              try_cast(price AS DECIMAL(18,6)) AS unit_price,
              try_cast(total AS DECIMAL(37,12)) AS amount FROM sales)
        SELECT *, order_id IS NOT NULL AND line_id IS NOT NULL AS keyed,
          CASE WHEN qty IS NOT NULL THEN coalesce(regexp_full_match(qty,'[+]?[0-9]+') AND units>0,false) END AS qty_ok,
          currency IN ('VND','USD','EUR') AS currency_ok,
          units * unit_price - try_cast(discount AS DECIMAL(30,12)) = amount AS money_ok, {reference} AS ref_ok
        FROM typed""")
    db.execute("""CREATE TABLE duplicates AS SELECT order_id,line_id,count(*) AS n,
        min(amount)>0 AND count(amount)=count(*) AS inflated
        FROM measured WHERE keyed GROUP BY order_id,line_id HAVING count(*)>1""")
    def query(sql):
        return tuple(value or 0 for value in db.execute(sql).fetchone())
    n,keys,products,checked,correct,missing,unreadable = query("""SELECT count(*),countif(keyed),
       count(product_id), count(money_ok), countif(money_ok), countif((price_mapped AND price IS NULL) OR (total_mapped AND total IS NULL)),
       countif(amount IS NULL OR unit_price IS NULL OR units IS NULL) FROM measured""")
    excess, inflated, uncertain = query("SELECT coalesce(sum(n-1),0),countif(inflated),countif(NOT inflated OR inflated IS NULL) FROM duplicates")
    present, valid_inputs, valid, refs = query("SELECT "+"+".join(f"count({k})" for k in FIELDS)+
        ",count(qty_ok)+count(currency_ok),countif(qty_ok)+countif(currency_ok),countif(ref_ok) FROM measured")
    metrics = dict(Q2=counts(7*n,present,7*n-present), Q4=counts(valid_inputs,valid,valid_inputs-valid),
                   Q5=counts(n,keys-excess,excess), N1=counts(n,correct,checked-correct),
                   Q7=counts(products,refs,query("SELECT countif(NOT ref_ok) FROM measured")[0]))
    critical, pending, review = [], [], []
    if catalogs and metrics["Q7"]["U"]:
        review.append("Q7 · Mã trong danh mục có nhiều dòng cùng khóa")
    if inflated:
        critical.append("Q5 · Khóa lặp làm tăng doanh thu")
    if uncertain:
        pending.append("Q5 · Cần xác minh tác động của khóa lặp")
    if missing:
        critical.append("Q2 · Thiếu đơn giá hoặc thành tiền")
    if unreadable:
        pending.append("N1 · Thiếu hoặc không đọc được số liệu")
    if checked and correct*1000 < checked*995:
        review.append("N1 < 99,5%")
    def examples(code, field, condition, reason, expected):
        sql = f"SELECT src, rownum, {field} FROM measured WHERE {condition} ORDER BY src,rownum LIMIT 25"
        for index,row,value in db.execute(sql).fetchall():
            table=tables[index]
            metrics[code].setdefault("findings",[]).append(dict(rule_id=code,row_ref=[table["name"],row],
                field=table["mapping"].get(field,field),observed=value if field in ("currency","product_id") else None,
                expected=expected,reason=reason))
    for field in FIELDS:
        examples("Q2",field,field+" IS NULL","Ô bắt buộc trống","Có giá trị")
    examples("N1","total","money_ok=false","Sai thành tiền","qty × price − discount")
    examples("Q4","qty","qty_ok=false","Sai số lượng","Số nguyên dương")
    examples("Q4","currency","currency_ok=false","Sai loại tiền","VND, USD, EUR")
    examples("Q5","line_id","(order_id,line_id) IN (SELECT order_id,line_id FROM duplicates)","Trùng khóa dòng","Khóa duy nhất")
    examples("Q7","product_id","ref_ok=false","Không có trong danh mục","Mã thuộc danh mục")
    return metrics, critical, pending, review


def evidence_states(code, item):
    """Evaluate records from a dated snapshot or import per-object audit outcomes."""
    if code=="D1":
        expected=FIELDS
    elif code=="O1":
        expected=("owner","manager","confirmation","review")
    else:
        expected=item.get("expected",[])
    if not isinstance(expected,(list,tuple,dict)) or not expected or not all(isinstance(k,str) for k in expected):
        raise ValueError("Thiếu tập đối tượng kỳ vọng cho "+code)
    states = {}
    for key in sorted(set(expected)):
        if "records" not in item:
            state=item.get("results",{}).get(key)
        else:
            observed=item["records"].get(key)
            if observed is None:
                state="FAIL" if item.get("complete") is True else "UNVERIFIED"
            elif code=="D1":
                fields=["definition","type","unit"]
                if observed.get("coded",False):
                    fields.append("codes")
                state="PASS" if all(observed.get(f) for f in fields) else "FAIL"
            elif code=="O1":
                state="PASS" if observed is True else "FAIL"
            else:
                fields={"P1":["source_id","issuer","export_id"],
                        "A1":["subject","resource","action","scope"],
                        "L2":["run_id","step","version","input","output","status"]}[code]
                if not isinstance(expected,dict) or not all(expected[key].get(f) for f in fields):
                    state="UNVERIFIED"
                else:
                    state="PASS" if all(observed.get(f)==expected[key][f] for f in fields) else "FAIL"
        states[key]=state
    values=list(states.values())
    data=counts(len(states),values.count("PASS"),values.count("FAIL"),values.count("ERROR"))
    data["findings"]=[dict(rule_id=code,row_ref=[code,index],field=code,
        reason=state or "UNVERIFIED",observed=None,expected="PASS")
        for index,state in enumerate(values,1) if state!="PASS"][:25]
    return data


def evidence_metrics(evidence, snapshot, as_of):
    result = {}
    for code, item in evidence.items():
        if code not in ("F3","A1","P1","L2","D1","O1") or not isinstance(item,dict):
            raise ValueError("Bằng chứng không hợp lệ")
        if not item.get("issuer") or not item.get("ref") or item.get("snapshot_id")!=snapshot:
            continue
        def stamp(key):
            dt=datetime.fromisoformat(item[key])
            if not dt.tzinfo:
                raise ValueError("Thiếu múi giờ cho "+key)
            return dt.timestamp()
        if not all(item.get(k) for k in ["valid_from","valid_to","collected_at"]):
            continue
        if not stamp("valid_from") <= as_of < stamp("valid_to") or stamp("collected_at")>as_of:
            continue
        if code=="F3":
            if not item.get("complete_through"):
                continue
            age=Fraction(str(as_of-stamp("complete_through")))/3600
            if age<0:
                continue
            result[code]=dict(x=min(100,max(0,100*(48-age)/24)),c=1,hours=float(age))
        else:
            # One independent attestation per expected object. Missing observations stay unknown.
            result[code]=evidence_states(code,item)
        result[code]["evidence_refs"]=[item["ref"]]
    return result


def assess(prepared, folder, version, options, as_of):
    import duckdb
    industry=version["industry_code"]
    tables, sales, catalogs = [], [], []
    with duckdb.connect(str(folder/"rules.duckdb")) as db:
        db.execute("SET memory_limit='2GB'")
        db.execute("SET threads=8")
        db.execute("SET preserve_insertion_order=true")
        for i,(path,raw,name,sheet) in enumerate(prepared):
            cols,_=_load_table(db,path,name,f"t{i}","duckdb")
            t=mapping(name,cols,industry,options.get("mapping",{}))
            tables.append(t)
            t.update(file_id=raw.name,sheet=sheet,rows=db.execute(f"SELECT count(*) FROM t{i}").fetchone()[0])
            def expr(field):
                return f"nullif(trim({ident(t['mapping'][field])}),'')" if field in t["mapping"] else "NULL::VARCHAR"
            if t["role"]=="sale_lines":
                fields=", ".join(expr(f)+" AS "+f for f in FIELDS)
                flags = ", ".join(f"{field in t['mapping']} AS {field}_mapped" for field in ("price","total"))
                discount_col = next((c for c in cols if norm(c) in ("discount","chiết khấu")),None)
                discount = ident(discount_col) if discount_col else "'0'"
                sales.append(f"SELECT {discount} AS discount, {flags}, {i} AS src,row_number() OVER ()+1 AS rownum,{fields} FROM t{i}")
            if t["role"]=="products" and "product_id" in t["mapping"]:
                catalogs.append(f"SELECT {expr('product_id')} AS product_id FROM t{i}")
        metrics,critical,pending,review={},[],[],[]
        if sales:
            metrics,critical,pending,review=retail(db,sales,catalogs,tables)
            if any(t["role"]=="sale_lines" and t["missing"] for t in tables):
                pending.append("Q1 · SCHEMA_MISSING")
                for code in ("Q2","Q4","Q5","N1","Q7"):
                    dependencies={"Q2":FIELDS,"Q4":["qty","currency"],"Q5":["order_id","line_id"],
                                  "N1":["qty","price","total"],"Q7":["product_id"]}
                    if any(t["role"]=="sale_lines" and set(t["missing"]).intersection(dependencies[code]) for t in tables):
                        metrics.pop(code,None)
            evidence = options.get("evidence",{})
            metrics.update(evidence_metrics(evidence,version["id"],as_of))
            if "A1" in metrics and evidence["A1"].get("forbidden"):
                review.append("A1 · Phát hiện quyền cấm")
        else:
            pending.append("Thiếu bảng nghiệp vụ" if industry=="BL" else "Chưa triển khai luật nghiệp vụ ngành này")
        if any(t["role"]=="unknown" for t in tables):
            pending.append("NEEDS_CONFIRMATION")
        report=aggregate(industry,metrics,critical=critical,pending=pending,review=review)
        report.update(tables=tables,engine="duckdb",as_of=as_of,options=options,selection_source="USER",
                      rules_version="2.3",snapshot_id=version["id"],dataset_id=version["dataset"])
        report["profile_id"]=industry+"-2.3"
        report["previous_profile"]=version.get("profile")
        report["mapping_id"]=sha256(json.dumps(tables,sort_keys=True).encode()).hexdigest()
        report["warnings"]=[t["name"]+" · ngoài phạm vi" for t in tables if t["role"]=="outside"]
        report["requests"]=[]
        for code, result in report["criteria"].items():
            if result["coverage_ratio"] < 1:
                rule=SPEC["rules"][code]
                report["requests"].append(dict(affected_rules=[code], role=rule["roles"],
                    reason="Chưa xác minh đủ",action=rule["setup"],
                    blocks_publication=bool(result["required"] or report["coverage"]<80)))
        for t in tables:
            expected=len(t["mapping"])+len(t["missing"])
            t["q1"] = dict(missing=t["missing"],status=t["status"],expected=expected,
                           matched=len(t["mapping"]),score=round(100*len(t["mapping"])/expected,2) if expected else None)
            t["column_map"]=[dict(source_column=col,target_field=key,
                method="USER" if key in t["confirmed"] else "EXACT" if norm(col)==key else "ALIAS",
                status="MATCHED") for key,col in t["mapping"].items()]
        return report
