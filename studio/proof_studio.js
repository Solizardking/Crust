/* Proof Studio, Stack, Start and Agents panels. Extends the existing Studio; it does not replace the editor. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const SECTIONS = ["proof", "stack", "start", "agents"];
  const el = (tag, props = {}, children = []) => {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === "text") node.textContent = v;
      else if (k === "class") node.className = v;
      else node.setAttribute(k, v);
    }
    for (const c of [].concat(children)) if (c) node.append(c);
    return node;
  };
  const LABELS = { verified: "Verified", failed: "Failed", refused: "Refused", not_run: "Not run", unknown: "Unknown",
                   open: "Open", stale: "Stale", degraded: "Degraded", ok: "OK", reported: "Reported", live: "Live",
                   repository_snapshot: "Repository snapshot", accepted: "Accepted" };
  const badge = (status) => el("span", { class: "ps-badge ps-" + String(status), text: LABELS[status] || String(status) });
  const when = (iso) => {
    if (!iso) return "unknown time";
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? String(iso) : d.toLocaleString() + " (your time)";
  };

  async function api(path, body) {
    const options = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" },
                                                 body: JSON.stringify(body) };
    const res = await fetch(path, options);
    let data = null;
    try { data = await res.json(); } catch { data = { error: "The server sent no JSON." }; }
    if (!res.ok) throw new Error((data && data.error) || ("HTTP " + res.status));
    return data;
  }

  function show(name) {
    document.querySelectorAll(".nav-pill").forEach((btn) => {
      const active = btn.dataset.section === name;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    ["ide", "lab", "computer", "playground", "github", "reference", ...SECTIONS].forEach((s) => {
      const node = $("section-" + s);
      if (node) node.hidden = s !== name;
    });
    if (name === "stack") loadStack();
    if (name === "proof") loadStarters();
    const heading = $("section-" + name) && $("section-" + name).querySelector("h2");
    if (heading) { heading.setAttribute("tabindex", "-1"); heading.focus({ preventScroll: true }); }
  }

  document.querySelectorAll('.nav-pill[data-ps]').forEach((btn) => btn.addEventListener("click", () => show(btn.dataset.section)));
  document.querySelectorAll('.nav-pill:not([data-ps])').forEach((btn) => btn.addEventListener("click", () => {
    SECTIONS.forEach((s) => { const n = $("section-" + s); if (n) n.hidden = true; });
  }));

  // ---- Proof Studio -------------------------------------------------------------------------------------
  let starters = null;
  let lastRun = null;
  const source = () => $("ps-source");

  async function loadStarters() {
    if (starters) return;
    try {
      const data = await api("/api/proof-studio/starters");
      starters = data.starters;
      const box = $("ps-starters");
      box.replaceChildren(...starters.map((s) => {
        const b = el("button", { type: "button", class: "ps-starter", "data-id": s.id });
        b.append(el("strong", { text: s.title }), el("small", { text: s.summary }),
                 el("code", { text: s.file + " · " + s.bytes + " B" }));
        b.addEventListener("click", () => {
          source().value = s.source;
          $("ps-file").textContent = s.file;
          markStep(1);
          $("ps-status").textContent = "Loaded " + s.title + ". Next: edit if you like, then compile and prove.";
          source().focus();
        });
        return b;
      }));
    } catch (e) {
      $("ps-status").textContent = "Could not load starters: " + e.message;
    }
  }

  function markStep(n) {
    document.querySelectorAll("#ps-steps li").forEach((li, i) => li.classList.toggle("done", i < n));
  }

  function kv(rows) {
    const dl = el("dl", { class: "ps-kv" });
    for (const [k, v] of rows) {
      if (v === undefined) continue;
      dl.append(el("dt", { text: k }), el("dd", { class: "mono", text: v === null ? "—" : String(v) }));
    }
    return dl;
  }

  function table(head, rows) {
    const t = el("table", { class: "ps-table" });
    const tr = el("tr");
    head.forEach((h) => tr.append(el("th", { scope: "col", text: h })));
    t.append(el("thead", {}, tr));
    const tb = el("tbody");
    rows.forEach((r) => { const row = el("tr"); r.forEach((c) => row.append(c instanceof Node ? el("td", {}, c) : el("td", { text: String(c ?? "—") }))); tb.append(row); });
    t.append(tb);
    return el("div", { class: "ps-scroll" }, t);
  }

  function markError(err) {
    const line = $("ps-error-line");
    if (!err) { line.hidden = true; line.textContent = ""; source().removeAttribute("aria-invalid"); return; }
    line.hidden = false;
    line.textContent = (err.line ? "Line " + err.line + (err.column ? ", column " + err.column : "") + ": " : "") + err.message;
    source().setAttribute("aria-invalid", "true");
    if (err.line) {
      const lines = source().value.split("\n");
      let start = 0;
      for (let i = 0; i < err.line - 1 && i < lines.length; i++) start += lines[i].length + 1;
      source().focus();
      source().setSelectionRange(start, start + (lines[err.line - 1] || "").length);
    }
  }

  function renderRun(r) {
    const out = $("ps-results");
    out.replaceChildren();
    if (r.status === "refused" && r.error) {
      markError(r.error);
      out.append(el("div", { class: "ps-card" }, [el("h3", {}, [badge("refused"), " The compiler refused this source"]),
        el("p", { class: "mono", text: r.error.message }),
        el("p", { class: "hint", text: "Nothing was compiled or proved. The line is selected in the editor." })]));
      return;
    }
    markError(null);
    markStep(6);
    const card = el("div", { class: "ps-card ps-evidence" });
    card.append(el("h3", {}, [badge(r.status), " Evidence for " + r.program]));
    card.append(kv([
      ["Source sha256", r.source_sha256], ["ELF sha256", r.artifact.sha256], ["ELF bytes", r.artifact.bytes],
      ["ISA", r.artifact.isa], ["Compiler sha256", r.toolchain.compiler_sha256],
      ["Server commit", r.toolchain.commit || "not reported by this server"],
      ["Z3", r.proof.solver + " · " + (r.proof.paths ?? "—") + " paths · " + (r.proof.queries ?? "—") + " queries"],
      ["Lean", (LABELS[r.lean.status] || r.lean.status) + " · " + (r.lean.scope || "")],
      ["Reference", LABELS[r.reference.status] || r.reference.status],
      ["Max local CU", r.measured_compute_units.max ?? "not measured"],
      ["Elapsed", r.elapsed_ms + " ms"], ["Checked at", when(r.checked_at)],
    ]));
    card.append(el("p", { class: "hint", text: "Not covered: " + r.not_covered.join("; ") + ". This card is not a signature." }));
    out.append(card);

    const st = el("div", { class: "ps-card" }, el("h3", { text: "Stages" }));
    st.append(table(["Stage", "Result", "What happened"], r.stages.map((s) => [s.stage.replace("_", " "), badge(s.status), s.summary || ""])));
    out.append(st);

    const tv = el("div", { class: "ps-card" }, el("h3", { text: "Typed program" }));
    tv.append(el("p", { class: "hint", text: r.typed.kind }));
    tv.append(table(["Account", "Fields", "Rules"], r.typed.accounts.map((a) => [a.name,
      a.fields.map((f) => f.name + ": " + f.type).join(", "), a.rules.join("; ") || "—"])));
    tv.append(table(["Instruction", "Accounts", "Arguments", "Statements"], r.typed.instructions.map((i) => [i.name,
      i.accounts.map((a) => a.name + " (" + a.kind + (a.type ? " " + a.type : "") + ")").join(", "),
      i.args.map((a) => a.name + ": " + a.type).join(", ") || "—", i.statements])));
    out.append(tv);

    const art = el("div", { class: "ps-card" }, el("h3", { text: "ELF, ABI and IDL" }));
    art.append(kv([["Valid ELF", r.artifact.elf.valid_elf], ["Valid sBPF", r.artifact.elf.valid_sbpf],
                   ["Machine", r.artifact.elf.machine], ["sBPF flags", r.artifact.elf.sbpf_flags],
                   ["Static instructions", r.artifact.static ? r.artifact.static.instruction_count : "not available"],
                   ["Static note", r.artifact.static ? r.artifact.static.note : undefined]]));
    const dl = el("button", { type: "button", class: "outline", text: "Download .so" });
    dl.addEventListener("click", () => download(r.program + ".so", Uint8Array.from(atob(r.artifact.binary_b64), (c) => c.charCodeAt(0)), "application/octet-stream"));
    const idl = el("details", {}, [el("summary", { text: "IDL (Anchor-style JSON)" }), el("pre", { text: JSON.stringify(r.artifact.idl, null, 2) })]);
    art.append(dl, idl);
    out.append(art);

    const pr = el("div", { class: "ps-card" }, [el("h3", {}, [badge(r.proof.status), " Z3 proof"])]);
    pr.append(el("p", { text: r.proof.summary || "" }));
    if (r.proof.rules && r.proof.rules.length) {
      pr.append(table(["Instruction", "Rule", "Line", "Result", "Counterexample"], r.proof.rules.map((x) => [x.instruction, x.rule, x.line,
        badge(x.status === "proved" ? "verified" : "failed"), x.example ? JSON.stringify(x.example) : "—"])));
    }
    if (r.proof.limits) pr.append(el("details", {}, [el("summary", { text: "What the proof trusts and does not cover" }),
      el("ul", {}, r.proof.limits.map((l) => el("li", { text: l })))]));
    out.append(pr);

    const ln = el("div", { class: "ps-card" }, [el("h3", {}, [badge(r.lean.status), " Lean check"])]);
    ln.append(el("p", { text: r.lean.summary || "" }));
    if (r.lean.sha256) ln.append(kv([["lean/Once.lean sha256", r.lean.sha256], ["Lean", r.lean.lean_version],
                                     ["Theorems", (r.lean.theorems || []).join(", ")]]));
    out.append(ln);

    const rf = el("div", { class: "ps-card" }, [el("h3", {}, [badge(r.reference.status), " Reference execution"])]);
    rf.append(el("p", { text: r.reference.summary || "" }));
    if (r.reference.scope) rf.append(el("p", { class: "hint", text: "Scope: " + r.reference.scope }));
    const steps = r.reference.steps || [];
    if (steps.length && "vm_accepted" in steps[0]) {
      rf.append(table(["Amount", "Saved before", "VM accepted", "VM saved after", "Reference accepted", "Reference saved after", "CU", "Same"],
        steps.map((s) => [s.amount, s.before_saved, s.vm_accepted, s.vm_saved_after, s.reference_accepted, s.reference_saved_after, s.compute_units, s.same ? "yes" : "no"])));
    } else if (steps.length) {
      rf.append(table(["Instruction", "Arguments", "Result", "Error", "CU", "State changed", "Refusal rolled back", "After"],
        steps.map((s) => [s.instruction, s.args ? JSON.stringify(s.args) : "—", s.status, s.error || s.why || "—", s.compute_units ?? "—",
          s.state_changed === undefined ? "—" : String(s.state_changed), s.refusal_rolled_back === null || s.refusal_rolled_back === undefined ? "—" : String(s.refusal_rolled_back),
          s.after ? JSON.stringify(s.after) : "—"])));
    }
    out.append(rf);
  }

  function download(name, data, type) {
    const blob = data instanceof Blob ? data : new Blob([data], { type });
    const a = el("a", { href: URL.createObjectURL(blob), download: name });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  async function runProof() {
    const btn = $("ps-run");
    btn.disabled = true;
    $("ps-status").textContent = "Compiling, proving and replaying in the sandbox…";
    const t0 = performance.now();
    try {
      const r = await api("/api/proof-studio/run", { source: source().value });
      lastRun = r;
      renderRun(r);
      $("ps-export").disabled = !r.receipt;
      $("ps-status").textContent = "Done in " + Math.round(performance.now() - t0) + " ms (round trip). Result: " + (LABELS[r.status] || r.status) + ".";
    } catch (e) {
      $("ps-status").textContent = "Could not run: " + e.message;
    } finally {
      btn.disabled = false;
    }
  }

  function exportReceipt() {
    if (!lastRun || !lastRun.receipt) return;
    download((lastRun.program || "program") + ".proof-studio-receipt.json", JSON.stringify(lastRun.receipt, null, 2) + "\n", "application/json");
  }

  async function importReceipt(file) {
    if (!file) return;
    if (file.size > 262144) { $("ps-import-result").textContent = "That file is too large to be a receipt."; return; }
    let receipt;
    try { receipt = JSON.parse(await file.text()); } catch { $("ps-import-result").textContent = "That file is not JSON."; return; }
    $("ps-import-result").textContent = "Rebuilding from the receipt's source…";
    try {
      const r = await api("/api/proof-studio/check-receipt", { receipt });
      const box = $("ps-import-result");
      box.replaceChildren(badge(r.status), document.createTextNode(r.holds ? " The receipt matches a fresh rebuild." : " The receipt does not match a fresh rebuild."));
      if (r.differences.length) box.append(el("ul", {}, r.differences.map((d) => el("li", { class: "mono", text: d }))));
      box.append(el("p", { class: "hint", text: r.note }));
      if (r.rebuilt && r.rebuilt.receipt) { source().value = receipt.source; lastRun = r.rebuilt; renderRun(r.rebuilt); $("ps-export").disabled = false; }
    } catch (e) {
      $("ps-import-result").textContent = "Refused: " + e.message;
    }
  }

  $("ps-run").addEventListener("click", runProof);
  $("ps-export").addEventListener("click", exportReceipt);
  $("ps-import").addEventListener("change", (e) => importReceipt(e.target.files[0]));
  source().addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); runProof(); } });
  source().addEventListener("input", () => { $("ps-export").disabled = true; });
  $("ps-break").addEventListener("click", () => {
    const line = "    require piggy.saved + amount <= piggy.cap;\n";
    if (source().value.includes(line)) { source().value = source().value.replace(line, ""); $("ps-status").textContent = "Removed the cap check. Run again to see Z3 find an input that breaks the rule."; }
    else { $("ps-status").textContent = "Load the piggy bank starter first, or the cap check is already gone."; }
  });

  // ---- Stack ---------------------------------------------------------------------------------------------
  let stackLoadedAt = 0;
  function link(l) { return el("a", { href: l.url, target: "_blank", rel: "noopener noreferrer", text: l.text }); }

  function renderStack(data) {
    const grid = $("stack-cards");
    grid.replaceChildren(...data.cards.map((c) => {
      const card = el("article", { class: "ps-card stack-card", "aria-labelledby": "stack-" + c.id });
      card.append(el("h3", { id: "stack-" + c.id }, [badge(c.state), " " + c.title]));
      if (c.summary) card.append(el("p", { text: c.summary }));
      if (c.id === "oracle") {
        const rows = [["State", c.state], ["Observed at", c.observed_at ? when(c.observed_at) : "unknown"],
                      ["Reading age", c.age_seconds === null || c.age_seconds === undefined ? "unknown" : c.age_seconds + " s"],
                      ["Network", c.network || "unknown"], ["Program", c.program], ["Program readback", c.program_readback || "unknown"]];
        if (c.price && c.price.value) {
          const v = Number(c.price.value) / Math.pow(10, c.price.decimals || 0);
          rows.push(["Price in market", v.toFixed(c.price.decimals || 0) + " (" + (c.price.feed || "feed") + ", age " + c.price.age_seconds + " s of " + c.price.limit_seconds + " s)"]);
          rows.push(["Confidence", c.price.confidence === null ? "none: " + (c.price.confidence_note || "") : String(c.price.confidence)]);
        } else rows.push(["Price in market", "not shown: reading is stale, refused or unknown"]);
        if (c.sampling_1h) {
          const w = c.sampling_1h;
          rows.push(["Last hour samples", w.sampled + "/" + w.scheduled + " sampled · open " + w.open + " · stale " + w.stale + " · refused " + w.refused + " · unknown " + w.unknown]);
        }
        rows.push(["Mainnet", "no-go"]);
        card.append(kv(rows));
      }
      if (c.id === "observer") {
        card.append(kv([["Status HTTP", c.status_http ?? "none"], ["Health HTTP", c.health_http ?? "none"], ["Cluster", c.cluster],
                        ["Last error", c.last_error], ["Trust model", c.trust_model]]));
        if (c.note) card.append(el("p", { class: "hint", text: c.note }));
      }
      if (c.id === "spotlight") {
        card.append(kv([["Contributors listed", c.contributors], ["Accepted slots", c.accepted_slots], ["Paid slots", c.paid_slots],
                        ["Last sync", c.last_sync ? when(c.last_sync) : c.snapshot]]));
        if (c.note) card.append(el("p", { class: "hint", text: c.note }));
      }
      if (c.reading) {
        const r = c.reading;
        card.append(kv([["What it means", r.state_text], ["Evidence", r.evidence_text], ["Compared with", r.reference],
                        ["Last slot", r.slot ?? "unknown"], ["Slots behind the reference", r.lag_slots ?? "unknown"],
                        ["Age of the reading", r.evidence === "recorded_replay" ? "none, it is a recording" : r.age_seconds === null ? "unknown" : r.age_seconds + " s"],
                        ["Not checked", r.complete ? "nothing left out" : r.not_checked.join(", ")], ["Voting", r.voting]]));
      }
      if (c.shown && c.shown.length) card.append(kv(c.shown.map((s) => [s.label, s.value])));
      if (c.gate) card.append(el("p", { class: "hint", text: "Gate: " + c.gate + (c.evidence ? " · " + c.evidence : "") }));
      if (c.scope_note) card.append(el("p", { class: "hint", text: c.scope_note }));
      if (c.missing && c.missing.length) card.append(el("details", {}, [el("summary", { text: "Still missing" }), el("ul", {}, c.missing.map((m) => el("li", { text: m })))]));
      if (c.why) card.append(el("p", { class: "ps-why", text: "Why: " + c.why }));
      card.append(el("p", { class: "hint mono", text: "Source: " + (c.source || "—") + " · fetched " + when(c.fetched_at) }));
      if (c.links && c.links.length) card.append(el("p", { class: "ps-links" }, c.links.flatMap((l, i) => [i ? " · " : "", link(l)])));
      return card;
    }));
    $("stack-status").textContent = "Updated " + when(data.generated_at) + ". " + data.note;
  }

  async function loadStack(force) {
    if (!force && Date.now() - stackLoadedAt < 30000) return;
    $("stack-status").textContent = "Reading the stack…";
    try {
      renderStack(await api("/api/stack"));
      stackLoadedAt = Date.now();
    } catch (e) {
      $("stack-status").textContent = "Stack status unavailable: " + e.message + ". Nothing is shown as open.";
    }
  }
  $("stack-refresh").addEventListener("click", () => loadStack(true));

  const fromHash = () => {
    const h = location.hash.slice(1);
    if (SECTIONS.includes(h)) show(h);
  };
  addEventListener("hashchange", fromHash);
  fromHash();
})();
