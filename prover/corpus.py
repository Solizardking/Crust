"""The frozen prover corpus: the rattle-prover manifest pattern,
applied to Crust's own artifacts.

`prover/corpus/` pins, per chain: the example spec, its compiled
obligations manifest, and the expected receipt from a local-only
proving run. `manifest.json` carries a sha256 for every pinned file
plus `manifest_sha256` — the sha256 of the manifest with that field
itself removed, in canonical (sorted-key, compact) serialization,
exactly the rattle-prover eval-manifest convention.

Any drift between the tree on disk and the manifest fails the
regression check (`check_corpus`); regenerating the pins is an
explicit act (`python3 -m prover.freeze`), never a side effect.
"""
import hashlib
import json
from pathlib import Path

CORPUS_DIR = Path(__file__).resolve().parent / "corpus"
MANIFEST_SCHEMA = "crust/corpus-manifest/v1"


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("ascii")


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def manifest_self_hash(manifest) -> str:
    stripped = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    return _sha_bytes(_canonical(stripped))


def build_manifest(entries) -> dict:
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "frozen": True,
        "fidelity": "model-level",
        "note": ("Pins the Crust toolchain corpus: per chain, the "
                 "example spec, its crust/obligations/v1 manifest and "
                 "the expected local-only proving receipt. Regenerate "
                 "with: python3 -m prover.freeze"),
        "entries": entries,
    }
    manifest["manifest_sha256"] = manifest_self_hash(manifest)
    return manifest


def load_manifest(corpus_dir=CORPUS_DIR) -> dict:
    return json.loads((Path(corpus_dir) / "manifest.json").read_text())


def check_corpus(corpus_dir=CORPUS_DIR):
    """Compare the pinned tree against the manifest.

    Returns a list of drift descriptions (empty = no drift)."""
    corpus_dir = Path(corpus_dir)
    manifest_path = corpus_dir / "manifest.json"
    if not manifest_path.is_file():
        return ["corpus manifest.json is missing (run python3 -m prover.freeze)"]
    manifest = json.loads(manifest_path.read_text())
    problems = []
    if manifest.get("schema") != MANIFEST_SCHEMA:
        problems.append(f"manifest schema {manifest.get('schema')!r} "
                        f"!= {MANIFEST_SCHEMA!r}")
    if manifest.get("manifest_sha256") != manifest_self_hash(manifest):
        problems.append("manifest_sha256 does not match the manifest "
                        "contents (manifest edited without re-freezing)")
    for entry in manifest.get("entries", []):
        for kind in ("spec", "obligations", "receipt"):
            rel = entry[f"{kind}_path"]
            pinned = entry[f"{kind}_sha256"]
            path = corpus_dir / rel
            if not path.is_file():
                problems.append(f"{entry['chain']}: pinned {kind} {rel} missing")
                continue
            actual = _sha_bytes(path.read_bytes())
            if actual != pinned:
                problems.append(
                    f"{entry['chain']}: {kind} {rel} drifted "
                    f"(manifest {pinned[:12]}…, disk {actual[:12]}…)")
    return problems
