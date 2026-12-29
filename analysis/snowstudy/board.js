"use strict";
const el = id => document.getElementById(id);
const form = el("form"), f = form.elements;
const kinds = {
  depth:"Depth reading", zero:"No new snow", trace:"Trace", clear:"Cleared to zero",
  approximate:"Approx. clear", unknown:"Clear unknown", obscured:"Unreadable", missed:"Missed check"
};
const issues = {settling:"Settlement", melt:"Melt", wind:"Drift / wind", stale:"Stale view",
  clock:"Clock unclear", shift:"View moved", gap:"Gap", disturbed:"Board disturbed"};
function choices(id, options, name, type) {
  for (const [value, caption] of Object.entries(options)) {
    const label = document.createElement("label"), input = document.createElement("input");
    Object.assign(input, {name, type, value, required:type === "radio"});
    label.append(input, document.createTextNode(caption));
    el(id).append(label);
  }
}
choices("kinds", kinds, "kind", "radio");
choices("flags", issues, "flag", "checkbox");
const sites = Object.create(null);
const book = {format:"board-1", scope:"synthetic", sites, events:[]};
const metadata = ["instrument","method","source","permission"];
function configure(site, instrument, point) {
  sites[site] = {instrument, point, method:"Manual board", source:"Practice log",
                 permission:"Synthetic only", qualified:true};
  f.site.add(new Option(site,site));
}
configure("Lodge snow ruler","L-01",[49.443,-117.146,1630]);
configure("Summit snow plot","S-01",[49.44,-117.15,1950]);
function defaults() {
  for (const k of metadata) f[k].value = sites[f.site.value][k];
}
let editing = null;
function controls() {
  const k = f.kind.value, reading = ["depth","trace","zero"].includes(k);
  el("numbers").hidden = !["depth","trace"].includes(k);
  el("low").hidden = k !== "depth";
  f.low.disabled = k !== "depth";
  f.high.disabled = el("numbers").hidden;
  f.low.required = k === "depth";
  f.high.required = k === "trace";
  el("limit").textContent = k === "trace" ? "Less than" : "Upper (optional)";
  el("continuity").hidden = !reading;
  el("help").textContent = {
    clear:"Only use this when you confirmed a clean board at the exact time.",
    depth:"Read the board as it stands. For a range, enter both limits.",
    trace:"Enter the detection limit in the selected unit.",
    zero:"Use only for an observed zero on a cleared board.",
    approximate:"Use your best time estimate. This breaks the scoring interval."
  }[k] || "A morning check alone cannot establish overnight snowfall.";
  el("zone").textContent = f.tz.value+" · UTC"+f.offset.value+" · "+f.unit.value;
}
function reset() {
  editing = null;
  const current = [f.site.value,f.day.value,f.clock.value];
  form.reset();
  [f.site.value,f.day.value,f.clock.value] = current;
  f.site.disabled = false;
  el("heading").textContent = "Record a check";
  form.querySelector("button").textContent = "Add entry";
  el("cancel").hidden = true;
  el("error").textContent = "";
  defaults();
  controls();
}
function correct(row) {
  reset();
  editing = row.id;
  f.site.disabled = true;
  for (const k of [...metadata,"site","unit","confidence","kind","notes","low","high","after_read"])
    f[k].value = row[k] ?? "";
  if (row.low === row.high) f.high.value = "";
  f.day.value = row.at.slice(0,10);
  f.clock.value = row.at.slice(11,16);
  f.offset.value = row.at.slice(-6);
  f.tz.value = row.zone;
  f.continuous.checked = row.continuous;
  for (const input of f.flag) input.checked = row.flags.includes(input.value);
  el("heading").textContent = "Correct entry "+row.id;
  form.querySelector("button").textContent = "Append correction";
  el("cancel").hidden = false;
  controls();
  form.scrollIntoView();
  f.day.focus();
}
function draw() {
  const replaced = new Set(book.events.map(r=>r.supersedes));
  el("entries").replaceChildren();
  el("count").textContent = book.events.length;
  for (const row of [...book.events].reverse()) {
    const item = document.createElement("div"), text = document.createElement("div");
    item.className = "item";
    const title = document.createElement("strong"), detail = document.createElement("small");
    const amount = row.kind === "depth" ? row.low+(row.high === row.low ? "" : "–"+row.high)+" "+row.unit
      : row.kind === "trace" ? "Trace < "+row.high+" "+row.unit : kinds[row.kind];
    title.textContent = row.site+" · "+amount;
    detail.textContent = row.id+" · "+row.at.replace("T"," ")+(row.supersedes ? " · corrects "+row.supersedes : "");
    text.append(title,detail);
    item.append(text);
    if (replaced.has(row.id)) text.append("Superseded");
    else {
      const edit = document.createElement("button");
      edit.textContent = "Correct";
      edit.onclick = () => correct(row);
      item.append(edit);
    }
    el("entries").append(item);
  }
}
function save() {
  const kind = f.kind.value, site = f.site.value;
  const at = f.day.value+"T"+f.clock.value+f.offset.value;
  const time = Date.parse(at);
  if (!Number.isFinite(time)) return "Check date and offset.";
  const low = kind === "depth" ? Number(f.low.value) : null;
  const high = ["depth","trace"].includes(kind) && f.high.value ? Number(f.high.value) : low;
  if (kind === "depth" && high === 0) return "Use No new snow for an observed zero.";
  if (high < low) return "Upper bound must be at least the lower reading.";
  const prior = book.events.at(-1);
  // Simulated transaction clock only. No access to the host's current time.
  const recorded = new Date(Math.max(time, prior ? Date.parse(prior.recorded)+1000 : time)).toISOString();
  const row = {id:"E"+(book.events.length+1), site, kind, at, recorded, low, high,
    after_read:kind === "clear" ? f.after_read.value.trim() : "",
    zone:f.tz.value, unit:f.unit.value, confidence:f.confidence.value, notes:f.notes.value,
    flags:new FormData(form).getAll("flag"), supersedes:editing,
    continuous:!el("continuity").hidden && f.continuous.checked};
  for (const k of metadata) row[k] = f[k].value;
  book.events.push(row);
  reset();
  draw();
  el("status").textContent = "Added "+row.id+" to practice log.";
  return "";
}
form.oninput = controls;
f.site.onchange = () => { defaults(); f.continuous.checked = false; };
form.onsubmit = event => {event.preventDefault(); el("error").textContent = save();};
el("cancel").onclick = reset;
el("add").onsubmit = event => {
  event.preventDefault();
  const a = event.target.elements, site = a.site.value.trim();
  if (!site || sites[site] || editing) {
    el("status").textContent = "Use a unique name and finish any correction first.";
    return;
  }
  configure(site,a.instrument.value,[+a.lat.value,+a.lon.value,+a.height.value]);
  f.site.value = site;
  reset();
  el("status").textContent = "Added "+site;
};
el("export").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(book,null,2)],{type:"application/json"}));
  a.download = "practice.json";
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
defaults();
f.day.value = "2026-12-28";
f.clock.value = "16:00";
f.kind.value = "clear";
save();
f.day.value = "2026-12-29";
f.clock.value = "09:00";
el("status").textContent = "";
form.addEventListener("invalid", event => {
  const panel = event.target.closest("details");
  if (panel) panel.open = true;
}, true);
