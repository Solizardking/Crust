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
          if (!/^[a-z][a-z0-9_]*$/.test(p.id) || p.source_path !== "examples/programs/" + p.id + ".crust") throw Error("Invalid example path");
          const row = document.createElement("article"), title = document.createElement("h3"), desc = document.createElement("p");
          title.textContent = p.title; desc.textContent = p.summary + " · " + p.group;
          const proof = document.createElement("p");
          proof.textContent = "Author-reported local proof: " + p.reported_status + " (" + p.reported_byte_rules + " scoped rules); optimized ELF " + p.elf_bytes + " B. Independent review pending.";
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
    }).catch(() => { list.replaceChildren(); status.textContent = "Crust example catalog unavailable"; });
}
