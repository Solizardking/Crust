"""COMP-EVID-01: offline compiler-pin and receipt provenance check.

Run from the repository root after the reviewed stack is available locally, e.g.:

    git fetch origin pull/1100/head:refs/heads/comp-evid-01-pin
    python3 -I -B research/comp-evid-01/check.py

Documentation-only: reads Git objects with `git cat-file` (read-only), parses
JSON and Cargo files, and recomputes SHA-256 digests in Python. It does not
build or run Cargo, the solana-sbpf verifier, Agave or any research fixture,
and it makes no network request of its own.
"""
import hashlib
import itertools
import json
import posixpath
import re
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

EXPECTED_MANIFEST_FILES = 99
EXPECTED_MANIFEST_BYTES = 548875
EXPECTED_COMMITS = 31
EXPECTED_SOURCE_PINS = 15
EXPECTED_VERIFIER_CASES = 163718
EXPECTED_VERIFIER_CASES_SHA = "a70748fcd92398fd0c7b5335dac5d8a9f60945702f446fdacf910ca9332372db"
EXPECTED_SBFP_SHA = "71ee1e7f90f6283e90389d0a39e87d86780eba5d95e99d76983a3c0d16a95332"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git(*args, binary=False):
    p = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True)
    if p.returncode != 0:
        return None
    return p.stdout if binary else p.stdout.decode("utf-8", "replace")


def git_rc(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True).returncode


def blob(sha1):
    return git("cat-file", "blob", sha1, binary=True)


def parse_toml_deps(text):
    """Direct dependencies from the [dependencies] table only."""
    deps, in_deps = {}, False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("["):
            in_deps = s == "[dependencies]"
            continue
        if not in_deps:
            continue
        s = s.split("#", 1)[0].rstrip()
        m = re.match(r'^([A-Za-z0-9_-]+)\s*=\s*(?:"=?([^"]+)"|\{[^}]*?version\s*=\s*"=?([^"]+)")', s)
        if m and (m.group(2) or m.group(3)):
            deps[m.group(1)] = m.group(2) or m.group(3)
    return deps


def parse_lock(text):
    pkgs, cur = [], None
    for line in text.splitlines():
        s = line.strip()
        if s == "[[package]]":
            if cur:
                pkgs.append(cur)
            cur = {}
            continue
        if cur is None:
            continue
        m = re.match(r'^(\w+)\s*=\s*"(.*)"$', s)
        if m and m.group(1) in ("name", "version", "source", "checksum"):
            cur[m.group(1)] = m.group(2)
    if cur:
        pkgs.append(cur)
    return pkgs


def main():
    pins = json.loads((HERE / "SOURCE-PINS.json").read_text(encoding="utf-8"))
    man = json.loads((HERE / "MANIFEST.json").read_text(encoding="utf-8"))
    head, tree = pins["reviewed_head"], pins["reviewed_tree"]
    failures = []

    # 0. Evidence checksums: fail on missing or mismatched files.
    sums = HERE / "SHA256SUMS"
    if not sums.is_file():
        failures.append("evidence SHA256SUMS is missing")
    else:
        entries = 0
        for line in sums.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            digest, _, name = line.partition("  ")
            f = HERE / name
            entries += 1
            if not f.is_file():
                failures.append(f"evidence file {name} listed in SHA256SUMS is missing")
            elif sha256(f.read_bytes()) != digest:
                failures.append(f"evidence file {name} does not match its SHA256SUMS entry")
        if entries != 5:
            failures.append(f"expected 5 SHA256SUMS entries, found {entries}")
    print(f"evidence checksums: {entries}/5 {'matched' if not failures else 'CHECKED'}")

    # 1. Manifest: every pinned blob resolves, matches length/SHA-256, and belongs to the tree.
    t = git("cat-file", "-t", head)
    if not t or t.strip() != "commit":
        failures.append(f"reviewed head {head} is not present as a commit object (fetch the PR head)")
        print("FAILED: missing reviewed head")
        return 1
    if (git("rev-parse", head + "^{tree}") or "").strip() != tree:
        failures.append("reviewed head tree differs from SOURCE-PINS")
    by_path = {e["path"]: e for e in man["files"]}
    good = 0
    for e in man["files"]:
        data = blob(e["git_blob_sha1"])
        if data is None:
            failures.append(f"{e['path']}: blob {e['git_blob_sha1'][:12]} is missing from the object store")
            continue
        if len(data) != e["bytes"]:
            failures.append(f"{e['path']}: byte length {len(data)} != {e['bytes']}")
        elif sha256(data) != e["sha256"]:
            failures.append(f"{e['path']}: sha256 differs from the manifest")
        else:
            good += 1
    if len(man["files"]) != EXPECTED_MANIFEST_FILES or man.get("total_bytes") != EXPECTED_MANIFEST_BYTES:
        failures.append("manifest file count or byte total differs from the pinned values")
    listing = git("ls-tree", "-r", head, "research/cv14", "research/cv15", "research/cv16") or ""
    tree_map = {}
    for line in listing.splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) == 3:
            tree_map[path] = parts[2]
    if set(tree_map) != set(by_path) or any(tree_map[p] != by_path[p]["git_blob_sha1"] for p in tree_map):
        failures.append("manifest paths/blobs differ from the reviewed tree listing")
    print(f"manifest: {good}/{EXPECTED_MANIFEST_FILES} blobs match reviewed tree {tree[:12]} "
          f"({man.get('total_bytes')} bytes)")

    # 2. Every 40-hex reference in the pinned text files is a commit and an ancestor of head.
    tokens = set()
    for e in man["files"]:
        data = blob(e["git_blob_sha1"]) or b""
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        tokens.update(re.findall(r"\b[0-9a-f]{40}\b", text))
    ok = 0
    for t in sorted(tokens):
        tt = git("cat-file", "-t", t)
        if tt and tt.strip() == "commit" and git_rc("merge-base", "--is-ancestor", t, head) == 0:
            ok += 1
        else:
            failures.append(f"reference {t} is not a commit ancestor of {head[:12]}")
    if len(tokens) != EXPECTED_COMMITS:
        failures.append(f"expected {EXPECTED_COMMITS} commit references, found {len(tokens)}")
    print(f"commit references: {ok}/{len(tokens)} resolve to commits and are ancestors of {head[:12]}")

    # 3. frozen-baseline.json is one unchanged blob at the three PR heads.
    heads = [p["head_commit"] for p in pins["reviewed_stack"]]
    fb_path = "research/cv15/frozen-baseline.json"
    fb_blob = by_path[fb_path]["git_blob_sha1"]
    found = []
    for h in heads:
        v = (git("rev-parse", f"{h}:{fb_path}") or "").strip()
        found.append(v)
        if v != fb_blob:
            failures.append(f"{fb_path} at {h[:7]} is {v[:12]}, expected {fb_blob[:12]}")
    print(f"frozen baseline: identical blob {fb_blob[:12]} at " + ", ".join(h[:7] for h in heads))

    # 4. CV-14 M4 receipt source_sha256 matches the pinned files.
    rec14 = json.loads(blob(by_path["research/cv14/m4/receipt.json"]["git_blob_sha1"]).decode("utf-8"))
    src = rec14.get("source_sha256", {})
    ok = 0
    for rel, want in src.items():
        target = posixpath.normpath(posixpath.join("research/cv14/m4", rel))
        entry = by_path.get(target)
        if entry is None:
            failures.append(f"cv14/m4 source pin {rel}: {target} is not in the manifest")
            continue
        data = blob(entry["git_blob_sha1"])
        if data is None or sha256(data) != want:
            failures.append(f"cv14/m4 source pin {rel}: sha256 differs from the receipt")
        else:
            ok += 1
    if len(src) != EXPECTED_SOURCE_PINS:
        failures.append(f"expected {EXPECTED_SOURCE_PINS} cv14/m4 source pins, found {len(src)}")
    print(f"cv14/m4 receipt source_sha256: {ok}/{len(src)} match the pinned files")

    # 5. Cargo pins: heavy checks on both lockfiles, then consistency with receipt and baseline.
    def text(path):
        return blob(by_path[path]["git_blob_sha1"]).decode("utf-8")

    v_toml = parse_toml_deps(text("research/cv16/verifier/Cargo.toml"))
    a_toml = parse_toml_deps(text("research/cv14/m4/agave/Cargo.toml"))
    v_lock = parse_lock(text("research/cv16/verifier/Cargo.lock"))
    a_lock = parse_lock(text("research/cv14/m4/agave/Cargo.lock"))
    roots = {"verifier": "crust-cv16-verifier", "agave": "crust-cv14-m4-agave"}
    for label, pkgs, root in (("verifier", v_lock, roots["verifier"]), ("agave", a_lock, roots["agave"])):
        local = [p for p in pkgs if "source" not in p]
        if [p.get("name") for p in local] != [root] or local[0].get("version") != "0.0.0":
            failures.append(f"{label} lock: local package set is not exactly {root} 0.0.0")
        reg = [p for p in pkgs if p.get("source")]
        if any(p["source"] != "registry+https://github.com/rust-lang/crates.io-index" for p in reg):
            failures.append(f"{label} lock: non-registry source found")
        if any("checksum" not in p for p in reg):
            failures.append(f"{label} lock: registry package without checksum")
    if v_toml.get("solana-sbpf") != "0.27.0":
        failures.append(f"verifier Cargo.toml solana-sbpf pin is {v_toml.get('solana-sbpf')}")
    if len(a_toml) != 16:
        failures.append(f"agave Cargo.toml direct pin count is {len(a_toml)}")
    for label, deps, pkgs in (("verifier", v_toml, v_lock), ("agave", a_toml, a_lock)):
        for name, ver in deps.items():
            if not any(p.get("name") == name and p.get("version") == ver for p in pkgs):
                failures.append(f"{label} lock does not resolve direct pin {name} = {ver}")
    vs = [p for p in v_lock if p.get("name") == "solana-sbpf"]
    as_ = [p for p in a_lock if p.get("name") == "solana-sbpf"]
    if len(vs) != 1 or vs[0].get("version") != "0.27.0" or vs[0].get("checksum") != EXPECTED_SBFP_SHA:
        failures.append("verifier lock solana-sbpf entry is not 0.27.0 with the expected checksum")
    if len(as_) != 1 or as_[0].get("version") != "0.27.0" or as_[0].get("checksum") != EXPECTED_SBFP_SHA:
        failures.append("agave lock solana-sbpf entry is not 0.27.0 with the expected checksum")
    for name, ver in (("solana-runtime", "4.5.2"), ("solana-svm", "4.5.2"), ("solana-program-binaries", "4.5.2"),
                      ("solana-leader-schedule", "4.5.2"), ("solana-svm-timings", "4.5.2"), ("solana-transaction", "6.0.0")):
        if not any(p.get("name") == name and p.get("version") == ver for p in a_lock):
            failures.append(f"agave lock lacks {name} {ver}")
    print(f"cargo pins: verifier lock {len(v_lock)} packages, agave lock {len(a_lock)} packages, "
          f"registry-only with checksums; direct pins match; solana-sbpf 0.27.0 checksum {EXPECTED_SBFP_SHA[:12]} in both locks; "
          f"solana-runtime/solana-svm 4.5.2 in agave lock")

    receipt = json.loads(text("research/cv16/receipt.json"))
    fb = json.loads(text(fb_path))
    if receipt.get("rust") != "1.99.1" or fb.get("rust_toolchain") != "1.99.1":
        failures.append("Rust toolchain strings differ between receipt and frozen baseline")
    if "solana-sbpf 0.27.0" not in receipt["verifier"].get("reference", "") or \
       "solana-sbpf 0.27.0" not in receipt["inventory"].get("reference", ""):
        failures.append("receipt verifier/inventory reference does not name solana-sbpf 0.27.0")
    if receipt["ordinary"].get("reference") != "Agave 4.5.2" or not str(fb.get("reference", "")).startswith("Agave 4.5.2"):
        failures.append("receipt/baseline Agave reference is not 4.5.2")
    pinned_toolchain = []
    for p in ("rust-toolchain.toml", "rust-toolchain", "research/cv16/verifier/rust-toolchain.toml",
              "research/cv14/m4/agave/rust-toolchain.toml"):
        if git("cat-file", "-e", f"{head}:{p}") is not None:
            pinned_toolchain.append(p)
    if pinned_toolchain or any("rust-version" in text(p) for p in ("research/cv16/verifier/Cargo.toml", "research/cv14/m4/agave/Cargo.toml")):
        failures.append("unexpected Rust toolchain pin found; update the author-reported classification")
    print("receipt vs pins: solana-sbpf 0.27.0 / Agave 4.5.2 / Rust 1.99.1 consistent; "
          "no rust toolchain file at the reviewed head (author-reported)")

    # 6. Reference executable digests: format, citations, and absence from the committed tree.
    exes = receipt.get("reference_executables_sha256", {})
    if len(exes) != 2:
        failures.append(f"expected 2 reference_executables_sha256 entries, found {len(exes)}")
    digests = list(exes.values())
    for key in exes:
        if not any(p.startswith(key + "/") for p in by_path):
            failures.append(f"executable key {key} is not a directory in the reviewed tree")
    q = fb.get("fixtures", {}).get("qualification", {})
    digests += [q.get("macos", {}).get("reference_sha256"), q.get("linux_arm64", {}).get("reference_sha256")]
    committed = {e["sha256"] for e in man["files"]}
    texts = {}
    for e in man["files"]:
        data = blob(e["git_blob_sha1"]) or b""
        try:
            texts[e["path"]] = data.decode("utf-8")
        except UnicodeDecodeError:
            pass
    for d in digests:
        if not d or not re.fullmatch(r"[0-9a-f]{64}", d):
            failures.append(f"reference executable digest is not 64-hex: {d!r}")
            continue
        if d in committed:
            failures.append(f"reference executable digest {d[:12]} matches a committed blob")
        hits = sum(1 for t in texts.values() if d in t)
        need = 2 if d in (q.get("macos", {}).get("reference_sha256"), q.get("linux_arm64", {}).get("reference_sha256")) else 1
        if hits < need:
            failures.append(f"reference executable digest {d[:12]} appears in {hits} pinned files, expected at least {need}")
    print("reference executables: 4 digests are author-reported; no committed blob matches any of them")

    # 7. Verifier input set: reproduce count and SHA-256 from the pinned generator source.
    ns = {"__name__": "comp_evid_pin_instructions"}
    exec(compile(text("research/cv16/instructions.py"), "instructions.py", "exec"), ns)
    constant = ns.get("CONSTANT")
    if constant != 0x18:
        failures.append("pinned instructions.CONSTANT is not 0x18")
    immediates = (0, 1, 15, 16, 31, 32, 33, 63, 64, 65, -1, -(1 << 31), (1 << 31) - 1)
    offsets = (0, 1, 2, 3, -1, -2, -3)
    registers = ((0, 0), (9, 10), (10, 0), (10, 10), (11, 0), (0, 11), (15, 15))
    move, end = struct.pack("<BBhi", 0xB7, 0, 0, 0), struct.pack("<BBhi", 0x95, 0, 0, 0)
    cases = []
    for op, (dst, srcr), off, imm in itertools.product(range(256), registers, offsets, immediates):
        cases.append(move + struct.pack("<BBhi", op, dst | srcr << 4, off, imm) + end)
        if op == constant:
            cases.append(move + struct.pack("<BBhi", op, dst | srcr << 4, off, imm) + bytes(8) + end)
    const = struct.pack("<BBhiQ", constant, 0, 0, 1, 1 << 32)
    for off in range(-3, 5):
        cases.append(struct.pack("<BBhi", 0x05, 0, off, 0) + const + end)
    cases.append(const[:8])
    digest = sha256(b"".join(len(c).to_bytes(4, "little") + c for c in cases))
    if len(cases) != EXPECTED_VERIFIER_CASES or len(cases) != receipt["verifier"].get("programs"):
        failures.append(f"verifier case count {len(cases)} does not match the receipt")
    if digest != EXPECTED_VERIFIER_CASES_SHA or digest != receipt["verifier"].get("cases_sha256"):
        failures.append("verifier cases_sha256 does not reproduce the receipt")
    print(f"verifier input set: {len(cases)} programs, cases_sha256 {digest[:12]} reproduced")

    if failures:
        print("FAILURES:")
        for f in failures:
            print("  -", f)
        return 1
    print("ALL COMP-EVID-01 CHECKS OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
