"use strict";
const $=id=>document.getElementById(id);
const states={uploading:"Đang tiếp nhận",queued:"Đợi worker",running:"Đang xử lý",ready:"Sẵn sàng",failed:"Lần chạy lỗi"};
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
 v=next;profile=p;result=r;view=justProfiled?"evidence":tab||(p&&(r?.dataset.score==null||r.model!==p.scoring_model)?"evidence":"overview");$("upload").hidden=true;$("detail").hidden=false;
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
 if(v.job?.kind==="score"&&["queued","running"].includes(v.state)){panel.append(node("p","Đang tính điểm từ trọng số và đánh giá đã lưu."));return}
 if(result){if(result.profile!==v.profile||result.model!==profile.scoring_model)panel.append(node("p","Kết quả này được chấm bằng profile hoặc mô hình trước đó. Mở Đánh giá để chấm lại.","warn"));renderScores(panel,result)}
 else panel.append(act("Nhập trọng số và đánh giá",()=>{view="evidence";draw()}))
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
function dimensions(parent,d,weights){for(const [key,x] of Object.entries(d.dimensions)){if(!x.rules.length)continue;
 const e=details(x.label+" · "+scoreLabel(x.score));
 const headers=["Nhãn metadata","Phạm vi","Điểm","Bằng chứng"];
 const active=x.rules.reduce((sum,r)=>sum+(r.na?0:r.weight),0);
 if(weights)headers.splice(2,0,"Trọng số trên điểm uy tín");
 const rows=x.rules.map(r=>{
  const row=[r.label,r.scope,r.na?"Không áp dụng":scoreLabel(r.score),[r.verification,r.detail].filter(Boolean).join(" · ")||"—"];
  if(weights)row.splice(2,0,r.na?"—":fmt(weights[key]*r.weight/active)+"%");
  return row
 });
 e.append(gridTable(headers,rows));parent.append(e)}}
const scoreLabel=score=>score==null?"Chưa đủ dữ liệu":fmt(score)+" / 100";
function metricsRow(parent,values){
 const row=node("div",undefined,"metrics");
 for(const [label,value] of values){const metric=node("div",undefined,"metric");metric.append(node("small",label),node("strong",value));row.append(metric)}
 parent.append(row)
}
function renderAutomatic(panel,p,preset){
 if(!p.automatic)return;
 const section=card("Điểm tự động từ metadata");
 const score=preset.preview;
 metricsRow(section,[["Điểm tự động · chiếm "+preset.automatic_share+"%",scoreLabel(score.score)],["Độ bao phủ tự động",fmt(score.coverage)+"%"]]);
 section.append(node("p","Chất lượng, Tài liệu, Nguồn gốc và Lineage được chấm từ metadata sau khi profiling."));
 dimensions(section,p.automatic,preset.weights);panel.append(section)
}
function renderScores(panel,r){
 const metrics=[];
 if(r.dataset.score!=null)metrics.push(["Điểm uy tín · 100%",scoreLabel(r.dataset.score)]);
 metrics.push(["Độ bao phủ",fmt(r.dataset.coverage)+"%"]);
 metricsRow(panel,metrics);
 if(r.automatic){
  const autoShare=r.weighting?.automatic_share??50,manualShare=r.weighting?.manual_share??50;
  if(r.weighting?.domain)panel.append(node("p","Lĩnh vực · "+r.weighting.label));
  metricsRow(panel,[["Điểm tự động · "+autoShare+"%",scoreLabel(r.automatic.score)],["Điểm người dùng · "+manualShare+"%",scoreLabel(r.manual.score)]]);
  panel.append(node("p","Độ bao phủ tự động "+fmt(r.automatic.coverage)+"% · Độ bao phủ người dùng "+fmt(r.manual.coverage)+"%."));
  if(r.dataset.score==null)panel.append(node("p","Điểm uy tín sẽ xuất hiện khi có đủ kết quả tự động áp dụng và điểm cho mọi tiêu chí có trọng số lớn hơn 0."));
 }else{
  panel.append(node("p","Kết quả lịch sử · mô hình "+r.model));
  if(r.dataset.verified_coverage!=null)panel.append(node("p","Kiểm tra tự động "+fmt(r.dataset.verified_score)+" điểm · bao phủ "+fmt(r.dataset.verified_coverage)+"%."));
 }
 if(r.blockers.length)panel.append(node("p",r.blockers.join(" "),"warn"));
 if(r.comparison){const x=r.comparison;panel.append(node("p",x.comparable?
   "So với lần trước: điểm "+fmt(x.delta)+" · thay đổi độ bao phủ "+fmt(x.coverage_delta)+" điểm %.":
   "Chính sách hoặc phạm vi đã đổi; hai lần đánh giá có cấu hình khác nhau.",x.alert?"warn":""))}
 const sc=card(r.automatic?"Kiểm tra tự động theo bảng":"Điểm theo bảng");for(const [name,d] of Object.entries(r.tables)){const e=details(name+" · "+scoreLabel(d.score)+" · bao phủ "+fmt(d.coverage)+"%");dimensions(e,d);sc.append(e)}panel.append(sc);
 if(r.automatic){
  const preset=r.weighting?.criteria;
  const auto=card("Chi tiết kiểm tra tự động");dimensions(auto,r.automatic,preset);panel.append(auto);
  const manual=card("Điểm người dùng theo tiêu chí");
  if(preset)dimensions(manual,r.manual,preset);
  else manual.append(gridTable(["Tiêu chí","Trọng số trong phần người dùng","Điểm người dùng"],
   Object.values(r.manual.dimensions).map(d=>[d.label,fmt(d.weight)+"%",d.weight===0?"Không áp dụng":scoreLabel(d.score)])));
  panel.append(manual);
 }else{const c=card("Giải thích 9 tiêu chí");dimensions(c,r.dataset);panel.append(c)}
 panel.append(act("Tải kết quả JSON",()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:"application/json"}));const a=node("a");a.href=url;a.download="trust-"+r.run+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),5000)}))}
const ratingGuides={
 freshness:"Đánh giá kỳ cập nhật hoặc mức phù hợp của snapshot với mục đích sử dụng.",
 security:"Đánh giá các biện pháp bảo vệ dữ liệu, gồm lưu trữ và xử lý dữ liệu nhạy cảm nếu có.",
 access:"Đối chiếu quyền sử dụng và chia sẻ với chính sách hoặc giấy phép áp dụng.",
 ownership:"Đánh giá trách nhiệm và khả năng liên hệ với chủ sở hữu dữ liệu.",
 incidents:"Đánh giá dựa trên nhật ký sự cố và tình trạng khắc phục."
};
function ratingContext(p){
 const source=p.source_verification,meta=source?.metadata||{},controls=p.storage_controls||{};
 const dates=p.tables.flatMap(t=>t.columns.filter(c=>c.observed_min!=null)
  .map(c=>t.name+" / "+c.name+" ("+c.observed_min+" → "+c.observed_max+")"));
 const incidentTables=p.tables.map(t=>t.name).filter(name=>/(^|[ _.\-])(incidents?|su_co|sự cố)(?=$|[ _.\-])/i.test(name));
 const owner=[meta.ownerName,meta.ownerRef].filter(Boolean).join(" · ");
 const observed=value=>value==null?"Chưa quan sát được":value?"Có":"Không";
 return {
  freshness:{last_updated:meta.lastUpdated?"Nguồn cập nhật "+meta.lastUpdated:"Chưa ghi nhận ngày cập nhật nguồn.",
   date_range:dates.join(" · ")||"Chưa ghi nhận khoảng ngày trong dữ liệu."},
  security:{uniform_access:"GCS bật uniform access · "+observed(controls.uniform_access)},
  access:{bucket_iam:"IAM trực tiếp không cấp quyền công khai · "+observed(controls.no_public_binding),
   license:"Giấy phép · "+(meta.licenseName||"Chưa ghi nhận")},
  ownership:{publisher:owner?"Đơn vị phát hành từ nguồn · "+owner:"Chưa ghi nhận đơn vị phát hành từ nguồn."},
  incidents:{incident_tables:incidentTables.length?"Bảng có tên liên quan đến sự cố · "+incidentTables.join(", "):"Metadata chưa ghi nhận bảng có tên liên quan đến sự cố."}
 }
}
function formView(panel){
 const old=result?.evidence||{},f=node("form"),fields={},configs={},labelRatings={};
 const domains=profile.domains||{};
 const domainOrder=["healthcare","finance","public_data","research","commerce","iot"];
 const domainOptions=domainOrder.filter(key=>domains[key]).map(key=>[key,domains[key].label]);
 const domainCard=card("Lĩnh vực đánh giá"),presetTable=node("div");
 const domainSelect=pick([["","Chọn một lĩnh vực"],...domainOptions,["none","None"]],
  result?(old.domain||"none"):"");
 domainSelect.id="domainChoice";domainSelect.name="domain";domainSelect.required=true;
 domainSelect.options[0].disabled=true;domainSelect.options[0].hidden=true;
 domainSelect.addEventListener("change",applyDomain);
 domainCard.append(label("Lĩnh vực",domainSelect),presetTable);
 const basics=card("Thông tin chung");for(const [k,s] of Object.entries({purpose:"Mục đích sử dụng",owner:"Chủ sở hữu",contact:"Kênh liên hệ"})){fields[k]=inp(old[k]??"");basics.append(label(s,fields[k]))}f.append(basics);
 const policies=details("Xác nhận khóa chính để áp dụng điều kiện chặn");
 policies.append(node("p","Nếu khóa đã xác nhận có giá trị thiếu hoặc trùng, kết quả được đánh dấu bị chặn. Điểm tự động dùng các quy tắc có sẵn trong metadata."));
 for(const t of profile.tables){
  const cfg=old.tables?.[t.name]||{},cols=t.columns.map(c=>c.name);
  const key=pick([["","Chưa xác nhận"],...(t.key_columns.length?[["@olist",t.key_columns.join(" + ")+" (gợi ý Olist)"]]:[]),...cols.map(col=>[col,col])],cfg.key??"");
  configs[t.name]=()=>({key:key.value});policies.append(label(t.name,key))
 }f.append(policies);
 const ev=card("Điểm người dùng theo metadata"),context=ratingContext(profile);
 const manualShare=node("p"),automaticPanel=node("div");
 ev.append(node("p","Nhập điểm từ 0 đến 100 cho từng nhãn metadata. Các nhãn trong cùng tiêu chí có trọng số bằng nhau."),manualShare);
 for(const [key,dimension] of Object.entries(profile.manual_criteria)){
  const box=details(dimension.label);box.open=true;
  const metadata=node("div");labelRatings[key]={};
  for(const [name,title] of Object.entries(profile.metadata_labels?.[key]||{})){
   const value=savedLabelScore(old,key,name);
   const entry=inp(value,"number");entry.min="0";entry.max="100";entry.step="any";
   const labelWeight=node("small");
   const evidence=node("p",context[key][name]);
   if(name==="owner_contact"){
    const updateOwner=()=>{evidence.textContent=[fields.owner.value,fields.contact.value].filter(Boolean).join(" · ")||"Chưa khai báo chủ sở hữu hoặc kênh liên hệ."};
    fields.owner.addEventListener("input",updateOwner);fields.contact.addEventListener("input",updateOwner);updateOwner()
   }
   metadata.append(label(title+" (0–100)",entry),labelWeight,evidence);
   labelRatings[key][name]={entry,labelWeight}
  }
  box.append(metadata,node("p",ratingGuides[key]));ev.append(box)
 }
 function applyDomain(){
  const selectedDomain=domainSelect.value;
  const preset=selectedDomain==="none"?profile.default_domain:domains[selectedDomain];
  ev.hidden=!preset;
  presetTable.replaceChildren();automaticPanel.replaceChildren();
  for(const [key,entries] of Object.entries(labelRatings)){
   const labels=Object.values(entries);
   for(const {entry,labelWeight} of labels){
    entry.disabled=!preset;
    if(preset)labelWeight.textContent=fmt(preset.weights[key]/labels.length)+"% điểm uy tín"
   }
  }
  if(!preset)return;
  manualShare.textContent="Phần người dùng chiếm "+(100-preset.automatic_share)+"% điểm uy tín.";
  const detail=details("Bộ trọng số "+preset.label);detail.open=true;
  detail.append(gridTable(["Tiêu chí","Trọng số trên điểm uy tín"],
   Object.entries(profile.criterion_labels).map(([key,name])=>[name,preset.weights[key]+"%"])));
  presetTable.append(detail);
  renderAutomatic(automaticPanel,profile,preset)
 }
 f.prepend(domainCard,ev);
 const submit=node("button","Lưu đánh giá và tính điểm");submit.disabled=["running","queued"].includes(v.state);f.append(submit);
 f.onsubmit=async e=>{e.preventDefault();
  submit.disabled=true;
  try{
   const form={...old,domain:domainSelect.value==="none"?"":domainSelect.value,tables:{},ratings:{},manual_weights:{},label_ratings:{}};
   for(const [key,input] of Object.entries(fields))form[key]=input.value;
   for(const [key,labels] of Object.entries(labelRatings)){
    form.label_ratings[key]={};
    for(const [name,{entry}] of Object.entries(labels))if(entry.value!=="")form.label_ratings[key][name]=entry.valueAsNumber
   }
   for(const [key,get] of Object.entries(configs))form.tables[key]=get();
   await run("score",form)
  }catch(err){showError(err)}finally{submit.disabled=false}
 };panel.append(f,automaticPanel);applyDomain()
}
function savedLabelScore(evidence,key,name){
 return evidence.label_ratings?evidence.label_ratings[key]?.[name]??"":evidence.ratings?.[key]??""
}
async function run(kind,form){await api(path(v.id)+"/runs/"+kind,"POST",{request_id:rid(),form,profile:v.profile});await openVersion(v.id,kind==="score"?"overview":"metadata")}
async function transfer(version,files){for(let i=0;i<version.files.length;i++){const m=version.files[i],target=await api(path(version.id)+"/files/"+i+"/session","POST",{});if(target.complete)continue;
 const f=files.find(x=>x.name===m.name&&x.size===m.size);if(!f)throw Error("Thiếu tệp trong manifest: "+m.name);
 note("Đang tải "+f.name+" ("+(i+1)+"/"+version.files.length+")");const headers={"Content-Type":"application/octet-stream"};if(!target.direct)headers["X-Trust-Client"]="workspace";
 const r=await fetch(target.url,{method:"PUT",headers,body:f,credentials:target.direct?"omit":"same-origin"});if(!r.ok)throw Error("Tải tệp lỗi: "+f.name+" (HTTP "+r.status+")")}
 await api(path(version.id)+"/runs/profile","POST",{request_id:rid()});await openVersion(version.id,"evidence")}
function resumeUpload(){const input=inp("","file");input.multiple=true;input.accept=".csv,.tsv,.parquet,.xlsx,.json,.jsonl,.zip";const version=v;input.onchange=()=>transfer(version,Array.from(input.files)).catch(showError);input.click()}
$("intake").onsubmit=async e=>{e.preventDefault();$("submitUpload").disabled=true;let created;try{const files=Array.from($("files").files);
 created=await api("/api/versions","POST",{title:$("title").value,source_url:$("sourceUrl").value.trim(),sheets:$("sheets").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean),json_field:$("jsonField").value.trim(),comparison_key:$("comparisonKey").value.trim(),files:files.map(f=>({name:f.name,size:f.size}))});await transfer(created,files)}catch(err){if(created)await openVersion(created.id);showError(err)}finally{$("submitUpload").disabled=false}};
$("files").onchange=()=>{$("selected").replaceChildren(...Array.from($("files").files,f=>node("li",f.name+" · "+fmt(f.size/1048576)+" MiB")))};
$("new").onclick=()=>{++selection;clearTimeout(timer);v=profile=result=null;note();$("upload").hidden=false;$("detail").hidden=true;$("intake").reset();$("selected").replaceChildren();list().catch(showError)};
document.querySelectorAll("[data-view]").forEach(b=>b.onclick=()=>{view=b.dataset.view;draw()});list().catch(showError);

