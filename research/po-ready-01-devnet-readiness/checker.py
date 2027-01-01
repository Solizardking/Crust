#!/usr/bin/env python3
"""Fail-closed checker for the PO-READY-01 release-gate dossier (offline, stdlib only)."""
import hashlib, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
MANIFEST = pathlib.Path(__file__).with_name("manifest.json")
READY = {"GO", "READY", "PASS"}
VERDICTS = READY | {"PARTIAL", "NO-GO", "NOT_RUN"}
EXPECTED_COMMIT = "cbdb1c9cf36d051d00bddeafb47f3a57ec149231"
# Evidence that can actually support each gate; a ready verdict needs at
# least one relevant pinned path, not merely any pinned file.
RELEVANT = {
    "local_fixture_persistence": {
        "research/percolator-oracle/m14/market.json",
        "research/percolator-oracle/m14/owner-linux-arm64-dec29/market.json",
        "research/percolator-oracle/m14/local_market.py",
    },
    "source_authentication": {
        "research/percolator-oracle/m15/README.md",
        "research/percolator-oracle/m14/owner-linux-arm64-dec29/README.md",
        "research/percolator-oracle/m14/README.md",
    },
    "independent_runtime_replay": {
        "research/percolator-oracle/m15/README.md",
        "research/percolator-oracle/m14/owner-linux-arm64-dec29/README.md",
        "research/percolator-oracle/m14/owner-linux-arm64-dec29/verify_archive.py",
    },
    "ci": {
        "research/percolator-oracle/m15/README.md",
        "research/percolator-oracle/m15/test_manifest.py",
    },
    "devnet_readiness": {
        "research/percolator-oracle/m15/README.md",
        "research/percolator-oracle/m15/manifest.json",
    },
}
EXPECTED_GATES = set(RELEVANT)
# Frozen dossier: historical M14/M15 pins support exactly these verdicts.
# Relabeling a gate READY needs new qualifying evidence and a new dossier version.
EXPECTED_VERDICTS = {
    "local_fixture_persistence": "PARTIAL",
    "source_authentication": "NO-GO",
    "independent_runtime_replay": "NOT_RUN",
    "ci": "NOT_RUN",
    "devnet_readiness": "NO-GO",
}
EXPECTED_OVERALL_PREFIX = "NO-GO"
EXPECTED_PINS = {
    ('research/percolator-oracle/m14/README.md', 2551, 'cef93e112d64ec24e4a5670ebf82d78b62a98141762069cc0dd38c5dae435ca9'),
    ('research/percolator-oracle/m14/market.json', 1834, '4b305c5e33eff4e6d23a7dcf4d3119bd38d2f1d5d7aea7aa299e2697102274ae'),
    ('research/percolator-oracle/m14/local_market.py', 8662, 'b5de6b1ec23436d671df867e5f832b6831fadd06a0a587ab12ccd7c3db81f42b'),
    ('research/percolator-oracle/m14/owner-linux-arm64-dec29/README.md', 2156, '305451c77fddd35e3dd478f26cbb59ebbcbfa224c9a63268a429bc41826fb977'),
    ('research/percolator-oracle/m14/owner-linux-arm64-dec29/market.json', 1404, 'f1ed14b0586b103e671a500a96edda2618cbcf13d7a15f24f822be80437f8798'),
    ('research/percolator-oracle/m14/owner-linux-arm64-dec29/verify_archive.py', 2772, '6cc70f4dc525aab2b1bb5b53192a337fc655c8377cdc0395b703167c981cd73c'),
    ('research/percolator-oracle/m15/README.md', 3876, '5b27299b64d131e2e31d87f7d840e1dee08082eac6f5a1d96bac9a0029979653'),
    ('research/percolator-oracle/m15/manifest.json', 27721, '9781f16f8c79fba3b1feb332ff3221d433d3f9901d5c624a31db23bb58a89c0e'),
    ('research/percolator-oracle/m15/manifest.py', 3598, '7e578ad9150ea13e1454b38548ebbc497685f82ed200f5f0567e00b2d2f53f0f'),
    ('research/percolator-oracle/m15/test_manifest.py', 2431, '0d88bd3ce15775991f420f88c012f7d1bf782259b4e775af34b07560b3516734'),
}

def check(doc, root=ROOT):
    errors = []
    if doc.get("pinned_commit") != EXPECTED_COMMIT:
        errors.append(f"pinned_commit changed: {doc.get('pinned_commit')!r} != {EXPECTED_COMMIT}")
    pin_paths = [p.get("path") for p in doc.get("pins", [])]
    if len(pin_paths) != len(set(pin_paths)):
        errors.append("duplicate pin paths")
    pins = {p["path"]: p for p in doc.get("pins", [])}
    actual_pins = {(p.get("path"), p.get("bytes"), p.get("sha256")) for p in doc.get("pins", [])}
    if actual_pins != EXPECTED_PINS:
        errors.append(f"pin set differs from frozen manifest: missing={sorted(EXPECTED_PINS-actual_pins)} substituted={sorted(actual_pins-EXPECTED_PINS)}")
    for path, pin in pins.items():
        f = root / path
        if not f.exists():
            errors.append(f"missing pinned file: {path}"); continue
        data = f.read_bytes()
        if len(data) != pin["bytes"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
            errors.append(f"pin mismatch: {path}")
    gates = doc.get("gates", [])
    gate_ids = [g.get("gate") for g in gates]
    if len(gate_ids) != len(set(gate_ids)):
        errors.append(f"duplicate gate identities: {gate_ids}")
    missing = EXPECTED_GATES - set(gate_ids)
    unknown_gates = set(gate_ids) - EXPECTED_GATES
    if missing:
        errors.append(f"missing gate identities: {sorted(missing)}")
    if unknown_gates:
        errors.append(f"unknown gate identities: {sorted(map(str, unknown_gates))}")
    for g in gates:
        ev = g.get("evidence", [])
        if not ev:
            errors.append(f"gate {g.get('gate')}: no evidence")
        for e in ev:
            if e not in pins:
                errors.append(f"gate {g.get('gate')}: evidence not pinned: {e}")
        verdict = g.get("verdict")
        expected = EXPECTED_VERDICTS.get(g.get("gate"))
        if expected is not None and verdict != expected:
            errors.append(f"gate {g.get('gate')}: frozen verdict {expected!r} relabeled {verdict!r} without new qualifying evidence")
        if verdict not in VERDICTS:
            errors.append(f"gate {g.get('gate')}: unknown verdict: {verdict!r}")
        if verdict in READY:
            if not ev or g.get("blockers"):
                errors.append(f"gate {g.get('gate')}: marked ready but unsupported/blocked")
            relevant = RELEVANT.get(g.get("gate"), set())
            if ev and not (set(ev) & relevant):
                errors.append(f"gate {g.get('gate')}: ready supported only by irrelevant pinned evidence")
        elif verdict in VERDICTS and not g.get("blockers"):
            errors.append(f"gate {g.get('gate')}: non-ready verdict without blockers")
    overall = doc.get("overall", "")
    if not overall.startswith(EXPECTED_OVERALL_PREFIX):
        errors.append(f"frozen overall verdict must start {EXPECTED_OVERALL_PREFIX!r}: {overall!r}")
    if not (overall.startswith("GO") or overall.startswith("NO-GO")):
        errors.append(f"unknown overall verdict: {overall!r}")
    elif overall.startswith("GO") and not overall.startswith("NO-GO"):
        blocked = [g.get("gate") for g in gates
                   if g.get("verdict") not in READY or g.get("blockers")]
        if blocked or missing or unknown_gates:
            errors.append(f"overall GO inconsistent with blocked gates: {blocked}")
    return errors

def main():
    doc = json.loads(MANIFEST.read_text())
    errors = check(doc)
    if errors:
        print("FAIL"); [print("-", e) for e in errors]; return 1
    print(f"OK: {len(doc['pins'])} pins, {len(doc['gates'])} gates, overall={doc['overall']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
