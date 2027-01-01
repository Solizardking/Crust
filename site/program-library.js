"use strict";

function sources(data) {
  const base = "https://github.com/solana-labs/solana-program-library/";
  return [
    ...data.identities.map(p => ["Address", p.name, p.source, p.address]),
    ...data.repositories.map(n => ["Repository", n, "https://github.com/solana-program/" + n]),
    ...data.directories.map(n => ["SPL directory", n, base + "tree/" + data.archive + "/" + n]),
    ...data.manifests.map(n => ["Rust manifest", n, base + "blob/" + data.archive + "/" + n])
  ];
}

function render(rows) {
  const get = id => document.getElementById(id);
  const filter = get("filter");
  const input = get("search");
  for (const name of new Set(rows.map(r => r[0]))) filter.add(new Option(name, name));
  function update() {
    const matches = rows.filter(r => (!filter.value || r[0] === filter.value) &&
      r.join(" ").toLowerCase().includes(input.value.trim().toLowerCase()));
    get("status").textContent = matches.length + " of " + rows.length + " sources";
    get("results").replaceChildren(...matches.map(([type, name, href, address]) => {
      const row = document.createElement("article");
      const link = document.createElement("a");
      if (new URL(href).protocol !== "https:") throw Error("Unexpected link");
      link.href = href;
      link.textContent = name;
      row.append(type + " · ", link);
      if (address) {
        const code = document.createElement("code");
        code.textContent = address;
        row.append(code);
      }
      return row;
    }));
  }
  input.oninput = filter.onchange = update;
  update();
}

if (typeof document === "undefined") module.exports = sources;
else fetch("spl-index.json").then(r => r.json()).then(sources).then(render).catch(() => {
  document.getElementById("status").textContent = "Source index unavailable";
});

if (typeof document !== "undefined") {
  const list = document.getElementById("crust-examples");
  const input = document.getElementById("crust-search");
  const status = document.getElementById("crust-status");
  if (list && input && status) fetch("crust-example-catalog.json")
    .then(r => { if (!r.ok) throw Error("Catalog unavailable"); return r.json(); })
    .then(data => {
      if (data.schema !== "crust/site-example-catalog/v1" || !Array.isArray(data.programs) ||
          !/^[a-f0-9]{40}$/.test(data.evidence_revision)) throw Error("Invalid catalog");
      function updateExamples() {
        const q = input.value.trim().toLowerCase();
        const matching = data.programs.filter(p => [p.id, p.title, p.summary, p.group].join(" ").toLowerCase().includes(q));
        status.textContent = matching.length + " of " + data.programs.length + " local research examples";
        list.replaceChildren(...matching.map(p => {
          if (!/^[a-z][a-z0-9_]*$/.test(p.id) || !["examples/programs/" + p.id + ".crust", "examples/programs/" + p.id + "/" + p.id + ".crust"].includes(p.source_path)) throw Error("Invalid example path");
          const row = document.createElement("article"), title = document.createElement("h3"), desc = document.createElement("p");
          title.textContent = p.title; desc.textContent = p.summary + " · " + p.group;
          const proof = document.createElement("p");
          proof.textContent = (typeof p.reported_status === "string" && Number.isInteger(p.reported_byte_rules) ? "Author-reported local proof: " + p.reported_status + " (" + p.reported_byte_rules + " scoped rules)" : "Proof scope not included in this preview; see pinned catalog") + "; optimized ELF " + p.elf_bytes + " B. Independent review pending.";
          const sha = document.createElement("code"); sha.textContent = "ELF SHA-256: " + p.elf_sha256;
          const source = document.createElement("a");
          source.href = "https://github.com/Solizardking/Crust/blob/" + data.evidence_revision + "/" + p.source_path;
          source.textContent = "View pinned source";
          row.append(title, desc, proof, sha, source);
          if (p.studio_preview === true) {
            const studio = document.createElement("a");
            studio.href = "https://studio.crust.trade/#program=" + encodeURIComponent(p.id);
            studio.textContent = "Open in Studio (after rollout)";
            row.append(" · ", studio);
          }
          return row;
        }));
      }
      input.addEventListener("input", updateExamples);
      updateExamples();
      setupReplay(data);
    }).catch(() => { list.replaceChildren(); status.textContent = "Crust example catalog unavailable"; });
}

const REPLAY_REVISION = "b6ae94a7c17d75a435b4675b37c1575822ab7eb4";
const REPLAY_STATES = ["Not run", "Matched", "Mismatch", "Blocked"];

function formatReplayReceipt(data, form) {
  if (data.evidence_revision !== REPLAY_REVISION || data.programs.length !== 25) throw Error("Unexpected catalog revision");
  const row = form.program ? data.programs.find(p => p.id === form.program) : null;
  if (form.program && !row) throw Error("Unknown program");
  if (!/^[0-9a-f]{40}$/i.test(form.commit) || !form.platform.trim() || !form.tools.trim()) throw Error("Enter your platform, tools and exact 40-character tested commit.");
  if (![form.build,form.proof,form.tests].every(s => REPLAY_STATES.includes(s))) throw Error("Unknown result");
  return [
    "## Independent replay — " + (row ? row.id : "Entire catalog (25 programs)"),
    "Status: self-reported; awaiting reviewer. No badge or award implied.",
    "Expected revision: " + REPLAY_REVISION,
    "Tested revision: " + form.commit.toLowerCase(),
    "Revision match: " + (form.commit.toLowerCase() === REPLAY_REVISION ? "yes" : "no — compare only after revision reconciliation"),
    "Platform: " + form.platform,
    "Tools: " + form.tools,
    "Expected artifact SHA-256: " + (row ? row.elf_sha256 : "see pinned catalog for each artifact"),
    "Rebuild: " + form.build,
    "Scoped proofs: " + form.proof,
    "Local replay: " + form.tests,
    "Actual results / hashes / counts / limitations:",
    form.results || "No additional details provided."
  ].join("\n");
}

function setupReplay(data) {
  const get = id => document.getElementById(id);
  const choice = get("replay-program");
  if (!choice) return;
  if (data.evidence_revision !== REPLAY_REVISION || data.programs.length !== 25 || new Set(data.programs.map(p => p.id)).size !== 25) {
    get("replay-message").textContent = "Unexpected catalog revision; use the pinned GitHub guide.";
    get("replay-prepare").disabled = true;
    return;
  }
  for (const p of data.programs) choice.add(new Option(p.title + " (" + p.id + ")", p.id));
  choice.addEventListener("change", () => {
    const row = data.programs.find(p => p.id === choice.value);
    get("replay-artifact").textContent = row ? "Expected ELF SHA-256: " + row.elf_sha256 : "Entire catalog: compare each exact artifact against the pinned guide.";
  });
  get("replay-prepare").addEventListener("click", () => {
    const value = id => get("replay-" + id).value;
    const form = Object.fromEntries(["program","platform","tools","commit","build","proof","tests","results"].map(k => [k,value(k)]));
    try {
      get("replay-output").value = formatReplayReceipt(data,form);
      get("replay-message").textContent = "Draft prepared. Review it, then submit manually on GitHub.";
    } catch (err) {
      get("replay-output").value = "";
      get("replay-message").textContent = err.message;
    }
  });
  get("replay-copy").addEventListener("click", async () => {
    const output = get("replay-output");
    if (!output.value) { get("replay-message").textContent = "Prepare a receipt first."; return; }
    try { await navigator.clipboard.writeText(output.value); get("replay-message").textContent = "Copied. Submit manually on GitHub."; }
    catch { output.focus(); output.select(); get("replay-message").textContent = "Select and copy the receipt manually."; }
  });
}
if (typeof document === "undefined") module.exports.formatReplayReceipt = formatReplayReceipt;
