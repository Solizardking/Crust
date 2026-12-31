"use strict";
const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const NAMES = {
  compiled_rules: "Compiled rules", lean_model: "Lean model", virtual_machine: "Virtual machine",
  independent_person: "Independent person", deployed_bytes: "Deployed bytes",
};
const words = (s) => s.toLowerCase().replaceAll("_", " ");

function input(example) {
  const parts = Object.entries(example.values).map(([k, v]) => `${k} = ${v}`);
  return parts.length ? parts.join(", ") : "accounts chosen by the solver, listed in the receipt";
}

function card(p) {
  const box = el("article", undefined, "panel");
  if (p.status === "REFUSED") {
    box.append(el("h3", p.program), el("p", `Refused: ${p.reason}. Nothing recorded here can be relied on.`, "bad"));
    return box;
  }
  box.append(el("h3", p.title), el("p", p.about),
    el("p", `${p.recorded_pass} of ${p.declared_rules} rules`, "value"));
  const list = el("dl", undefined, "checks");
  for (const [key, c] of Object.entries(p.checks)) {
    const answer = el("dd");
    answer.append(el("span", words(c.status), c.status === "UNKNOWN" ? "tag" : "tag ok"), el("span", " " + c.scope, "muted"));
    list.append(el("dt", NAMES[key] || key), answer);
  }
  box.append(list, el("h4", "Break it"));
  for (const b of p.broken_versions) {
    box.append(el("p", `${b.change} The proof fails on “${b.broken_rule.instruction}: ${b.broken_rule.rule}”. Input: ${input(b.broken_rule.example)}.`));
  }
  if (p.rule_gaps.length) box.append(el("h4", "What the rules miss"));
  for (const g of p.rule_gaps) box.append(el("p", `${g.change} ${g.meaning}`, "warn"));
  box.append(el("h4", "Not covered"));
  const gaps = el("ul");
  for (const t of p.not_covered) gaps.append(el("li", t));
  box.append(gaps);
  const more = el("details");
  more.append(el("summary", "Rules and hashes"));
  const rules = el("ul");
  for (const r of p.rules) rules.append(el("li", `${r.instruction}: ${r.rule}`));
  more.append(rules);
  for (const [name, value] of [["ELF", p.elf_sha256], ["Source", p.source_sha256], ["Receipt", p.receipt_sha256], ["Replay receipt", p.replay_receipt_sha256]]) {
    more.append(el("p", `${name} ${value}`, "hash"));
  }
  box.append(more);
  const links = el("p", undefined, "links");
  for (const [kind, text] of [["source", "Source"], ["receipt", "First receipt"], ["replay", "Replay receipt"]]) {
    const a = el("a", text, "button");
    a.href = `/api/v2/programs/${p.program}/${kind}`;
    a.setAttribute("aria-label", `Download ${p.title} ${text.toLowerCase()}`);
    links.append(a);
  }
  box.append(links);
  return box;
}

async function run() {
  const r = await fetch("/api/v2/catalog");
  if (!r.ok) throw Error("The evidence does not match its pins, so nothing is shown.");
  const c = await r.json();
  const good = c.programs.filter((p) => p.status !== "REFUSED");
  const sum = (key) => good.reduce((n, p) => n + p[key], 0);
  for (const [value, label] of [
    [`${sum("recorded_pass")} of ${sum("declared_rules")}`, "recorded rules proved"],
    [String(good.reduce((n, p) => n + p.broken_versions.length, 0)), "broken versions caught"],
    [`${c.participants_independently_verified} of ${c.participant_goal}`, "independent builders so far"],
  ]) {
    const a = el("article", undefined, "panel");
    a.append(el("div", value, "value"), el("div", label, "muted"));
    document.querySelector("#metrics").append(a);
  }
  for (const p of c.programs) document.querySelector("#cards").append(card(p));
  document.querySelector("#footer").textContent =
    `Recorded ${c.recorded} at Crust ${c.source_commit.slice(0, 12)}. Manifest ${c.manifest_sha256}, not signed. A hash shows a file did not change. It does not show that a proof was run.`;
}
run().catch((e) => { document.querySelector("#error").textContent = e.message; });
