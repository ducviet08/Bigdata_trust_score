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
    const score = d.score ?? d.automatic?.score ?? d.manual?.score;
    const item = node("div", undefined, "dim-bar-item");
    const head = node("div", undefined, "dim-bar-head");
    head.append(
      node("span", d.label, "dim-bar-name"),
      node("span", score == null ? "Chưa đo" : fmt(score) + " đ", "dim-bar-val")
    );
    item.append(head, scoreBar(score));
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
    if (!v.industry_code) $("actions").append(act("Sửa dữ liệu đầu vào", () => openEditInput(v)));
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
              if (d.industry_code) industryReport(panel, d, false);
              else if (h.kind === "score") renderScores(panel, d);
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

  if (profile.industry_code) {
    if (["queued", "running"].includes(v.state)) {
      panel.append(node("p", "Đang chấm lại…"));
      return;
    }
    return industryReport(panel, profile, true);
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
  if (p.performance) {
    const performance = details("Hiệu năng profiling");
    const stageLabels = {
      fetch_and_hash: "Đọc tệp vào worker và tính checksum",
      expand: "Giải nén và kiểm tra",
      prepare: "Chuẩn hóa định dạng",
      profile: "Profiling",
      verify_source: "Đối chiếu nguồn"
    };
    const stages = Object.entries(p.performance.stage_seconds)
      .map(([key, seconds]) => [stageLabels[key], fmt(seconds)]);
    if (p.performance.upload_seconds != null) {
      stages.unshift(["Tải lên từ trình duyệt (lượt này)", fmt(p.performance.upload_seconds)]);
    }
    performance.append(gridTable(["Giai đoạn", "Giây"], stages));
    const peak = value => value == null ? "Chưa đo" : fmtBytes(value);
    performance.append(node("p", "RAM cao nhất quan sát được · " + peak(p.performance.sampled_peak_rss_bytes)
      + " · Dung lượng tạm cao nhất quan sát được · " + peak(p.performance.sampled_peak_temp_bytes)));
    performance.append(node("p", "Số bảng dùng lại thống kê · " + p.tables.filter(t => t.statistics_reused).length));
    panel.append(performance);
  }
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
  if (r.performance?.stage_seconds.score != null) {
    panel.append(node("p", "Thời gian đọc profile và tính điểm · " + fmt(r.performance.stage_seconds.score) + " giây"));
  }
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
    if (x.comparable && x.changes?.length) {
      const scopeLabels = { table: "Bảng", automatic: "Tiêu chí tự động", manual: "Tiêu chí người dùng" };
      const breakdown = details("Bảng và tiêu chí thay đổi");
      breakdown.open = true;
      const formatCoverage = value => value == null ? "Không áp dụng" : fmt(value) + "%";
      breakdown.append(gridTable(
        ["Phạm vi", "Bảng hoặc tiêu chí", "Điểm trước → sau", "Độ bao phủ trước → sau"],
        x.changes.map(change => [
          scopeLabels[change.scope], change.label,
          change.scores.map(scoreLabel).join(" → "),
          change.coverages.map(formatCoverage).join(" → ")
        ])
      ));
      panel.append(breakdown);
    }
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

const ratingLevels = {
  last_updated: {
    0: "Quá cũ để sử dụng", 25: "Trễ nhiều so với kỳ cập nhật", 50: "Trễ so với kỳ cập nhật",
    75: "Trễ nhẹ, vẫn dùng được", 100: "Cập nhật đúng yêu cầu"
  },
  date_range: {
    0: "Nằm ngoài kỳ cần dùng", 25: "Bao phủ rất ít kỳ cần dùng", 50: "Bao phủ một phần kỳ cần dùng",
    75: "Bao phủ gần đủ kỳ cần dùng", 100: "Bao phủ đủ kỳ cần dùng"
  },
  uniform_access: { 0: "Uniform access đang tắt", 100: "Uniform access đang bật" },
  bucket_iam: { 0: "IAM cấp quyền công khai", 100: "IAM không cấp quyền công khai trực tiếp" },
  license: {
    0: "Cấm mục đích sử dụng này", 25: "Chỉ cho phép phạm vi rất hẹp", 50: "Cho phép một phần mục đích",
    75: "Cho phép với điều kiện còn phải đáp ứng", 100: "Cho phép và đủ điều kiện"
  },
  publisher: {
    0: "Thông tin đơn vị đã bị bác bỏ", 25: "Chỉ có dấu hiệu sơ bộ", 50: "Có tên hoặc mã đơn vị",
    75: "Đã xác minh đơn vị", 100: "Đã xác minh đơn vị và vai trò phát hành"
  },
  owner_contact: {
    0: "Đã xác nhận thiếu chủ sở hữu", 25: "Có đầu mối, trách nhiệm chưa rõ", 50: "Rõ chủ sở hữu, chưa xác minh liên hệ",
    75: "Xác minh được liên hệ, trách nhiệm còn thiếu", 100: "Xác minh được trách nhiệm và liên hệ"
  },
  incident_tables: {
    0: "Sự cố nghiêm trọng chưa khắc phục", 25: "Sự cố lớn còn tồn đọng", 50: "Đã xử lý một phần sự cố",
    75: "Chỉ còn sự cố nhẹ", 100: "Đã đối chiếu và xác nhận không còn sự cố ảnh hưởng"
  }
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
  const domain = v.domain || old.domain;
  const domainDescription = v.domain ? v.domain_description : old.domain_description;
  const preset = profile.domains?.[domain];
  const domainCard = card("Lĩnh vực đánh giá");
  if (!preset) {
    const choose = act("Chọn lĩnh vực trong dữ liệu đầu vào", () => openEditInput(v));
    choose.disabled = ["running", "queued"].includes(v.state);
    domainCard.append(choose);
    panel.append(domainCard);
    return;
  }
  if (domainDescription) domainCard.append(node("p", domainDescription));

  const basics = card("Thông tin chung");
  const basicsGrid = node("div", undefined, "form-grid");
  for (const [k, s] of Object.entries({ purpose: "Mục đích sử dụng", owner: "Chủ sở hữu", contact: "Kênh liên hệ" })) {
    fields[k] = inp(old[k] ?? "");
    basicsGrid.append(label(s, fields[k]));
  }
  basics.append(basicsGrid);
  f.append(basics);

  const policies = details("Xác nhận khóa chính để áp dụng điều kiện chặn");
  policies.append(node("p", "Nếu khóa đã xác nhận có giá trị thiếu hoặc trùng, kết quả được đánh dấu bị chặn. Điểm tự động dùng các quy tắc có sẵn trong metadata."));
  const policyGrid = node("div", undefined, "form-grid");
  for (const t of profile.tables) {
    const cfg = old.tables?.[t.name] || {}, cols = t.columns.map(c => c.name);
    const key = pick([
      ["", "Chưa xác nhận"],
      ...(t.key_columns.length ? [["@olist", t.key_columns.join(" + ") + " (gợi ý Olist)"]] : []),
      ...cols.map(col => [col, col])
    ], cfg.key ?? "");
    configs[t.name] = () => ({ key: key.value });
    policyGrid.append(label(t.name, key));
  }
  policies.append(policyGrid);
  f.append(policies);

  const ev = card("Điểm người dùng theo metadata"), context = ratingContext(profile);
  const manualShare = node("p"), automaticPanel = node("div");
  ev.append(node("p", "Chọn mức phù hợp với bằng chứng. Khi chưa đủ thông tin, chọn Chưa đánh giá để ghi nhận độ bao phủ còn thiếu."), manualShare);

  const criteriaGrid = node("div", undefined, "criteria-grid");
  for (const [key, dimension] of Object.entries(profile.manual_criteria)) {
    const box = details(dimension.label);
    box.open = true;
    const metadata = node("div");
    labelRatings[key] = {};
    for (const [name, title] of Object.entries(profile.metadata_labels?.[key] || {})) {
      const value = savedLabelScore(old, key, name);
      const levels = ratingLevels[name];
      const options = [["", "Chưa đánh giá"], ...Object.entries(levels).map(([score, text]) => [score, score + " · " + text])];
      if (value !== "" && !Object.hasOwn(levels, value)) {
        options.push([value, value + " · Điểm đã lưu"]);
      }
      const entry = pick(options, value);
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
      metadata.append(label(title, entry), labelWeight, evidence);
      labelRatings[key][name] = entry;
      labelWeight.textContent = "Trọng số: " + fmt(preset.weights[key] / Object.keys(profile.metadata_labels[key]).length) + "% điểm uy tín";
    }
    box.append(metadata, node("p", ratingGuides[key]));
    criteriaGrid.append(box);
  }
  ev.append(criteriaGrid);

  manualShare.textContent = "Phần người dùng chiếm " + (100 - preset.automatic_share) + "% điểm uy tín.";
  const detail = details("Bộ trọng số " + preset.label);
  detail.open = true;
  if (preset.description) detail.append(node("p", preset.description, "evidence-note"));
  detail.append(gridTable(
    ["Tiêu chí", "Trọng số trên điểm uy tín"],
    Object.entries(profile.criterion_labels).map(([key, name]) => [name, preset.weights[key] + "%"])
  ));
  domainCard.append(detail);
  renderAutomatic(automaticPanel, profile, preset);

  f.prepend(domainCard, ev);
  const submit = node("button", "Lưu đánh giá và tính điểm", "btn-primary");
  submit.disabled = ["running", "queued"].includes(v.state);
  f.append(submit);

  f.onsubmit = async e => {
    e.preventDefault();
    submit.disabled = true;
    try {
      const form = { ...old, domain, domain_description: domainDescription || "", tables: {}, ratings: {}, manual_weights: {}, label_ratings: {} };
      for (const [key, input] of Object.entries(fields)) form[key] = input.value;
      for (const [key, labels] of Object.entries(labelRatings)) {
        form.label_ratings[key] = {};
        for (const [name, entry] of Object.entries(labels)) {
          if (entry.value !== "") form.label_ratings[key][name] = Number(entry.value);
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
  const started = performance.now();
  let uploaded = false;
  for (let i = 0; i < version.files.length; i++) {
    const m = version.files[i];
    const target = await api(path(version.id) + "/files/" + i + "/session", "POST", {});
    if (target.complete) continue;
    const f = files.find(x => x.name === m.name && x.size === m.size);
    if (!f) throw Error("Thiếu tệp trong manifest: " + m.name);
    uploaded = true;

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
  const request = { request_id: rid() };
  if (uploaded) request.upload_seconds = (performance.now() - started) / 1000;
  await api(path(version.id) + "/runs/profile", "POST", request);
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

function updateIntakeDomain() {
  const isOther = $("intakeDomain").value === "other";
  $("intakeDomainDescriptionRow").hidden = !isOther;
  $("intakeDomainDescription").required = isOther;
}

function setIntakeMode(version = null) {
  editingVersionId = version ? version.id : null;
  $("intake").reset();
  $("selected").replaceChildren();
  if (version) {
    $("intakeEyebrow").textContent = "Chỉnh sửa phiên bản · " + version.id.slice(0, 12);
    $("intakeTitle").textContent = "Sửa dữ liệu đầu vào";
    $("intakeLead").textContent = "Cập nhật lĩnh vực, thông tin nguồn hoặc tùy chọn đọc. Chọn tệp mới nếu cần thay dữ liệu.";
    $("submitUploadText").textContent = "Lưu thay đổi và phân tích lại";
    $("cancelEdit").hidden = false;
    $("files").required = false;
    $("title").value = version.title || "";
    $("intakeDomain").value = version.domain || result?.evidence?.domain || "";
    $("intakeDomainDescription").value = (version.domain ? version.domain_description : result?.evidence?.domain_description) || "";
    $("sourceUrl").value = version.source_url || "";
    $("sheets").value = (version.sheets || []).join("\n");
    $("jsonField").value = version.json_field || "";
    $("comparisonKey").value = version.comparison_key || "";
  } else {
    $("intakeEyebrow").textContent = "Tiếp nhận & Kiểm định";
    $("intakeTitle").textContent = "Tiếp nhận dữ liệu";
    $("intakeLead").textContent = "Tải CSV, TSV, Parquet, Excel, JSON/JSONL hoặc ZIP của cùng một phiên bản. JSON object lồng được tách thành cột; mảng giữ nguyên dưới dạng JSON text.";
    $("submitUploadText").textContent = "Tải lên và phân tích";
    $("cancelEdit").hidden = true;
    $("files").required = true;
  }
  updateIntakeDomain();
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
      domain: $("intakeDomain").value,
      domain_description: $("intakeDomain").value === "other" ? $("intakeDomainDescription").value.trim() : "",
      source_url: $("sourceUrl").value.trim(),
      sheets: $("sheets").value.split(/\r?\n/).map(x => x.trim()).filter(Boolean),
      json_field: $("jsonField").value.trim(),
      comparison_key: $("comparisonKey").value.trim()
    };
    if (/^[A-Z]{2}$/.test(payload.domain)) {
      if (editingVersionId) throw Error("Hãy tạo phiên bản mới cho DTS 2.3.");
      payload.industry_code = payload.domain;
      delete payload.domain;
      payload.relative_paths = files.map(f => f.webkitRelativePath || f.name);
      if (new Set(files.map(f => f.name.toLowerCase())).size < files.length) {
        files.forEach((f,i) => {
          files[i] = new File([f], (i+1) + "_" + f.name, {type:f.type});
        });
      }
    }
    if (editingVersionId) {
      const domainChanged = v.domain !== payload.domain || (v.domain_description || "") !== payload.domain_description;
      const otherInputsMatch = ["title", "source_url", "sheets", "json_field", "comparison_key"]
        .every(key => JSON.stringify(v[key] ?? (key === "sheets" ? [] : "")) === JSON.stringify(payload[key]));
      const reuseProfile = v.profile && domainChanged && otherInputsMatch;
      if (files.length) {
        payload.files = files.map(f => ({ name: f.name, size: f.size }));
      }
      targetVersion = await api(path(editingVersionId) + "/input", "PUT", payload);
      setIntakeMode(null);
      if (files.length) {
        await transfer(targetVersion, files);
      } else if (reuseProfile) {
        await openVersion(targetVersion.id, "evidence");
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
$("intakeDomain").onchange = updateIntakeDomain;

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
$("folderFiles").onchange = () => {
  $("files").files = $("folderFiles").files;
  $("files").dispatchEvent(new Event("change"));
};

function industryReport(panel, report, current) {
  const heading = card("DTS " + report.profile_version + " · " + report.industry_code);
  heading.append(node("h2", report.final_status),
    node("p", "Điểm quan sát " + fmt(report.observed_dts) + " · Bao phủ " + fmt(report.coverage) + "%"),
    node("strong", report.published_score == null ? "Chưa công bố điểm" : "Điểm công bố " + fmt(report.published_score)));
  for (const message of [...report.critical, ...report.pending, ...report.review, ...report.errors, ...report.warnings || []]) {
    heading.append(node("p", message, "warn"));
  }
  heading.append(node("p",""), act("Tải báo cáo JSON", () => {
    const link = node("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], {type:"application/json"}));
    link.download = report.industry_code + "-" + report.run + ".json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
  }));
  panel.append(heading);
  const metrics = card("Kết quả theo tiêu chí");
  const items = Object.values(report.criteria);
  metrics.append(gridTable(["Mã", "Tiêu chí", "S", "Điểm gốc", "Chuẩn hóa", "Bao phủ", "Đóng góp"],
    items.map(x => [x.code + (x.required ? "*" : ""), x.name, x.swing, fmt(x.raw_score), fmt(x.value),
      fmt(100*x.coverage_ratio) + "%", fmt(x.contribution)])));
  metrics.append(node("small", "* Cần xác minh đủ. Các tiêu chí chưa có bằng chứng vẫn tính vào mẫu số độ bao phủ."));
  for (const request of report.requests || []) {
    metrics.append(node("p", request.affected_rules.join(", ") + " · " + request.action));
  }
  const findings = items.flatMap(x => x.findings);
  if (findings.length) metrics.append(node("h3","Mẫu vi phạm"), gridTable(["Mã","Bảng","Dòng","Cột","Lý do","Kỳ vọng"],
    findings.map(x => [x.rule_id,...x.row_ref,x.field,x.reason,x.expected])));
  if (findings.length) metrics.append(act("Tải mẫu lỗi CSV", () => {
    const csvCell = value => {
      let text = String(value ?? "");
      if (/^[=+@\s-]/.test(text)) text = "'" + text;
      return '"' + text.replaceAll('"', '""') + '"';
    };
    const lines = findings.map(x => [x.rule_id,...x.row_ref,x.field,x.reason,x.expected].map(csvCell).join(","));
    const link = node("a");
    link.href = URL.createObjectURL(new Blob(["\uFEFFMã,Bảng,Dòng,Cột,Lý do,Kỳ vọng\r\n" + lines.join("\r\n")], {type:"text/csv"}));
    link.download = "findings-" + report.run + ".csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
  }));
  panel.append(metrics);
  const settings = card("Nhận diện bảng và kiểm tra cấu trúc Q1");
  const mapping = Object.create(null);
  for (const t of report.tables) {
    const box = details(t.name + " · " + t.role + " · " + t.status);
    box.open = t.status !== "MATCHED";
    box.append(node("p", fmt(t.rows) + " dòng · " + Object.entries(t.mapping).map(([k,v]) => v+" → "+k).join(", ")));
    if (t.missing.length) box.append(node("p","Chưa ghép được " + t.missing.join(", ")));
    if (current && view === "evidence" && report.industry_code === "BL") {
      const role = pick([["unknown","Chờ xác nhận"],["sale_lines","Dòng bán"],["products","Danh mục"],["outside","Ngoài phạm vi"]],t.role);
      box.append(label("Vai trò",role));
      const fields = {};
      for (const key of ["order_id","line_id","product_id","qty","price","total","currency"]) {
        fields[key] = pick([["","Tự nhận diện"],...t.columns.map(c => [c,c])], t.mapping[key] || "");
        box.append(label(key,fields[key]));
      }
      mapping[t.name] = () => ({role:role.value,...Object.fromEntries(Object.entries(fields)
        .filter(([,el]) => el.value).map(([key,el]) => [key,el.value]))});
    }
    settings.append(box);
  }
  panel.append(settings);
  if (current) {
    settings.hidden = view === "overview";
    metrics.hidden = view === "metadata";
  }
  if (!current || report.industry_code !== "BL" || view === "metadata") return;
  const evidence = node("textarea");
  evidence.rows = 12;
  evidence.value = JSON.stringify(report.options.evidence || {},null,2);
  const example = details("Mẫu bằng chứng theo đối tượng");
  example.append(node("pre",JSON.stringify({O1:{snapshot_id:v.id,issuer:"Đơn vị xác nhận",ref:"Mã hồ sơ",
    valid_from:"2026-01-01T00:00:00Z",valid_to:"2027-01-01T00:00:00Z",collected_at:"2026-01-02T00:00:00Z",
    results:{owner:"PASS",manager:"PASS",confirmation:"PASS",review:"FAIL"}}},null,2)));
  settings.append(node("p","A1, L2, P1 cần danh sách expected và kết quả results theo mã đối tượng. D1 dùng bảy trường chuẩn. F3 cần complete_through có múi giờ."),
    example,label("Bằng chứng JSON",evidence),act("Xác nhận và chấm lại",async () => {
      const choices = Object.fromEntries(Object.entries(mapping).map(([name,read]) => [name,read()]));
      await run("profile",{mapping:choices,evidence:JSON.parse(evidence.value)});
    },""));
}
