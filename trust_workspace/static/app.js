"use strict";
const $=id=>document.getElementById(id);
const states={uploading:"Đang tiếp nhận",queued:"Đợi worker",running:"Đang xử lý",ready:"Sẵn sàng",failed:"Lần chạy lỗi"};
const modes={blocked:"Chưa đạt",provisional:"Tạm tính",assessed:"Đã đánh giá"};
const attests={owner_review:"Trách nhiệm của owner còn hiệu lực",source_verified:"Đã xác minh đơn vị phát hành",upstream:"Đã kiểm chứng lineage trước khi upload",security:"Các kiểm soát bảo mật đã đối chiếu",access:"Quyền thực tế phù hợp ma trận quyền",docs:"Tài liệu khớp schema hiện tại",incident_log:"Nhật ký sự cố đầy đủ trong 90 ngày"};
let v=null,profile=null,result=null,view="overview",timer=null,selection=0;
function node(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e}
function note(s=""){$("notice").textContent=s}
function showError(e){note(e.message||String(e))}
function act(label,fn,cls="light"){const b=node("button",label,cls);b.type="button";b.onclick=async()=>{b.disabled=true;try{await fn()}catch(e){showError(e)}finally{b.disabled=false}};return b}
function label(s,input){const l=node("label",s);l.append(input);return l}
function inp(value="",type="text"){const e=node("input");e.type=type;e.value=value;return e}
function pick(options,value){const e=node("select");for(const [k,s] of options){const o=node("option",s);o.value=k;e.append(o)}e.value=value;return e}
function card(title){const e=node("section",undefined,"card");e.append(node("h2",title));return e}
function details(title){const e=node("details");e.append(node("summary",title));return e}
function gridTable(headers,rows){const wrap=node("div",undefined,"table-wrap"),t=node("table"),tr=node("tr");for(const h of headers)tr.append(node("th",h));const head=node("thead");head.append(tr);t.append(head);const body=node("tbody");for(const row of rows){const r=node("tr");for(const s of row){const td=node("td");if(s instanceof Node)td.append(s);else td.textContent=s;r.append(td)}body.append(r)}t.append(body);wrap.append(t);return wrap}
const fmt=x=>x==null?"Chưa đo":Number(x).toLocaleString("vi-VN",{maximumFractionDigits:2});
const when=x=>new Date(x*1000).toLocaleString("vi-VN");
async function api(url,method="GET",body){const opts={method,headers:{"X-Trust-Client":"workspace"}};if(body!==undefined){opts.headers["Content-Type"]="application/json";opts.body=JSON.stringify(body)}const r=await fetch(url,opts);if(!r.ok){let msg;try{msg=(await r.json()).error}catch{}throw Error(msg||"Lỗi HTTP "+r.status)}return r.json()}
const path=id=>"/api/versions/"+id;
const rid=()=>crypto.randomUUID().replaceAll("-","");
async function list(){const data=await api("/api/versions");$("versions").replaceChildren();for(const x of data.versions){const b=act(x.title,()=>openVersion(x.id),x.id===v?.id?"active":"");b.append(node("small",when(x.created)));$("versions").append(b)}}
async function openVersion(id,tab){clearTimeout(timer);const epoch=++selection;
 const next=await api(path(id));if(epoch!==selection)return;
 const justProfiled=v?.id===id && ["queued","running"].includes(v.state) && next.state==="ready" && next.job?.kind==="profile";
 const [p,r]=await Promise.all([next.profile?api(path(id)+"/results/profile"):null,next.latest?api(path(id)+"/results/latest"):null]);
 if(epoch!==selection)return;
 v=next;profile=p;result=r;view=justProfiled?"evidence":tab||(p&&!r?"evidence":"overview");$("upload").hidden=true;$("detail").hidden=false;
 $("name").textContent=v.title;$("versionId").textContent="Phiên bản "+v.id.slice(0,12);$("state").textContent=states[v.state];
 note(v.error||"");$("actions").replaceChildren();
 if(v.state==="uploading"){$("actions").append(act("Tiếp tục nộp tệp",()=>resumeUpload()),act("Đã tải đủ · bắt đầu phân tích",()=>run("profile")))}
 if(["failed","ready"].includes(v.state))$("actions").append(act("Chạy lại profiling",()=>run("profile")));
 draw();await list();if(epoch===selection&&["queued","running"].includes(next.state))timer=setTimeout(()=>openVersion(id,view).catch(showError),1800)
}
function draw(){const panel=$("panel");panel.replaceChildren();document.querySelectorAll("[data-view]").forEach(b=>b.classList.toggle("current",b.dataset.view===view));
 if(view==="history"){const c=card("Các lần chạy đã hoàn thành");c.append(gridTable(["Thời gian","Bước","Điểm","Độ bao phủ","Chi tiết"],[...v.history].reverse().map(h=>[when(h.at),h.kind==="score"?"Chấm điểm":"Profiling",fmt(h.score),h.coverage==null?"—":fmt(h.coverage)+"%",act("Xem",async()=>{const d=await api(path(v.id)+"/results/"+h.id);panel.replaceChildren(node("h2","Kết quả · "+when(h.at)));if(h.kind==="score")renderScores(panel,d);else renderProfile(panel,d)})])));panel.append(c);return}
 if(!profile){panel.append(node("p",v.state==="uploading"?"Chờ hoàn tất upload.":"Metadata xuất hiện sau khi worker hoàn tất profiling."));return}
 if(view==="metadata"){renderProfile(panel,profile);return}
 if(view==="evidence"){formView(panel);return}
 if(result){if(result.profile!==v.profile)panel.append(node("p","Điểm này thuộc lần profiling trước. Mở Bằng chứng để chấm lại.","warn"));renderScores(panel,result)}
 else panel.append(node("p","Metadata đã sẵn sàng. Xác nhận bằng chứng để tính điểm."),act("Mở biểu mẫu",()=>{view="evidence";draw()}))
}
function renderProfile(panel,p){
 const s=p.source_verification;
 if(s){const c=card("Xác minh nguồn");const states={no_source:"Không cung cấp link",reference_only:"Đã ghi nhận link, chưa đối chiếu",metadata_only:"Chỉ lấy được metadata nguồn",unavailable:"Không truy xuất được nguồn",compared:"Đã đối chiếu tệp"};
 c.append(node("p",states[s.state]),node("small",s.url||"Tiếp tục chấm bằng dữ liệu upload."));
 if(s.metadata&&Object.keys(s.metadata).length)c.append(gridTable(["Trường nguồn","Giá trị"],Object.entries(s.metadata)));
 const status={matched:"Khớp SHA-256",different:"Khác SHA-256",missing_reference:"Thiếu tệp tham chiếu",equivalent:"Khớp dữ liệu theo khóa",unavailable:"Không thể so theo khóa"};
 if(s.files.length)c.append(gridTable(["Bảng","Nội dung tệp","Đối chiếu theo khóa"],s.files.map(x=>[x.name,status[x.status],status[x.table_comparison]||x.table_comparison||"—"])));
 if(s.reference_only_files?.length)c.append(node("p","Chỉ có ở nguồn: "+s.reference_only_files.join(", ")));panel.append(c)}
 panel.append(node("h2","Bảng dữ liệu"),node("p",p.tables.length+" bảng · Engine "+p.engine+" · "+when(p.observed_at)));
 for(const t of p.tables){const d=details(t.name+" · "+fmt(t.rows)+" dòng");d.append(node("p",fmt(t.duplicate_rows)+" dòng trùng toàn bộ · SHA-256"),node("code",t.sha256),gridTable(["Cột","Kiểu gợi ý","Thiếu","Phân biệt"],t.columns.map(c=>[c.name,c.suggested_type,fmt(c.missing),fmt(c.unique)])));
 if(t.refs.length)d.append(gridTable(["Khóa ngoại","Bảng cha","Khớp / áp dụng"],t.refs.map(x=>[x.column,x.parent,fmt(x.passed)+" / "+fmt(x.total)])));panel.append(d)}}
function dimensions(parent,d){for(const x of Object.values(d.dimensions)){const e=details(x.label+" · "+fmt(x.score)+" điểm");e.append(gridTable(["Kiểm tra","Phạm vi","Điểm","Bằng chứng"],x.rules.map(r=>[r.label,r.scope,r.na?"Không áp dụng":fmt(r.score),[r.verification,r.detail].filter(Boolean).join(" · ")||"—"])));parent.append(e)}}
function renderScores(panel,r){const m=node("div",undefined,"metrics");for(const [s,x] of [["Điểm bộ dữ liệu",fmt(r.dataset.score)],["Độ bao phủ",fmt(r.dataset.coverage)+"%"],["Trạng thái",modes[r.status]]]){const b=node("div",undefined,"metric");b.append(node("small",s),node("strong",x));m.append(b)}panel.append(m);
 if(r.dataset.verified_coverage!=null)panel.append(node("p","Riêng bằng chứng đã kiểm tra tự động: "+fmt(r.dataset.verified_score)+" điểm · bao phủ "+fmt(r.dataset.verified_coverage)+"%."));
 if(r.blockers.length)panel.append(node("p",r.blockers.join(" "),"warn"));
 if(r.status==="provisional")panel.append(node("p","Điểm chỉ tổng hợp phần có bằng chứng. Xem độ bao phủ trước khi dùng kết quả."));
 if(r.comparison){const x=r.comparison;panel.append(node("p",x.comparable?
   "So với lần trước: điểm "+fmt(x.delta)+" · thay đổi độ bao phủ "+fmt(x.coverage_delta)+" điểm %.":
   "Chính sách hoặc phạm vi đã đổi; hai lần đánh giá có cấu hình khác nhau.",x.alert?"warn":""))}
 const sc=card("Điểm theo bảng");for(const [name,d] of Object.entries(r.tables)){const e=details(name+" · "+fmt(d.score)+" điểm · bao phủ "+fmt(d.coverage)+"%");dimensions(e,d);sc.append(e)}panel.append(sc);
 const c=card("Giải thích 9 tiêu chí");dimensions(c,r.dataset);panel.append(c);
 panel.append(act("Tải kết quả JSON",()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:"application/json"}));const a=node("a");a.href=url;a.download="trust-"+r.run+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),5000)}))}
function formView(panel){const old=result?.evidence||{},f=node("form"),fields={},atts={},configs={};
 const basics=card("Thông tin chung");for(const [k,s] of Object.entries({purpose:"Mục đích sử dụng",source:"Nguồn phát hành / URL",snapshot:"Phiên bản nguồn",owner:"Chủ sở hữu",contact:"Kênh liên hệ"})){fields[k]=inp(old[k]??(k==="source"?profile.source_verification?.url:k==="snapshot"?String(profile.source_verification?.metadata?.version??""):""));basics.append(label(s,fields[k]))}f.append(basics);
 const policies=card("Quy tắc từng bảng");policies.append(node("p","Xác nhận các gợi ý bên dưới. Trường bỏ trống được ghi là chưa đánh giá."));
 for(const t of profile.tables){const d=details(t.name),cfg=old.tables?.[t.name]||{},cols=t.columns.map(x=>x.name);
 const key=pick([["","Chưa xác định"],...(t.key_columns.length?[["@olist",t.key_columns.join(" + ")+" (gợi ý Olist)"]]:[]),...cols.map(x=>[x,x])],cfg.key??(t.key_columns.length?"@olist":""));
 const weight=inp(cfg.weight??1,"number");weight.min="0.01";weight.max="100";weight.step="any";const hash=inp(cfg.expected_sha);hash.maxLength=64;
 d.append(label("Khóa chính",key),label("Trọng số bảng cho mục đích này",weight),label("SHA-256 trong manifest tham chiếu",hash),node("b","Cột bắt buộc"));
 const checks=node("div",undefined,"checks"),required={};for(const col of cols){const cb=inp("","checkbox");cb.checked=(cfg.required||t.key_columns).includes(col);required[col]=cb;checks.append(label(col,cb))}d.append(checks);
 const fk=inp("","checkbox"),valid=inp("","checkbox");fk.checked=cfg.check_refs??!!t.refs.length;valid.checked=cfg.check_validity??!!t.validity.length;
 if(t.refs.length)d.append(label("Áp dụng quan hệ khóa ngoại đã phát hiện",fk));if(t.validity.length)d.append(label("Áp dụng quy tắc miền Olist",valid));
 configs[t.name]=()=>({key:key.value,weight:Number(weight.value),expected_sha:hash.value.trim(),required:Object.keys(required).filter(k=>required[k].checked),check_refs:fk.checked,check_validity:valid.checked});policies.append(d)}f.append(policies);
 const ev=card("Bằng chứng quản trị");ev.append(node("p","Đánh dấu đạt hoặc vi phạm khi có tham chiếu. Các khai báo này được lưu cùng lần chấm."));
 for(const [k,s] of Object.entries(attests)){const d=details(s),a=old[k]||{},state=pick([["unknown","Chưa có bằng chứng"],["pass","Đạt"],["fail","Vi phạm"]],a.state||"unknown"),ref=inp(a.ref);
 d.append(label("Kết luận",state),label("Tham chiếu bằng chứng",ref));ev.append(d);atts[k]=()=>({state:state.value,ref:ref.value})}f.append(ev);
 const schedule=details("Độ mới và nhật ký sự cố");fields.freshness=pick([["unknown","Chưa xác định"],["static","Snapshot tĩnh"],["periodic","Định kỳ"]],old.freshness||"unknown");schedule.append(label("Chế độ cập nhật",fields.freshness));
 for(const [k,s] of Object.entries({fresh_due:"Số kỳ đến hạn",fresh_ontime:"Số kỳ đúng hạn",minor:"Sự cố nhẹ",open_minor:"Số nhẹ còn mở",medium:"Sự cố vừa",open_medium:"Số vừa còn mở",severe:"Sự cố nghiêm trọng",open_severe:"Số nghiêm trọng còn mở"})){fields[k]=inp(old[k]??0,"number");fields[k].min=0;schedule.append(label(s,fields[k]))}f.append(schedule);
 const submit=node("button","Xác nhận và chấm điểm");submit.disabled=["running","queued"].includes(v.state);f.append(submit);f.onsubmit=async e=>{e.preventDefault();submit.disabled=true;try{const form={tables:{}};for(const [k,x] of Object.entries(fields))form[k]=x.type==="number"?Number(x.value):x.value;for(const [k,get] of Object.entries(atts))form[k]=get();for(const [k,get] of Object.entries(configs))form.tables[k]=get();await run("score",form)}catch(err){showError(err)}finally{submit.disabled=false}};panel.append(f)
}
async function run(kind,form){await api(path(v.id)+"/runs/"+kind,"POST",{request_id:rid(),form,profile:v.profile});await openVersion(v.id,kind==="score"?"overview":"metadata")}
async function transfer(version,files){for(let i=0;i<version.files.length;i++){const m=version.files[i],target=await api(path(version.id)+"/files/"+i+"/session","POST",{});if(target.complete)continue;
 const f=files.find(x=>x.name===m.name&&x.size===m.size);if(!f)throw Error("Thiếu tệp trong manifest: "+m.name);
 note("Đang tải "+f.name+" ("+(i+1)+"/"+version.files.length+")");const headers={"Content-Type":"application/octet-stream"};if(!target.direct)headers["X-Trust-Client"]="workspace";
 const r=await fetch(target.url,{method:"PUT",headers,body:f,credentials:target.direct?"omit":"same-origin"});if(!r.ok)throw Error("Tải tệp lỗi: "+f.name+" (HTTP "+r.status+")")}
 await api(path(version.id)+"/runs/profile","POST",{request_id:rid()});await openVersion(version.id,"metadata")}
function resumeUpload(){const input=inp("","file");input.multiple=true;input.accept=".csv,.tsv,.parquet,.xlsx,.json,.jsonl,.zip";const version=v;input.onchange=()=>transfer(version,Array.from(input.files)).catch(showError);input.click()}
$("intake").onsubmit=async e=>{e.preventDefault();$("submitUpload").disabled=true;let created;try{const files=Array.from($("files").files);
 created=await api("/api/versions","POST",{title:$("title").value,source_url:$("sourceUrl").value.trim(),sheets:$("sheets").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean),json_field:$("jsonField").value.trim(),comparison_key:$("comparisonKey").value.trim(),files:files.map(f=>({name:f.name,size:f.size}))});await transfer(created,files)}catch(err){if(created)await openVersion(created.id);showError(err)}finally{$("submitUpload").disabled=false}};
$("files").onchange=()=>{$("selected").replaceChildren(...Array.from($("files").files,f=>node("li",f.name+" · "+fmt(f.size/1048576)+" MiB")))};
$("new").onclick=()=>{++selection;clearTimeout(timer);v=profile=result=null;note();$("upload").hidden=false;$("detail").hidden=true;$("intake").reset();$("selected").replaceChildren();list().catch(showError)};
document.querySelectorAll("[data-view]").forEach(b=>b.onclick=()=>{view=b.dataset.view;draw()});list().catch(showError);

