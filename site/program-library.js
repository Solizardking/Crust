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
