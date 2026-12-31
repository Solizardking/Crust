"""The receipts behind crust.trade/proofs. A caller names a SHA-256 from the page's own list, never a path or a URL."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "site/proofs.json"
ARCHIVE = "evidence/passports/archive"   # one file per SHA-256: receipts that have changed since, and pinned reviews
PREFIX = "/api/proofs/receipt/"
MOST = 2_000_000
SHA256 = re.compile(r"[0-9a-f]{64}")
TYPES = {".json": "application/json", ".md": "text/plain; charset=utf-8", ".lean": "text/plain; charset=utf-8",
         ".crust": "text/plain; charset=utf-8"}
_LISTED = None


def listed() -> dict:
    """SHA-256 -> path, for the files that the page offers. The path only gives a type and a first place to look."""
    global _LISTED
    if _LISTED is None:
        rows = json.loads(INDEX.read_bytes())["passports"]
        _LISTED = {e["sha256"]: e["path"] for p in rows for e in p["evidence"] if e["served"]}
        _LISTED.update({p["replay"]["review_sha256"]: f"{ARCHIVE}/review.json" for p in rows if p["replay"]})
    return _LISTED


def read(path, digest):
    """A regular file of this repository with exactly this hash, or None. Links and big files are refused."""
    path = ROOT / path
    try:
        if path.resolve() != path or not path.is_relative_to(ROOT) or not path.is_file():
            return None
        with path.open("rb") as stream:
            raw = stream.read(MOST + 1)
    except OSError:
        return None
    return raw if len(raw) <= MOST and hashlib.sha256(raw).hexdigest() == digest else None


def receipt(digest):
    """The original bytes and their type, or None. Bytes that differ from the pinned ones are never sent."""
    if type(digest) is not str or not SHA256.fullmatch(digest) or digest not in listed():
        return None
    path = listed()[digest]
    raw = read(path, digest) or read(f"{ARCHIVE}/{digest}", digest)
    return raw and (raw, TYPES.get(Path(path).suffix, "text/plain; charset=utf-8"))
