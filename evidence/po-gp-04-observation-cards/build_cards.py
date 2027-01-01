#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic offline generator for PO-GP-04 observation evidence cards.

Reads fixtures/fictional_observations.json, independently validates every
fictional arithmetic tuple and fail-closed policy invariant, and renders
accessible static HTML5 (cards.html) plus canonical manifest.json and
SHA256SUMS. Zero third-party dependencies, zero network access, zero
ephemeral timestamps in generated output.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
FIXTURE_PATH = BASE_DIR / "fixtures" / "fictional_observations.json"

ALLOWED_TIER1_STATUS = {"demo_only", "not_run", "unknown", "refused_by_schema"}
ALLOWED_TIER2_STATUS = {
    "host_differential_only",
    "model_only",
    "local_artifact_recorded",
    "not_run",
    "unknown",
}
ALLOWED_TIER3_STATUS = {"unqualified", "unknown", "not_run"}
ALLOWED_SUBSTATES = {
    "not_run",
    "unknown",
    "unpinned",
    "documented_scope",
    "recorded_fictional_placeholder",
}

FORBIDDEN_REAL_TICKER_RE = re.compile(
    r"\b(SOL/USD|BTC/USD|ETH/USD|USDC|USDT|AAPL|NVDA|TSLA|SPY|QQQ)\b",
    re.IGNORECASE,
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def format_substate_pill(value: str) -> str:
    esc = html.escape(value.upper().replace("_", " "))
    if value == "not_run":
        return f'<span class="pill pill-state-notrun"><span aria-hidden="true">&#9675;</span> NOT RUN</span>'
    if value in ("unknown", "unpinned"):
        return f'<span class="pill pill-state-unknown"><span aria-hidden="true">&#63;</span> {esc}</span>'
    return f'<span class="pill pill-no-verdict">{esc}</span>'


def validate_fixture(data: dict[str, Any]) -> list[dict[str, Any]]:
    if data.get("fictional_only") is not True:
        raise ValueError("Top-level fictional_only must be strictly true.")
    if data.get("overall_trust_verdict_allowed") is not False:
        raise ValueError("overall_trust_verdict_allowed must be strictly false.")
    cards = data.get("cards")
    if not isinstance(cards, list) or not cards:
        raise ValueError("cards must be a non-empty list.")

    computed_summaries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for card in cards:
        cid = card.get("card_id", "")
        if not cid or cid in seen_ids:
            raise ValueError(f"Duplicate or empty card_id: {cid!r}")
        seen_ids.add(cid)

        if card.get("fictional_only") is not True:
            raise ValueError(f"{cid}: fictional_only must be strictly true.")
        if card.get("overall_trust_verdict") is not None:
            raise ValueError(f"{cid}: overall_trust_verdict must be null (no trust verdict).")

        inst = card.get("instrument_label", "")
        if FORBIDDEN_REAL_TICKER_RE.search(inst):
            raise ValueError(f"{cid}: real market ticker forbidden in instrument_label: {inst!r}")
        if "SYNTH-" not in inst or "FICT-" not in inst:
            raise ValueError(f"{cid}: instrument_label must carry SYNTH-/FICT- synthetic markers.")

        obs = card["observation"]
        samples = obs["samples_int"]
        if not (isinstance(samples, list) and len(samples) == 3 and all(isinstance(x, int) for x in samples)):
            raise ValueError(f"{cid}: samples_int must contain exactly 3 integers.")

        sorted_s = sorted(samples)
        median_calc = sorted_s[1]
        spread_calc = sorted_s[2] - sorted_s[0]
        if median_calc != obs["expected_median_int"]:
            raise ValueError(f"{cid}: median mismatch ({median_calc} != {obs['expected_median_int']}).")
        if spread_calc != obs["expected_display_spread_int"]:
            raise ValueError(f"{cid}: spread mismatch ({spread_calc} != {obs['expected_display_spread_int']}).")

        obs_slot = obs["observation_slot"]
        ref_slot = obs["reference_slot"]
        max_age = obs["max_age_slots"]
        age = ref_slot - obs_slot
        if age < 0:
            fresh_code = "refused_future_skew"
        elif age > max_age:
            fresh_code = "stale"
        else:
            fresh_code = "within_fictional_window"

        tiers = card["tiers"]
        t1 = tiers["host_signature_demo"]
        t2 = tiers["compiled_correspondence"]
        t3 = tiers["unqualified_provider_status"]

        if t1["status"] not in ALLOWED_TIER1_STATUS:
            raise ValueError(f"{cid}: invalid tier 1 status {t1['status']!r}")
        if t2["status"] not in ALLOWED_TIER2_STATUS:
            raise ValueError(f"{cid}: invalid tier 2 status {t2['status']!r}")
        if t3["status"] not in ALLOWED_TIER3_STATUS:
            raise ValueError(f"{cid}: invalid tier 3 status {t3['status']!r}")

        for field in ("model_proof_state", "compiled_elf_state", "validator_runtime_state"):
            if t2[field] not in ALLOWED_SUBSTATES:
                raise ValueError(f"{cid}: invalid tier 2 substate {field}={t2[field]!r}")
        for field in ("feed_mapping_pin_state", "display_entitlement_state", "live_publisher_auth_state"):
            if t3[field] not in ALLOWED_SUBSTATES:
                raise ValueError(f"{cid}: invalid tier 3 substate {field}={t3[field]!r}")

        card_hash = sha256_bytes(canonical_json(card).encode("utf-8"))
        computed_summaries.append(
            {
                "card_id": cid,
                "instrument_label": inst,
                "age_slots": age,
                "freshness_code": fresh_code,
                "median_int": median_calc,
                "display_spread_int": spread_calc,
                "tier1_status": t1["status"],
                "tier2_status": t2["status"],
                "tier3_status": t3["status"],
                "card_sha256": card_hash,
            }
        )

    return computed_summaries


def render_card_html(card: dict[str, Any], summary: dict[str, Any]) -> str:
    cid = html.escape(card["card_id"])
    cid_slug = html.escape(card["card_id"].lower())
    inst = html.escape(card["instrument_label"])
    title = html.escape(card["scenario_title"])
    tags_attr = html.escape(" ".join(card.get("scenario_tags", [])))
    obs = card["observation"]
    t1 = card["tiers"]["host_signature_demo"]
    t2 = card["tiers"]["compiled_correspondence"]
    t3 = card["tiers"]["unqualified_provider_status"]

    samples_str = ", ".join(str(x) for x in obs["samples_int"])
    age = summary["age_slots"]
    age_display = f"{age} slots" if age >= 0 else f"REFUSED ({age} slots; future skew)"

    non_claims_li = "\n".join(f"              <li>{html.escape(item)}</li>" for item in card["non_claims"])
    raw_json_esc = html.escape(canonical_json(card).rstrip("\n"))

    return f"""        <article class="evidence-card" id="{cid_slug}" data-card-id="{cid}" data-tags="{tags_attr}" aria-labelledby="title-{cid_slug}">
          <header class="card-header">
            <div>
              <p class="card-id">{cid} · {inst}</p>
              <h3 id="title-{cid_slug}">{title}</h3>
              <p class="card-subtitle">Fictional unit scale: {html.escape(obs["unit_scale"])}</p>
            </div>
            <div class="card-flags">
              <span class="pill pill-fictional"><span aria-hidden="true">&#9635;</span> FICTIONAL VALUES ONLY</span>
              <span class="pill pill-no-verdict"><span aria-hidden="true">&#8709;</span> NO TRUST VERDICT</span>
            </div>
          </header>

          <section class="obs-box" aria-labelledby="obs-heading-{cid_slug}">
            <h4 id="obs-heading-{cid_slug}">Fictional Observation Tuple (Synthetic Integer Display)</h4>
            <dl class="obs-dl">
              <div><dt>Synthetic samples (3-tuple)</dt><dd>[{html.escape(samples_str)}]</dd></div>
              <div><dt>Integer median</dt><dd>{summary["median_int"]}</dd></div>
              <div><dt>Display spread (max - min)</dt><dd>{summary["display_spread_int"]}</dd></div>
              <div><dt>Slot delta (ref - obs)</dt><dd>{html.escape(age_display)}</dd></div>
              <div><dt>Fictional freshness boundary</dt><dd>{html.escape(obs["freshness_label"])}</dd></div>
            </dl>
          </section>

          <div class="tiers-container">
            <section class="tier-panel" data-tier="host-signature-demo" data-status="{html.escape(t1["status"])}" aria-labelledby="t1-{cid_slug}">
              <h4 id="t1-{cid_slug}"><span aria-hidden="true">&#9632;</span> Tier 1: Host Signature Demonstration</h4>
              <span class="tier-badge">{html.escape(t1["badge_text"])}</span>
              <p class="tier-summary">{html.escape(t1["summary"])}</p>
              <dl class="tier-dl">
                <div><dt>Status token</dt><dd>{format_substate_pill(t1["status"])}</dd></div>
                <div><dt>Checked object</dt><dd>{html.escape(t1["checked_object"])}</dd></div>
                <div><dt>Source citation pin</dt><dd><code>{html.escape(t1["reference_pin"])}</code></dd></div>
              </dl>
              <p class="tier-limit"><strong>Does not establish:</strong> {html.escape(t1["does_not_establish"])}</p>
            </section>

            <section class="tier-panel" data-tier="compiled-correspondence" data-status="{html.escape(t2["status"])}" aria-labelledby="t2-{cid_slug}">
              <h4 id="t2-{cid_slug}"><span aria-hidden="true">&#9670;</span> Tier 2: Compiled Correspondence</h4>
              <span class="tier-badge">{html.escape(t2["badge_text"])}</span>
              <p class="tier-summary">{html.escape(t2["summary"])}</p>
              <dl class="tier-dl">
                <div><dt>Model proof</dt><dd>{format_substate_pill(t2["model_proof_state"])}</dd></div>
                <div><dt>Compiled ELF artifact</dt><dd>{format_substate_pill(t2["compiled_elf_state"])}</dd></div>
                <div><dt>Validator runtime replay</dt><dd>{format_substate_pill(t2["validator_runtime_state"])}</dd></div>
                <div><dt>Source citation pin</dt><dd><code>{html.escape(t2["reference_pin"])}</code></dd></div>
              </dl>
              <p class="tier-limit"><strong>Does not establish:</strong> {html.escape(t2["does_not_establish"])}</p>
            </section>

            <section class="tier-panel" data-tier="unqualified-provider-status" data-status="{html.escape(t3["status"])}" aria-labelledby="t3-{cid_slug}">
              <h4 id="t3-{cid_slug}"><span aria-hidden="true">&#9650;</span> Tier 3: Unqualified Provider Status</h4>
              <span class="tier-badge">{html.escape(t3["badge_text"])}</span>
              <p class="tier-summary">{html.escape(t3["summary"])}</p>
              <dl class="tier-dl">
                <div><dt>Numeric feed-ID pin</dt><dd>{format_substate_pill(t3["feed_mapping_pin_state"])}</dd></div>
                <div><dt>Display entitlement</dt><dd>{format_substate_pill(t3["display_entitlement_state"])}</dd></div>
                <div><dt>Live publisher auth</dt><dd>{format_substate_pill(t3["live_publisher_auth_state"])}</dd></div>
                <div><dt>Execution eligibility</dt><dd><code>{html.escape(t3["execution_eligibility"])}</code></dd></div>
                <div><dt>Source citation pin</dt><dd><code>{html.escape(t3["reference_pin"])}</code></dd></div>
              </dl>
              <p class="tier-limit"><strong>Does not establish:</strong> {html.escape(t3["does_not_establish"])}</p>
            </section>
          </div>

          <details class="provenance-details">
            <summary>Provenance, explicit non-claims, and raw fictional JSON ({cid})</summary>
            <ul class="non-claims-list">
{non_claims_li}
            </ul>
            <p id="json-cap-{cid_slug}">Canonical fictional fixture JSON:</p>
            <pre class="code-block" role="region" aria-labelledby="json-cap-{cid_slug}" tabindex="0"><code>{raw_json_esc}</code></pre>
          </details>

          <footer class="card-footer">
            <span>Overall trust verdict: <strong>NONE (omitted by policy)</strong></span>
            <span>Fixture SHA-256: <code>{summary["card_sha256"][:16]}&hellip;</code></span>
          </footer>
        </article>"""


def render_table_rows(cards: list[dict[str, Any]], summaries: list[dict[str, Any]]) -> str:
    rows: list[str] = []
    for card, summary in zip(cards, summaries):
        cid = html.escape(card["card_id"])
        cid_slug = html.escape(card["card_id"].lower())
        inst = html.escape(card["instrument_label"])
        t1 = html.escape(card["tiers"]["host_signature_demo"]["badge_text"])
        t2 = html.escape(card["tiers"]["compiled_correspondence"]["badge_text"])
        t3 = html.escape(card["tiers"]["unqualified_provider_status"]["badge_text"])
        rows.append(
            f"""            <tr>
              <th scope="row"><a href="#{cid_slug}">{cid}</a> ({inst})</th>
              <td>{summary["median_int"]} (spread {summary["display_spread_int"]})</td>
              <td>{t1}</td>
              <td>{t2}</td>
              <td>{t3}</td>
              <td>None (omitted)</td>
            </tr>"""
        )
    return "\n".join(rows)


def render_html(data: dict[str, Any], summaries: list[dict[str, Any]], fixture_sha: str) -> str:
    cards_markup = "\n".join(
        render_card_html(card, summary) for card, summary in zip(data["cards"], summaries)
    )
    table_rows = render_table_rows(data["cards"], summaries)
    total = len(data["cards"])

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>PO-GP-04 Offline Observation Evidence Cards | Percolator x Crust Research</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <header class="site-header">
    <div class="page-shell">
      <a href="#main-content" class="skip-link visually-hidden">Skip to main evidence cards</a>
      <p class="eyebrow">PO-GP-04 · Percolator x Crust Offline Research Presentation · Base rev <code>{html.escape(data["pinned_main_revision"][:12])}</code></p>
      <nav class="primary-nav" aria-label="Evidence sections">
        <ul>
          <li><a href="#tier-definitions">Three Evidence Tiers</a></li>
          <li><a href="#evidence-cards">Fictional Evidence Cards ({total})</a></li>
          <li><a href="#comparison-matrix">Comparison Table</a></li>
          <li><a href="#source-citations">Pinned Citations</a></li>
          <li><a href="#scope-boundaries">Scope &amp; Non-Claims</a></li>
        </ul>
      </nav>
      <p class="fictional-banner" role="note">
        <span aria-hidden="true">&#9888;</span>
        FICTIONAL OFFLINE RESEARCH ONLY — Zero live market feeds, zero trust decisions, zero signing, zero execution. Every numeric value below is synthetic.
      </p>
    </div>
  </header>

  <main class="page-shell">
    <h1 id="main-content" tabindex="-1">Observation Evidence Presentation Cards (PO-GP-04)</h1>
    <p>
      This static, offline document demonstrates accessible presentation of fictional oracle observation records while enforcing strict structural, visual, and semantic separation across three independent evidence tiers. In alignment with Crust&rsquo;s evidence-set principle, <strong>no combined trust score or overall pass/fail verdict is ever synthesized</strong>: a host-side demo never vouches for a compiled artifact, and neither ever qualifies a provider.
    </p>

    <section id="tier-definitions" aria-labelledby="tier-defs-heading">
      <h2 id="tier-defs-heading">Three Strictly Separated Evidence Tiers</h2>
      <div class="tier-legend">
        <div class="legend-item" data-tier="host-signature-demo">
          <h3><span aria-hidden="true">&#9632;</span> Tier 1: Host Signature Demonstration</h3>
          <p>Synthetic local framing/signature demonstration only. Never authenticates a live network publisher or on-chain signer.</p>
        </div>
        <div class="legend-item" data-tier="compiled-correspondence">
          <h3><span aria-hidden="true">&#9670;</span> Tier 2: Compiled Correspondence</h3>
          <p>Separates model scope, host arithmetic differential checks, compiled ELF artifacts, and validator runtime replay (explicitly marking <code>NOT RUN</code>).</p>
        </div>
        <div class="legend-item" data-tier="unqualified-provider-status">
          <h3><span aria-hidden="true">&#9650;</span> Tier 3: Unqualified Provider Status</h3>
          <p>Fail-closed provider boundary. Surfaces <code>UNQUALIFIED</code>, <code>UNKNOWN</code>, and <code>NOT RUN</code> entitlements without implying live integration or execution eligibility.</p>
        </div>
      </div>
    </section>

    <section id="evidence-cards" aria-labelledby="cards-heading">
      <h2 id="cards-heading">Fictional Observation Evidence Cards</h2>
      <search class="controls-bar" aria-label="Filter fictional observation cards">
        <fieldset class="filter-group">
          <legend>Filter cards:</legend>
          <button type="button" class="control-btn" data-filter="all" aria-pressed="true">All ({total})</button>
          <button type="button" class="control-btn" data-filter="boundary-refused" aria-pressed="false">Refused / Fail-Closed</button>
          <button type="button" class="control-btn" data-filter="boundary-stale" aria-pressed="false">Stale Boundary</button>
          <button type="button" class="control-btn" data-filter="incomplete-evidence" aria-pressed="false">Missing Receipts</button>
          <button type="button" class="control-btn" id="expand-all-details">Expand all raw JSON</button>
          <button type="button" class="control-btn" id="collapse-all-details">Collapse all raw JSON</button>
        </fieldset>
        <p id="filter-live-status" class="live-status" role="status" aria-live="polite">Showing {total} of {total} fictional cards (filter: all).</p>
      </search>

      <div class="cards-grid">
{cards_markup}
      </div>
    </section>

    <section id="comparison-matrix" aria-labelledby="matrix-heading">
      <h2 id="matrix-heading">Accessible Tabular Comparison Across All Tiers</h2>
      <div class="table-wrap">
        <table>
          <caption>Summary of all {total} fictional observation cards showing separate tier statuses and omitted overall verdict</caption>
          <thead>
            <tr>
              <th scope="col">Card ID &amp; Fictional Label</th>
              <th scope="col">Synthetic Median &amp; Spread</th>
              <th scope="col">Tier 1: Host Signature Demo</th>
              <th scope="col">Tier 2: Compiled Correspondence</th>
              <th scope="col">Tier 3: Unqualified Provider Status</th>
              <th scope="col">Overall Trust Verdict</th>
            </tr>
          </thead>
          <tbody>
{table_rows}
          </tbody>
        </table>
      </div>
    </section>

    <section id="source-citations" aria-labelledby="citations-heading">
      <h2 id="citations-heading">Pinned Public Source Revisions</h2>
      <p>
        Every terminology boundary and tier separation rule cites exact public revisions in <code>Solizardking/Crust</code> (links below are static documentation references; this page loads zero remote resources):
      </p>
      <ul>
        <li>
          <strong>Merged repository baseline (<code>main</code>):</strong>
          <a href="https://github.com/Solizardking/Crust/commit/4d7713d24fc8025aa9a1aee52d541d0a759e905e"><code>4d7713d24fc8</code></a>
          — including <code>docs/evidence-set.md</code> (no overall verdict rule), <code>research/round-17/r17-03-evidence-glossary.md</code> (five evidence labels), and activation PR
          <a href="https://github.com/Solizardking/Crust/pull/1157">#1157</a> (merged at <code>1384c6f3a7b6</code>).
        </li>
        <li>
          <strong>Open draft PRs cited for terminology alignment only (unmerged, not rerun here):</strong>
          <a href="https://github.com/Solizardking/Crust/pull/1101">PR #1101</a> (<code>2a54468b4af2</code>, M0&ndash;M10 fictional observation helpers),
          <a href="https://github.com/Solizardking/Crust/pull/1137">PR #1137</a> (<code>0df2e45e6a24</code>, M11 fail-closed candidate gate),
          <a href="https://github.com/Solizardking/Crust/pull/1138">PR #1138</a> (<code>fee745ccd0fa</code>, M12 preview scope reference), and
          <a href="https://github.com/Solizardking/Crust/pull/1159">PR #1159</a> (<code>3f38ea69c18f</code>, M15 M0&ndash;M14 evidence summary).
        </li>
      </ul>
    </section>

    <aside id="scope-boundaries" class="boundaries-aside" aria-labelledby="boundaries-heading">
      <h2 id="boundaries-heading">Scope Boundaries, Limitations &amp; Explicit Non-Claims</h2>
      <ul>
        <li><strong>No trust decision:</strong> This presentation displays separate tier labels and intentionally refuses to emit any trust score, pass/fail gate, or trading readiness status.</li>
        <li><strong>No live market feed or execution:</strong> Contains zero live RPC calls, zero external scripts/fonts, zero wallet hooks, zero signing, and zero market transactions.</li>
        <li><strong>No compiler or cryptographic proof rerun:</strong> PO-GP-04 is a static presentation deliverable. No Ed25519 verification, Lean proof replay, sBPF ELF build, or validator run was executed to produce these cards; all such checks are explicitly marked <code>NOT RUN</code> or <code>UNKNOWN</code>.</li>
        <li><strong>Accessibility verification scope:</strong> Automated checks verify semantic HTML landmarks, heading hierarchy, non-color indicators, Forced Colors Mode rules, and WCAG 2.1 AA mathematical contrast (&ge; 4.5:1) across light and dark schemes; full assistive-technology testing with human screen-reader users remains outside automated offline verification.</li>
      </ul>
    </aside>
  </main>

  <footer class="site-footer">
    <div class="page-shell">
      <p>
        Apache-2.0 · Original independent contribution for <code>PO-GP-04</code> (<a href="https://github.com/Solizardking/Crust/issues/1129">Solizardking/Crust#1129</a>) · Fixture SHA-256: <code>{fixture_sha}</code> · Bounty claims solely via <a href="https://crust.trade/claim">https://crust.trade/claim</a> under published terms.
      </p>
    </div>
  </footer>

  <script src="cards.js" defer></script>
</body>
</html>
"""


def build_all(output_dir: Path, write_manifest: bool = True) -> dict[str, Any]:
    raw_fixture = FIXTURE_PATH.read_bytes()
    fixture_sha = sha256_bytes(raw_fixture)
    data = json.loads(raw_fixture.decode("utf-8"))
    summaries = validate_fixture(data)

    html_text = render_html(data, summaries, fixture_sha)
    out_html = output_dir / "cards.html"
    out_html.write_bytes(html_text.encode("utf-8"))

    manifest: dict[str, Any] = {
        "schema_version": "crust/po-gp-04-manifest/v1",
        "bounty_id": "PO-GP-04",
        "issue": "Solizardking/Crust#1129",
        "activation_pr": "Solizardking/Crust#1157",
        "activation_merge_commit": "1384c6f3a7b629a55e0e8e78e01ad6c91c559609",
        "base_main_commit": data["pinned_main_revision"],
        "fictional_only": True,
        "overall_trust_verdict_allowed": False,
        "card_count": len(summaries),
        "cards": summaries,
        "files": {},
    }

    if write_manifest:
        tracked = [
            "fixtures/fictional_observations.json",
            "styles.css",
            "cards.js",
            "cards.html",
            "build_cards.py",
            "verify_cards.py",
            "test_po_gp_04.py",
            "SOURCES.md",
            "LIMITATIONS.md",
            "README.md",
        ]
        sha_lines: list[str] = []
        for rel in tracked:
            fpath = output_dir / rel if rel == "cards.html" else BASE_DIR / rel
            if fpath.exists():
                digest = sha256_file(fpath)
                manifest["files"][rel] = {
                    "sha256": digest,
                    "bytes": fpath.stat().st_size,
                }
                sha_lines.append(f"{digest}  {rel}")
        (output_dir / "manifest.json").write_bytes(canonical_json(manifest).encode("utf-8"))
        (output_dir / "SHA256SUMS").write_bytes(("\n".join(sha_lines) + "\n").encode("utf-8"))

    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Build PO-GP-04 offline observation evidence cards.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=BASE_DIR,
        help="Target directory for generated cards.html, manifest.json, and SHA256SUMS.",
    )
    parser.add_argument(
        "--html-only",
        action="store_true",
        help="Emit cards.html only (useful for deterministic regeneration checks).",
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest = build_all(args.output_dir, write_manifest=not args.html_only)
    print(f"Built {manifest['card_count']} fictional observation cards -> {args.output_dir / 'cards.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
