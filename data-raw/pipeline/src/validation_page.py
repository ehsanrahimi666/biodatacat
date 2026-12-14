"""Write a self-contained HTML page for labelling the validation sample.

The page shows one entry at a time, in a fixed random order and without its stratum or match basis (to keep the
labelling blind), with its link, the groups, data types and realm assigned by the rules, and buttons for the
labeller's decisions. Labels are kept in the browser while working and exported as a CSV file
that src/validation_summary.py reads.
Inputs
    output/full/labelling_sample.xlsx (sheet "sample"), data/derived/catalogue.csv.gz (DOIs of the entries),
    config/catalogue.yaml (scope definition, group and data-type names)
Outputs
    output/full/validation_sample.html
Run
    python src/validation_page.py
"""
import json
import pathlib
from html import escape as html_escape

import pandas as pd
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
GROUPS = ["mammals", "birds", "reptiles", "amphibians", "fishes", "bees", "butterflies_moths", "beetles", "other_insects",
          "arachnids", "crustaceans", "molluscs", "cnidarians", "other_invertebrates", "vascular_plants", "bryophytes",
          "algae_protists", "fungi_lichens", "microorganisms", "pollinators", "multi_taxon"]
STRATA = {("A_repository", "True"): "Repository, core set", ("A_repository", "False"): "Repository, subjects only",
          ("A_miner", "True"): "Data papers", ("A_miner", "False"): "Data papers", ("L_library", "True"): "Library",
          ("B_web", "True"): "Web resources"}

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Catalogue validation sample</title>
<style>
:root { --ink:#1f2933; --muted:#5f6c7b; --line:#d9e0e7; --bg:#f6f8fa; --card:#ffffff; --acc:#2a6f97;
        --yes:#2d6a4f; --no:#b23a48; --unsure:#b7791f; --chip:#eef2f6; }
* { box-sizing:border-box; }
body { margin:0; font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif; color:var(--ink); background:var(--bg); }
header { position:sticky; top:0; z-index:5; background:#fff; border-bottom:1px solid var(--line); padding:10px 18px; display:flex; gap:14px; align-items:center; flex-wrap:wrap; }
header h1 { font-size:17px; margin:0 8px 0 0; }
.bar { flex:1; min-width:180px; height:10px; background:var(--chip); border-radius:6px; overflow:hidden; }
.bar > div { height:100%; background:var(--yes); width:0; transition:width .2s; }
input[type=text], select, textarea { font:inherit; border:1px solid var(--line); border-radius:6px; padding:6px 8px; background:#fff; }
button { font:inherit; border:1px solid var(--line); background:#fff; border-radius:8px; padding:7px 12px; cursor:pointer; }
button:hover { border-color:var(--acc); }
button.primary { background:var(--acc); border-color:var(--acc); color:#fff; }
main { max-width:1180px; margin:18px auto; padding:0 18px; display:grid; grid-template-columns: 1fr 300px; gap:18px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:18px 20px; }
.meta { color:var(--muted); font-size:13px; }
.title { font-size:19px; font-weight:600; margin:6px 0 10px; }
.chips span { display:inline-block; background:var(--chip); border-radius:999px; padding:2px 10px; margin:2px 4px 2px 0; font-size:13px; }
.desc { background:#fbfcfd; border-left:3px solid var(--line); padding:8px 12px; color:#334; font-size:14px; margin:10px 0; }
.open { display:inline-block; margin:6px 0 4px; padding:9px 14px; border-radius:8px; background:#e8f1f7; color:var(--acc); font-weight:600; text-decoration:none; }
.q { margin:16px 0 6px; font-weight:600; }
.opts button { margin:0 6px 6px 0; min-width:86px; }
.opts button.sel.y { background:var(--yes); border-color:var(--yes); color:#fff; }
.opts button.sel.n { background:var(--no); border-color:var(--no); color:#fff; }
.opts button.sel.u { background:var(--unsure); border-color:var(--unsure); color:#fff; }
.opts button.sel.c { background:var(--acc); border-color:var(--acc); color:#fff; }
.groups button { min-width:0; font-size:13px; padding:4px 9px; }
.nav { display:flex; gap:8px; margin-top:16px; flex-wrap:wrap; }
.side h3 { margin:0 0 8px; font-size:15px; }
table { border-collapse:collapse; width:100%; font-size:13px; }
td, th { padding:4px 6px; border-bottom:1px solid var(--line); text-align:left; }
.list { max-height:340px; overflow:auto; margin-top:8px; }
.list div { padding:3px 6px; border-radius:6px; cursor:pointer; font-size:13px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.list div:hover { background:var(--chip); }
.list .done::before { content:"✓ "; color:var(--yes); }
.list .cur { outline:2px solid var(--acc); }
.keys { color:var(--muted); font-size:12px; margin-top:10px; }
.hidden { display:none; }
.help { max-width:1180px; margin:12px auto 0; padding:0 18px; color:var(--muted); font-size:13px; }
#allok { border-color:var(--yes); color:var(--yes); font-weight:600; }
#notorg { border-color:var(--no); color:var(--no); font-weight:600; }
@media (max-width: 900px) { main { grid-template-columns: 1fr; } }
main > * { min-width:0; }
.title, .desc { overflow-wrap:anywhere; }
@media (max-width: 600px) { header { position:static; padding:8px 10px; gap:8px; } main { padding:0 10px; margin-top:10px; }
  .card { padding:14px; } .opts button { min-width:0; padding:10px 12px; }
  #allok, #notorg { display:block; width:100%; margin:8px 0; padding:12px; } .help { padding:0 10px; } }
</style>
</head>
<body>
<header>
  <h1>Catalogue validation</h1>
  <label>Labeller <input type="text" id="labeller" placeholder="your name" size="12"></label>
  <div class="bar"><div id="prog"></div></div>
  <span id="count" class="meta"></span>
  <label class="meta" style="cursor:pointer" title="Each time you move to another entry, its dataset page opens in the same separate tab"><input type="checkbox" id="autoopen"> open each dataset page automatically</label>
  <button id="nextOpen">Next unlabelled</button>
  <button id="export" class="primary">Export CSV</button>
  <label class="meta" style="cursor:pointer">Import CSV <input type="file" id="import" accept=".csv" class="hidden"></label>
</header>
<div class="help"><b>Question 1, in scope:</b> is the record in scope by this definition? __SCOPE__ Press <b>X</b> to mark a record out of scope and move on. Use <b>Unsure (3)</b> when you cannot decide. The title and description are often enough; open the page
(O) when they are not. <b>Question 2, groups:</b> do the coloured group labels match the organisms in the data?
Press <b>A</b> only when both answers are yes. Your answers stay in this browser; click <b>Export CSV</b> at the end
and send the file.</div>
<main>
  <section class="card" id="entry"></section>
  <aside class="card side">
    <h3>Results so far <button id="showres" style="font-size:12px;padding:2px 8px">show</button></h3>
    <div id="res" class="hidden"><table id="summary"></table>
    <div class="keys">Share in scope with a 95% Wilson interval, per stratum. Best viewed after labelling.</div></div>
    <h3 style="margin-top:16px">Entries</h3>
    <div class="list" id="list"></div>
  </aside>
</main>
<script>
const DATA = __DATA__;
const GROUPS = __GROUPS__;
const TYPES = __TYPES__;
const REASONS = ["not data", "GBIF or OBIS occurrence records", "single specimen, strain or result table",
                 "remote sensing or environmental layer", "molecular", "clinical, laboratory-animal or chemistry",
                 "not about organisms", "duplicate", "other"];
const KEY = "bdc-validation-sample-v3";
let labels = {}; let idx = 0; let order = DATA.map((d, i) => i);
try { labels = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) { labels = {}; }
try { document.getElementById("labeller").value = localStorage.getItem(KEY + "-name") || ""; } catch (e) {}
function save() { try { localStorage.setItem(KEY, JSON.stringify(labels)); } catch (e) {} }
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const pretty = s => String(s || "").replace(/_/g, " ");
function lab(d) { return labels[d.entry_id] || (labels[d.entry_id] = {}); }
function isDone(d) { const l = labels[d.entry_id]; return l && l.in_scope; }

function render() {
  const d = DATA[order[idx]]; if (!d) return;
  const l = lab(d);
  const assigned = (d.groups || "").split(";").filter(Boolean);
  if (!l.groups) l.groups = assigned.slice();
  const types = (d.data_types || "").split(";").filter(t => t && t !== "unclassified");
  if (!l.main_type) l.main_type = types[0] || "";
  const btn = (field, val, cls, text, key) =>
    `<button data-f="${field}" data-v="${val}" class="${l[field] === val ? "sel " + cls : ""}">${text}${key ? ` <span class="meta">(${key})</span>` : ""}</button>`;
  document.getElementById("entry").innerHTML = `
    <div class="meta">${idx + 1} of ${order.length} · ${esc(d.entry_id)} · ${esc(d.repository || "")} ${esc(d.year || "")}</div>
    <div class="title">${esc(d.title)}</div>
    <a class="open" id="openlink" href="${esc(d.link)}" target="bdc_dataset">Open the dataset page ↗</a>
    <div class="meta" style="margin-top:6px">Assigned groups:</div><div class="chips">${assigned.map(g => `<span>${esc(pretty(g))}</span>`).join("") || "<span>none</span>"}</div>
    <div class="meta">Assigned data types: ${esc(pretty(d.data_types))} · realm: ${esc(pretty(d.realms) || "not stated")}</div>
    ${d.description ? `<div class="desc">${esc(d.description)}</div>` : ""}
    <div class="q">1. Is this a dataset (or data resource) about living organisms?</div>
    <div class="opts">${btn("in_scope", "Y", "y", "Yes", "1")}${btn("in_scope", "N", "n", "No", "2")}${btn("in_scope", "U", "u", "Unsure", "3")}
      <button id="allok" title="In scope, groups right, data type as assigned, not remote sensing; then next">In scope, groups right → next <span class="meta">(A)</span></button>
      <button id="notorg" title="Not data about living organisms; then next">Not organism data → next <span class="meta">(X)</span></button></div>
    <div class="${l.in_scope === "N" ? "" : "hidden"}"><div class="q">Why not?</div><div class="opts">${REASONS.map(r => btn("reason", r, "n", r)).join("")}</div></div>
    <div class="${l.in_scope === "N" ? "hidden" : ""}">
      <div class="q">2. Are the assigned groups right?</div>
      <div class="opts">${btn("groups_ok", "Y", "y", "Yes", "Y")}${btn("groups_ok", "P", "u", "Partly", "P")}${btn("groups_ok", "N", "n", "No", "N")}</div>
      <div class="${l.groups_ok && l.groups_ok !== "Y" ? "" : "hidden"}"><div class="meta">Click the groups the dataset really covers:</div>
        <div class="opts groups">${GROUPS.map(g => `<button data-g="${g}" class="${l.groups.includes(g) ? "sel c" : ""}">${esc(pretty(g))}</button>`).join("")}</div></div>
      <div class="q">3. Main data type</div>
      <select id="mtype">${["", ...TYPES, "other"].map(t => `<option value="${t}" ${l.main_type === t ? "selected" : ""}>${t ? esc(pretty(t)) : "choose"}</option>`).join("")}</select>
      <div class="q">4. Mainly satellite, drone or environmental-layer data?</div>
      <div class="opts">${btn("rs", "N", "y", "No")}${btn("rs", "Y", "n", "Yes")}</div>
    </div>
    <div class="q">Duplicate of another entry (optional)</div>
    <input type="text" id="dup" list="ids" value="${esc(l.dup || "")}" placeholder="entry id, e.g. BDC-000123" size="22">
    <datalist id="ids">${DATA.map(x => `<option value="${x.entry_id}">`).join("")}</datalist>
    <div class="q">Note (optional)</div>
    <textarea id="note" rows="2" style="width:100%">${esc(l.note || "")}</textarea>
    <div class="nav"><button id="prev">← Previous</button><button id="next" class="primary">Save and next →</button></div>
    <div class="keys">Keys: A in scope and groups right, next · X not organism data, next · 1 yes · 2 no · 3 unsure · Y/P/N groups · O open link · Enter next · ← previous</div>`;
  bind(d, l); refresh();
}

function bind(d, l) {
  document.querySelectorAll("#entry [data-f]").forEach(b => b.onclick = () => {
    l[b.dataset.f] = b.dataset.v;
    if (b.dataset.f === "reason") l.rs = b.dataset.v === "remote sensing or environmental layer" ? "Y" : (l.rs || "N");
    if (b.dataset.f === "in_scope" && b.dataset.v === "Y" && !l.rs) l.rs = "N";
    stamp(l); save(); render();
  });
  document.querySelectorAll("#entry [data-g]").forEach(b => b.onclick = () => {
    const g = b.dataset.g; l.groups = l.groups.includes(g) ? l.groups.filter(x => x !== g) : [...l.groups, g];
    stamp(l); save(); render();
  });
  document.getElementById("mtype").onchange = e => { l.main_type = e.target.value; stamp(l); save(); refresh(); };
  document.getElementById("dup").onchange = e => { l.dup = e.target.value.trim(); stamp(l); save(); };
  document.getElementById("note").onchange = e => { l.note = e.target.value; stamp(l); save(); };
  document.getElementById("allok").onclick = () => allCorrect(d, l);
  document.getElementById("notorg").onclick = () => notOrganism(d, l);
  document.getElementById("openlink").onclick = e => { e.preventDefault(); openLink(d.link); };
  document.getElementById("prev").onclick = () => go(-1);
  document.getElementById("next").onclick = () => go(1);
}
function stamp(l) { l.at = new Date().toISOString(); l.by = document.getElementById("labeller").value.trim(); }
function allCorrect(d, l) {
  l.in_scope = "Y"; l.groups_ok = "Y"; l.groups = (d.groups || "").split(";").filter(Boolean); l.rs = "N";
  if (!l.main_type) { const t = (d.data_types || "").split(";").filter(x => x && x !== "unclassified"); l.main_type = t[0] || "other"; }
  stamp(l); save(); go(1);
}
function notOrganism(d, l) {
  l.in_scope = "N"; l.reason = l.reason || ""; l.groups_ok = ""; l.groups = []; l.main_type = "";
  stamp(l); save(); go(1);
}
function openLink(url) {
  // One separate tab is reused for all dataset pages; the opened page gets no access to this page.
  const w = window.open(url, "bdc_dataset"); if (w) { try { w.opener = null; } catch (e) {} }
}
function autoOpen() { if (document.getElementById("autoopen").checked) openLink(DATA[order[idx]].link); }
function go(step) { const before = idx; idx = Math.min(order.length - 1, Math.max(0, idx + step)); render(); window.scrollTo(0, 0);
  if (idx !== before) autoOpen(); }
function nextOpen() { const k = order.findIndex((o, j) => j > idx && !isDone(DATA[o])); const k2 = k >= 0 ? k : order.findIndex(o => !isDone(DATA[o])); if (k2 >= 0) { idx = k2; render(); autoOpen(); } }

function wilson(k, n) { if (!n) return ["", ""]; const z = 1.959964, p = k / n, c = (p + z*z/(2*n)) / (1 + z*z/n),
  h = z * Math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n); return [Math.max(0, c - h), Math.min(1, c + h)]; }
function refresh() {
  const done = DATA.filter(isDone).length;
  document.getElementById("prog").style.width = (100 * done / DATA.length) + "%";
  document.getElementById("count").textContent = `${done} / ${DATA.length} labelled`;
  const strata = [...new Set(DATA.map(d => d.stratum))];
  let rows = "<tr><th>Stratum</th><th>n</th><th>in scope</th><th>95% CI</th></tr>";
  for (const s of strata) {
    const lab = DATA.filter(d => d.stratum === s && isDone(d) && labels[d.entry_id].in_scope !== "U");
    const k = lab.filter(d => labels[d.entry_id].in_scope === "Y").length, n = lab.length, [lo, hi] = wilson(k, n);
    rows += `<tr><td>${esc(s)}</td><td>${n}</td><td>${n ? Math.round(100*k/n) + "%" : ""}</td><td>${n ? Math.round(100*lo) + "–" + Math.round(100*hi) + "%" : ""}</td></tr>`;
  }
  document.getElementById("summary").innerHTML = rows;
  document.getElementById("list").innerHTML = order.map((o, j) => { const d = DATA[o];
    return `<div data-j="${j}" class="${isDone(d) ? "done" : ""} ${j === idx ? "cur" : ""}">${esc(d.entry_id)} · ${esc(d.title)}</div>`; }).join("");
  document.querySelectorAll("#list div").forEach(x => x.onclick = () => { idx = +x.dataset.j; render(); autoOpen(); });
}

function csvCell(v) { v = String(v ?? ""); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }
function exportCsv() {
  const head = ["entry_id", "doi", "link", "labeller", "in_scope_Y_N", "out_of_scope_reason", "correct_groups_Y_N", "correct_group_if_wrong",
                "main_data_type", "remote_sensing_Y_N", "duplicate_of_entry_id", "note", "labelled_at"];
  const lines = [head.join(",")];
  for (const d of DATA) { const l = labels[d.entry_id]; if (!l || !l.in_scope) continue;
    const wrong = l.groups_ok && l.groups_ok !== "Y" ? (l.groups || []).join(";") : "";
    const gy = l.in_scope === "N" ? "" : (l.groups_ok === "Y" ? "Y" : l.groups_ok ? "N" : "");
    lines.push([d.entry_id, d.doi || "", d.link || "", l.by || document.getElementById("labeller").value, l.in_scope, l.reason || "", gy, wrong,
                l.in_scope === "N" ? "" : (l.main_type || ""), l.rs || "", l.dup || "", l.note || "", l.at || ""].map(csvCell).join(",")); }
  const name = (document.getElementById("labeller").value.trim() || "labeller").replace(/[^A-Za-z0-9_-]+/g, "_");
  const blob = new Blob(["﻿" + lines.join("\r\n")], {type: "text/csv"});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob);
  a.download = `validation_${name}_${new Date().toISOString().slice(0, 10)}.csv`; a.click();
}
function importCsv(file) {
  file.text().then(t => { const rows = t.replace(/^﻿/, "").split(/\r?\n/).filter(Boolean).map(parse);
    const h = rows.shift(); const ix = n => h.indexOf(n);
    for (const r of rows) { const id = r[ix("entry_id")]; if (!id) continue;
      labels[id] = { in_scope: r[ix("in_scope_Y_N")], reason: r[ix("out_of_scope_reason")],
        groups_ok: r[ix("correct_groups_Y_N")] === "Y" ? "Y" : (r[ix("correct_group_if_wrong")] ? "N" : ""),
        groups: (r[ix("correct_group_if_wrong")] || (DATA.find(d => d.entry_id === id) || {}).groups || "").split(";").filter(Boolean),
        main_type: r[ix("main_data_type")], rs: r[ix("remote_sensing_Y_N")], dup: r[ix("duplicate_of_entry_id")],
        note: r[ix("note")], at: r[ix("labelled_at")], by: r[ix("labeller")] }; }
    save(); render(); });
}
function parse(line) { const out = []; let cur = "", q = false;
  for (let i = 0; i < line.length; i++) { const c = line[i];
    if (q) { if (c === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (c === '"') q = false; else cur += c; }
    else if (c === '"') q = true; else if (c === ",") { out.push(cur); cur = ""; } else cur += c; }
  out.push(cur); return out; }

document.getElementById("export").onclick = exportCsv;
document.getElementById("import").onchange = e => e.target.files[0] && importCsv(e.target.files[0]);
document.getElementById("nextOpen").onclick = nextOpen;
document.getElementById("labeller").onchange = e => { try { localStorage.setItem(KEY + "-name", e.target.value); } catch (x) {} };
try { document.getElementById("autoopen").checked = localStorage.getItem(KEY + "-auto") === "1"; } catch (e) {}
document.getElementById("autoopen").onchange = e => { try { localStorage.setItem(KEY + "-auto", e.target.checked ? "1" : "0"); } catch (x) {} };
document.getElementById("showres").onclick = e => { const r = document.getElementById("res"); r.classList.toggle("hidden");
  e.target.textContent = r.classList.contains("hidden") ? "show" : "hide"; };
document.addEventListener("keydown", e => {
  const a = document.activeElement;
  if ((a.tagName === "INPUT" && a.type !== "checkbox") || ["TEXTAREA", "SELECT"].includes(a.tagName)) return;
  const d = DATA[order[idx]]; const l = lab(d); const k = e.key.toLowerCase();
  const set = (f, v) => { l[f] = v; stamp(l); save(); render(); };
  if (k === "1") { if (!l.rs) l.rs = "N"; set("in_scope", "Y"); } else if (k === "2") set("in_scope", "N"); else if (k === "3") set("in_scope", "U");
  else if (k === "a") allCorrect(d, l); else if (k === "x") notOrganism(d, l);
  else if (k === "y") set("groups_ok", "Y"); else if (k === "p") set("groups_ok", "P");
  else if (k === "n") set("groups_ok", "N"); else if (k === "o") openLink(d.link);
  else if (k === "enter" || k === "arrowright") go(1); else if (k === "arrowleft") go(-1);
});
const first = DATA.findIndex(d => !isDone(d)); idx = first >= 0 ? first : 0; render();
</script>
</body>
</html>
"""


def main() -> None:
    s = pd.read_excel(ROOT / "output" / "full" / "labelling_sample.xlsx", sheet_name="sample", dtype=str).fillna("")
    if "doi" not in s.columns:
        # DOIs identify the labelled datasets across builds, whose entry numbers can change
        cat = pd.read_csv(ROOT / "data" / "derived" / "catalogue.csv.gz", dtype=str, keep_default_na=False,
                          usecols=["entry_id", "doi"])
        s = s.merge(cat, on="entry_id", how="left").fillna("")
    s["stratum"] = [STRATA.get((t, c), t) for t, c in zip(s["tier"], s["core"])]
    cols = ["entry_id", "doi", "stratum", "tier", "core", "group_basis", "title", "link", "repository", "year", "groups",
            "data_types", "realms", "description"]
    s = s.sample(frac=1, random_state=20261213).reset_index(drop=True)  # fixed random order, strata mixed
    data = s[cols].to_dict(orient="records")
    cfg = yaml.safe_load((ROOT / "config" / "catalogue.yaml").read_text(encoding="utf-8"))
    types = list(cfg["classification"]["data_type_patterns"].keys())
    html = (PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False))
            .replace("__GROUPS__", json.dumps(GROUPS)).replace("__TYPES__", json.dumps(types))
            .replace("__SCOPE__", html_escape(" ".join(cfg["scope"]["definition"].split()))))
    out = ROOT / "output" / "full" / "validation_sample.html"
    out.write_text(html, encoding="utf-8")
    print(f"written: {out} ({len(data)} entries, {out.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
