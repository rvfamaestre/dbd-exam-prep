/* DBD Practice — front end. Plain JS, Monaco for the editor, Mermaid for ER diagrams. */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const view = $("#view");

const settings = Object.assign({ fontSize: 14, autocomplete: true }, JSON.parse(localStorage.getItem("dbd.settings") || "{}"));
function saveSettings() { localStorage.setItem("dbd.settings", JSON.stringify(settings)); }

let UNITS = {};
let currentSchema = null;     // for autocomplete
let examLock = null;          // when a mock exam is running: {noAutocomplete, ...}
let editors = [];

async function api(method, url, body) {
  const r = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
  const txt = await r.text();
  let data; try { data = JSON.parse(txt); } catch { data = { internal_error: txt }; }
  if (!r.ok && !data.internal_error) data.internal_error = data.detail || r.statusText;
  return data;
}

/* ------------------------------------------------------------------ markdown */
function md(src) {
  if (!src) return "";
  const lines = src.replace(/\r/g, "").split("\n");
  let out = [], i = 0;
  const inline = s => esc(s)
    .replace(/`([^`]+)`/g, (_, c) => `<code>${c}</code>`)
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
  while (i < lines.length) {
    let l = lines[i];
    if (/^```/.test(l)) {
      const lang = l.slice(3).trim() || "sql"; const buf = []; i++;
      while (i < lines.length && !/^```/.test(lines[i])) buf.push(lines[i++]);
      i++; out.push(`<pre><code data-lang="${esc(lang)}">${esc(buf.join("\n"))}</code></pre>`); continue;
    }
    if (/^\s*[-*] /.test(l)) {
      const items = [];
      while (i < lines.length && /^\s*[-*] /.test(lines[i])) { let it = lines[i].replace(/^\s*[-*] /, ""); i++; while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s*[-*] /.test(lines[i])) it += " " + lines[i++].trim(); items.push(`<li>${inline(it)}</li>`); }
      out.push(`<ul>${items.join("")}</ul>`); continue;
    }
    if (/^\s*\d+\. /.test(l)) {
      const items = [];
      while (i < lines.length && /^\s*\d+\. /.test(lines[i])) { let it = lines[i].replace(/^\s*\d+\. /, ""); i++; while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s*\d+\. /.test(lines[i])) it += " " + lines[i++].trim(); items.push(`<li>${inline(it)}</li>`); }
      out.push(`<ol>${items.join("")}</ol>`); continue;
    }
    if (/^\|/.test(l)) {
      const rows = [];
      while (i < lines.length && /^\|/.test(lines[i])) rows.push(lines[i++]);
      const cells = r => r.replace(/^\||\|$/g, "").split("|").map(c => c.trim());
      let html = "<table>";
      rows.forEach((r, k) => { if (/^\|[\s:-]+\|/.test(r) && k === 1) return; const tag = k === 0 ? "th" : "td"; html += "<tr>" + cells(r).map(c => `<${tag}>${inline(c)}</${tag}>`).join("") + "</tr>"; });
      out.push(html + "</table>"); continue;
    }
    if (/^### /.test(l)) { out.push(`<h3>${inline(l.slice(4))}</h3>`); i++; continue; }
    if (!l.trim()) { i++; continue; }
    const buf = [];
    while (i < lines.length && lines[i].trim() && !/^```|^\s*[-*] |^\s*\d+\. |^\||^### /.test(lines[i])) buf.push(lines[i++]);
    out.push(`<p>${inline(buf.join(" "))}</p>`);
  }
  return out.join("\n");
}
function colorize(root) {
  $$("pre code", root).forEach(el => {
    if (el.dataset.done) return; el.dataset.done = 1;
    monaco.editor.colorize(el.textContent, "pgsql", {}).then(html => { el.innerHTML = html; });
  });
}

/* ------------------------------------------------------------------ monaco setup */
const KEYWORDS = "SELECT FROM WHERE GROUP BY HAVING ORDER LIMIT OFFSET JOIN LEFT RIGHT FULL INNER OUTER CROSS ON USING AS DISTINCT UNION ALL INTERSECT EXCEPT WITH RECURSIVE INSERT INTO VALUES UPDATE SET DELETE RETURNING CREATE TABLE VIEW MATERIALIZED INDEX UNIQUE PRIMARY KEY FOREIGN REFERENCES CONSTRAINT CHECK NOT NULL DEFAULT ALTER ADD DROP COLUMN BEGIN COMMIT ROLLBACK SAVEPOINT TRANSACTION ISOLATION LEVEL REPEATABLE READ COMMITTED SERIALIZABLE FOR SKIP LOCKED NOWAIT EXPLAIN ANALYZE CASE WHEN THEN ELSE END AND OR IN EXISTS BETWEEN LIKE ILIKE IS NULLS FIRST LAST ASC DESC FILTER COALESCE NULLIF CAST INTERVAL DATE TIMESTAMPTZ TRUE FALSE ON CONFLICT DO NOTHING EXCLUDED".split(" ");
const FUNCS = "count sum avg min max string_agg array_agg json_agg json_build_object jsonb_build_object coalesce nullif greatest least round ceil floor abs lower upper length trim substring replace concat unaccent now current_date age extract date_trunc uuidv7 gen_random_uuid to_tsvector plainto_tsquery websearch_to_tsquery to_tsquery ts_rank".split(" ");
let completionRegistered = false;
function registerCompletion() {
  if (completionRegistered) return; completionRegistered = true;
  monaco.languages.registerCompletionItemProvider("pgsql", {
    triggerCharacters: ["."],
    provideCompletionItems(model, pos) {
      if (!settings.autocomplete || (examLock && examLock.noAutocomplete)) return { suggestions: [] };
      const word = model.getWordUntilPosition(pos);
      const range = { startLineNumber: pos.lineNumber, endLineNumber: pos.lineNumber, startColumn: word.startColumn, endColumn: word.endColumn };
      const before = model.getLineContent(pos.lineNumber).slice(0, word.startColumn - 1);
      const K = monaco.languages.CompletionItemKind;
      const sugg = [];
      const tables = (currentSchema && currentSchema.tables) || [];
      const dot = before.match(/([A-Za-z_][A-Za-z0-9_]*)\.$/);
      if (dot) {
        // alias.column: resolve the alias from the text
        const text = model.getValue();
        const alias = dot[1];
        const m = new RegExp(`\\b([A-Za-z_][A-Za-z0-9_]*)\\s+(?:AS\\s+)?${alias}\\b`, "i").exec(text);
        const tname = tables.find(t => t.name === alias) ? alias : (m ? m[1] : null);
        const t = tables.find(t => t.name === tname);
        if (t) t.columns.forEach(c => sugg.push({ label: c.name, kind: K.Field, detail: c.type, insertText: c.name, range }));
        return { suggestions: sugg };
      }
      tables.forEach(t => {
        sugg.push({ label: t.name, kind: K.Class, detail: t.kind, insertText: t.name, range });
        t.columns.forEach(c => sugg.push({ label: c.name, kind: K.Field, detail: `${t.name}.${c.name} ${c.type}`, insertText: c.name, range, sortText: "z" + c.name }));
      });
      KEYWORDS.forEach(k => sugg.push({ label: k, kind: K.Keyword, insertText: k, range, sortText: "y" + k }));
      FUNCS.forEach(f => sugg.push({ label: f, kind: K.Function, insertText: f, range, sortText: "x" + f }));
      return { suggestions: sugg };
    }
  });
}
function applyEditorOptions() {
  const ac = settings.autocomplete && !(examLock && examLock.noAutocomplete);
  editors.forEach(e => e.updateOptions({ fontSize: settings.fontSize, quickSuggestions: ac ? { other: true, comments: false, strings: false } : false, suggestOnTriggerCharacters: ac, wordBasedSuggestions: ac ? "currentDocument" : "off" }));
  $("#fontsize").textContent = settings.fontSize;
  $("#autocomplete").checked = settings.autocomplete;
  $("#autocomplete").disabled = !!(examLock && examLock.noAutocomplete);
}
function makeEditor(el, value, opts = {}) {
  registerCompletion();
  const ed = monaco.editor.create(el, {
    value, language: opts.language || "pgsql", automaticLayout: true, minimap: { enabled: false },
    fontFamily: "Cascadia Mono, Consolas, monospace", fontSize: settings.fontSize, tabSize: 2, insertSpaces: true,
    scrollBeyondLastLine: false, renderLineHighlight: "line", lineNumbersMinChars: 3, wordWrap: opts.wrap ? "on" : "off",
    fixedOverflowWidgets: true, autoIndent: "full", detectIndentation: false
  });
  editors.push(ed);
  applyEditorOptions();
  return ed;
}
function disposeEditors() { editors.forEach(e => e.dispose()); editors = []; }
$("#fontup").onclick = () => { settings.fontSize = Math.min(24, settings.fontSize + 1); saveSettings(); applyEditorOptions(); };
$("#fontdown").onclick = () => { settings.fontSize = Math.max(10, settings.fontSize - 1); saveSettings(); applyEditorOptions(); };
$("#autocomplete").onchange = e => { settings.autocomplete = e.target.checked; saveSettings(); applyEditorOptions(); };

/* ------------------------------------------------------------------ modal */
function modal(title, html) { $("#modal-title").textContent = title; $("#modal-body").innerHTML = html; $("#modal").classList.remove("hidden"); return $("#modal-body"); }
$("#modal-close").onclick = () => $("#modal").classList.add("hidden");
$("#modal").onclick = e => { if (e.target.id === "modal") $("#modal").classList.add("hidden"); };
document.addEventListener("keydown", e => { if (e.key === "Escape") $("#modal").classList.add("hidden"); });

/* ------------------------------------------------------------------ rendering helpers */
const LEVEL = { basic: "Basic", intermediate: "Intermediate", exam: "Exam-level" };
const KIND = { query: "SQL query", dml: "Data change", constraint: "Constraints", plan: "Indexing", tx: "Two sessions", choice: "Concept", text: "Written answer", design: "Design" };

function schemaHTML(schema, dataset) {
  if (!schema || !schema.tables) return "";
  return schema.tables.map(t => {
    const rows = t.columns.map(c => {
      const flags = c.flags.join(",");
      const nullable = !c.not_null && !c.flags.includes("PK");
      return `<tr><td>${esc(c.name)}</td><td class="type">${esc(c.type)}${nullable ? "?" : ""}</td><td class="flags">${esc(flags)}</td><td class="type">${c.default ? "default " + esc(c.default.replace(/::\w+( \w+)*/g, "")) : ""}</td></tr>`;
    }).join("");
    const cons = t.constraints.filter(c => c.type !== "p").map(c => {
      if (c.type === "f") return `${c.name}: (${c.columns.join(", ")}) → ${c.ref_table} (${c.ref_columns.join(", ")})`;
      if (c.type === "u") return `${c.name}: UNIQUE (${c.columns.join(", ")})`;
      if (c.type === "c") return `${c.name}: ${c.definition}`;
      return `${c.name}: ${c.definition}`;
    });
    const pk = t.constraints.find(c => c.type === "p");
    if (pk && pk.columns.length > 1) cons.unshift(`${pk.name}: PRIMARY KEY (${pk.columns.join(", ")})`);
    const extraIdx = (t.indexes || []).filter(i => !i.constraint).map(i => i.definition.replace(/ USING btree/, "").replace(/public\./g, ""));
    const preview = dataset ? `<a href="#" data-preview="${esc(dataset)}:${esc(t.name)}" class="small">rows${t.rows != null ? " (" + t.rows + ")" : ""}</a>` : "";
    return `<div class="schema-table"><div class="tname"><span>${esc(t.name)}${t.kind !== "table" ? ` <span class="muted">(${t.kind})</span>` : ""}</span>${preview}</div><table>${rows}</table>${cons.length || extraIdx.length ? `<div class="cons">${esc(cons.concat(extraIdx).join("\n"))}</div>` : ""}</div>`;
  }).join("") + `<div class="small muted">PK primary key · FK foreign key · UK alternate key · U uniqueness rule · <code>?</code> nullable</div>`;
}
document.addEventListener("click", async e => {
  const a = e.target.closest("[data-preview]");
  if (!a) return;
  e.preventDefault();
  const [ds, t] = a.dataset.preview.split(":");
  const body = modal(`${t} — first rows`, `<div class="spin">Loading…</div>`);
  const d = await api("GET", `/api/preview/${ds}/${t}`);
  body.innerHTML = gridHTML(d.columns, d.rows);
});

function gridHTML(cols, rows, truncated) {
  if (!cols) return "";
  const head = cols.map(c => `<th>${esc(c)}</th>`).join("");
  const body = rows.map(r => "<tr>" + r.map(v => v === null ? `<td class="null">NULL</td>` : `<td title="${esc(v)}">${esc(v)}</td>`).join("") + "</tr>").join("");
  return `<table class="grid"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table><div class="small muted">${rows.length} row${rows.length === 1 ? "" : "s"}${truncated ? " (truncated)" : ""}</div>`;
}

function errorHTML(err) {
  if (!err) return "";
  let where = "";
  if (err.line) where = ` (line ${err.line}${err.col ? ", column " + err.col : ""})`;
  let snippet = "";
  if (err.statement && err.col == null) snippet = "";
  return `<div class="errbox"><div class="emsg">ERROR: ${esc(err.message)}${esc(where)}${err.detail ? "\nDETAIL: " + esc(err.detail) : ""}${err.hint ? "\nHINT: " + esc(err.hint) : ""}</div>${err.explanation ? `<div class="eexp">${md(err.explanation)}</div>` : ""}${snippet}</div>`;
}

function resultHTML(res, ms) {
  if (!res) return "";
  let h = "";
  const sts = res.statements || [];
  if (res.error) h += `<div class="status bad">Execution failed${sts.length ? ` after ${sts.length} statement${sts.length > 1 ? "s" : ""}` : ""}</div>` + errorHTML(res.error);
  else h += `<div class="status">Ran without errors — <b>not checked yet</b>. Press <b>Submit Code</b> to see if it is correct.${ms != null ? ` <span class="muted small">(${ms} ms, fresh copy of the sample data)</span>` : ""}</div>`;
  const shown = sts.filter(s => s.columns);
  sts.forEach((s, i) => {
    const notices = (s.notices || []).map(n => `<div class="notice">${esc(n)}</div>`).join("");
    if (s.columns && s === shown[shown.length - 1]) {
      h += `<div class="stmtline">line ${s.line}: ${esc(s.status)} · ${s.ms} ms</div>${notices}` + gridHTML(s.columns, s.rows, s.truncated);
    } else {
      h += `<div class="stmtline">line ${s.line}: ${esc(s.status)}${s.columns ? ` · ${s.rows.length} row(s) <a href="#" data-showgrid="${i}">show</a>` : ""}</div>${notices}`;
    }
  });
  return h;
}

function testsHTML(out) {
  let h = "";
  if (out.internal_error) return `<div class="errbox"><div class="emsg">${esc(out.internal_error)}</div></div>`;
  const tests = out.tests || [];
  const n = tests.filter(t => t.ok).length;
  if (out.execution === "error") h += `<div class="status bad">Execution: failed</div>` + errorHTML(out.error);
  else if (out.execution === "ok") h += `<div class="status ${out.passed ? "ok" : "bad"}">${out.passed ? "CORRECT" : "NOT CORRECT"} · Tests passed: ${n}/${tests.length}</div>`;
  h += `<div class="tests">` + tests.map(t => `<div class="${t.ok ? "pass" : "fail"}">${t.ok ? "PASS" : "FAIL"} — ${esc(t.name)}${t.detail ? ` <span class="muted">(${esc(t.detail)})</span>` : ""}</div>`).join("") + `</div>`;
  if (out.feedback && out.feedback.length) h += `<div class="feedback"><strong>Feedback</strong>${out.feedback.map(f => `<p>${md(f).replace(/^<p>|<\/p>$/g, "")}</p>`).join("")}</div>`;
  if (out.explanation && out.passed) h += `<div class="feedback">${md(out.explanation)}</div>`;
  return h;
}

function timelineHTML(tl) {
  if (!tl) return "";
  let h = `<table class="tl"><tr><th>t (s)</th><th>Session A</th><th>Session B</th></tr>`;
  const cell = e => {
    if (e.kind === "start") return `<span>${esc(e.sql)}</span>`;
    if (e.kind === "wait") return `<span class="waiting">… waiting (step ${e.step} is blocked)</span>`;
    if (e.kind === "stuck") return `<span class="error">${esc(e.note)}</span>`;
    if (e.kind === "done") {
      if (e.error) return `<span class="error">ERROR ${esc(e.error.sqlstate || "")}: ${esc(e.error.message)}</span>${e.error.explanation ? `<div class="res">${esc(e.error.explanation)}</div>` : ""}`;
      let r = `<span class="res">→ ${esc(e.status || "")}${e.ms > 900 ? ` after ${(e.ms / 1000).toFixed(1)} s` : ""}</span>`;
      if (e.columns && e.rows) r += `<div class="res">${e.rows.slice(0, 6).map(row => esc(row.map(v => v === null ? "NULL" : v).join(" | "))).join("<br>")}</div>`;
      return r;
    }
    return "";
  };
  tl.events.forEach(e => {
    if (e.kind === "start") {
      // merge start with an immediately following done of the same step
      const done = tl.events.find(x => x.kind === "done" && x.step === e.step);
      if (done && done.t - e.t < 0.85) { e._merged = done; }
    }
  });
  tl.events.forEach(e => {
    if (e.kind === "done" && tl.events.some(s => s._merged === e)) return;
    let content = cell(e);
    if (e._merged) content += "<br>" + cell(e._merged);
    h += `<tr><td class="t">${e.t.toFixed(2)}</td><td>${e.session === "A" ? content : ""}</td><td>${e.session === "B" ? content : ""}</td></tr>`;
  });
  h += `</table>`;
  if (tl.final) {
    const last = (tl.final.statements || []).filter(s => s.columns).pop();
    if (last) h += `<div class="section"><div class="stitle">Afterwards</div>${gridHTML(last.columns, last.rows)}</div>`;
  }
  return h;
}

function setMarkers(editor, err) {
  const model = editor.getModel();
  if (!err || !err.line) { monaco.editor.setModelMarkers(model, "pg", []); return; }
  const line = Math.min(err.line, model.getLineCount());
  const col = err.col || 1;
  monaco.editor.setModelMarkers(model, "pg", [{ startLineNumber: line, startColumn: col, endLineNumber: line, endColumn: Math.max(col + 1, model.getLineMaxColumn(line)), message: err.message, severity: monaco.MarkerSeverity.Error }]);
}

/* ------------------------------------------------------------------ split panes */
function makeSplit(ws) {
  const left = $(".left", ws), gutter = $(".gutter", ws);
  const saved = localStorage.getItem("dbd.split"); if (saved) left.style.width = saved;
  gutter.onmousedown = e => {
    e.preventDefault();
    const move = ev => { const w = Math.max(240, Math.min(ev.clientX, window.innerWidth - 320)); left.style.width = w + "px"; };
    const up = () => { document.removeEventListener("mousemove", move); document.removeEventListener("mouseup", up); localStorage.setItem("dbd.split", left.style.width); };
    document.addEventListener("mousemove", move); document.addEventListener("mouseup", up);
  };
  const hg = $(".hgutter", ws), bottom = $(".bottom", ws), right = $(".right", ws);
  const hs = localStorage.getItem("dbd.hsplit"); if (hs) bottom.style.height = hs;
  if (hg) hg.onmousedown = e => {
    e.preventDefault();
    const rect = right.getBoundingClientRect();
    const move = ev => { const h = Math.max(34, Math.min(rect.bottom - ev.clientY, rect.height - 80)); bottom.style.height = h + "px"; bottom.classList.remove("collapsed"); };
    const up = () => { document.removeEventListener("mousemove", move); document.removeEventListener("mouseup", up); localStorage.setItem("dbd.hsplit", bottom.style.height); };
    document.addEventListener("mousemove", move); document.addEventListener("mouseup", up);
  };
}

/* ================================================================== router */
let leaveHook = null;
async function route() {
  if (leaveHook) { try { leaveHook(); } catch { } leaveHook = null; }
  disposeEditors();
  const h = location.hash || "#/list";
  const [, page, arg] = h.split("/");
  $$("#top nav a").forEach(a => a.classList.toggle("on", a.dataset.nav === page || (page === "p" && a.dataset.nav === "list") || (page === "mock" && a.dataset.nav === "mocks")));
  if (!examLock || page === "mock") { /* ok */ }
  if (page === "p") return showProblem(decodeURIComponent(arg));
  if (page === "designs") return showList("design");
  if (page === "quick") return showQuick();
  if (page === "mocks") return showMocks();
  if (page === "mock") return showMock(arg);
  if (page === "progress") return showProgress();
  return showList();
}
window.addEventListener("hashchange", route);

/* ------------------------------------------------------------------ list */
const filters = Object.assign({ unit: "", level: "", status: "", kind: "", bookmarked: false, search: "", essential: "" }, JSON.parse(localStorage.getItem("dbd.filters") || "{}"));
async function showList(onlyDesign) {
  view.innerHTML = `<div class="page"><div class="spin">Loading…</div></div>`;
  const d = await api("GET", "/api/exercises");
  UNITS = d.units;
  const page = $(".page");
  const isDesign = onlyDesign === "design";
  page.innerHTML = `
    <h1>${isDesign ? "Design cases" : "Problems"}</h1>
    ${isDesign ? `<p class="muted small" style="max-width:820px">Each case describes an organisation. Identify the entities, relationships and rules yourself and write the full CREATE TABLE script. Your schema is built in an empty PostgreSQL database, inspected through the system catalogues and tested with valid and invalid rows. Automatic checks cannot prove a design correct: compare with the reference design and mark the rubric when you finish.</p>` : ""}
    <div class="filters">
      ${isDesign ? "" : `<label>Unit <select id="f-unit"><option value="">All</option>${Object.entries(UNITS).map(([k, v]) => `<option value="${k}">${k} — ${esc(v)}</option>`).join("")}</select></label>`}
      <label>Difficulty <select id="f-level"><option value="">All</option><option value="basic">Basic</option><option value="intermediate">Intermediate</option><option value="exam">Exam-level</option></select></label>
      <label>Status <select id="f-status"><option value="">All</option><option value="new">Not attempted</option><option value="failed">Failed</option><option value="solved">Solved</option></select></label>
      ${isDesign ? "" : `<label>Type <select id="f-kind"><option value="">All</option>${Object.entries(KIND).filter(([k]) => k !== "design").map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select></label>`}
      <label><input type="checkbox" id="f-bm"> Bookmarked</label>
      <input type="text" id="f-search" placeholder="Search title or topic" style="width:200px">
      <button id="f-mistakes" title="Show the exercises you failed and have not solved since">Revisit mistakes</button>
      <span class="muted small" id="f-count"></span>
    </div>
    <table class="list"><thead><tr><th style="width:18px"></th><th style="width:74px">ID</th><th>Title</th><th>Topic</th><th style="width:100px">Difficulty</th><th style="width:110px">Type</th><th style="width:70px">Attempts</th><th style="width:18px"></th></tr></thead><tbody id="rows"></tbody></table>`;
  const bind = (id, key, prop = "value") => { const el = $(id); if (!el) return; el[prop] = filters[key]; el.oninput = () => { filters[key] = el[prop]; localStorage.setItem("dbd.filters", JSON.stringify(filters)); draw(); }; };
  bind("#f-unit", "unit"); bind("#f-level", "level"); bind("#f-status", "status"); bind("#f-kind", "kind"); bind("#f-bm", "bookmarked", "checked"); bind("#f-search", "search");
  $("#f-mistakes").onclick = () => { filters.status = "failed"; $("#f-status").value = "failed"; localStorage.setItem("dbd.filters", JSON.stringify(filters)); draw(); };
  function draw() {
    const s = filters.search.toLowerCase();
    const items = d.items.filter(e => (isDesign ? e.kind === "design" : e.kind !== "design")
      && (isDesign || !filters.unit || String(e.unit) === filters.unit) && (!filters.level || e.level === filters.level)
      && (!filters.status || e.status === filters.status) && (isDesign || !filters.kind || e.kind === filters.kind)
      && (!filters.bookmarked || e.bookmarked) && (!s || (e.title + " " + (e.topic || "") + " " + e.id).toLowerCase().includes(s)));
    let lastUnit = null, h = "";
    items.forEach(e => {
      if (!isDesign && e.unit !== lastUnit) { lastUnit = e.unit; h += `<tr class="unitrow"><td colspan="8">Unit ${e.unit} — ${esc(UNITS[e.unit] || "")}</td></tr>`; }
      h += `<tr class="row" data-id="${esc(e.id)}"><td><span class="dot ${e.status}" title="${e.status}"></span></td><td class="mono small">${esc(e.id)}</td><td>${esc(e.title)}${e.essential === false ? ` <span class="muted small">(complementary)</span>` : ""}</td><td class="muted small">${esc(e.topic || "")}</td><td class="lvl ${e.level}">${LEVEL[e.level]}</td><td class="muted small">${KIND[e.kind] || e.kind}</td><td class="small">${e.attempts || ""}</td><td>${e.bookmarked ? `<span class="star">★</span>` : ""}</td></tr>`;
    });
    $("#rows").innerHTML = h || `<tr><td colspan="8" class="muted">No exercises match these filters.</td></tr>`;
    $("#f-count").textContent = `${items.length} shown`;
    $$("#rows tr.row").forEach(tr => tr.onclick = () => location.hash = "#/p/" + tr.dataset.id);
  }
  draw();
}

/* ------------------------------------------------------------------ problem workspace */
async function showProblem(id, mockCtx) {
  view.innerHTML = `<div class="page"><div class="spin">Loading…</div></div>`;
  const ex = await api("GET", `/api/exercise/${encodeURIComponent(id)}`);
  if (ex.internal_error) { view.innerHTML = `<div class="page">${esc(ex.internal_error)}</div>`; return; }
  currentSchema = ex.schema || null;
  const q = quickState();
  let leftTop = "";
  if (q && q.ids.includes(ex.id)) {
    const i = q.ids.indexOf(ex.id);
    q.i = i; localStorage.setItem("dbd.quick", JSON.stringify(q));
    ex.prev = i > 0 ? q.ids[i - 1] : null;
    ex.next = i + 1 < q.ids.length ? q.ids[i + 1] : null;
    leftTop = `<div class="small muted">Quick round · ${i + 1} / ${q.ids.length} · <a href="#/quick">round</a></div>`;
  }
  buildWorkspace(ex, { container: view, leftTop });
}

function quickState() {
  try { return JSON.parse(localStorage.getItem("dbd.quick") || "null"); } catch { return null; }
}

async function showQuick() {
  const q = quickState();
  view.innerHTML = `<div class="page">
    <h1>Quick round</h1>
    <p>Problems in random order, the most useful first: exam level, not solved yet or failed before, and the Unit 8 multiple-choice questions.
    Basic-level problems and Units 10 and 11 are left out. Prev / Next follow the round.</p>
    <p><label><input type="checkbox" id="qdes"> Include design cases (slow)</label></p>
    <p><button id="qnew" class="primary">Start a new round</button>
    ${q && q.ids.length ? ` <button id="qgo">Continue (${(q.i || 0) + 1} / ${q.ids.length})</button>` : ""}</p>
    ${q && q.ids.length ? `<h2>Current round</h2><ol class="small">${q.ids.map((id, k) => `<li${k === (q.i || 0) ? ' class="pass"' : ""}><a href="#/p/${id}">${esc(id)}</a> ${esc((q.titles || {})[id] || "")}</li>`).join("")}</ol>` : ""}
  </div>`;
  $("#qnew").onclick = async () => {
    const d = await api("GET", `/api/quick?include_designs=${$("#qdes").checked}`);
    localStorage.setItem("dbd.quick", JSON.stringify({ ids: d.ids, titles: d.titles, i: 0 }));
    location.hash = "#/p/" + d.ids[0];
  };
  if ($("#qgo")) $("#qgo").onclick = () => { location.hash = "#/p/" + q.ids[q.i || 0]; };
}

function buildWorkspace(ex, opts) {
  const mock = opts.mock;                 // {settings, getAnswer, setAnswer}
  const st = ex.state || {};
  const isChoice = ex.kind === "choice", isText = ex.kind === "text", isDesign = ex.kind === "design", isTx = ex.kind === "tx";
  const exam = !!mock;
  const container = opts.container;
  container.innerHTML = `
  <div class="ws">
    <div class="left"><div class="prob">
      ${opts.leftTop || ""}
      <div class="head"><h1>${esc(ex.title)}</h1>
        ${exam ? "" : `<button class="mini" id="bm" title="Bookmark">${st.bookmarked ? "★" : "☆"}</button>
        <span class="nav"><button class="mini" id="prev" ${ex.prev ? "" : "disabled"}>‹ Prev</button><button class="mini" id="next" ${ex.next ? "" : "disabled"}>Next ›</button></span>`}
      </div>
      <div class="meta">${esc(ex.id)} · Unit ${ex.unit} — ${esc(UNITS[ex.unit] || "")}${ex.topic ? " · " + esc(ex.topic) : ""} · ${LEVEL[ex.level]} · ${KIND[ex.kind]}${ex.essential === false ? " · complementary" : ""}${exam ? "" : (st.status ? ` · <span class="${st.status === "solved" ? "pass" : st.status === "failed" ? "fail" : ""}">${st.status}</span>` : "")}</div>
      <div class="md" id="statement">${md(ex.statement)}</div>
      ${ex.deliverable ? `<div class="section"><div class="stitle">What to hand in</div><div class="md">${md(ex.deliverable)}</div></div>` : ""}
      ${ex.columns ? `<div class="section"><div class="stitle">Expected output</div><table class="expect"><tr><td class="muted">Columns</td><td>${ex.columns.map(c => `<code>${esc(c)}</code>`).join(", ")}</td></tr>${ex.order ? `<tr><td class="muted">Order</td><td>${md(ex.order).replace(/^<p>|<\/p>$/g, "")}</td></tr>` : `<tr><td class="muted">Order</td><td>Any order.</td></tr>`}</table></div>` : ""}
      ${isTx && ex.predict ? `<div class="section"><div class="stitle">Your prediction</div><div class="md">${md(ex.predict.question)}</div><div class="opts" id="predict">${ex.predict.options.map((o, i) => `<label><input type="radio" name="pred" value="${i}" ${st.prediction === i ? "checked" : ""}>${md(o).replace(/^<p>|<\/p>$/g, "")}</label>`).join("")}</div></div>` : ""}
      ${isTx ? `<div class="section"><div class="stitle">How to write a timeline</div><div class="small muted">Each step starts with <code>A:</code> or <code>B:</code>, the session that runs it. A and B are two separate connections to the same fresh database. Steps run in order; a step that has to wait for a lock is shown as waiting, and the next step starts anyway.</div></div>` : ""}
      ${ex.schema && !exam ? `<div class="section" id="schema-sec"><div class="stitle toggle">Schema</div><div class="sbody">${schemaHTML(ex.schema, ex.dataset)}</div></div>` : ""}
      ${!exam && ex.hint_count ? `<div class="section" id="hints-sec"><div class="stitle">Hints</div><div id="hints"></div><button id="hintbtn" class="mini">Show hint 1 of ${ex.hint_count}</button></div>` : ""}
      ${!exam ? `<div class="section"><div class="stitle">Solution</div><button id="solbtn" class="mini">Show solution</button><div id="sol"></div></div>` : ""}
    </div></div>
    <div class="gutter"></div>
    <div class="right">
      ${isChoice ? `<div class="toolbar">Choose ${ex.multi ? "all that apply" : "one answer"}<div class="spacer"></div></div><div class="out" style="padding:14px 18px;overflow:auto;flex:1"><div class="opts" id="opts">${ex.options.map((o, i) => `<label><input type="${ex.multi ? "checkbox" : "radio"}" name="opt" value="${i}">${md(o).replace(/^<p>|<\/p>$/g, "")}</label>`).join("")}</div></div>`
      : `<div class="toolbar"><span>${isTx ? "Timeline — PostgreSQL 18" : isText ? "Your answer (free text)" : "PostgreSQL 18"}</span><div class="spacer"></div>${ex.starter ? `<button class="mini" id="reset" title="Restore the starting code">Reset</button>` : ""}<span><kbd>Ctrl</kbd>+<kbd>Enter</kbd> run · <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Enter</kbd> submit</span></div><div id="editor"></div>`}
      ${isChoice ? "" : `<div class="hgutter"></div>`}
      <div class="bottom" ${isChoice ? `style="height:45%"` : ""}>
        <div class="bar">
          <span class="tab on" data-tab="result">${isText ? "Model answer" : "Result"}</span>
          ${isText || isChoice ? "" : `<span class="tab" data-tab="tests">Tests</span>`}
          ${isDesign ? `<span class="tab" data-tab="er">Schema &amp; ER</span><span class="tab" data-tab="checks">Checks</span>` : ""}
          <span class="spacer"></span>
          <span class="muted small" id="busy"></span>
          ${!isChoice && !isText && !(mock && mock.settings && mock.settings.noExecution) ? `<button id="run">Run Code</button>` : ""}
          ${exam ? "" : (isText ? `<button id="model" class="primary">Show model answer</button>` : `<button id="submit" class="primary">Submit Code</button>`)}
          <button class="mini" id="collapse" title="Collapse or expand">▾</button>
        </div>
        <div class="out" data-pane="result"><span class="muted small">${isChoice ? "Select an answer and submit." : isText ? "Write your answer, then compare it with the model answer." : (isDesign ? "Run builds your schema in an empty database. Submit runs the checks." : "Run executes your SQL on a fresh copy of the sample data. Submit checks it against the requirements, including hidden datasets.")}</span></div>
        <div class="out hidden" data-pane="tests"></div>
        <div class="out hidden" data-pane="er"></div>
        <div class="out hidden" data-pane="checks"></div>
      </div>
    </div>
  </div>`;
  const ws = $(".ws", container);
  makeSplit(ws);
  colorize(ws);
  $$(".stitle.toggle", ws).forEach(t => t.onclick = () => t.parentElement.classList.toggle("closed"));

  // tabs
  const showTab = name => { $$(".bar .tab", ws).forEach(t => t.classList.toggle("on", t.dataset.tab === name)); $$(".out[data-pane]", ws).forEach(p => p.classList.toggle("hidden", p.dataset.pane !== name)); $(".bottom", ws).classList.remove("collapsed"); };
  $$(".bar .tab", ws).forEach(t => t.onclick = () => showTab(t.dataset.tab));
  $("#collapse", ws).onclick = () => $(".bottom", ws).classList.toggle("collapsed");
  const pane = n => $(`.out[data-pane="${n}"]`, ws);

  // editor
  let editor = null;
  if (!isChoice) {
    const initial = mock ? (mock.getAnswer().sql ?? ex.starter ?? "") : (st.draft ?? ex.starter ?? "");
    editor = makeEditor($("#editor", ws), initial, { wrap: isText, language: isText ? "plaintext" : "pgsql" });
    let t = null;
    editor.onDidChangeModelContent(() => {
      clearTimeout(t);
      t = setTimeout(() => {
        if (mock) mock.setAnswer({ sql: editor.getValue() });
        else api("POST", `/api/exercise/${ex.id}/draft`, { sql: editor.getValue() });
      }, 700);
    });
    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => $("#run", ws) && $("#run", ws).click());
    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyMod.Shift | monaco.KeyCode.Enter, () => $("#submit", ws) && $("#submit", ws).click());
    if ($("#reset", ws)) $("#reset", ws).onclick = () => { if (confirm("Replace your code with the starting code?")) editor.setValue(ex.starter || ""); };
    setTimeout(() => editor.focus(), 50);
  }
  if (isChoice && mock) {
    const a = mock.getAnswer().answer || [];
    $$("#opts input", ws).forEach(i => { i.checked = a.includes(+i.value); i.onchange = () => mock.setAnswer({ answer: $$("#opts input:checked", ws).map(x => +x.value) }); });
  }
  if (isTx && mock) {
    const p = mock.getAnswer().prediction;
    $$("#predict input", ws).forEach(i => { i.checked = p === +i.value; i.onchange = () => mock.setAnswer({ prediction: +i.value }); });
  }
  const prediction = () => { const r = $("#predict input:checked", ws); return r ? +r.value : null; };

  // navigation, bookmark
  if (!exam) {
    $("#prev", ws).onclick = () => ex.prev && (location.hash = "#/p/" + ex.prev);
    $("#next", ws).onclick = () => ex.next && (location.hash = "#/p/" + ex.next);
    $("#bm", ws).onclick = async () => { st.bookmarked = !st.bookmarked; $("#bm", ws).textContent = st.bookmarked ? "★" : "☆"; await api("POST", `/api/exercise/${ex.id}/bookmark`, { on: st.bookmarked }); };
    let shown = 0;
    const hintbtn = $("#hintbtn", ws);
    const showHint = async n => { const h = await api("GET", `/api/exercise/${ex.id}/hint/${n}`); $("#hints", ws).insertAdjacentHTML("beforeend", `<div class="hintbox"><strong>Hint ${n}.</strong> ${md(h.text).replace(/^<p>|<\/p>$/g, "")}</div>`); shown = n; if (hintbtn) { if (n >= ex.hint_count) hintbtn.classList.add("hidden"); else hintbtn.textContent = `Show hint ${n + 1} of ${ex.hint_count}`; } colorize(ws); };
    if (hintbtn) hintbtn.onclick = () => showHint(shown + 1);
    if (st.hints_used) (async () => { for (let n = 1; n <= st.hints_used; n++) await showHint(n); })();
    $("#solbtn", ws).onclick = async () => {
      if (!st.solution_seen && !confirm("Show the full solution? Try the hints first if you have not.")) return;
      const s = await api("GET", `/api/exercise/${ex.id}/solution`);
      st.solution_seen = true;
      $("#solbtn", ws).classList.add("hidden");
      $("#sol", ws).innerHTML = solutionHTML(ex, s);
      colorize(ws);
      if (isDesign && s.rubric) bindRubric(ex, s.rubric, st.rubric);
    };
  }

  // run
  const busy = on => { $("#busy", ws).textContent = on ? "Running…" : ""; $$(".bar button", ws).forEach(b => { if (b.id !== "collapse") b.disabled = on; }); };
  const runBtn = $("#run", ws);
  if (runBtn) runBtn.onclick = async () => {
    busy(true); showTab("result");
    pane("result").innerHTML = `<div class="spin">Running on a fresh copy of the sample data…</div>`;
    const out = await api("POST", `/api/run/${ex.id}`, { sql: editor.getValue() });
    busy(false);
    if (out.internal_error) { pane("result").innerHTML = errorHTML({ message: out.internal_error }); return; }
    if (out.timeline) { pane("result").innerHTML = timelineHTML(out.timeline); return; }
    pane("result").innerHTML = resultHTML(out.result, out.ms);
    bindShowGrid(pane("result"), out.result);
    setMarkers(editor, out.result.error);
    if (isDesign) { renderER(pane("er"), out); }
  };

  // submit
  const subBtn = $("#submit", ws);
  if (subBtn) subBtn.onclick = async () => {
    const body = { sql: editor ? editor.getValue() : "" };
    if (isChoice) { body.answer = $$("#opts input:checked", ws).map(x => +x.value); if (!body.answer.length) { pane("result").innerHTML = `<span class="muted">Choose an answer first.</span>`; return; } }
    if (isTx && ex.predict) { body.prediction = prediction(); if (body.prediction === null) { showTab("result"); pane("result").innerHTML = `<div class="status bad">Make a prediction first (left panel).</div>`; return; } }
    if (isDesign && ws._mapping) body.mapping = ws._mapping;
    busy(true);
    const target = isChoice ? "result" : (isDesign ? "checks" : "tests");
    showTab(target);
    pane(target).innerHTML = `<div class="spin">${isDesign ? "Building your schema and testing it…" : "Checking against the sample data and hidden datasets…"}</div>`;
    const out = await api("POST", `/api/submit/${ex.id}`, body);
    busy(false);
    if (out.internal_error) { pane(target).innerHTML = errorHTML({ message: out.internal_error }); return; }
    if (isDesign) { renderDesign(ws, ex, out.design, pane); return; }
    let h = testsHTML(out);
    if (out.timeline) h += `<div class="section"><div class="stitle">What happened</div>${timelineHTML(out.timeline)}</div>`;
    pane(target).innerHTML = h;
    if (out.result && !isChoice) { pane("result").innerHTML = resultHTML(out.result); bindShowGrid(pane("result"), out.result); }
    if (editor && out.error) setMarkers(editor, out.error); else if (editor) setMarkers(editor, null);
    colorize(pane(target));
  };

  // written answers
  const modelBtn = $("#model", ws);
  if (modelBtn) modelBtn.onclick = async () => {
    const s = await api("GET", `/api/exercise/${ex.id}/solution`);
    showTab("result");
    pane("result").innerHTML = `<div class="md">${md(s.solution)}</div>${s.explanation ? `<div class="md">${md(s.explanation)}</div>` : ""}
      <div style="margin-top:10px">Did your answer cover the same points? <button id="selfyes" class="mini">Yes</button> <button id="selfno" class="mini">Not fully</button> <span id="selfres" class="small"></span></div>`;
    colorize(pane("result"));
    const mark = async ok => { const r = await api("POST", `/api/submit/${ex.id}`, { sql: editor.getValue(), self_mark: ok }); $("#selfres", ws).innerHTML = ok ? `<span class="pass">Marked as solved.</span>` : `<span class="fail">Marked for review.</span>`; };
    $("#selfyes", ws).onclick = () => mark(true); $("#selfno", ws).onclick = () => mark(false);
  };
  return { editor, ws };
}

function bindShowGrid(el, res) {
  $$("[data-showgrid]", el).forEach(a => a.onclick = e => { e.preventDefault(); const s = res.statements[+a.dataset.showgrid]; modal(`Result of line ${s.line}`, gridHTML(s.columns, s.rows, s.truncated)); });
}

function solutionHTML(ex, s) {
  let h = `<div class="solbox">`;
  if (ex.kind === "choice") h += `<p><strong>Answer:</strong> ${s.answer.map(i => md(ex.options[i]).replace(/^<p>|<\/p>$/g, "")).join("; ")}</p>`;
  else if (ex.kind === "text") h += `<div class="md">${md(s.solution)}</div>`;
  else if (s.solution) h += `<pre><code>${esc(s.solution)}</code></pre>`;
  if (s.predict_answer != null && ex.predict) h += `<p><strong>What happens:</strong> ${md(ex.predict.options[s.predict_answer]).replace(/^<p>|<\/p>$/g, "")}</p>`;
  if (s.explanation) h += `<div class="md">${md(s.explanation)}</div>`;
  if (s.mistakes && s.mistakes.length) h += `<div class="md"><strong>Common mistakes</strong><ul>${s.mistakes.map(m => `<li>${md(m).replace(/^<p>|<\/p>$/g, "")}</li>`).join("")}</ul></div>`;
  if (s.alternatives && s.alternatives.length) h += `<div><strong>Other valid answers</strong>${s.alternatives.map(a => `<pre><code>${esc(a)}</code></pre>`).join("")}</div>`;
  if (s.ref) h += `<div class="small muted">Course material: ${esc(s.ref)}</div>`;
  if (s.rubric) h += `<div class="section"><div class="stitle">Self-assessment rubric</div><div class="small muted">Tick what your design achieves. Half marks count as half. This is a practice rubric, not the official marking sheet.</div><div class="rubric" id="rubric"></div><div id="rubric-score" class="small"></div></div>`;
  return h + `</div>`;
}

function bindRubric(ex, rubric, saved, onChange) {
  const el = $("#rubric");
  if (!el) return;
  el.innerHTML = rubric.map((r, i) => `<label><select data-i="${i}"><option value="0">—</option><option value="0.5">½</option><option value="1">✓</option></select><span>${md(r).replace(/^<p>|<\/p>$/g, "")}</span></label>`).join("");
  const sels = $$("select", el);
  if (saved) sels.forEach((s, i) => s.value = String(saved[i] ?? 0));
  const upd = async () => {
    const ticks = sels.map(s => parseFloat(s.value));
    const sum = ticks.reduce((a, b) => a + b, 0);
    $("#rubric-score").textContent = `Self-assessed: ${sum} / ${rubric.length} (≈ ${(10 * sum / rubric.length).toFixed(1)} / 10, practice estimate)`;
    if (onChange) onChange(ticks); else await api("POST", `/api/exercise/${ex.id}/rubric`, { ticks });
  };
  sels.forEach(s => s.onchange = upd);
  upd();
}

/* ------------------------------------------------------------------ design results */
let merCount = 0;
async function renderMermaid(el, code) {
  if (!code) { el.innerHTML = `<span class="muted">No tables yet.</span>`; return; }
  try {
    mermaid.initialize({ startOnLoad: false, theme: "neutral", er: { useMaxWidth: false }, securityLevel: "strict" });
    const { svg } = await mermaid.render("mer" + (++merCount), code);
    el.innerHTML = svg;
  } catch (e) { el.innerHTML = `<pre>${esc(code)}</pre>`; }
}
function renderER(el, out) {
  el.innerHTML = `<div class="small muted" style="margin-bottom:6px">Generated from the catalogue of the schema you ran. Crow's feet: <code>|o</code> optional, <code>||</code> mandatory, <code>o{</code> many.</div><div class="er" id="erbox"></div><div class="section"><div class="stitle toggle">Tables as PostgreSQL sees them</div><div class="sbody">${schemaHTML(out.schema)}</div></div>`;
  renderMermaid($("#erbox", el), out.er);
  $$(".stitle.toggle", el).forEach(t => t.onclick = () => t.parentElement.classList.toggle("closed"));
}
function renderDesign(ws, ex, d, pane) {
  pane("result").innerHTML = (d.error ? `<div class="status bad">Your script stopped at an error. The checks below use the tables created before it.</div>` + errorHTML(d.error) : `<div class="status ok">Script ran: ${d.statements} statement(s).</div>`);
  renderER(pane("er"), { schema: d.schema, er: d.er });
  const icon = s => ({ pass: `<span class="pass">PASS</span>`, fail: `<span class="fail">FAIL</span>`, warn: `<span class="warn">NOTE</span>`, skip: `<span class="skip">N/A&nbsp;</span>`, manual: `<span class="skip">REVIEW</span>` }[s] || s);
  const trust = t => ({ auto: "", partial: ` <span class="muted small">(partial check)</span>` }[t] || "");
  const opts = d.mapping_options;
  let h = `<div class="status ${d.auto_score.passed === d.auto_score.total && d.auto_score.total ? "ok" : "bad"}">Automatic checks: ${d.auto_score.passed}/${d.auto_score.total} passed</div>
    <div class="small muted" style="margin-bottom:8px">PASS/FAIL lines were tested against your real database (catalogue reads and inserts that must be refused or accepted). N/A means the check could not run with your design, usually because a concept is not mapped. REVIEW lines need your judgement: use the rubric under <em>Show solution</em>.</div>
    <table class="checks">${d.checks.map(c => `<tr><td class="st">${icon(c.status)}</td><td>${esc(c.label)}${trust(c.trust)}${c.detail ? `<div class="small muted">${esc(c.detail)}</div>` : ""}${c.status === "fail" && c.why ? `<div class="small">${md(c.why).replace(/^<p>|<\/p>$/g, "")}</div>` : ""}</td></tr>`).join("")}</table>
    <div class="section"><div class="stitle">Course conventions</div><table class="checks">${d.conventions.map(c => `<tr><td class="st">${icon(c.status)}</td><td>${esc(c.label)}${c.detail ? `<div class="small muted">${esc(c.detail)}</div>` : ""}</td></tr>`).join("")}</table></div>
    <div class="section"><div class="stitle toggle">How your names were matched to the case</div><div class="sbody">
      <div class="small muted">Names were matched automatically. If a concept is matched to the wrong table or column, correct it and re-run the checks.</div>
      <table class="mapping">${opts.concepts.map(c => {
        const cur = d.mapping[c.key];
        let sel;
        if (c.kind === "entity") sel = `<select data-key="${esc(c.key)}"><option value="">(none)</option>${opts.tables.map(t => `<option ${t === cur ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
        else { const tname = d.mapping[c.entity]; const cols = (tname && opts.columns[tname]) || []; sel = `<select data-key="${esc(c.key)}"><option value="">(none)</option>${cols.map(t => `<option ${t === cur ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`; }
        return `<tr><td>${c.kind === "attr" ? "&nbsp;&nbsp;&nbsp;" : ""}${esc(c.label)}</td><td>${sel}</td></tr>`;
      }).join("")}</table>
      <button class="mini" id="remap">Re-run checks with this mapping</button></div></div>`;
  pane("checks").innerHTML = h;
  $$(".stitle.toggle", pane("checks")).forEach(t => t.onclick = () => t.parentElement.classList.toggle("closed"));
  $("#remap", ws).onclick = () => {
    const m = {}; $$(".mapping select", ws).forEach(s => m[s.dataset.key] = s.value || null);
    ws._mapping = m; $("#submit", ws).click();
  };
}

/* ------------------------------------------------------------------ mocks */
async function showMocks() {
  view.innerHTML = `<div class="page"><div class="spin">Loading…</div></div>`;
  const d = await api("GET", "/api/mocks");
  $(".page").innerHTML = `<h1>Mock exams</h1>
    <p class="muted small" style="max-width:820px">Practice exams in the format of the mid-semester exam and the final: Part I is several questions on one database, Part II is a design case written from scratch. They are not official exams. Grades are an estimated practice rubric: Part I from automatic tests, Part II from automatic checks plus your self-assessment against the reference design.</p>
    <table class="list"><thead><tr><th>Exam</th><th>Part I</th><th>Time</th><th>Status</th></tr></thead><tbody>
    ${d.items.map(m => `<tr class="row" data-id="${m.id}"><td><strong>${esc(m.title)}</strong><div class="small muted">${esc(m.summary || "")}</div></td><td class="small">${m.questions} questions + design case</td><td class="small">${m.minutes} min</td><td class="small">${m.state.finished ? `Finished · <strong>${m.state.score}</strong> / 10 (estimate)` : m.state.started_at ? "In progress" : "Not started"}</td></tr>`).join("")}
    </tbody></table>`;
  $$("tr.row").forEach(tr => tr.onclick = () => location.hash = "#/mock/" + tr.dataset.id);
}

async function showMock(id) {
  view.innerHTML = `<div class="page"><div class="spin">Loading…</div></div>`;
  const m = await api("GET", `/api/mock/${id}`);
  const st = m.state || {};
  if (st.finished) return showMockResult(m, st);
  if (!st.started_at) {
    $(".page").innerHTML = `<h1>${esc(m.title)}</h1><div class="md" style="max-width:820px">${md(m.intro || "")}</div>
      <div class="section" style="max-width:820px"><div class="stitle">Exam settings</div>
      <label style="display:block"><input type="checkbox" id="s-timer" checked> Countdown timer (${m.minutes} minutes)</label>
      <label style="display:block"><input type="checkbox" id="s-exec" checked> Allow running SQL (untick to practise as on paper)</label>
      <label style="display:block"><input type="checkbox" id="s-ac"> Allow autocomplete</label>
      <label style="display:block"><input type="checkbox" id="s-ref" checked> Allow the final SQL reference sheet</label>
      <p class="small muted">Hints, solutions and test results stay hidden until you finish. Answers are saved automatically as you type.</p>
      <button class="primary" id="start">Start exam</button></div>`;
    $("#start").onclick = async () => {
      const settingsM = { timer: $("#s-timer").checked, noExecution: !$("#s-exec").checked, noAutocomplete: !$("#s-ac").checked, refSheet: $("#s-ref").checked };
      await api("POST", `/api/mock/${id}/save`, { answers: {}, started_at: Date.now() / 1000, settings: settingsM });
      showMock(id);
    };
    return;
  }
  const s = st.settings || {};
  examLock = { noAutocomplete: s.noAutocomplete };
  $("#refsheet").classList.toggle("hidden", s.refSheet === false);
  const answers = st.answers || {};
  const saveAnswers = debounce(() => api("POST", `/api/mock/${id}/save`, { answers }), 600);
  // timer
  const clock = $("#examclock");
  let timerH = null;
  if (s.timer) {
    clock.classList.remove("hidden");
    const end = st.started_at * 1000 + m.minutes * 60000;
    const tick = () => {
      const left = Math.max(0, end - Date.now());
      const mm = Math.floor(left / 60000), ss = Math.floor(left / 1000) % 60;
      clock.textContent = `${mm}:${String(ss).padStart(2, "0")}`;
      clock.classList.toggle("low", left < 10 * 60000);
      if (left <= 0) { clearInterval(timerH); alert("Time is up. Your answers will be submitted."); finish(); }
    };
    tick(); timerH = setInterval(tick, 1000);
  }
  leaveHook = () => { clearInterval(timerH); clock.classList.add("hidden"); examLock = null; $("#refsheet").classList.remove("hidden"); applyEditorOptions(); };
  const items = m.part1.map((q, i) => ({ label: `Q${i + 1}`, ex: q })).concat([{ label: "Part II", ex: Object.assign({ kind: "design", unit: 5, level: "exam", id: m.part2.id }, m.part2) }]);
  let cur = 0;
  async function finish() {
    clearInterval(timerH);
    view.innerHTML = `<div class="page"><div class="spin">Correcting your exam. Each answer runs against the sample data and the hidden datasets…</div></div>`;
    const res = await api("POST", `/api/mock/${id}/finish`, { answers });
    if (leaveHook) { leaveHook(); leaveHook = null; }
    showMockResult(m, res);
  }
  function draw() {
    disposeEditors();
    const it = items[cur];
    const key = cur < m.part1.length ? it.ex.id : "part2";
    currentSchema = cur < m.part1.length ? m.schema : null;
    const nav = `<div class="qnav">${items.map((x, i) => { const k = i < m.part1.length ? x.ex.id : "part2"; const a = answers[k] || {}; const done = (a.sql && a.sql.trim()) || (a.answer && a.answer.length); return `<button class="${i === cur ? "on" : ""} ${done ? "done" : ""}" data-i="${i}">${x.label}</button>`; }).join("")}<span style="flex:1"></span><button id="finish" class="primary">Finish and correct</button></div>
      ${cur < m.part1.length ? `${m.context ? `<div class="md small">${md(m.context)}</div>` : ""}<div class="section" id="schema-sec"><div class="stitle toggle">Schema</div><div class="sbody">${schemaHTML(m.schema, m.dataset)}</div></div>` : ""}`;
    const ex = Object.assign({}, it.ex, { state: {} });
    buildWorkspace(ex, {
      container: view, leftTop: nav,
      mock: { settings: s, getAnswer: () => answers[key] || {}, setAnswer: v => { answers[key] = Object.assign(answers[key] || {}, v); saveAnswers(); } }
    });
    // move schema below the statement for readability
    const sec = $("#schema-sec"); if (sec) $(".prob").appendChild(sec);
    $$(".qnav button[data-i]").forEach(b => b.onclick = () => { cur = +b.dataset.i; draw(); });
    $("#finish").onclick = () => { if (confirm("Finish the exam and see the correction?")) finish(); };
    $$(".stitle.toggle").forEach(t => t.onclick = () => t.parentElement.classList.toggle("closed"));
  }
  draw();
}

function showMockResult(m, r) {
  view.innerHTML = `<div class="page"></div>`;
  const p = $(".page");
  const d = r.part2.design;
  p.innerHTML = `<h1>${esc(m.title)} — correction</h1>
    <div class="score">Estimated grade: <span id="total">${r.score}</span> / 10</div>
    <div class="small muted" style="max-width:860px">This is an estimated practice rubric, not an official one. Part I: full points when every test passes; otherwise up to 60 % of the question in proportion to the tests passed, and a small amount for an answer that does not run. Part II: half from the automatic checks and, once you mark it, half from your self-assessment against the reference design.</div>
    <h2>Part I — ${r.part1_points} / 5</h2>
    ${r.part1.map((q, i) => `<div class="card-row"><strong>Q${i + 1}. ${esc(q.title)}</strong> — ${q.points} / ${q.max}
      <div style="display:flex;gap:16px;flex-wrap:wrap"><div style="flex:1;min-width:320px"><div class="stitle small muted">Your answer</div><pre><code>${esc((r.answers[q.id] || {}).sql || (r.answers[q.id] || {}).answer || "(blank)")}</code></pre>${testsHTML(q.result)}</div>
      <div style="flex:1;min-width:320px"><div class="stitle small muted">Reference solution</div><pre><code>${esc(q.solution || "")}</code></pre><div class="md small">${md(q.explanation || "")}</div>${q.mistakes && q.mistakes.length ? `<div class="md small"><strong>Common mistakes</strong><ul>${q.mistakes.map(x => `<li>${md(x).replace(/^<p>|<\/p>$/g, "")}</li>`).join("")}</ul></div>` : ""}</div></div></div>`).join("")}
    <h2>Part II — design case</h2>
    <div>Automatic checks: ${d ? `${d.auto_score.passed}/${d.auto_score.total} → ${r.part2.auto_points} / 5` : "no answer"}</div>
    <div id="p2"></div>
    <div class="section"><div class="stitle">Reference design (one valid answer among several)</div><pre><code>${esc(r.part2.reference)}</code></pre><div class="md">${md(r.part2.explanation || "")}</div></div>
    <div class="section"><div class="stitle">Self-assessment rubric</div><div class="small muted">Compare your design with the reference and the case. ✓ achieved, ½ partly, — not achieved.</div><div class="rubric" id="rubric"></div><div id="rubric-score" class="small"></div></div>
    <p><button id="again">Retake this exam</button></p>`;
  colorize(p);
  if (d) {
    const holder = $("#p2");
    holder.innerHTML = `<div class="er" id="er2"></div><table class="checks">${d.checks.map(c => `<tr><td class="st ${c.status === "pass" ? "pass" : c.status === "fail" ? "fail" : "skip"}">${c.status.toUpperCase()}</td><td>${esc(c.label)}${c.detail ? `<div class="small muted">${esc(c.detail)}</div>` : ""}${c.status === "fail" && c.why ? `<div class="small">${esc(c.why)}</div>` : ""}</td></tr>`).join("")}</table>`;
    renderMermaid($("#er2"), d.er);
  }
  if (r.part2.rubric) bindRubric(null, r.part2.rubric, r.part2.ticks, async ticks => {
    const res = await api("POST", `/api/mock/${m.id}/rubric`, { ticks });
    if (res.score != null) $("#total").textContent = res.score;
  });
  $("#again").onclick = async () => { if (confirm("Start this exam again? Your previous answers will be cleared.")) { await api("POST", `/api/mock/${m.id}/reset`); showMock(m.id); } };
}

function debounce(fn, ms) { let t; return () => { clearTimeout(t); t = setTimeout(fn, ms); }; }

/* ------------------------------------------------------------------ progress */
async function showProgress() {
  view.innerHTML = `<div class="page"><div class="spin">Loading…</div></div>`;
  const [d, l] = await Promise.all([api("GET", "/api/progress"), api("GET", "/api/exercises")]);
  UNITS = l.units;
  const bar = (a, b) => `<span class="bar-outer"><span class="bar-inner" style="width:${b ? Math.round(100 * a / b) : 0}%;display:block"></span></span>`;
  $(".page").innerHTML = `<h1>Progress</h1>
    <table class="list" style="max-width:900px"><thead><tr><th>Unit</th><th>Solved</th><th></th><th>Failed</th><th>Attempted</th></tr></thead><tbody>
    ${Object.entries(d.by_unit).map(([u, v]) => `<tr class="row" data-unit="${u}"><td>${u} — ${esc(UNITS[u] || "")}</td><td>${v.solved} / ${v.total}</td><td>${bar(v.solved, v.total)}</td><td class="${v.failed ? "fail" : ""}">${v.failed || ""}</td><td>${v.attempted}</td></tr>`).join("")}
    </tbody></table>
    <h2>Weak areas</h2>
    ${d.weak.length ? `<ul>${d.weak.map(w => `<li>${esc(w)} — ${d.by_topic[w].failed} unsolved failure(s)</li>`).join("")}</ul>` : `<p class="muted">Nothing failed and unsolved yet.</p>`}
    ${d.suggestions.length ? `<h2>Suggested next</h2><ul>${d.suggestions.map(s => `<li><a href="#/p/${s.id}">${esc(s.id)} — ${esc(s.title)}</a> <span class="muted small">${esc(s.topic)}</span></li>`).join("")}</ul>` : ""}
    <p><a href="#/list" id="revisit">Revisit my mistakes →</a></p>
    <h2>Mock exams</h2>
    ${d.mocks.filter(x => x.finished).length ? `<ul>${d.mocks.filter(x => x.finished).map(x => `<li><a href="#/mock/${x.id}">${esc(x.id)}</a>: ${x.score} / 10 (estimate)</li>`).join("")}</ul>` : `<p class="muted">No mock exam finished yet.</p>`}`;
  $("#revisit").onclick = () => { filters.status = "failed"; filters.unit = ""; localStorage.setItem("dbd.filters", JSON.stringify(filters)); };
  $$("tr.row[data-unit]").forEach(tr => tr.onclick = () => { filters.unit = tr.dataset.unit; filters.status = ""; localStorage.setItem("dbd.filters", JSON.stringify(filters)); location.hash = "#/list"; });
}

/* ------------------------------------------------------------------ boot */
require(["vs/editor/editor.main"], async () => {
  const d = await api("GET", "/api/exercises");
  UNITS = d.units || {};
  applyEditorOptions();
  route();
});
