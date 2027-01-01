"""Create a deterministic manifest of deliverable-file SHA-256 digests."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {
    "results/deterministic-receipt.json",
    "results/test-run.log",
    "results/native-differential.jsonl",
    "results/wasm-differential.jsonl",
    "results/vectors.json",
}
INCLUDE_DIRS = ["reference", "native", "wasm", "scripts", "tests", "docs", "results", "evidence"]
ROOT_FILES = ["README.md", "SOURCE-PINS.json", "build.sh", ".gitignore", "SUBMISSION_PREVIEW.md"]


def main():
    files = {}
    for dirname in INCLUDE_DIRS:
        for path in sorted((ROOT / dirname).rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            rel = path.relative_to(ROOT).as_posix()
            if rel in EXCLUDED or path.suffix == ".pyc":
                continue
            files[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    for name in ROOT_FILES:
        path = ROOT / name
        if path.is_file():
            files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    body = {
        "schema": "crust-asm-wasm-receipt/v1",
        "source_commit": "c6cca119e4ade44472b2cafcabd8febe999e191e",
        "source_blob_sha1": "7859ef5d75ea933b4526c7547540d24bd22b00d1",
        "artifact_count": len(files),
        "artifacts": files,
        "receipt_note": "The receipt excludes itself, the generated live test log, expanded per-case JSONL files, and the generated vector corpus. The expanded JSONL logs are generated under results/ by the reproducible build and are not committed as prebuilt files or stored in a separate archive. The build regenerates vectors and expanded logs, then verifies the complete comparison matrix. Every listed deliverable path is checked against its SHA-256 digest by the test suite and standalone verifier."
    }
    (ROOT / "results/deterministic-receipt.json").write_text(json.dumps(body, sort_keys=True, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
