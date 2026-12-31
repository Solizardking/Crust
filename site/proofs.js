// The proof passports of proofs.json. It shows statuses that the build worked out and never makes one up.
"use strict";
(() => {
  const $ = id => document.getElementById(id), HEX = /^[0-9a-f]{64}$/;
  const LABEL = { checked: "Checked", repeated: "Repeated", recorded: "Author’s run", observed: "Seen once", refuted: "False", unknown: "Not stated", not_run: "Not done", not_applicable: "Doesn’t apply" };
  const MARK = { checked: "✓", repeated: "✓", recorded: "●", observed: "◷", refuted: "✕", unknown: "?", not_run: "–", not_applicable: "·" };
  const CHECK = { schema_valid: "Known format", hash_match: "File hash", kernel_checked_model: "Model", executable_checked: "Compiled bytes", runtime_replayed: "Ran in a VM", independently_replayed: "Someone else", deployment_bytes_match: "On the network", authenticated_state: "Consensus proof" };
  const GATES = ["kernel_checked_model", "executable_checked", "deployment_bytes_match", "independently_replayed"];
  const KIND = { bytes: "Proof on compiled bytes", model: "Proof on a model", proof: "Proof, kind not stated", refuted: "Refuted claim", runtime: "Test or replay", measurement: "Measurement or build", observation: "Chain reading", design: "Design or review" };
  const NETWORK = { devnet: "Devnet", local: "Local only", "": "None" };
  const LINK = /^https:\/\/github\.com\/Solizardking\/[\w.-]+\/(?:blob|tree)\/[0-9a-f]{40}(?:\/[\w.-]+)*$|^https:\/\/github\.com\/Solizardking\/[\w.-]+\/(?:issues|pull)\/\d+(?:#issuecomment-\d+)?$/;
  let data = null, cards = {};

  // Text only: nothing from the file is ever read as HTML.
  const el = (tag, props = {}, ...kids) => {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) k === "class" ? node.className = v : k === "on" ? node.addEventListener("click", v) : node.setAttribute(k, v);
    node.append(...kids.flat().filter(x => x !== null && x !== undefined && x !== ""));
    return node;
  };
  const link = (url, text) => LINK.test(url) ? el("a", { href: url, rel: "noopener" }, text) : el("span", {}, text);
  const day = at => at.slice(0, 10);

  function valid(d) {
    const need = ["id", "title", "kind", "claim", "result", "status", "evidence", "not_shown", "revision"];
    const checks = Object.keys(CHECK).join();
    return d && d.schema === "crust/proof-explorer/v1" && Array.isArray(d.passports) && d.passports.length === d.count &&
      Object.keys(d.states).join() === Object.keys(LABEL).join() && d.passports.every(p =>
        need.every(k => k in p) && HEX.test(p.id) && p.kind in KIND && p.not_shown.length > 0 && Object.keys(p.status).join() === checks &&
        Object.values(p.status).every(s => s.state in LABEL && s.why));
  }
  const state = s => el("b", { class: "s-" + s.state }, MARK[s.state] + " " + LABEL[s.state]);
  // The shared status component: one row of gates, or the whole vector with reasons.
  const gates = p => el("ul", { class: "gates", "aria-label": "Status" }, GATES.map(k => el("li", {}, CHECK[k], state(p.status[k]))));
  const vector = p => el("dl", { class: "vector" }, Object.entries(p.status).map(([k, s]) =>
    el("div", {}, el("dt", {}, data.checks[k] + "."), el("dd", {}, state(s)), el("dd", {}, s.why))));

  const others = p => ["repeated"].includes(p.status.independently_replayed.state);
  const hay = p => [p.title, p.claim, p.result, p.track, p.key, p.author, p.revision, p.id, p.artifact?.sha256, p.source?.path, p.source?.sha256, p.deployment?.address,
    ...p.evidence.flatMap(e => [e.path, e.sha256]), ...p.obligations.map(o => o.id)].filter(Boolean).join("\n").toLowerCase();
  function matches() {
    const words = $("q").value.trim().toLowerCase().split(/\s+/).filter(Boolean), who = $("who").value;
    return data.passports.filter(p => (!$("kind").value || p.kind === $("kind").value) && (!$("track").value || p.track === $("track").value) &&
      (!$("network").value || (p.network || "") === ($("network").value === "none" ? "" : $("network").value)) &&
      (!who || others(p) === (who === "others")) && words.every(w => p.hay.includes(w)));
  }
  const face = (p, size) => cards[p.id] ? el("img", { src: `/cards/${cards[p.id].art}.svg`, alt: "", width: size, height: size, loading: "lazy", class: "face" }) : null;
  const row = p => el("li", {}, face(p, 88) || el("span"), el("div", {}, el("h2", {}, el("a", { href: "#" + p.id }, p.title)),
    el("p", {}, p.claim), el("p", { class: "fine" }, `${KIND[p.kind]} · ${p.track}` + (p.artifact ? ` · ${p.artifact.sha256.slice(0, 12)}…` : ""))), gates(p));
  function list() {
    const found = matches(), q = $("q").value.trim();
    $("rows").replaceChildren(...found.map(row));
    $("count").textContent = found.length ? `${found.length} of ${data.count} passports` :
      HEX.test(q.toLowerCase()) ? "No passport has this hash. That means we have no evidence about it, good or bad." : "No passport matches. Try fewer words or clear a filter.";
  }

  const copy = text => el("button", { class: "btn small", type: "button", on: async e => {
    const b = e.currentTarget;
    try { await navigator.clipboard.writeText(text); b.textContent = "Copied"; } catch { b.textContent = "Select and copy it"; }
    setTimeout(() => { b.textContent = "Copy"; }, 1600);
  } }, "Copy");
  const hash = h => el("span", { class: "hash" }, el("code", {}, h), copy(h));
  const command = c => el("div", { class: "cmd" }, el("code", {}, c), copy(c));
  const kv = rows => el("dl", { class: "kv" }, rows.filter(r => r[1]).flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]));
  const block = (title, ...kids) => el("section", {}, el("h2", {}, title), ...kids);

  function file(p, e) {
    const here = e.served, url = "/api/proofs/receipt/" + e.sha256, said = el("p", { role: "status" });
    async function check() {
      said.textContent = "Reading the file.";
      try {
        const r = await fetch(url);
        if (!r.ok) throw new Error(r.status === 404 ? "This server doesn’t have these exact bytes. Use the GitHub link." : "The server didn’t send the file. Try again in a minute.");
        const sum = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", await r.arrayBuffer())), b => b.toString(16).padStart(2, "0")).join("");
        said.textContent = sum === e.sha256 ? "✓ Your browser hashed the file and got the same SHA-256. That identifies the file. It doesn’t rerun the proof." : "✕ The hash is different: " + sum;
      } catch (err) { said.textContent = err instanceof TypeError ? "The server can’t be reached." : err.message; }
    }
    return el("div", { class: "file" }, el("p", {}, link(e.url, e.path), e.bytes ? ` · ${e.bytes.toLocaleString("en-US")} bytes` : ""), hash(e.sha256),
      here ? el("div", { class: "acts" }, el("button", { class: "btn small", type: "button", on: check }, "Check the hash here"),
        el("a", { class: "btn small", href: url, download: e.path.split("/").pop() }, "Download")) : el("p", { class: "fine" }, "Not available here. The link goes to the exact version in its own repository."), said);
  }

  // The card is a picture of the passport. Whether one was minted is on the mint page, which reads the network.
  const collectible = p => { const c = cards[p.id]; return c ? block("The card", el("div", { class: "own" }, face(p, 320), el("div", {},
    el("p", {}, "The same passport as a picture that you can own on Solana. Anyone can mint a copy on Devnet. Only a card that Crust minted is an original, and owning one proves nothing by itself."),
    el("div", { class: "acts" }, el("a", { class: "btn", href: "/mint#" + p.id }, "Mint or check it"), el("a", { class: "btn small", href: `/cards/${c.art}.svg`, download: "" }, "Picture"),
      el("a", { class: "btn small", href: `/cards/${c.card}.json`, download: "" }, "Metadata")), el("p", { class: "fine" }, "Metadata SHA-256"), hash(c.card)))) : null; };

  function detail(p) {
    const twins = p.artifact ? data.passports.filter(x => x !== p && x.artifact?.sha256 === p.artifact.sha256) : [];
    const pick = el("select", {}, data.passports.filter(x => x !== p).map(x => el("option", { value: x.id }, x.title)));
    if (twins[0]) pick.value = twins[0].id;
    const d = p.deployment;
    return [el("a", { href: "#" }, "← All passports"),
      el("div", {}, el("h1", { tabindex: "-1" }, p.title), el("p", { class: "claim" }, p.claim)),
      el("div", { class: "meta" }, el("span", { class: "chip" }, KIND[p.kind]), el("span", { class: "chip" }, p.track), p.network ? el("span", { class: "chip" }, NETWORK[p.network]) : null,
        p.as_of ? el("span", { class: "chip warn" }, "Recorded " + p.as_of) : null),
      el("section", { class: "not", "aria-label": "What this does NOT prove" }, el("h2", {}, "What this does NOT prove"), el("ul", {}, p.not_shown.map(x => el("li", {}, x)))),
      block("Status", vector(p)),
      block("Result", el("p", {}, p.result), p.obligations.length ? el("ul", { class: "ob" }, p.obligations.map(o => el("li", {},
        el("b", { class: o.verdict === "refuted" ? "s-refuted" : o.verdict === "proved" ? "s-recorded" : "s-unknown" }, o.verdict),
        el("span", {}, (o.group === "model" ? "Model: " : "") + o.id + (o.reason ? ` (${o.reason})` : ""))))) : null),
      p.assumptions.length ? block("Assumptions", el("ul", { class: "plain" }, [...new Set(p.assumptions)].map(a => el("li", {}, a)))) : null,
      block("What it’s about", kv([["Program SHA-256", p.artifact && hash(p.artifact.sha256)], ["Program size", p.artifact?.bytes && p.artifact.bytes.toLocaleString("en-US") + " bytes"],
        ["Source", p.source && link(p.source.url, p.source.path)], ["Source SHA-256", p.source?.sha256 && hash(p.source.sha256)], ["Commit", el("code", {}, p.revision)], ["Author", p.author],
        ["Tools", Object.entries(p.tool).map(([k, v]) => `${k} ${v}`).join(", ")],
        ["On " + (d ? NETWORK[d.cluster] : ""), d && `${d.address}, read at slot ${d.slot.toLocaleString("en-US")} on ${day(d.at)}`],
        ["Same bytes in", twins.length ? el("span", {}, twins.flatMap((x, i) => [i ? ", " : "", el("a", { href: "#" + x.id }, x.title)])) : null]])),
      p.evidence.length ? block("Evidence", p.evidence.map(e => file(p, e))) : block("Evidence", el("p", { class: "fine" }, "The record pins no receipt file. Follow the source link.")),
      p.replay ? block("The pinned replay", el("p", {}, `${p.replay.by} on ${p.replay.platform}, ${day(p.replay.at)}. ${p.replay.scope}`),
        p.replay.withdrawn ? el("p", {}, "Withdrawn: " + p.replay.withdrawn) : null,
        file(p, { path: `Review by ${p.replay.by}.json`, url: p.replay.review_url, sha256: p.replay.review_sha256, bytes: p.replay.bytes, served: true })) : null,
      p.runs.length || p.checks.length ? block("What people reported", p.checks.length ? el("p", { class: "fine" }, "Linked comments. A comment is not proof that a rerun took place, so it changes no status.") : null, el("ul", { class: "plain" },
        p.checks.map(c => el("li", {}, `${c.by}: ${c.found} `, link(c.url, "Read it"))), p.runs.map(r => el("li", {}, `${r.by}, ${day(r.at)}, ${r.tool}: ${r.found}`)))) : null,
      p.commands.length ? block("Do it yourself", el("p", { class: "fine" }, "In a checkout of the repository. A hash check identifies a file; only rerunning the checker repeats a proof."), p.commands.map(command)) : null,
      collectible(p),
      block("Link and compare", kv([["Passport ID", hash(p.id)]]), el("div", { class: "pick" }, el("label", {}, "Compare with", pick),
        el("button", { class: "btn", type: "button", on: () => { location.hash = p.id + ".." + pick.value; } }, "Compare")))];
  }

  function compare(a, b) {
    const rows = [["Kind", x => KIND[x.kind]], ["Claim", x => x.claim], ["Program SHA-256", x => x.artifact?.sha256], ["Program bytes", x => x.artifact?.bytes?.toLocaleString("en-US")],
      ["Source", x => x.source?.path], ["Source SHA-256", x => x.source?.sha256], ["Commit", x => x.revision], ["Tools", x => Object.entries(x.tool).map(e => e.join(" ")).join(", ")],
      ["Rules", x => x.obligations.map(o => `${o.verdict}: ${o.id}`).join("; ")], ["Assumptions", x => [...new Set(x.assumptions)].join(" ")], ["Network", x => NETWORK[x.network || ""]],
      ...Object.keys(CHECK).map(k => [CHECK[k], x => LABEL[x.status[k].state]])];
    const same = a.artifact && b.artifact && a.artifact.sha256 === b.artifact.sha256;
    return [el("a", { href: "#" + a.id }, "← " + a.title), el("h1", { tabindex: "-1" }, "Two passports, side by side"),
      el("p", { class: "claim" }, same ? "Both are about the same compiled program." : "These are not about the same compiled program, so their results can’t be added up or ranked."),
      el("div", { class: "diff", tabindex: "0", role: "region", "aria-label": "Differences" }, el("table", {}, el("colgroup", {}, el("col", { class: "k" }), el("col"), el("col")),
        el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Field"), [a, b].map(x => el("th", { scope: "col" }, el("a", { href: "#" + x.id }, x.title))))),
        el("tbody", {}, rows.map(([name, get]) => { const [x, y] = [get(a) || "Not stated", get(b) || "Not stated"];
          return el("tr", { class: x === y ? "same" : "" }, el("th", { scope: "row" }, name + (x === y ? "" : " ≠")), el("td", {}, x), el("td", {}, y)); }))))];
  }

  function missing(id) {
    const near = data.passports.filter(p => p.artifact?.sha256 === id || p.evidence.some(e => e.sha256 === id));
    return [el("a", { href: "#" }, "← All passports"), el("h1", { tabindex: "-1" }, near.length ? "That’s a file’s hash, not a passport" : "No passport has this ID"),
      el("p", { class: "claim" }, near.length ? "These passports are about that file:" : "It may be mistyped, or its evidence may have been replaced. We don’t show another one in its place."),
      el("ul", { class: "rows", style: "padding-inline:0" }, near.map(row))];
  }
  const withdrawn = p => [el("a", { href: "#" }, "← All passports"), el("h1", { tabindex: "-1" }, "This passport was withdrawn"), el("p", { class: "claim" }, data.revoked[p.id]),
    el("p", {}, "It was about: " + p.title + "."), ...p.evidence.map(e => file(p, e))];

  function route(event) {
    const at = decodeURIComponent(location.hash.slice(1)), ids = at.split("..");
    if (at === "main") return;
    const open = at !== "" && !$(at);
    if (open) {
      const found = ids.map(id => data.passports.find(p => p.id === id));
      const gone = found.find(p => p && data.revoked[p.id]);
      const view = found.includes(undefined) || ids.length > 2 ? missing(ids[found.indexOf(undefined)] || at) : gone ? withdrawn(gone) : ids.length === 2 ? compare(...found) : detail(found[0]);
      $("one").replaceChildren(el("div", { class: "view" }, view.filter(Boolean)));
      document.title = (found[0] ? found[0].title + " · " : "") + "Crust proof passports";
    } else document.title = "Crust proof passports";
    $("one").hidden = !open; $("list").hidden = open;
    if (event) { scrollTo(0, 0); (open ? $("one").querySelector("h1") : $("q")).focus({ preventScroll: true }); }
  }

  async function start() {
    try {
      const r = await fetch("/proofs.json");
      if (!r.ok) throw new Error("The passports didn’t load. Reload the page to try again.");
      const d = await r.json();
      if (!valid(d)) throw new Error("The passport file has a format this page doesn’t know, so nothing is shown.");
      data = d;
    } catch (err) {
      $("count").textContent = err instanceof TypeError || err instanceof SyntaxError ? "The passports didn’t load. Reload the page to try again." : err.message;
      return;
    }
    try {
      const list = await (await fetch("/cards/index.json")).json();
      for (const [id, c] of Object.entries(list.cards)) if (HEX.test(c.card) && HEX.test(c.art)) cards[id] = c;
    } catch { /* The page works without the pictures. */ }
    data.passports.forEach(p => { p.hay = hay(p); });
    const fill = (id, pairs) => $(id).append(...pairs.map(([v, t]) => el("option", { value: v }, t)));
    const used = key => [...new Set(data.passports.map(p => p[key]))];
    fill("kind", Object.entries(KIND).filter(([k]) => used("kind").includes(k)));
    fill("track", used("track").sort().map(t => [t, t]));
    fill("network", used("network").map(n => [n || "none", NETWORK[n || ""]]));
    $("words").append(...Object.entries(data.states).flatMap(([k, v]) => [el("dt", { class: "s-" + k }, MARK[k] + " " + LABEL[k]), el("dd", {}, v)]));
    $("waiting").append(...data.waiting.map(w => el("article", { class: "card" }, el("h3", {}, w.title), el("p", {}, w.note), link(w.url, "Read the draft"))));
    $("find").addEventListener("submit", e => e.preventDefault());
    $("find").addEventListener("input", list);
    addEventListener("hashchange", route);
    list(); route();
  }
  start();
})();
