"""The receipts behind crust.trade/proofs. A caller names a SHA-256 from the page's own list, never a path or a URL."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "site/proofs.json"
PREFIX = "/api/proofs/receipt/"
MOST = 2_000_000
SHA256 = re.compile(r"[0-9a-f]{64}")
TYPES = {".json": "application/json", ".md": "text/plain; charset=utf-8", ".lean": "text/plain; charset=utf-8",
         ".crust": "text/plain; charset=utf-8"}
_LISTED = None


def listed() -> dict:
    """SHA-256 -> path, for the evidence of this repository that the page lists."""
    global _LISTED
    if _LISTED is None:
        rows = json.loads(INDEX.read_bytes())["passports"]
        _LISTED = {e["sha256"]: e["path"] for p in rows for e in p["evidence"]
                   if e["url"].startswith("https://github.com/Solizardking/Crust/")}
    return _LISTED


def receipt(digest):
    """The original bytes and their type, or None. Bytes that changed since they were pinned are never sent."""
    if type(digest) is not str or not SHA256.fullmatch(digest) or digest not in listed():
        return None
    path = ROOT / listed()[digest]
    try:
        if path.resolve() != path or not path.is_file():
            return None
        with path.open("rb") as stream:
            raw = stream.read(MOST + 1)
    except OSError:
        return None
    if len(raw) > MOST or hashlib.sha256(raw).hexdigest() != digest:
        return None
    return raw, TYPES.get(path.suffix, "text/plain; charset=utf-8")
