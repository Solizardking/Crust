#!/usr/bin/env python3
"""Docs parity gate for the repo's translated pages.

    python3 tools/docs_parity_gate.py                  # check this repo
    python3 tools/docs_parity_gate.py --root DIR       # check another tree
    python3 tools/docs_parity_gate.py --report-file docs-parity-report.json

Why this gate exists: the translated pages drift away from the English
pages silently. PR #443 (2026-12-24) brought the Japanese pages back in
line with the English ones and said plainly in its own body that the
Japanese is machine-written and still needs a native speaker's review
before it is called final — but nothing in the repo recorded that, and
nothing noticed when the other five README translations (de, es, fr,
ko, zh-CN) fell behind the English README's current section set. This
gate makes both facts mechanical:

  * docs/i18n-status.json is the manifest of record. It lists every
    English source page that has translations, every translation of
    it (locale, path), and each translation's review status:
    "machine" (machine-written, not yet reviewed by a native
    speaker), "unreviewed" (no native review is recorded either way),
    or "native-reviewed". Adding a translation or a locale is a data
    change to the manifest, not a code change to this gate.
  * Existence parity: every translation the manifest lists must exist
    on disk, and every Markdown file under docs/i18n/ must be listed
    in the manifest. A translation nobody tracks, or a tracked
    translation that was deleted, fails the gate.
  * Structural parity: a translation's heading structure must match
    its English source exactly — the sequence of ATX heading levels
    (#, ##, ...) outside fenced code blocks. Heading TEXT is never
    compared (it is supposed to differ across languages); only the
    skeleton is. A section added to the English page, or dropped from
    a translation, changes the skeleton and fails the gate.
  * Marker parity: some things in a page are not prose and must not
    drift in translation — the claims URL (claims go through
    https://crust.trade/claim, never by DM) and the license-scope
    links (LICENSING.md and the license texts under LICENSES/, which
    state what is and is not Apache-2.0). When the English source
    carries the claims URL, every translation must carry that exact
    URL; when the source links a license-scope target, every
    translation must link the same target (a relative prefix such as
    ../../ is fine — translations sit deeper in the tree). The
    markers are derived from the source page, never hardcoded per
    document, so a page that carries neither is checked for neither.
    This is how the README translations came to point at a superseded
    claim page (and at DMs) after the English README moved claims to
    crust.trade/claim: the skeleton still matched, so nothing noticed.

Review status is reported, not gated. Entries whose status is
"machine" or "unreviewed" are listed in the report (and printed as
review debt) on every run, so the debt stays visible and tracked —
but they do not fail the gate: the status can only change through a
human native-speaker review, never through anything a pull request
author can do to the docs themselves, and a permanently red gate
would train everyone to ignore it. Existence and structural breaks
fail because they are mechanical drift a change can introduce and
fix.

Deliberately NOT checked: translation quality, wording, or meaning.
This gate compares file existence, heading skeletons, and the
non-prose markers above only. A translation can pass this gate and
still be wrong in every sentence; only a native speaker's review
(recorded in the manifest) speaks to that.

Exit codes: 0 parity holds (review debt may still be listed), 1 an
existence, structural, or marker parity failure, 2 usage/environment errors
(the manifest is missing, unparseable, or has the wrong schema).
Standard library only.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MANIFEST_SCHEMA = "crust.docs.i18n/1"
DEFAULT_MANIFEST = Path("docs") / "i18n-status.json"
I18N_DIR = Path("docs") / "i18n"

STATUSES = ("machine", "unreviewed", "native-reviewed")
DEBT_STATUSES = ("machine", "unreviewed")

_HEADING = re.compile(r"^(#{1,6})\s")
_FENCE = re.compile(r"^\s*(```|~~~)")
_LINK_TARGET = re.compile(r"\]\(([^)\s]+)\)")

CLAIM_URL = "https://crust.trade/claim"


def heading_levels(text: str) -> list:
    """The sequence of ATX heading levels in a Markdown document.

    Lines inside fenced code blocks (``` or ~~~) are ignored, so a
    `# comment` in a shell example is not a heading.
    """
    levels = []
    in_fence = False
    for line in text.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING.match(line)
        if match:
            levels.append(len(match.group(1)))
    return levels


def link_targets(text: str) -> list:
    """The targets of a Markdown document's inline links, in order
    (the part inside the parentheses, without any title)."""
    return _LINK_TARGET.findall(text)


def required_markers(source_text: str):
    """The non-prose markers a translation must carry because its
    English source does. Returns (claim_url, license_targets):
    claim_url is CLAIM_URL when the source carries it, else None;
    license_targets is the source's license-scope link targets —
    LICENSING.md and everything under LICENSES/ — in source order.
    Both are derived from the source page, so a page that carries
    neither marker requires neither of its translations."""
    claim_url = CLAIM_URL if CLAIM_URL in source_text else None
    license_targets = []
    for target in link_targets(source_text):
        if target == "LICENSING.md" or target.startswith("LICENSES/"):
            if target not in license_targets:
                license_targets.append(target)
    return claim_url, license_targets


def _carries_target(targets: list, wanted: str) -> bool:
    """True when one of the targets is the wanted path, allowing a
    relative prefix (../../LICENSING.md carries LICENSING.md)."""
    return any(t == wanted or t.endswith("/" + wanted) for t in targets)


def _first_divergence(source_levels: list, translation_levels: list) -> str:
    for index, (want, got) in enumerate(zip(source_levels, translation_levels)):
        if want != got:
            return f"first divergence at heading {index + 1} " \
                   f"(source level {want}, translation level {got})"
    return f"heading counts differ (source {len(source_levels)}, " \
           f"translation {len(translation_levels)})"


def check(root: Path, manifest: dict) -> dict:
    """Compare the manifest against the tree at root. Pure: reads
    files, changes nothing. Returns the report dict."""
    failures = []
    review_debt = []
    documents = []

    if manifest.get("schema") != MANIFEST_SCHEMA:
        failures.append(
            f"manifest schema {manifest.get('schema')!r} "
            f"!= {MANIFEST_SCHEMA!r}")

    seen_paths = set()
    listed_paths = set()
    for doc in manifest.get("documents", []):
        source = doc.get("source", "")
        source_path = root / source
        source_levels = None
        source_claim_url = None
        source_license_targets = []
        if not source_path.is_file():
            failures.append(f"{source}: English source listed in the "
                            f"manifest is missing from the tree")
        else:
            source_text = source_path.read_text(encoding="utf-8")
            source_levels = heading_levels(source_text)
            source_claim_url, source_license_targets = \
                required_markers(source_text)
        for entry in doc.get("translations", []):
            locale = entry.get("locale", "?")
            rel = entry.get("path", "")
            status = entry.get("status", "")
            label = f"{rel} ({locale} of {source})"
            if rel in seen_paths:
                failures.append(f"{label}: path listed twice in the manifest")
            seen_paths.add(rel)
            listed_paths.add(rel)
            if status not in STATUSES:
                failures.append(
                    f"{label}: status {status!r} is not one of {STATUSES}")
            elif status in DEBT_STATUSES:
                review_debt.append(f"{label}: {status}")
            path = root / rel
            if not path.is_file():
                failures.append(f"{label}: listed in the manifest but "
                                f"missing from the tree")
                documents.append({
                    "source": source, "locale": locale, "path": rel,
                    "status": status, "exists": False,
                    "source_headings": None, "translation_headings": None,
                    "structure_ok": False, "claim_ok": False,
                    "license_ok": False})
                continue
            translation_text = path.read_text(encoding="utf-8")
            translation_levels = heading_levels(translation_text)
            structure_ok = source_levels is not None and \
                translation_levels == source_levels
            if source_levels is not None and not structure_ok:
                failures.append(
                    f"{label}: heading structure differs from {source} — "
                    + _first_divergence(source_levels, translation_levels))
            claim_ok = source_claim_url is None or \
                source_claim_url in translation_text
            if not claim_ok:
                failures.append(
                    f"{label}: missing the claims link "
                    f"{source_claim_url} that {source} carries — claims "
                    f"go through that page, never by DM, so a translation "
                    f"without it (or pointing at another claim page) "
                    f"has drifted")
            translation_targets = link_targets(translation_text)
            missing_license = [t for t in source_license_targets
                               if not _carries_target(
                                   translation_targets, t)]
            license_ok = not missing_license
            for target in missing_license:
                failures.append(
                    f"{label}: missing the license-scope link to "
                    f"{target} that {source} carries — every translation "
                    f"must keep the license split linked")
            documents.append({
                "source": source, "locale": locale, "path": rel,
                "status": status, "exists": True,
                "source_headings": None if source_levels is None
                else len(source_levels),
                "translation_headings": len(translation_levels),
                "structure_ok": structure_ok, "claim_ok": claim_ok,
                "license_ok": license_ok})

    i18n_dir = root / I18N_DIR
    if i18n_dir.is_dir():
        for path in sorted(i18n_dir.glob("*.md")):
            rel = path.relative_to(root).as_posix()
            if rel not in listed_paths:
                failures.append(
                    f"{rel}: translation file on disk is not listed "
                    f"in {DEFAULT_MANIFEST.as_posix()} — add it to the "
                    f"manifest with its review status")

    return {"ok": not failures, "failures": failures,
            "review_debt": review_debt, "documents": documents}


def _print_human(report: dict) -> None:
    for doc in report["documents"]:
        if not doc["exists"]:
            state = "MISSING"
        elif doc["structure_ok"] and doc["claim_ok"] and doc["license_ok"]:
            state = f"structure ok ({doc['translation_headings']} headings)"
        elif doc["structure_ok"]:
            state = "structure ok, claim/license markers DIFFER"
        else:
            state = f"structure DIFFERS ({doc['translation_headings']} " \
                    f"headings vs {doc['source_headings']} in source)"
        print(f"{doc['path']:<36} {doc['locale']:<6} "
              f"{doc['status']:<16} {state}")
    for line in report["review_debt"]:
        print(f"review debt: {line}")
    if report["ok"]:
        print("docs parity gate: PASS (existence, heading structure and "
              "claim/license markers match the manifest; review debt "
              "above is reported, not gated)")
    else:
        for line in report["failures"]:
            print(f"FAIL: {line}")
        print("docs parity gate: FAIL")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="docs_parity_gate", description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="repository root (default: this repo)")
    parser.add_argument("--manifest", type=Path, default=None,
                        help="manifest path (default: <root>/docs/"
                             "i18n-status.json)")
    parser.add_argument("--json-report", action="store_true",
                        help="print the report as JSON")
    parser.add_argument("--report-file", type=Path,
                        help="also write the JSON report to this path")
    args = parser.parse_args(argv)

    manifest_path = args.manifest or (args.root / DEFAULT_MANIFEST)
    if not manifest_path.is_file():
        print(f"docs parity gate: manifest {manifest_path} not found",
              file=sys.stderr)
        return 2
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"docs parity gate: cannot read manifest: {exc}",
              file=sys.stderr)
        return 2
    if manifest.get("schema") != MANIFEST_SCHEMA:
        print(f"docs parity gate: manifest schema "
              f"{manifest.get('schema')!r} != {MANIFEST_SCHEMA!r}",
              file=sys.stderr)
        return 2

    report = check(args.root, manifest)
    report["manifest"] = manifest_path.as_posix()
    if args.report_file:
        args.report_file.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    if args.json_report:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        _print_human(report)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
