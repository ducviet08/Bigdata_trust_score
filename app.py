import json
import csv
import io
import html
import uuid
from pathlib import Path
import yaml
from datetime import datetime, timezone
import streamlit as st
import psycopg2
from psycopg2.extras import Json
from pipeline import ASSETS, run
from evidence import assess

st.set_page_config(page_title="Data Trust Scoring",layout="wide")
st.title("Đánh giá độ tin cậy dữ liệu")
def db():
    return psycopg2.connect(host="db",user="postgres",dbname="postgres")
def query(sql,params=(),fetch=False):
    con=db()
    try:
        with con, con.cursor() as cur:
            cur.execute(sql,params)
            if fetch:
                return cur.fetchall()
    finally:
        con.close()
query("CREATE TABLE IF NOT EXISTS evaluations(id uuid PRIMARY KEY, created_at timestamptz DEFAULT now(), asset text NOT NULL, result jsonb NOT NULL)")
query("CREATE TABLE IF NOT EXISTS registered_assets(name text PRIMARY KEY, config jsonb NOT NULL)")
query("CREATE TABLE IF NOT EXISTS domain_policies(domain text PRIMARY KEY, weights jsonb NOT NULL)")
base=yaml.safe_load(Path("policy.yaml").read_text())
defaults={k:v["weight"] for k,v in base["dimensions"].items()}
with st.sidebar.expander("Bộ trọng số theo lĩnh vực"):
    domain=st.text_input("Tên lĩnh vực",value=base["domain"])
    saved=query("SELECT weights FROM domain_policies WHERE domain=%s",(domain,),True)
    with st.form("weights"):
        weights={d:st.number_input(d,min_value=0.0,max_value=1.0,value=float((saved[0][0] if saved else defaults)[d]),step=.01,key=f"{domain}-{d}") for d in defaults}
        if st.form_submit_button("Lưu trọng số"):
            if not domain.strip() or abs(sum(weights.values())-1)>1e-9:
                st.error("Điền lĩnh vực và điều chỉnh tổng trọng số bằng 1.")
            else:
                query("INSERT INTO domain_policies VALUES (%s,%s) ON CONFLICT(domain) DO UPDATE SET weights=EXCLUDED.weights",(domain,Json(weights)))
                st.success("Đã lưu")
domains=dict(query("SELECT domain,weights FROM domain_policies",fetch=True))
domains.setdefault(base["domain"],defaults)
with st.sidebar.expander("Đăng ký bảng dữ liệu"):
    with st.form("register"):
        name=st.text_input("Tên bảng mới")
        filenames=sorted(p.name for p in Path("/olist").iterdir() if p.is_file() and p.suffix.lower() in (".csv",".parquet"))
        filename=st.selectbox("File trong thư mục data",filenames)
        sector=st.selectbox("Lĩnh vực",list(domains))
        keys=st.text_input("Cột khóa, cách nhau bằng dấu phẩy")
        required=st.text_input("Cột bắt buộc")
        numeric=st.text_input("Cột cần kiểm tra không âm")
        if st.form_submit_button("Đăng ký"):
            split=lambda s:[x.strip() for x in s.split(",") if x.strip()]
            if name.strip() and name.strip() not in ASSETS and filename and split(keys) and split(required):
                cfg=dict(filename=filename,domain=sector,keys=split(keys),required=split(required),nonnegative=split(numeric))
                added=query("INSERT INTO registered_assets VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING name",(name.strip(),Json(cfg)),True)
                if added: st.success("Đã đăng ký")
                else: st.error("Tên bảng đã tồn tại")
            else: st.error("Kiểm tra tên bảng, file và danh sách cột")
registry=dict(query("SELECT name,config FROM registered_assets ORDER BY name",fetch=True))
asset=st.selectbox("Bảng dữ liệu",list(ASSETS)+list(registry))
cfg=registry.get(asset)
sector=cfg["domain"] if cfg else base["domain"]
st.caption("Lĩnh vực: "+sector)
with st.form("evaluate"):
    scenario=st.selectbox("Kịch bản",["Gốc","Trùng khóa","Thiếu khóa"])
    seed=st.number_input("Seed thử nghiệm",value=19,step=1)
    evidence={}
    with st.expander("Bằng chứng quản trị của bản sao nội bộ"):
        for code,label in [("OWN.owner","Người chịu trách nhiệm"),("OWN.steward","Người quản lý dữ liệu"),("DOC.table","Mô tả bảng")]:
            detail=st.text_input(label)
            ref=st.text_input("Tham chiếu cho " + label.lower())
            if detail.strip() and ref.strip():
                evidence[code]=dict(status="VALID",score=1,detail=detail,reference=ref,scope="DATASET_COPY",method="MANUAL",recorded_at=datetime.now(timezone.utc).isoformat())
        records=st.text_area("Bằng chứng bổ sung theo mã kiểm tra (JSON)",value="{}",help="Xem ví dụ trong README.")
    submitted=st.form_submit_button("Chạy đánh giá",type="primary")
if submitted:
    try:
        with st.spinner("Spark đang kiểm tra dữ liệu…"):
            for code,record in json.loads(records).items():
                if code.startswith("DQ."):
                    raise ValueError("DQ được tính trực tiếp từ bảng")
                evidence[code]=assess(code,record,datetime.now(timezone.utc))
            result=run(asset,scenario,int(seed),evidence,cfg,domains[sector])
            query("INSERT INTO evaluations(id,asset,result) VALUES (%s,%s,%s)",(str(uuid.uuid4()),asset,Json(result)))
    except Exception as exc:
        st.error("Đánh giá thất bại. "+str(exc))
history=query("SELECT created_at,result FROM evaluations WHERE asset=%s ORDER BY created_at DESC",(asset,),True)
if history:
    pos=st.selectbox("Lịch sử đánh giá",range(len(history)),format_func=lambda i:f"{history[i][0]:%Y-%m-%d %H:%M UTC} · {history[i][1]['scenario']}")
    date,r=history[pos]
    cols=st.columns(3)
    cols[0].metric("Trust Score",f"{r['score']:.2f}/100")
    cols[1].metric("Độ bao phủ bằng chứng",f"{r['coverage']:.2f}%")
    cols[2].metric("Số dòng",f"{r['rows']:,}")
    if r["severe_alert"]: st.error("Có vi phạm nghiêm trọng được xác nhận")
    st.caption(r["recommendation"])
    if r["recommendation"]=="INSUFFICIENT_EVIDENCE": st.warning("Chưa đủ bằng chứng. Các mục thiếu thông tin được tính 0 theo chính sách.")
    prior=next((v for _,v in history[pos+1:] if v["scenario"]=="Gốc" and v["policy"]==r["policy"] and (r["scenario"]=="Gốc" or v["hashes"]==r["hashes"])),None)
    if prior:
        delta=r["score"]-prior["score"]
        st.write(f"Chênh lệch với lần đánh giá gốc: {delta:+.3f} điểm")
        if delta <= -r["policy"]["alerts"]["score_drop_points"]: st.warning("Điểm giảm vượt ngưỡng cảnh báo")
        if prior["coverage"]-r["coverage"] >= r["policy"]["alerts"]["coverage_drop_points"]: st.warning("Độ bao phủ giảm vượt ngưỡng cảnh báo")
    st.dataframe(r["dimensions"],use_container_width=True)
    if r.get("catalog"):
        with st.expander("Metadata từ bảng Dataplex đã công bố"):
            st.write(r["catalog"]["table"],r["catalog"]["uri"])
            st.dataframe(r["catalog"]["schema"])
    with st.expander("Chi tiết phép kiểm tra và nguồn bằng chứng"): st.json(r)
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(r["dimensions"][0]))
    writer.writeheader()
    writer.writerows(r["dimensions"])
    st.download_button("Tải bảng điểm CSV",out.getvalue().encode("utf-8-sig"),"dimensions.csv")
    report="<meta charset=utf-8><h1>Data Trust Scoring</h1><pre>"+html.escape(json.dumps(r,ensure_ascii=False,indent=2))+"</pre>"
    st.download_button("Tải báo cáo HTML",report,"report.html")
else:
    st.info("Chọn bảng và chạy đánh giá đầu tiên.")
