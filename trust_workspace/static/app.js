"use strict";

const $ = id => document.getElementById(id);
const SVG_NS = "http://www.w3.org/2000/svg";
const states = {
  uploading: "Đang tiếp nhận",
  queued: "Đợi worker",
  running: "Đang xử lý",
  ready: "Sẵn sàng",
  failed: "Lần chạy lỗi"
};

let v = null, profile = null, result = null, view = "overview", timer = null, selection = 0;
let allVersions = [];
let editingVersionId = null;

function node(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function svgEl(tag, attrs) {
  const e = document.createElementNS(SVG_NS, tag);
  if (attrs) {
    for (const [k, val] of Object.entries(attrs)) {
      e.setAttribute(k, String(val));
    }
  }
  return e;
}

function note(s = "") {
  $("notice").textContent = s;
}

function showError(e) {
  note(e.message || String(e));
}

function act(label, fn, cls = "light") {
  const b = node("button", label, cls);
  b.type = "button";
  b.onclick = async () => {
    b.disabled = true;
    try {
      await fn();
    } catch (e) {
      showError(e);
    } finally {
      b.disabled = false;
    }
  };
  return b;
}

function label(s, input) {
  const l = node("label", s);
  l.append(input);
  return l;
}

function inp(value = "", type = "text") {
  const e = node("input");
  e.type = type;
  e.value = value;
  return e;
}

function pick(options, value) {
  const e = node("select");
  for (const [k, s] of options) {
    const o = node("option", s);
    o.value = k;
    e.append(o);
  }
  e.value = value;
  return e;
}

function card(title) {
  const e = node("section", undefined, "card");
  if (title) e.append(node("h2", title));
  return e;
}

function details(title) {
  const e = node("details");
  e.append(node("summary", title));
  return e;
}

function gridTable(headers, rows) {
  const wrap = node("div", undefined, "table-wrap");
  const t = node("table");
  const tr = node("tr");
  for (const h of headers) tr.append(node("th", h));
  const head = node("thead");
  head.append(tr);
  t.append(head);
  const body = node("tbody");
  for (const row of rows) {
    const r = node("tr");
    for (const s of row) {
      const td = node("td");
      if (s instanceof Node) td.append(s);
      else td.textContent = s;
      r.append(td);
    }
    body.append(r);
  }
  t.append(body);
  wrap.append(t);
  return wrap;
}

const fmt = x => x == null ? "Chưa đo" : Number(x).toLocaleString("vi-VN", { maximumFractionDigits: 2 });
const when = x => new Date(x * 1000).toLocaleString("vi-VN");
const scoreTier = score => score == null ? "score-na" : score >= 80 ? "score-high" : score >= 50 ? "score-mid" : "score-low";
const scoreLabel = score => score == null ? "Chưa đủ dữ liệu" : fmt(score) + " / 100";

function scoreBar(score) {
  const bar = node("progress", undefined, "score-bar " + scoreTier(score));
  bar.max = 100;
  bar.value = score == null ? 0 : Math.max(0, Math.min(100, Number(score)));
  return bar;
}

function scoreGauge(score, coverage) {
  const wrap = node("div", undefined, "gauge-card");
  const ring = node("div", undefined, "gauge-wrap");
  const r = 58;
  const circ = 2 * Math.PI * r;
  const pct = score == null ? 0 : Math.max(0, Math.min(100, Number(score)));
  const offset = circ * (1 - pct / 100);

  const svg = svgEl("svg", { class: "gauge-svg", width: 148, height: 148, viewBox: "0 0 148 148" });
  svg.append(
    svgEl("circle", { class: "gauge-track", cx: 74, cy: 74, r }),
    svgEl("circle", {
      class: "gauge-fill " + scoreTier(score),
      cx: 74,
      cy: 74,
      r,
      "stroke-dasharray": circ.toFixed(2),
      "stroke-dashoffset": offset.toFixed(2)
    })
  );

  const center = node("div", undefined, "gauge-center");
  center.append(
    node("strong", score == null ? "—" : fmt(score), "gauge-value"),
    node("span", score == null ? "Chưa đủ dữ liệu" : "/ 100 điểm", "gauge-unit")
  );

  ring.append(svg, center);
  wrap.append(
    ring,
    node("div", "Điểm uy tín tổng hợp", "gauge-label"),
    node("div", "Độ bao phủ: " + fmt(coverage) + "%", "gauge-sub")
  );
  return wrap;
}

function dimBars(dimensions) {
  const grid = node("div", undefined, "dim-bars");
  for (const d of Object.values(dimensions)) {
    if (d.rules && !d.rules.length) continue;
    const item = node("div", undefined, "dim-bar-item");
    const head = node("div", undefined, "dim-bar-head");
    head.append(
      node("span", d.label, "dim-bar-name"),
      node("span", d.score == null ? "Chưa đo" : fmt(d.score) + " đ", "dim-bar-val")
    );
    item.append(head, scoreBar(d.score));
    grid.append(item);
  }
  return grid;
}

async function api(url, method = "GET", body) {
  const opts = { method, headers: { "X-Trust-Client": "workspace" } };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const r = await fetch(url, opts);
  if (!r.ok) {
    let msg;
    try { msg = (await r.json()).error; } catch {}
    throw Error(msg || "Lỗi HTTP " + r.status);
  }
  return r.json();
}

const path = id => "/api/versions/" + id;
const rid = () => crypto.randomUUID().replaceAll("-", "");

function renderVersionList() {
  const nav = $("versions");
  const q = ($("versionSearch")?.value || "").trim().toLowerCase();
  const filtered = q ? allVersions.filter(x => x.title.toLowerCase().includes(q) || x.id.toLowerCase().includes(q)) : allVersions;
  const badge = $("versionCount");
  if (badge) {
    badge.textContent = String(allVersions.length);
    badge.hidden = allVersions.length === 0;
  }
  nav.replaceChildren();
  if (!filtered.length) {
    nav.append(node("p", allVersions.length ? "Không tìm thấy phiên bản phù hợp." : "Chưa có phiên bản nào.", "empty-versions"));
    return;
  }
  for (const x of filtered) {
    const b = act("", () => openVersion(x.id), x.id === v?.id ? "active" : "");
    const row = node("div", undefined, "ver-row");
    row.append(
      node("span", x.title, "ver-title"),
      node("span", undefined, "ver-dot state-" + (x.state || "uploading"))
    );
    b.append(row, node("small", when(x.created)));
    nav.append(b);
  }
}

async function list() {
  const data = await api("/api/versions");
  allVersions = data.versions || [];
  renderVersionList();
}

async function openVersion(id, tab) {
  clearTimeout(timer);
  const epoch = ++selection;
  const next = await api(path(id));
  if (epoch !== selection) return;
  const justProfiled = v?.id === id && ["queued", "running"].includes(v.state) && next.state === "ready" && next.job?.kind === "profile";
  const [p, r] = await Promise.all([
    next.profile ? api(path(id) + "/results/profile") : null,
    next.latest ? api(path(id) + "/results/latest") : null
  ]);
  if (epoch !== selection) return;

  v = next;
  profile = p;
  result = r;
  view = justProfiled ? "evidence" : tab || (p && (r?.dataset.score == null || r.model !== p.scoring_model) ? "evidence" : "overview");

  $("upload").hidden = true;
  $("detail").hidden = false;
  $("name").textContent = v.title;
  $("versionId").textContent = "Phiên bản " + v.id.slice(0, 12);

  const pill = $("state");
  pill.textContent = states[v.state] || v.state;
  pill.className = "pill state-" + (v.state || "uploading");

  note(v.error || "");
  $("actions").replaceChildren();
  if (v.state === "uploading") {
    $("actions").append(
      act("Tiếp tục nộp tệp", () => resumeUpload()),
      act("Đã tải đủ · bắt đầu phân tích", () => run("profile"), "")
    );
  }
  if (["failed", "ready"].includes(v.state)) {
    $("actions").append(act("Chạy lại profiling", () => run("profile")));
  }
  if (["failed", "ready", "uploading"].includes(v.state)) {
    $("actions").append(act("Sửa dữ liệu đầu vào", () => openEditInput(v)));
    $("actions").append(act("Xóa phiên bản", () => removeVersion(v), "btn-danger"));
  }

  draw();
  await list();
  if (epoch === selection && ["queued", "running"].includes(next.state)) {
    timer = setTimeout(() => openVersion(id, view).catch(showError), 1800);
  }
}

function draw() {
  const panel = $("panel");
  panel.replaceChildren();
  document.querySelectorAll("[data-view]").forEach(b => b.classList.toggle("current", b.dataset.view === view));

  if (view === "history") {
    const c = card();
    const head = node("div", undefined, "card-head");
    head.append(node("h2", "Các lần chạy đã hoàn thành"));
    if (v.history?.length > 1) {
      head.append(act("Dọn lịch sử cũ (giữ bản mới nhất)", () => cleanupHistory(), "btn-danger"));
    }
    c.append(head);
    if (!v.history?.length) {
      c.append(node("p", "Chưa có lần chạy nào hoàn thành."));
    } else {
      c.append(gridTable(
        ["Thời gian", "Bước", "Điểm", "Độ bao phủ", "Thao tác"],
        [...v.history].reverse().map(h => {
          const btns = node("div", undefined, "row-actions");
          btns.append(
            act("Xem", async () => {
              const d = await api(path(v.id) + "/results/" + h.id);
              panel.replaceChildren(node("h2", "Kết quả · " + when(h.at)));
              if (h.kind === "score") renderScores(panel, d);
              else renderProfile(panel, d);
            }),
            act("Xóa", async () => {
              if (!confirm("Xóa kết quả lịch sử này để giải phóng bộ nhớ?")) return;
              v = await api(path(v.id) + "/history/" + h.id, "DELETE");
              if (!v.profile) profile = null;
              if (!v.latest) result = null;
              draw();
            }, "btn-danger")
          );
          return [
            when(h.at),
            h.kind === "score" ? "Chấm điểm" : "Profiling",
            fmt(h.score),
            h.coverage == null ? "—" : fmt(h.coverage) + "%",
            btns
          ];
        })
      ));
    }
    panel.append(c);
    return;
  }

  if (!profile) {
    if (v.state === "failed") {
      const errCard = node("section", undefined, "card error-card");
      errCard.append(
        node("h2", "Không thể nạp hoặc phân tích dữ liệu đầu vào"),
        node("p", v.error || "Worker gặp lỗi không xác định khi đọc dữ liệu.", "error-reason"),
        node("p", "Bạn có thể sửa lại tùy chọn đọc hoặc chọn tệp dữ liệu đã chỉnh sửa bên dưới."),
        act("Sửa dữ liệu đầu vào", () => openEditInput(v), "")
      );
      panel.append(errCard);
      return;
    }
    const msg = v.state === "uploading"
      ? "Chờ hoàn tất upload tệp dữ liệu."
      : "Metadata sẽ xuất hiện sau khi worker hoàn tất profiling.";
    panel.append(node("p", msg, "info-banner"));
    return;
  }

  if (view === "metadata") {
    renderProfile(panel, profile);
    return;
  }

  if (view === "evidence") {
    formView(panel);
    return;
  }

  if (v.job?.kind === "score" && ["queued", "running"].includes(v.state)) {
    panel.append(node("p", "Đang tính điểm từ trọng số và đánh giá đã lưu…", "info-banner"));
    return;
  }

  if (result) {
    if (result.profile !== v.profile || result.model !== profile.scoring_model) {
      panel.append(node("p", "Kết quả này được chấm bằng profile hoặc mô hình trước đó. Mở Đánh giá để chấm lại.", "warn"));
    }
    renderScores(panel, result);
  } else {
    const empty = card("Chưa có kết quả chấm điểm");
    empty.append(
      node("p", "Profiling đã hoàn tất. Hãy chọn lĩnh vực và nhập bằng chứng đánh giá để tính điểm uy tín."),
      act("Nhập trọng số và đánh giá", () => { view = "evidence"; draw(); }, "")
    );
    panel.append(empty);
  }
}

function renderProfile(panel, p) {
  const s = p.source_verification;
  if (s) {
    const c = card("Xác minh nguồn");
    const stateLabels = {
      no_source: "Không cung cấp link",
      reference_only: "Đã ghi nhận link, chưa đối chiếu",
      metadata_only: "Chỉ lấy được metadata nguồn",
      unavailable: "Không truy xuất được nguồn",
      compared: "Đã đối chiếu tệp"
    };
    c.append(node("p", stateLabels[s.state] || s.state), node("small", s.url || "Tiếp tục chấm bằng dữ liệu upload."));
    if (s.metadata && Object.keys(s.metadata).length) {
      c.append(gridTable(["Trường nguồn", "Giá trị"], Object.entries(s.metadata)));
    }
    const status = {
      matched: "Khớp SHA-256",
      different: "Khác SHA-256",
      missing_reference: "Thiếu tệp tham chiếu",
      equivalent: "Khớp dữ liệu theo khóa",
      unavailable: "Không thể so theo khóa"
    };
    if (s.files?.length) {
      c.append(gridTable(
        ["Bảng", "Nội dung tệp", "Đối chiếu theo khóa"],
        s.files.map(x => [x.name, status[x.status] || x.status, status[x.table_comparison] || x.table_comparison || "—"])
      ));
    }
    if (s.reference_only_files?.length) {
      c.append(node("p", "Chỉ có ở nguồn: " + s.reference_only_files.join(", ")));
    }
    panel.append(c);
  }

  const tablesCard = card("Bảng dữ liệu");
  tablesCard.append(node("p", p.tables.length + " bảng · Engine " + p.engine + " · " + when(p.observed_at)));
  for (const t of p.tables) {
    const d = details(t.name + " · " + fmt(t.rows) + " dòng");
    d.append(
      node("p", fmt(t.duplicate_rows) + " dòng trùng toàn bộ · SHA-256"),
      node("code", t.sha256),
      gridTable(
        ["Cột", "Kiểu gợi ý", "Thiếu", "Phân biệt"],
        t.columns.map(c => [c.name, c.suggested_type, fmt(c.missing), fmt(c.unique)])
      )
    );
    if (t.refs.length) {
      d.append(gridTable(
        ["Khóa ngoại", "Bảng cha", "Khớp / áp dụng"],
        t.refs.map(x => [x.column, x.parent, fmt(x.passed) + " / " + fmt(x.total)])
      ));
    }
    tablesCard.append(d);
  }
  panel.append(tablesCard);
}

function dimensions(parent, d, weights) {
  for (const [key, x] of Object.entries(d.dimensions)) {
    if (!x.rules.length) continue;
    const e = details(x.label + " · " + scoreLabel(x.score));
    const headers = ["Nhãn metadata", "Phạm vi", "Điểm", "Bằng chứng"];
    const active = x.rules.reduce((sum, r) => sum + (r.na ? 0 : r.weight), 0);
    if (weights) headers.splice(2, 0, "Trọng số trên điểm uy tín");
    const rows = x.rules.map(r => {
      const row = [
        r.label,
        r.scope,
        r.na ? "Không áp dụng" : scoreLabel(r.score),
        [r.verification, r.detail].filter(Boolean).join(" · ") || "—"
      ];
      if (weights) row.splice(2, 0, r.na ? "—" : fmt(weights[key] * r.weight / active) + "%");
      return row;
    });
    e.append(gridTable(headers, rows));
    parent.append(e);
  }
}

function metricsRow(parent, values, darkFirst = false) {
  const row = node("div", undefined, "metrics");
  values.forEach(([lbl, value, scoreVal], idx) => {
    const metric = node("div", undefined, "metric" + (darkFirst && idx === 0 ? " metric-dark" : ""));
    metric.append(node("small", lbl), node("strong", value));
    if (scoreVal !== undefined) metric.append(scoreBar(scoreVal));
    row.append(metric);
  });
  parent.append(row);
}

function renderAutomatic(panel, p, preset) {
  if (!p.automatic) return;
  const section = card("Điểm tự động từ metadata");
  const score = preset.preview;
  metricsRow(section, [
    ["Điểm tự động · chiếm " + preset.automatic_share + "%", scoreLabel(score.score), score.score],
    ["Độ bao phủ tự động", fmt(score.coverage) + "%", score.coverage]
  ], true);
  section.append(node("p", "Chất lượng, Tài liệu, Nguồn gốc và Lineage được chấm từ metadata sau khi profiling."));
  dimensions(section, p.automatic, preset.weights);
  panel.append(section);
}

function renderScores(panel, r) {
  const dash = node("div", undefined, "score-dashboard");
  dash.append(scoreGauge(r.dataset.score, r.dataset.coverage));

  const rightCol = node("div");
  if (r.weighting?.domain) {
    const domainText = r.weighting.domain === "other" && r.weighting.domain_description
      ? r.weighting.label + " · " + r.weighting.domain_description : r.weighting.label;
    rightCol.append(node("div", "Lĩnh vực: " + domainText, "domain-pill"));
  }

  if (r.automatic) {
    const autoShare = r.weighting?.automatic_share ?? 50;
    const manualShare = r.weighting?.manual_share ?? 50;
    metricsRow(rightCol, [
      ["Điểm tự động · " + autoShare + "%", scoreLabel(r.automatic.score), r.automatic.score],
      ["Điểm người dùng · " + manualShare + "%", scoreLabel(r.manual.score), r.manual.score],
      ["Bao phủ tự động", fmt(r.automatic.coverage) + "%", r.automatic.coverage],
      ["Bao phủ người dùng", fmt(r.manual.coverage) + "%", r.manual.coverage]
    ]);
    if (r.dataset.score == null) {
      rightCol.append(node("p", "Điểm uy tín sẽ xuất hiện khi có đủ kết quả tự động áp dụng và điểm cho mọi tiêu chí có trọng số lớn hơn 0.", "info-banner"));
    }
  } else {
    const histMetrics = [["Độ bao phủ", fmt(r.dataset.coverage) + "%", r.dataset.coverage]];
    if (r.dataset.verified_coverage != null) {
      histMetrics.push(["Kiểm tra tự động", fmt(r.dataset.verified_score) + " / 100", r.dataset.verified_score]);
      histMetrics.push(["Bao phủ tự động", fmt(r.dataset.verified_coverage) + "%", r.dataset.verified_coverage]);
    }
    metricsRow(rightCol, histMetrics);
    rightCol.append(node("p", "Kết quả lịch sử · mô hình " + r.model));
  }

  dash.append(rightCol);
  panel.append(dash);

  if (r.blockers.length) {
    panel.append(node("p", r.blockers.join(" "), "warn"));
  }

  if (r.comparison) {
    const x = r.comparison;
    const cmpText = x.comparable
      ? "So với lần trước: điểm " + fmt(x.delta) + " · thay đổi độ bao phủ " + fmt(x.coverage_delta) + " điểm %."
      : "Chính sách hoặc phạm vi đã đổi; hai lần đánh giá có cấu hình khác nhau.";
    panel.append(node("p", cmpText, x.alert ? "warn" : "info-banner"));
  }

  if (r.dataset?.dimensions) {
    const overviewCard = card("Tổng quan theo tiêu chí");
    overviewCard.append(dimBars(r.dataset.dimensions));
    panel.append(overviewCard);
  }

  const sc = card(r.automatic ? "Kiểm tra tự động theo bảng" : "Điểm theo bảng");
  for (const [name, d] of Object.entries(r.tables)) {
    const e = details(name + " · " + scoreLabel(d.score) + " · bao phủ " + fmt(d.coverage) + "%");
    dimensions(e, d);
    sc.append(e);
  }
  panel.append(sc);

  if (r.automatic) {
    const preset = r.weighting?.criteria;
    const auto = card("Chi tiết kiểm tra tự động");
    dimensions(auto, r.automatic, preset);
    panel.append(auto);

    const manual = card("Điểm người dùng theo tiêu chí");
    if (preset) {
      dimensions(manual, r.manual, preset);
    } else {
      manual.append(gridTable(
        ["Tiêu chí", "Trọng số trong phần người dùng", "Điểm người dùng"],
        Object.values(r.manual.dimensions).map(d => [d.label, fmt(d.weight) + "%", d.weight === 0 ? "Không áp dụng" : scoreLabel(d.score)])
      ));
    }
    panel.append(manual);
  } else {
    const c = card("Giải thích 9 tiêu chí");
    dimensions(c, r.dataset);
    panel.append(c);
  }

  panel.append(act("Tải kết quả JSON", () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(r, null, 2)], { type: "application/json" }));
    const a = node("a");
    a.href = url;
    a.download = "trust-" + r.run + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }));
}

const ratingGuides = {
  freshness: "Đánh giá kỳ cập nhật hoặc mức phù hợp của snapshot với mục đích sử dụng.",
  security: "Đánh giá các biện pháp bảo vệ dữ liệu, gồm lưu trữ và xử lý dữ liệu nhạy cảm nếu có.",
  access: "Đối chiếu quyền sử dụng và chia sẻ với chính sách hoặc giấy phép áp dụng.",
  ownership: "Đánh giá trách nhiệm và khả năng liên hệ với chủ sở hữu dữ liệu.",
  incidents: "Đánh giá dựa trên nhật ký sự cố và tình trạng khắc phục."
};

function ratingContext(p) {
  const source = p.source_verification, meta = source?.metadata || {}, controls = p.storage_controls || {};
  const dates = p.tables.flatMap(t => t.columns.filter(c => c.observed_min != null)
    .map(c => t.name + " / " + c.name + " (" + c.observed_min + " → " + c.observed_max + ")"));
  const incidentTables = p.tables.map(t => t.name).filter(name => /(^|[ _.\-])(incidents?|su_co|sự cố)(?=$|[ _.\-])/i.test(name));
  const owner = [meta.ownerName, meta.ownerRef].filter(Boolean).join(" · ");
  const observed = value => value == null ? "Chưa quan sát được" : value ? "Có" : "Không";
  return {
    freshness: {
      last_updated: meta.lastUpdated ? "Nguồn cập nhật " + meta.lastUpdated : "Chưa ghi nhận ngày cập nhật nguồn.",
      date_range: dates.join(" · ") || "Chưa ghi nhận khoảng ngày trong dữ liệu."
    },
    security: {
      uniform_access: "GCS bật uniform access · " + observed(controls.uniform_access)
    },
    access: {
      bucket_iam: "IAM trực tiếp không cấp quyền công khai · " + observed(controls.no_public_binding),
      license: "Giấy phép · " + (meta.licenseName || "Chưa ghi nhận")
    },
    ownership: {
      publisher: owner ? "Đơn vị phát hành từ nguồn · " + owner : "Chưa ghi nhận đơn vị phát hành từ nguồn."
    },
    incidents: {
      incident_tables: incidentTables.length
        ? "Bảng có tên liên quan đến sự cố · " + incidentTables.join(", ")
        : "Metadata chưa ghi nhận bảng có tên liên quan đến sự cố."
    }
  };
}

function formView(panel) {
  const old = result?.evidence || {}, f = node("form"), fields = {}, configs = {}, labelRatings = {};
  const domains = profile.domains || {};
  const domainOrder = ["healthcare", "finance", "public_data", "research", "commerce", "iot"];
  const domainOptions = domainOrder.filter(key => domains[key]).map(key => [key, domains[key].label]);
  if (domains.other) domainOptions.push(["other", domains.other.label]);

  const domainCard = card("Lĩnh vực đánh giá"), presetTable = node("div");
  const domainSelect = pick([["", "Chọn một lĩnh vực"], ...domainOptions], result && domains[old.domain] ? old.domain : "");
  domainSelect.id = "domainChoice";
  domainSelect.name = "domain";
  domainSelect.required = true;
  domainSelect.options[0].disabled = true;
  domainSelect.options[0].hidden = true;
  domainSelect.addEventListener("change", applyDomain);
  domainCard.append(label("Lĩnh vực", domainSelect), presetTable);
  const domainDescription = inp(old.domain_description || "");
  domainDescription.maxLength = 1000;
  domainDescription.placeholder = "Ví dụ: logistics, giáo dục, năng lượng…";
  const domainDescriptionRow = label("Mô tả lĩnh vực (bắt buộc khi chọn Khác)", domainDescription);
  domainDescriptionRow.hidden = true;
  domainCard.append(domainDescriptionRow);

  const basics = card("Thông tin chung");
  const basicsGrid = node("div", undefined, "form-grid");
  for (const [k, s] of Object.entries({ purpose: "Mục đích sử dụng", owner: "Chủ sở hữu", contact: "Kênh liên hệ" })) {
    fields[k] = inp(old[k] ?? "");
    basicsGrid.append(label(s, fields[k]));
  }
  basics.append(basicsGrid);
  f.append(basics);

  const policies = details("Contract Quality theo từng bảng");
  policies.append(node("p", "Chọn cột bắt buộc để tính completeness, khóa để tính uniqueness và bật các phép đo validity/FK có thể áp dụng. Bật phép đo nhưng không có rule khả dụng sẽ để trạng thái chưa đánh giá."));
  for (const t of profile.tables) {
    const cfg = old.tables?.[t.name] || {}, cols = t.columns.map(c => c.name);
    const key = pick([
      ["", "Chưa xác nhận"],
      ...(t.key_columns.length ? [["@olist", t.key_columns.join(" + ") + " (gợi ý Olist)"]] : []),
      ...cols.map(col => [col, col])
    ], cfg.key ?? "");
    const required = node("select");
    required.multiple = true;
    required.size = Math.min(Math.max(cols.length, 2), 6);
    for (const col of cols) {
      const option = node("option", col);
      option.value = col;
      option.selected = (cfg.required || []).includes(col);
      required.append(option);
    }
    const validity = node("input");
    validity.type = "checkbox";
    validity.checked = cfg.check_validity ?? Boolean(t.validity.length);
    const refs = node("input");
    refs.type = "checkbox";
    refs.checked = cfg.check_refs ?? Boolean(t.refs.length);
    const box = details(t.name);
    box.open = true;
    box.append(label("Khóa chính đã xác nhận", key),
               label("Cột bắt buộc cho completeness · chọn nhiều cột", required),
               label("Tính validity từ rule hiện có", validity),
               label("Tính toàn vẹn tham chiếu từ quan hệ hiện có", refs));
    configs[t.name] = () => ({
      key: key.value,
      required: [...required.selectedOptions].map(option => option.value),
      check_validity: validity.checked,
      check_refs: refs.checked
    });
    policies.append(box);
  }
  f.append(policies);

  const freshnessCard = card("Cách đánh giá Freshness");
  const freshnessMode = pick([
    ["unknown", "Chưa chọn cách đo · dùng rating hiện tại"],
    ["static", "Snapshot tĩnh · chấm mức phù hợp khoảng ngày"],
    ["periodic", "Dữ liệu định kỳ · tính tỷ lệ đến đúng hạn"],
    ["age", "Dữ liệu có ngày · tính điểm theo tuổi dữ liệu"]
  ], old.freshness || "unknown");
  fields.freshness = freshnessMode;
  const due = inp(String(old.fresh_due ?? 0), "number");
  due.min = "0"; due.step = "1"; fields.fresh_due = due;
  const ontime = inp(String(old.fresh_ontime ?? 0), "number");
  ontime.min = "0"; ontime.step = "1"; fields.fresh_ontime = ontime;
  const windowDays = inp(String(old.fresh_window_days ?? 90), "number");
  windowDays.min = "1"; windowDays.step = "1"; fields.fresh_window_days = windowDays;
  const usefulDays = inp(String(old.fresh_valid_days ?? 365), "number");
  usefulDays.min = "0.000001"; usefulDays.step = "any"; fields.fresh_valid_days = usefulDays;
  const decay = inp(String(old.fresh_decay ?? 1), "number");
  decay.min = "0.000001"; decay.step = "any"; fields.fresh_decay = decay;
  const freshnessDates = node("select");
  freshnessDates.multiple = true;
  freshnessDates.size = 4;
  const selectedFreshnessDates = new Set((old.fresh_date_columns || []).map(item => JSON.stringify(item)));
  for (const table of profile.tables) for (const column of table.columns) {
    if (column.suggested_type !== "date/time" || column.observed_max == null) continue;
    const ref = { table: table.name, column: column.name };
    const option = node("option", table.name + " / " + column.name);
    option.value = JSON.stringify(ref);
    option.selected = selectedFreshnessDates.has(option.value);
    freshnessDates.append(option);
  }
  fields.fresh_date_columns = freshnessDates;
  freshnessCard.append(
    node("p", "Chọn một cách đo cho phiên bản này. Dữ liệu định kỳ dùng số kỳ dự kiến/đúng hạn. Dữ liệu theo tuổi dùng observed_max từ profile, thời hạn hữu ích và hệ số suy giảm. Snapshot tĩnh giữ rating về phạm vi ngày."),
    label("Cách đo", freshnessMode),
    label("Cửa sổ đo kỳ cập nhật (ngày)", windowDays),
    label("Số kỳ dự kiến trong cửa sổ", due),
    label("Số kỳ đến đúng hạn", ontime),
    label("Cột ngày/giờ đại diện cho thời điểm dữ liệu (chọn nhiều cột)", freshnessDates),
    label("Thời hạn hữu ích V (ngày)", usefulDays),
    label("Hệ số suy giảm s", decay)
  );
  const updateFreshnessMode = () => {
    const mode = freshnessMode.value;
    due.disabled = mode !== "periodic";
    ontime.disabled = mode !== "periodic";
    windowDays.disabled = mode !== "periodic";
    usefulDays.disabled = mode !== "age";
    decay.disabled = mode !== "age";
    freshnessDates.disabled = mode !== "age";
    for (const [name, rating] of Object.entries(labelRatings.freshness || {})) {
      rating.entry.disabled = mode === "periodic" || mode === "age" || (mode === "static" && name === "last_updated");
    }
  };
  freshnessMode.addEventListener("change", () => {
    updateFreshnessMode();
    applyDomain();
  });
  f.append(freshnessCard);

  const licenseReview = old.license_review || { state: "unknown", ref: "" };
  const licenseReviewState = pick([
    ["unknown", "Chưa có kết luận · dùng rating hiện tại nếu đã nhập"],
    ["pass", "Người rà soát xác nhận phù hợp với mục đích"],
    ["fail", "Người rà soát xác nhận chưa phù hợp"],
    ["not_applicable", "Có căn cứ xác nhận không áp dụng"]
  ], licenseReview.state || "unknown");
  const licenseReviewRef = inp(licenseReview.ref || "");
  licenseReviewRef.maxLength = 1000;
  licenseReviewRef.placeholder = "URL điều khoản, bản ghi rà soát hoặc tham chiếu tương đương";
  const licenseReviewCard = card("Bằng chứng rà soát giấy phép");
  licenseReviewCard.append(
    node("p", "Tên giấy phép từ metadata chỉ là ngữ cảnh. Người đánh giá ghi kết luận theo mục đích sử dụng và tham chiếu bằng chứng. Hệ thống không tự diễn giải điều khoản giấy phép."),
    label("Kết luận rà soát", licenseReviewState),
    label("Tham chiếu bằng chứng hoặc lý do không áp dụng", licenseReviewRef)
  );
  const updateLicenseReview = () => {
    const reviewed = licenseReviewState.value !== "unknown";
    licenseReviewRef.disabled = !reviewed;
    licenseReviewRef.required = reviewed;
  };
  licenseReviewState.addEventListener("change", () => {
    updateLicenseReview();
    applyDomain();
  });
  updateLicenseReview();
  f.append(licenseReviewCard);

  const ownerReview = old.owner_review || { state: "unknown", ref: "" };
  const ownerReviewState = pick([
    ["unknown", "Chưa xác nhận"],
    ["pass", "Chủ sở hữu được xác nhận"],
    ["fail", "Chủ sở hữu không được xác nhận"]
  ], ownerReview.state || "unknown");
  const ownerReviewRef = inp(ownerReview.ref || "");
  ownerReviewRef.maxLength = 1000;
  ownerReviewRef.placeholder = "Tham chiếu hồ sơ, danh mục nội bộ hoặc nguồn xác nhận";
  const ownerReviewedAt = inp(old.owner_reviewed_at || "", "date");
  const ownerReviewCard = card("Xác nhận chủ sở hữu và thời hạn");
  ownerReviewCard.append(
    node("p", "Ghi kết luận có bằng chứng. Xác nhận đạt chỉ còn hiệu lực trong 365 ngày tính từ ngày rà soát; hết hạn sẽ nhận 0 điểm cho check hiệu lực."),
    label("Kết luận", ownerReviewState),
    label("Ngày rà soát", ownerReviewedAt),
    label("Tham chiếu bằng chứng", ownerReviewRef)
  );
  const updateOwnerReview = () => {
    const reviewed = ownerReviewState.value !== "unknown";
    ownerReviewRef.disabled = !reviewed;
    ownerReviewRef.required = reviewed;
    ownerReviewedAt.disabled = !reviewed;
    ownerReviewedAt.required = reviewed;
  };
  ownerReviewState.addEventListener("change", () => {
    updateOwnerReview();
    applyDomain();
  });
  updateOwnerReview();
  f.append(ownerReviewCard);

  const documentationLabels = {
    purpose: "Mục đích và phạm vi sử dụng",
    column_meaning: "Ý nghĩa các cột",
    units: "Đơn vị đo hoặc định dạng",
    keys: "Khóa và quan hệ giữa bảng",
    constraints: "Quy tắc, giới hạn và giả định"
  };
  const documentationReview = old.documentation_review || {};
  const documentationInputs = {};
  const documentationCard = card("Checklist Documentation");
  documentationCard.append(node("p", "Đánh dấu đạt/không đạt sau khi đối chiếu tài liệu với schema của dataset. Chọn không áp dụng khi mục thực sự không liên quan; mỗi kết luận cần tham chiếu hoặc lý do."));
  for (const [key, title] of Object.entries(documentationLabels)) {
    const saved = documentationReview[key] || { state: "unknown", ref: "" };
    const state = pick([
      ["unknown", "Chưa đối chiếu"],
      ["pass", "Có và đã đối chiếu"],
      ["fail", "Thiếu hoặc không khớp"],
      ["not_applicable", "Không áp dụng"]
    ], saved.state || "unknown");
    const ref = inp(saved.ref || "");
    ref.maxLength = 1000;
    ref.placeholder = "Tên tài liệu/mục, URL hoặc lý do không áp dụng";
    const row = card(title);
    row.append(label("Trạng thái", state), label("Tham chiếu hoặc lý do", ref));
    const update = () => {
      const needsRef = state.value !== "unknown";
      ref.disabled = !needsRef;
      ref.required = needsRef;
    };
    state.addEventListener("change", () => { update(); applyDomain(); });
    update();
    documentationCard.append(row);
    documentationInputs[key] = { state, ref };
  }
  f.append(documentationCard);

  const incidentCoverage = old.incident_log || { state: "unknown", ref: "" };
  const incidentCoverageState = pick([
    ["unknown", "Chưa xác nhận độ bao phủ"],
    ["pass", "Xác nhận sổ bao phủ đầy đủ cửa sổ"],
    ["fail", "Sổ không bao phủ đầy đủ cửa sổ"]
  ], incidentCoverage.state || "unknown");
  const incidentCoverageRef = inp(incidentCoverage.ref || "");
  incidentCoverageRef.maxLength = 1000;
  incidentCoverageRef.placeholder = "Nguồn sổ, báo cáo kiểm toán hoặc căn cứ xác nhận độ bao phủ";
  const incidentWindow = inp(String(old.incident_window_days ?? 90), "number");
  incidentWindow.min = "1"; incidentWindow.max = "36500"; incidentWindow.step = "1";
  fields.incident_window_days = incidentWindow;
  const incidentAsOf = inp(old.incident_as_of || new Date().toISOString().slice(0, 10), "date");
  fields.incident_as_of = incidentAsOf;
  const incidentRows = Array.isArray(old.incident_records) ? old.incident_records.map(item => ({ ...item })) : [];
  const incidentRowControls = [];
  const incidentRowsBox = node("div");
  const incidentCard = card("Sổ Incident history");
  const addIncident = node("button", "Thêm sự cố", "btn-secondary");
  addIncident.type = "button";
  const renderIncidentRows = () => {
    incidentRowsBox.replaceChildren();
    incidentRowControls.length = 0;
    incidentRows.forEach((item, index) => {
      const id = inp(item.id || "");
      const severity = pick([["minor", "Nhẹ"], ["medium", "Vừa"], ["severe", "Nghiêm trọng"]], item.severity || "minor");
      const status = pick([["open", "Đang mở"], ["closed", "Đã đóng"]], item.status || "open");
      const occurred = inp(item.occurred_at || "", "date");
      const known = inp(item.known_at || "", "date");
      const scope = inp(item.scope || "");
      const remove = node("button", "Xóa", "btn-secondary");
      remove.type = "button";
      remove.addEventListener("click", () => { incidentRows.splice(index, 1); renderIncidentRows(); });
      const row = card("Sự cố " + (index + 1));
      row.append(label("ID duy nhất", id), label("Mức độ", severity), label("Trạng thái", status),
                 label("Ngày xảy ra", occurred), label("Ngày được biết", known), label("Phạm vi/bảng liên quan", scope), remove);
      incidentRowsBox.append(row);
      incidentRowControls.push({ id, severity, status, occurred_at: occurred, known_at: known, scope });
    });
  };
  addIncident.addEventListener("click", () => {
    incidentRows.push({ id: "", severity: "minor", status: "open", occurred_at: "", known_at: "", scope: "" });
    renderIncidentRows();
  });
  const updateIncidentCoverage = () => {
    const reviewed = incidentCoverageState.value !== "unknown";
    incidentCoverageRef.disabled = !reviewed;
    incidentCoverageRef.required = reviewed;
  };
  incidentCoverageState.addEventListener("change", () => { updateIncidentCoverage(); applyDomain(); });
  updateIncidentCoverage();
  renderIncidentRows();
  incidentCard.append(
    node("p", "Điểm chỉ được suy ra từ sổ khi người đánh giá xác nhận sổ bao phủ đầy đủ cửa sổ. Sự cố được khử trùng theo ID; bản ghi chỉ tính nếu ngày xảy ra nằm trong cửa sổ và ngày được biết không muộn hơn ngày chốt."),
    label("Độ bao phủ sổ", incidentCoverageState),
    label("Căn cứ xác nhận", incidentCoverageRef),
    label("Cửa sổ đánh giá (ngày)", incidentWindow),
    label("Ngày chốt đánh giá", incidentAsOf),
    incidentRowsBox, addIncident
  );
  f.append(incidentCard);

  const ev = card("Bằng chứng và điểm người dùng"), context = ratingContext(profile);
  const manualShare = node("p"), automaticPanel = node("div");
  ev.append(node("p", "Nhập rating cho các tiêu chí quản trị còn lại. Freshness dùng mode và công thức đã chọn ở phần trên."), manualShare);

  const criteriaGrid = node("div", undefined, "criteria-grid");
  for (const [key, dimension] of Object.entries(profile.manual_criteria)) {
    const box = details(dimension.label);
    box.open = true;
    const metadata = node("div");
    labelRatings[key] = {};
    for (const [name, title] of Object.entries(profile.metadata_labels?.[key] || {})) {
      const value = savedLabelScore(old, key, name);
      const entry = inp(value, "number");
      entry.min = "0";
      entry.max = "100";
      entry.step = "any";
      const labelWeight = node("span", "", "weight-tag");
      const evidence = node("p", context[key][name], "evidence-note");
      if (name === "owner_contact") {
        const updateOwner = () => {
          evidence.textContent = [fields.owner.value, fields.contact.value].filter(Boolean).join(" · ") || "Chưa khai báo chủ sở hữu hoặc kênh liên hệ.";
        };
        fields.owner.addEventListener("input", updateOwner);
        fields.contact.addEventListener("input", updateOwner);
        updateOwner();
      }
      metadata.append(label(title + " (0–100)", entry), labelWeight, evidence);
      labelRatings[key][name] = { entry, labelWeight };
    }
    box.append(metadata, node("p", ratingGuides[key]));
    criteriaGrid.append(box);
  }
  ev.append(criteriaGrid);

  function applyDomain() {
    const selectedDomain = domainSelect.value;
    const preset = domains[selectedDomain];
    domainDescriptionRow.hidden = selectedDomain !== "other";
    domainDescription.required = selectedDomain === "other";
    ev.hidden = !preset;
    presetTable.replaceChildren();
    automaticPanel.replaceChildren();
    for (const [key, entries] of Object.entries(labelRatings)) {
      const labels = Object.values(entries);
      for (const [name, { entry, labelWeight }] of Object.entries(entries)) {
        entry.disabled = !preset || (key === "freshness" &&
          (freshnessMode.value === "periodic" || freshnessMode.value === "age" ||
           (freshnessMode.value === "static" && name === "last_updated"))) ||
          (key === "access" && name === "license" && licenseReviewState.value !== "unknown");
        if (preset && key === "freshness" && freshnessMode.value === "static") {
          labelWeight.textContent = name === "date_range" ? "Trọng số: " + fmt(preset.weights[key]) + "% điểm uy tín" : "Không áp dụng ở chế độ snapshot tĩnh";
        } else if (preset && key === "freshness" && ["periodic", "age"].includes(freshnessMode.value)) {
          labelWeight.textContent = "Được thay bằng phép đo theo công thức";
        } else if (preset) labelWeight.textContent = "Trọng số: " + fmt(preset.weights[key] / labels.length) + "% điểm uy tín";
      }
    }
    if (!preset) return;
    manualShare.textContent = "Phần người dùng chiếm " + (100 - preset.automatic_share) + "% điểm uy tín.";
    const detail = details("Bộ trọng số " + preset.label);
    detail.open = true;
    if (preset.description) detail.append(node("p", preset.description, "evidence-note"));
    detail.append(gridTable(
      ["Tiêu chí", "Trọng số trên điểm uy tín"],
      Object.entries(profile.criterion_labels).map(([key, name]) => [name, preset.weights[key] + "%"])
    ));
    presetTable.append(detail);
    renderAutomatic(automaticPanel, profile, preset);
  }

  f.prepend(domainCard, freshnessCard, licenseReviewCard, ev);
  const submit = node("button", "Lưu đánh giá và tính điểm", "btn-primary");
  submit.disabled = ["running", "queued"].includes(v.state);
  f.append(submit);

  f.onsubmit = async e => {
    e.preventDefault();
    submit.disabled = true;
    try {
      const form = { ...old, domain: domainSelect.value, domain_description: domainDescription.value.trim(), tables: {}, ratings: {}, manual_weights: {}, label_ratings: {} };
      form.license_review = { state: licenseReviewState.value, ref: licenseReviewRef.value.trim() };
      form.owner_review = { state: ownerReviewState.value, ref: ownerReviewRef.value.trim() };
      form.owner_reviewed_at = ownerReviewedAt.value;
      form.documentation_review = Object.fromEntries(Object.entries(documentationInputs).map(([key, item]) => [
        key, { state: item.state.value, ref: item.ref.value.trim() }
      ]));
      form.incident_log = { state: incidentCoverageState.value, ref: incidentCoverageRef.value.trim() };
      form.incident_records = incidentRowControls.map(item => ({
        id: item.id.value.trim(), severity: item.severity.value, status: item.status.value,
        occurred_at: item.occurred_at.value, known_at: item.known_at.value, scope: item.scope.value.trim()
      }));
      for (const [key, input] of Object.entries(fields)) {
        if (key === "fresh_date_columns") {
          form[key] = [...input.selectedOptions].map(option => JSON.parse(option.value));
        } else if (input.type === "number") {
          form[key] = Number.isFinite(input.valueAsNumber) ? input.valueAsNumber : 0;
          if (["fresh_window_days", "fresh_due", "fresh_ontime", "incident_window_days"].includes(key)) form[key] = Math.trunc(form[key]);
        } else form[key] = input.value;
      }
      for (const [key, labels] of Object.entries(labelRatings)) {
        form.label_ratings[key] = {};
        for (const [name, { entry }] of Object.entries(labels)) {
          if (entry.value !== "") form.label_ratings[key][name] = entry.valueAsNumber;
        }
      }
      for (const [key, get] of Object.entries(configs)) form.tables[key] = get();
      await run("score", form);
    } catch (err) {
      showError(err);
    } finally {
      submit.disabled = false;
    }
  };

  panel.append(f, automaticPanel);
  applyDomain();
  updateFreshnessMode();
}

function savedLabelScore(evidence, key, name) {
  return evidence.label_ratings ? evidence.label_ratings[key]?.[name] ?? "" : evidence.ratings?.[key] ?? "";
}

async function run(kind, form) {
  await api(path(v.id) + "/runs/" + kind, "POST", { request_id: rid(), form, profile: v.profile });
  await openVersion(v.id, kind === "score" ? "overview" : "metadata");
}

const fmtBytes = bytes => {
  if (bytes >= 1073741824) return fmt(bytes / 1073741824) + " GiB";
  if (bytes >= 1048576) return fmt(bytes / 1048576) + " MiB";
  return fmt(bytes / 1024) + " KiB";
};

async function transfer(version, files) {
  for (let i = 0; i < version.files.length; i++) {
    const m = version.files[i];
    const target = await api(path(version.id) + "/files/" + i + "/session", "POST", {});
    if (target.complete) continue;
    const f = files.find(x => x.name === m.name && x.size === m.size);
    if (!f) throw Error("Thiếu tệp trong manifest: " + m.name);

    const chunkSize = target.chunk_size || 16 * 1048576;
    if (!target.direct && target.chunked && f.size > chunkSize) {
      let offset = target.offset || 0;
      if (offset > f.size) offset = 0;
      while (offset < f.size) {
        const end = Math.min(offset + chunkSize, f.size);
        const pct = Math.round((offset / f.size) * 100);
        note(`Đang tải ${f.name} (${i + 1}/${version.files.length}) · ${pct}% (${fmtBytes(offset)} / ${fmtBytes(f.size)})`);
        const headers = {
          "Content-Type": "application/octet-stream",
          "Content-Range": `bytes ${offset}-${end - 1}/${f.size}`,
          "X-Trust-Client": "workspace"
        };
        const r = await fetch(target.url, { method: "PUT", headers, body: f.slice(offset, end), credentials: "same-origin" });
        if (!r.ok) throw Error("Tải tệp lỗi: " + f.name + " (HTTP " + r.status + ")");
        offset = end;
      }
    } else {
      note("Đang tải " + f.name + " (" + (i + 1) + "/" + version.files.length + ")");
      const headers = { "Content-Type": "application/octet-stream" };
      if (!target.direct) headers["X-Trust-Client"] = "workspace";
      const r = await fetch(target.url, { method: "PUT", headers, body: f, credentials: target.direct ? "omit" : "same-origin" });
      if (!r.ok) throw Error("Tải tệp lỗi: " + f.name + " (HTTP " + r.status + ")");
    }
  }
  await api(path(version.id) + "/runs/profile", "POST", { request_id: rid() });
  await openVersion(version.id, "evidence");
}

function resumeUpload() {
  const input = inp("", "file");
  input.multiple = true;
  input.accept = ".csv,.tsv,.parquet,.xlsx,.json,.jsonl,.zip";
  const version = v;
  input.onchange = () => transfer(version, Array.from(input.files)).catch(showError);
  input.click();
}

function renderSelectedFiles() {
  const listEl = $("selected");
  listEl.replaceChildren(...Array.from($("files").files, f => {
    const li = node("li");
    const ext = (f.name.split(".").pop() || "file").toUpperCase();
    const meta = node("div", undefined, "file-meta");
    meta.append(
      node("span", ext, "ext-badge"),
      node("span", fmtBytes(f.size))
    );
    li.append(node("span", f.name, "file-name"), meta);
    return li;
  }));
}

function setIntakeMode(version = null) {
  editingVersionId = version ? version.id : null;
  $("intake").reset();
  $("selected").replaceChildren();
  if (version) {
    $("intakeEyebrow").textContent = "Chỉnh sửa phiên bản · " + version.id.slice(0, 12);
    $("intakeTitle").textContent = "Sửa dữ liệu đầu vào";
    $("intakeLead").textContent = "Cập nhật thông tin nguồn, tùy chọn đọc hoặc chọn lại tệp dữ liệu mới để thay thế tệp lỗi (để trống phần tệp nếu chỉ sửa tùy chọn đọc).";
    $("submitUploadText").textContent = "Lưu thay đổi và phân tích lại";
    $("cancelEdit").hidden = false;
    $("files").required = false;
    $("title").value = version.title || "";
    $("sourceUrl").value = version.source_url || "";
    $("sheets").value = (version.sheets || []).join("\n");
    $("jsonField").value = version.json_field || "";
    $("comparisonKey").value = version.comparison_key || "";
  } else {
    $("intakeEyebrow").textContent = "Tiếp nhận & Kiểm định";
    $("intakeTitle").textContent = "Tiếp nhận dữ liệu";
    $("intakeLead").textContent = "Tải CSV, TSV, Parquet, Excel, JSON/JSONL hoặc ZIP của cùng một phiên bản. Hệ thống sẽ kiểm tra dữ liệu và thu thập metadata khi nhận đủ tệp.";
    $("submitUploadText").textContent = "Tải lên và phân tích";
    $("cancelEdit").hidden = true;
    $("files").required = true;
  }
}

function openEditInput(version) {
  clearTimeout(timer);
  setIntakeMode(version);
  note(version.error ? "Lỗi trước đó: " + version.error : "");
  $("upload").hidden = false;
  $("detail").hidden = true;
}

async function removeVersion(version) {
  if (!confirm(`Xóa toàn bộ phiên bản "${version.title}" và các tệp dữ liệu gốc để giải phóng bộ nhớ?`)) return;
  await api(path(version.id), "DELETE");
  ++selection;
  clearTimeout(timer);
  v = profile = result = null;
  setIntakeMode(null);
  note("Đã xóa phiên bản và giải phóng dữ liệu.");
  $("upload").hidden = false;
  $("detail").hidden = true;
  await list();
}

async function cleanupHistory() {
  if (!v?.history?.length) return;
  const keepProfile = [...v.history].reverse().find(h => h.kind === "profile")?.id;
  const keepScore = [...v.history].reverse().find(h => h.kind === "score")?.id;
  const toDelete = v.history.filter(h => h.id !== keepProfile && h.id !== keepScore);
  if (!toDelete.length) {
    note("Không có bản lịch sử cũ nào cần dọn.");
    return;
  }
  if (!confirm(`Xóa ${toDelete.length} bản lịch sử cũ (giữ lại bản profiling và chấm điểm mới nhất)?`)) return;
  for (const h of toDelete) {
    v = await api(path(v.id) + "/history/" + h.id, "DELETE");
  }
  note(`Đã xóa ${toDelete.length} bản lịch sử cũ.`);
  draw();
}

$("intake").onsubmit = async e => {
  e.preventDefault();
  $("submitUpload").disabled = true;
  let targetVersion;
  try {
    const files = Array.from($("files").files);
    const payload = {
      title: $("title").value,
      source_url: $("sourceUrl").value.trim(),
      sheets: $("sheets").value.split(/\r?\n/).map(x => x.trim()).filter(Boolean),
      json_field: $("jsonField").value.trim(),
      comparison_key: $("comparisonKey").value.trim()
    };
    if (editingVersionId) {
      if (files.length) {
        payload.files = files.map(f => ({ name: f.name, size: f.size }));
      }
      targetVersion = await api(path(editingVersionId) + "/input", "PUT", payload);
      setIntakeMode(null);
      if (files.length) {
        await transfer(targetVersion, files);
      } else {
        await api(path(targetVersion.id) + "/runs/profile", "POST", { request_id: rid() });
        await openVersion(targetVersion.id, "metadata");
      }
    } else {
      payload.files = files.map(f => ({ name: f.name, size: f.size }));
      targetVersion = await api("/api/versions", "POST", payload);
      await transfer(targetVersion, files);
    }
  } catch (err) {
    if (targetVersion) await openVersion(targetVersion.id);
    showError(err);
  } finally {
    $("submitUpload").disabled = false;
  }
};

if ($("cancelEdit")) {
  $("cancelEdit").onclick = () => {
    setIntakeMode(null);
    if (v) {
      $("upload").hidden = true;
      $("detail").hidden = false;
    }
  };
}

$("files").onchange = renderSelectedFiles;

const dropzone = $("dropzone");
if (dropzone) {
  ["dragenter", "dragover"].forEach(ev => dropzone.addEventListener(ev, e => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  }));
  ["dragleave", "drop"].forEach(ev => dropzone.addEventListener(ev, e => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
  }));
  dropzone.addEventListener("drop", e => {
    if (e.dataTransfer?.files?.length) {
      $("files").files = e.dataTransfer.files;
      renderSelectedFiles();
    }
  });
}

if ($("versionSearch")) {
  $("versionSearch").addEventListener("input", renderVersionList);
}

$("new").onclick = () => {
  ++selection;
  clearTimeout(timer);
  v = profile = result = null;
  note();
  setIntakeMode(null);
  $("upload").hidden = false;
  $("detail").hidden = true;
  list().catch(showError);
};

document.querySelectorAll("[data-view]").forEach(b => {
  b.onclick = () => {
    view = b.dataset.view;
    draw();
  };
});

list().catch(showError);
