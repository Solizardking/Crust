/* Crust Software Factory Workspace Preview (M2). Read-only inspection + fail-closed receipt verification. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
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

  async function loadOverview() {
    const target = $("fw-content");
    if (!target) return;
    target.textContent = "Loading Factory Workspace overview...";
    try {
      const res = await fetch("/api/factory/overview");
      const data = await res.json();
      target.textContent = "";
      const passport = data.reference_passport && data.reference_passport.passport;

      target.append(el("div", { class: "fw-banner", role: "note" }, [
        el("strong", { text: "Read-only M2 preview: " }),
        document.createTextNode(data.worker_security_status.trusted_input_only_notice + " " + data.controls.reason)
      ]));

      const timeline = el("ol", { class: "fw-timeline", "aria-label": "Factory pipeline states" });
      const curState = passport ? passport.state : "";
      let reached = true;
      for (const st of data.pipeline_states || []) {
        const li = el("li", { class: reached ? "fw-done" : "", text: st });
        timeline.append(li);
        if (st === curState) reached = false;
      }

      const controlsCard = el("section", { class: "fw-card" }, [
        el("h3", { text: "Safety Controls (Disabled by Policy)" }),
        el("span", { class: "fw-pill fw-pill-nogo", text: "Mainnet Deploy: NO-GO" }),
        el("span", { class: "fw-pill fw-pill-nogo", text: "Devnet Deploy: Disabled" }),
        el("span", { class: "fw-pill fw-pill-nogo", text: "Wallet Signing: Disabled" }),
        el("span", { class: "fw-pill fw-pill-nogo", text: "Public Voting: NO-GO" }),
        el("p", { class: "muted", text: "Source timestamp: " + (data.source_timestamp || "unknown") }),
        timeline
      ]);

      const parity = data.cross_architecture_parity || {};
      const parityCard = el("section", { class: "fw-card" }, [
        el("h3", { text: "Cross-Architecture Parity (agent_budget.so)" }),
        el("p", { class: "mono", text: "Linux x86_64 (local): " + (parity.linux_x86_64_locally_reproduced ? parity.linux_x86_64_locally_reproduced.elf_bytes + " B · " + parity.linux_x86_64_locally_reproduced.elf_sha256.slice(0, 16) + "..." : "n/a") }),
        el("p", { class: "mono", text: "macOS arm64 (owner-reported): " + (parity.macos_arm64_owner_reported ? parity.macos_arm64_owner_reported.elf_bytes + " B · " + parity.macos_arm64_owner_reported.elf_sha256_prefix + "... (" + parity.macos_arm64_owner_reported.verifier_id + ")" : "n/a") })
      ]);

      const grid = el("div", { class: "fw-grid" }, [controlsCard, parityCard]);
      if (passport) {
        const gatesCard = el("section", { class: "fw-card" }, [
          el("h3", { text: "Reference Passport Gates (" + passport.job_id + ")" }),
          el("p", { class: "mono", text: "content_sha256: " + passport.content_sha256 }),
          el("p", { class: "muted", text: "Executable Z3: " + passport.executable_proof.proved_count + "/" + passport.executable_proof.total_count + " · Lean 4 model (separate): " + passport.model_proof.proved_count + "/" + passport.model_proof.total_count + " · LiteSVM replay: " + passport.runtime_replay.passed_count + "/" + passport.runtime_replay.total_count })
        ]);
        for (const [g, gv] of Object.entries(passport.gates || {})) {
          gatesCard.append(el("span", { class: gv.verdict === "passed" ? "fw-pill fw-pill-pass" : "fw-pill fw-pill-nogo", text: g + ": " + gv.verdict + " (" + gv.evidence_status + ")" }));
        }
        grid.append(gatesCard);
      }
      target.append(grid);
    } catch (err) {
      target.textContent = "Failed to load Factory overview: " + String(err);
    }
  }

  async function verifyPastedReceipt() {
    const box = $("fw-receipt-input");
    const out = $("fw-verify-output");
    if (!box || !out) return;
    try {
      const parsed = JSON.parse(box.value);
      const res = await fetch("/api/factory/verify-receipt", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ receipt: parsed })
      });
      const body = await res.json();
      out.textContent = JSON.stringify(body, null, 2);
    } catch (err) {
      out.textContent = "Invalid JSON or verification error: " + String(err);
    }
  }

  window.addEventListener("DOMContentLoaded", () => {
    const refresh = $("fw-refresh");
    if (refresh) refresh.addEventListener("click", loadOverview);
    const verifyBtn = $("fw-verify-btn");
    if (verifyBtn) verifyBtn.addEventListener("click", verifyPastedReceipt);
    loadOverview();
  });
})();
