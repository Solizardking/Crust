"use strict";

// Review provenance and evidence kind are independent catalog dimensions.
function classify(record) {
  const replay = record.level === "reproduced" && record.checks.some(check =>
    check.outcome === "same_result" && check.by && record.author &&
    check.by.toLowerCase() !== record.author.toLowerCase());
  if (record.level === "reproduced" && !replay) throw Error("Missing replay");
  return {
    replay,
    proof: record.kind === "proof" && ["recorded", "reviewed", "reproduced"].includes(record.level),
    prototype: record.level === "prototype"
  };
}

function github(url) {
  const parsed = new URL(url);
  if (parsed.origin !== "https://github.com" || parsed.protocol !== "https:") {
    throw Error("Unexpected destination");
  }
  return parsed.href;
}

// Curated topic links. Never infer implementation coverage from filenames.
const features = {
  "C and native backend agreement": ["EV-0003", "EV-0004"],
  "Checked arithmetic in Lean output": ["EV-0018"],
  "Rootbit manifest validation": ["EV-0021"],
  "Reproducible compiler output": ["EV-0045"],
  "GPU research": ["EV-0046"],
  "Lexer, parser and type checker": [],
  "PDA and CPI lowering": [],
  "sBPF optimization": [],
  "C debit obligations and swap counterexample": ["EV-0001", "EV-0002"],
  "Fee rounding and numeric bounds": ["EV-0008", "EV-0009"],
  "Compiled launchpad rules": ["EV-0011"],
  "Lean order admission and replay": ["EV-0022", "EV-0023"],
  "Bitcoin policy compilation": ["EV-0036"]
};

function dashboard(data) {
  if (data.schema !== "crust/evidence-catalog/v1" || !data.records.length) {
    throw Error("Unsupported catalog");
  }
  const get = id => document.getElementById(id);
  const add = (parent, tag, text, css = "") => {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = css;
    parent.append(node);
    return node;
  };
  const link = (parent, label, url) => {
    add(parent, "a", label).href = github(url);
  };
  const records = data.records;
  const ids = new Set(records.map(r => r.id));
  if (ids.size !== records.length || records.some(r =>
    !/^EV-\d+$/.test(r.id) || !r.limit || !r.result || !data.levels[r.level])) {
    throw Error("Invalid record");
  }
  const flags = records.map(classify);
  const rows = document.createDocumentFragment();
  const fields = ["kind", "level", "track"];
  const entries = records.map(record => {
    const row = add(rows, "details", "");
    row.id = record.id;
    const summary = add(row, "summary", "");
    add(summary, "span", record.id + " / " + record.track);
    add(summary, "span", record.kind);
    add(summary, "span", data.levels[record.level].label, record.level);
    add(summary, "b", record.title);
    add(summary, "span", record.result);
    const body = add(row, "div", "");
    add(body, "p", record.claim);
    add(body, "p", record.limit, "limit");
    link(body, record.author + " · " + record.revision.slice(0, 12) + " ↗", record.source);
    for (const check of record.checks) {
      const line = add(body, "p", "");
      link(line, check.by + " · " + check.outcome + " ↗", check.url);
      add(line, "span", " " + check.found);
    }
    for (const receipt of record.receipts) {
      const line = add(body, "p", receipt.path + " · SHA-256 ");
      add(line, "code", receipt.sha256);
    }
    return {row, record, search: row.textContent.toLowerCase()};
  });
  for (const field of fields) {
    for (const value of [...new Set(records.map(r => r[field]))].sort()) {
      const label = field === "level" ? data.levels[value].label : value;
      get(field).add(new Option(label, value));
    }
  }
  get("stamp").textContent = "EVIDENCE CATALOG / " + data.date;
  for (const [name, key] of [["Records", null], ["Proof records", "proof"],
    ["Reproduced", "replay"], ["Prototypes", "prototype"]]) {
    const tile = add(get("metrics"), "div", "");
    add(tile, "strong", key ? flags.filter(f => f[key]).length : records.length);
    add(tile, "span", name);
  }
  get("rows").append(rows);
  function filter() {
    let count = 0;
    const term = get("query").value.trim().toLowerCase();
    for (const {row, record, search} of entries) {
      row.hidden = !search.includes(term) || fields.some(field =>
        get(field).value && get(field).value !== record[field]);
      if (!row.hidden) count++;
    }
    get("status").textContent = count + " of " + records.length + " records shown";
  }
  const form = document.querySelector("form");
  for (const [topic, references] of Object.entries(features)) {
    const line = add(get("features"), "p", topic + " · ");
    if (!references.length) add(line, "span", "No mapping yet", "limit");
    for (const id of references) {
      const entry = entries.find(item => item.record.id === id);
      if (!entry) { add(line, "span", id + " unavailable ", "limit"); continue; }
      const {record, row} = entry;
      const label = id + " / " + record.kind + " / " + data.levels[record.level].label;
      const anchor = add(line, "a", label);
      anchor.href = "#" + id;
      anchor.onclick = () => {
        form.reset();
        filter();
        row.open = true;
      };
      add(line, "span", " ");
    }
  }
  form.oninput = filter;
  form.onsubmit = event => event.preventDefault();
  form.onreset = () => queueMicrotask(filter);
  form.hidden = false;
  filter();
}

if (typeof document !== "undefined") {
  fetch("evidence-catalog.json").then(response => {
    if (!response.ok) throw Error("Unavailable catalog");
    return response.json();
  }).then(dashboard).catch(() => {
    document.getElementById("status").textContent =
      "Could not load the catalog. Open the evidence guide above.";
  });
} else if (typeof module !== "undefined") {
  module.exports = {classify, github, dashboard, features};
}
