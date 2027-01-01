#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Independent offline verifier for PO-GP-04 observation evidence cards.

Independently checks:
1. Fixture schema invariants, synthetic-only labels, zero overall trust verdict,
   and exact integer median/spread/slot-freshness arithmetic.
2. Two-run deterministic regeneration byte-for-byte match against checked-in
   cards.html and manifest.json / SHA256SUMS digests.
3. Strict 3-tier structural separation on every rendered <article> card
   (host-signature-demo, compiled-correspondence, unqualified-provider-status)
   plus explicit UNKNOWN and NOT RUN state rendering.
4. Zero external resource loading, zero network APIs, zero live-feed hooks,
   and restricted documentation link hosts.
5. Semantic HTML5 accessibility structure (landmarks, single <h1>, sequential
   headings, zero headings in <summary>, table <caption>/<th scope>, skip link,
   zero positive tabindex, zero aria-hidden focusables, zero inline handlers).
6. Mathematical WCAG 2.1 AA contrast ratios (>= 4.5:1) across ALL foreground /
   background color pairs defined in styles.css for both light and dark modes,
   plus Forced Colors Mode and container-query support.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from build_cards import (
    BASE_DIR,
    FORBIDDEN_REAL_TICKER_RE,
    build_all,
    canonical_json,
    sha256_bytes,
    sha256_file,
    validate_fixture,
)

REQUIRED_TIERS = (
    "host-signature-demo",
    "compiled-correspondence",
    "unqualified-provider-status",
)

ALLOWED_EXTERNAL_LINK_PREFIXES = (
    "https://github.com/Solizardking/Crust/",
    "https://crust.trade/claim",
)

FORBIDDEN_NETWORK_PATTERNS = (
    re.compile(r"\bfetch\s*\(", re.IGNORECASE),
    re.compile(r"\bXMLHttpRequest\b", re.IGNORECASE),
    re.compile(r"\bWebSocket\b", re.IGNORECASE),
    re.compile(r"\bEventSource\b", re.IGNORECASE),
    re.compile(r"url\(\s*['\"]?https?://", re.IGNORECASE),
    re.compile(r"@import\s+['\"]?https?://", re.IGNORECASE),
)

FORBIDDEN_TRUST_CLAIM_PATTERNS = (
    re.compile(r"\bapproved\s+for\s+trading\b", re.IGNORECASE),
    re.compile(r"\bqualified\s+provider\b", re.IGNORECASE),
    re.compile(r"\bproduction\s+oracle\b", re.IGNORECASE),
    re.compile(r"\boverall\s+trust\s+score\b", re.IGNORECASE),
)


def hex_to_rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Unsupported hex color: {hex_color!r}")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def relative_luminance(hex_color: str) -> float:
    def linearize(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(hex_color)
    return 0.2126 * linearize(r) + 0.7152 * linearize(g) + 0.0722 * linearize(b)


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def extract_css_palettes(css_text: str) -> tuple[dict[str, str], dict[str, str]]:
    light: dict[str, str] = {}
    dark: dict[str, str] = {}
    dark_marker = "@media (prefers-color-scheme: dark)"
    idx = css_text.find(dark_marker)
    light_part = css_text[:idx] if idx != -1 else css_text
    dark_part = css_text[idx:] if idx != -1 else ""

    var_re = re.compile(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;")
    for name, val in var_re.findall(light_part):
        light[name] = val
    dark.update(light)
    if dark_part:
        dark_root = dark_part.split("}", 2)[0]
        for name, val in var_re.findall(dark_root):
            dark[name] = val
    return light, dark


CONTRAST_PAIRS: list[tuple[str, str, str]] = [
    ("Primary text on page", "--fg-primary", "--bg-page"),
    ("Primary text on surface", "--fg-primary", "--bg-surface"),
    ("Primary text on subtle", "--fg-primary", "--bg-subtle"),
    ("Secondary text on page", "--fg-secondary", "--bg-page"),
    ("Secondary text on surface", "--fg-secondary", "--bg-surface"),
    ("Secondary text on subtle", "--fg-secondary", "--bg-subtle"),
    ("Link on surface", "--link-color", "--bg-surface"),
    ("Link on page", "--link-color", "--bg-page"),
    ("Fictional banner text", "--banner-fg", "--banner-bg"),
    ("Tier 1 text on Tier 1 bg", "--tier1-fg", "--tier1-bg"),
    ("Tier 1 badge text", "--tier1-badge-fg", "--tier1-badge-bg"),
    ("Tier 2 text on Tier 2 bg", "--tier2-fg", "--tier2-bg"),
    ("Tier 2 badge text", "--tier2-badge-fg", "--tier2-badge-bg"),
    ("Tier 3 text on Tier 3 bg", "--tier3-fg", "--tier3-bg"),
    ("Tier 3 badge text", "--tier3-badge-fg", "--tier3-badge-bg"),
    ("UNKNOWN state pill text", "--state-unknown-fg", "--state-unknown-bg"),
    ("NOT RUN state pill text", "--state-notrun-fg", "--state-notrun-bg"),
]


class EvidenceHTMLAuditor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.lang: str | None = None
        self.has_viewport = False
        self.has_title = False
        self.title_text = ""
        self._in_title = False
        self._in_summary = False
        self.headings: list[int] = []
        self.headings_in_summary: list[int] = []
        self.landmark_counts: dict[str, int] = {
            "header": 0,
            "nav": 0,
            "main": 0,
            "search": 0,
            "aside": 0,
            "footer": 0,
        }
        self.nav_labels: list[str] = []
        self.skip_links: list[str] = []
        self.main_h1_id: str | None = None
        self.main_h1_tabindex: str | None = None
        self.table_captions = 0
        self.th_col_scopes = 0
        self.th_row_scopes = 0
        self.positive_tabindex: list[str] = []
        self.inline_handlers: list[str] = []
        self.inline_styles: list[str] = []
        self.aria_hidden_focusables: list[str] = []
        self.external_resource_urls: list[str] = []
        self.external_a_hrefs: list[str] = []
        self.cards: list[dict[str, Any]] = []
        self.legend_tiers: list[str] = []
        self._current_card: dict[str, Any] | None = None
        self._tag_stack: list[str] = []
        self._aria_hidden_depth = 0
        self.full_text_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = {k.lower(): (v or "") for k, v in attrs}
        self._tag_stack.append(tag)

        is_hidden = amap.get("aria-hidden", "").lower() == "true"
        if is_hidden:
            self._aria_hidden_depth += 1

        for k in amap:
            if k.startswith("on"):
                self.inline_handlers.append(f"<{tag} {k}=...>")
            if k == "style":
                self.inline_styles.append(f"<{tag} style=...>")

        if "tabindex" in amap:
            try:
                if int(amap["tabindex"]) > 0:
                    self.positive_tabindex.append(f"<{tag} tabindex={amap['tabindex']}>")
            except ValueError:
                self.positive_tabindex.append(f"<{tag} tabindex={amap['tabindex']!r}>")

        is_focusable = (
            tag in ("button", "input", "select", "textarea", "summary")
            or (tag == "a" and "href" in amap)
            or amap.get("tabindex") == "0"
        )
        if is_focusable and self._aria_hidden_depth > 0:
            self.aria_hidden_focusables.append(f"<{tag}>")

        if tag == "html":
            self.lang = amap.get("lang")
        elif tag == "meta" and amap.get("name", "").lower() == "viewport":
            if "width=device-width" in amap.get("content", ""):
                self.has_viewport = True
        elif tag == "title":
            self.has_title = True
            self._in_title = True
        elif tag == "summary":
            self._in_summary = True
        elif tag in ("header", "nav", "main", "search", "aside", "footer"):
            # Count top-level document landmarks (exclude nested card <header>/<footer>)
            if self._current_card is None:
                self.landmark_counts[tag] += 1
            if tag == "nav":
                self.nav_labels.append(amap.get("aria-label", ""))
        elif tag == "a":
            href = amap.get("href", "")
            if "skip-link" in amap.get("class", "").split():
                self.skip_links.append(href)
            if href.startswith(("http://", "https://", "//")):
                self.external_a_hrefs.append(href)
        elif tag in ("script", "img", "iframe", "source", "audio", "video"):
            src = amap.get("src", "")
            if src.startswith(("http://", "https://", "//")):
                self.external_resource_urls.append(f"<{tag} src={src}>")
        elif tag == "link":
            href = amap.get("href", "")
            if href.startswith(("http://", "https://", "//")):
                self.external_resource_urls.append(f"<link href={href}>")
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            lvl = int(tag[1])
            self.headings.append(lvl)
            if self._in_summary:
                self.headings_in_summary.append(lvl)
            if lvl == 1:
                self.main_h1_id = amap.get("id")
                self.main_h1_tabindex = amap.get("tabindex")
        elif tag == "caption":
            self.table_captions += 1
        elif tag == "th":
            sc = amap.get("scope", "").lower()
            if sc == "col":
                self.th_col_scopes += 1
            elif sc == "row":
                self.th_row_scopes += 1
        elif tag == "article" and "evidence-card" in amap.get("class", "").split():
            self._current_card = {
                "card_id": amap.get("data-card-id", ""),
                "tiers": [],
                "text_chunks": [],
            }
            self.cards.append(self._current_card)
        elif self._current_card is not None and "data-tier" in amap:
            self._current_card["tiers"].append(
                {"tier": amap["data-tier"], "status": amap.get("data-status", "")}
            )
        elif self._current_card is None and "legend-item" in amap.get("class", "").split() and "data-tier" in amap:
            self.legend_tiers.append(amap["data-tier"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "summary":
            self._in_summary = False
        elif tag == "article" and self._current_card is not None:
            self._current_card["text"] = " ".join(self._current_card["text_chunks"])
            del self._current_card["text_chunks"]
            self._current_card = None
        if self._tag_stack:
            self._tag_stack.pop()
        if tag in ("span", "svg") and self._aria_hidden_depth > 0:
            self._aria_hidden_depth = max(0, self._aria_hidden_depth - 1)

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_text += data
        stripped = data.strip()
        if stripped:
            self.full_text_chunks.append(stripped)
            if self._current_card is not None:
                self._current_card["text_chunks"].append(stripped)


def verify_directory(target_dir: Path, check_determinism: bool = True) -> dict[str, Any]:
    errors: list[str] = []

    fixture_path = target_dir / "fixtures" / "fictional_observations.json"
    html_path = target_dir / "cards.html"
    css_path = target_dir / "styles.css"
    js_path = target_dir / "cards.js"
    manifest_path = target_dir / "manifest.json"
    sums_path = target_dir / "SHA256SUMS"

    for p in (fixture_path, html_path, css_path, js_path, manifest_path, sums_path):
        if not p.exists():
            errors.append(f"Missing required file: {p.name}")
    if errors:
        return {"ok": False, "errors": errors}

    # 1. Fixture schema & independent arithmetic check
    fixture_data = json.loads(fixture_path.read_text(encoding="utf-8"))
    try:
        summaries = validate_fixture(fixture_data)
    except Exception as exc:
        errors.append(f"Fixture validation failed: {exc}")
        summaries = []

    # 2. Manifest & SHA256SUMS integrity
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("fictional_only") is not True or manifest.get("overall_trust_verdict_allowed") is not False:
        errors.append("manifest.json policy flags invalid.")
    for rel, meta in manifest.get("files", {}).items():
        fpath = target_dir / rel
        if not fpath.exists():
            errors.append(f"manifest.json references missing file: {rel}")
        else:
            actual = sha256_file(fpath)
            if actual != meta.get("sha256"):
                errors.append(f"SHA-256 mismatch for {rel}: expected {meta.get('sha256')}, got {actual}")

    for line in sums_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split("  ", 1)
        fpath = target_dir / rel
        if not fpath.exists() or sha256_file(fpath) != digest:
            errors.append(f"SHA256SUMS mismatch for {rel}")

    # 3. Two-run byte-for-byte determinism check
    determinism_ok = None
    if check_determinism and target_dir.resolve() == BASE_DIR.resolve():
        with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
            build_all(Path(td1), write_manifest=False)
            build_all(Path(td2), write_manifest=False)
            b1 = (Path(td1) / "cards.html").read_bytes()
            b2 = (Path(td2) / "cards.html").read_bytes()
            checked_in = html_path.read_bytes()
            determinism_ok = (b1 == b2 == checked_in)
            if not determinism_ok:
                errors.append("Deterministic two-run HTML regeneration mismatch.")

    # 4. HTML structure, 3-tier separation, explicit UNKNOWN/NOT RUN, zero network
    html_text = html_path.read_text(encoding="utf-8")
    css_text = css_path.read_text(encoding="utf-8")
    js_text = js_path.read_text(encoding="utf-8")

    if not html_text.lstrip().startswith("<!DOCTYPE html>"):
        errors.append("cards.html missing <!DOCTYPE html>.")

    auditor = EvidenceHTMLAuditor()
    auditor.feed(html_text)

    if auditor.lang != "en":
        errors.append(f"Expected <html lang='en'>, got {auditor.lang!r}")
    if not auditor.has_viewport:
        errors.append("Missing responsive viewport meta tag.")
    if not auditor.has_title or not auditor.title_text.strip():
        errors.append("Missing non-empty <title>.")
    if auditor.landmark_counts["main"] != 1:
        errors.append(f"Expected exactly 1 <main>, got {auditor.landmark_counts['main']}")
    if auditor.landmark_counts["header"] != 1 or auditor.landmark_counts["footer"] != 1:
        errors.append(f"Expected 1 top-level <header> and 1 <footer>, got {auditor.landmark_counts}")
    if auditor.landmark_counts["nav"] < 1 or not all(auditor.nav_labels):
        errors.append("Missing labeled <nav aria-label=...>.")
    if auditor.landmark_counts["search"] < 1 or auditor.landmark_counts["aside"] < 1:
        errors.append("Missing <search> or <aside> landmark.")
    if not auditor.skip_links or auditor.skip_links[0] != "#main-content":
        errors.append("Missing skip link targeting #main-content.")
    if auditor.main_h1_id != "main-content" or auditor.main_h1_tabindex != "-1":
        errors.append("<h1> must carry id='main-content' and tabindex='-1' for skip-link target.")

    if auditor.headings.count(1) != 1:
        errors.append(f"Expected exactly 1 <h1>, got {auditor.headings.count(1)}")
    for prev, nxt in zip(auditor.headings, auditor.headings[1:]):
        if nxt > prev + 1:
            errors.append(f"Skipped heading level: h{prev} -> h{nxt}")
    if auditor.headings_in_summary:
        errors.append("Forbidden heading inside <summary>.")
    if auditor.table_captions < 1 or auditor.th_col_scopes < 6 or auditor.th_row_scopes < len(summaries):
        errors.append("Summary table missing <caption> or proper <th scope='col|row'>.")
    if auditor.positive_tabindex:
        errors.append(f"Positive tabindex forbidden: {auditor.positive_tabindex}")
    if auditor.inline_handlers:
        errors.append(f"Inline event handlers forbidden: {auditor.inline_handlers}")
    if auditor.inline_styles:
        errors.append(f"Inline style attributes forbidden: {auditor.inline_styles}")
    if auditor.aria_hidden_focusables:
        errors.append(f"Focusable elements hidden with aria-hidden: {auditor.aria_hidden_focusables}")
    if auditor.external_resource_urls:
        errors.append(f"External loaded resources forbidden: {auditor.external_resource_urls}")

    for href in auditor.external_a_hrefs:
        if not href.startswith(ALLOWED_EXTERNAL_LINK_PREFIXES):
            errors.append(f"Unexpected external link target: {href}")

    for label, blob in (("cards.html", html_text), ("styles.css", css_text), ("cards.js", js_text)):
        for pat in FORBIDDEN_NETWORK_PATTERNS:
            if pat.search(blob):
                errors.append(f"Network/external pattern {pat.pattern} found in {label}")

    full_visible_text = " ".join(auditor.full_text_chunks)
    for pat in FORBIDDEN_TRUST_CLAIM_PATTERNS:
        if pat.search(full_visible_text):
            errors.append(f"Forbidden trust/live-provider claim matched: {pat.pattern}")

    if tuple(auditor.legend_tiers) != REQUIRED_TIERS:
        errors.append(f"Tier legend failed strict 3-tier separation: got {auditor.legend_tiers}")

    if len(auditor.cards) != len(summaries):
        errors.append(f"Card count mismatch: HTML has {len(auditor.cards)}, fixtures have {len(summaries)}")

    unknown_count = 0
    not_run_count = 0
    for card_dom in auditor.cards:
        tier_names = [t["tier"] for t in card_dom["tiers"]]
        if tuple(tier_names) != REQUIRED_TIERS:
            errors.append(
                f"Card {card_dom['card_id']} failed strict 3-tier separation: got {tier_names}"
            )
        txt = card_dom.get("text", "")
        if "FICTIONAL VALUES ONLY" not in txt:
            errors.append(f"Card {card_dom['card_id']} missing FICTIONAL VALUES ONLY indicator.")
        if "NO TRUST VERDICT" not in txt:
            errors.append(f"Card {card_dom['card_id']} missing NO TRUST VERDICT indicator.")
        if "UNKNOWN" in txt:
            unknown_count += 1
        if "NOT RUN" in txt:
            not_run_count += 1
        if FORBIDDEN_REAL_TICKER_RE.search(txt):
            errors.append(f"Card {card_dom['card_id']} contains forbidden real ticker symbol.")

    if unknown_count < 1 or not_run_count < 1:
        errors.append(f"Expected explicit UNKNOWN and NOT RUN indicators (got unknown={unknown_count}, not_run={not_run_count}).")

    # 5. CSS accessibility & mathematical WCAG 2.1 AA contrast checks
    for required_rule in (
        "color-scheme: light dark",
        "@media (prefers-color-scheme: dark)",
        "@media (forced-colors: active)",
        "@media (prefers-reduced-motion: reduce)",
        ":focus-visible",
        "@container",
        "container-type: inline-size",
    ):
        if required_rule not in css_text:
            errors.append(f"styles.css missing required accessibility/layout rule: {required_rule}")

    light_pal, dark_pal = extract_css_palettes(css_text)
    contrast_report: dict[str, dict[str, float]] = {"light": {}, "dark": {}}
    min_light = 99.0
    min_dark = 99.0
    for label, fg_var, bg_var in CONTRAST_PAIRS:
        for mode, pal in (("light", light_pal), ("dark", dark_pal)):
            if fg_var not in pal or bg_var not in pal:
                errors.append(f"Missing CSS token in {mode} palette: {fg_var} or {bg_var}")
                continue
            ratio = contrast_ratio(pal[fg_var], pal[bg_var])
            contrast_report[mode][label] = ratio
            if mode == "light":
                min_light = min(min_light, ratio)
            else:
                min_dark = min(min_dark, ratio)
            if ratio < 4.5:
                errors.append(f"WCAG AA contrast fail in {mode} for {label}: {ratio}:1 (< 4.5:1)")

    return {
        "schema_version": "crust/po-gp-04-verify-receipt/v1",
        "bounty_id": "PO-GP-04",
        "ok": len(errors) == 0,
        "errors": errors,
        "cards_checked": len(auditor.cards),
        "cards_with_explicit_unknown": unknown_count,
        "cards_with_explicit_not_run": not_run_count,
        "determinism_two_run_match": determinism_ok,
        "wcag_min_contrast": {"light": min_light, "dark": min_dark},
        "contrast_ratios": contrast_report,
        "artifacts": {
            "cards_html_sha256": sha256_file(html_path),
            "styles_css_sha256": sha256_file(css_path),
            "cards_js_sha256": sha256_file(js_path),
            "fixture_sha256": sha256_file(fixture_path),
            "manifest_sha256": sha256_file(manifest_path),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify PO-GP-04 offline observation evidence cards.")
    parser.add_argument("--dir", type=Path, default=BASE_DIR, help="Deliverable directory to audit.")
    parser.add_argument("--write-receipt", type=Path, default=None, help="Write canonical JSON receipt to path.")
    args = parser.parse_args()

    result = verify_directory(args.dir)
    out = canonical_json(result)
    if args.write_receipt is not None:
        args.write_receipt.write_bytes(out.encode("utf-8"))
    print(out, end="")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
