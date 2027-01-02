"""The Proof Foundry preview: one example from its source to a passport, from files that are already in this repository.

Reads only. It compiles, proves, signs and fetches nothing, and it takes no path: every file is in FILES or in the evidence
folders. On a hosted Studio the page asks for the GitHub sign-in that Studio has anyway. Nobody is signed in to anything new.
"""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE, SITE, EVIDENCE = ROOT / "studio/foundry_page", ROOT / "site", ROOT / "evidence/foundry"
CATALOG = SITE / "crust-example-catalog.json"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json", ".jsonl": "text/plain; charset=utf-8",
         ".crust": "text/plain; charset=utf-8", ".so": "application/octet-stream", ".svg": "image/svg+xml", ".woff2": "font/woff2"}
FILES = {"/foundry": PAGE / "index.html", "/foundry/foundry.js": PAGE / "foundry.js", "/foundry/foundry.css": PAGE / "foundry.css", "/foundry/tokens.css": SITE / "tokens.css", "/foundry/home.css": SITE / "home.css",
         "/foundry/favicon.svg": SITE / "brand/favicon.svg", "/foundry/fonts/inter.woff2": SITE / "fonts/inter.woff2", "/foundry/fonts/jetbrains-mono.woff2": SITE / "fonts/jetbrains-mono.woff2"}
KITS = {"pay_once": ("pay_once.crust", "pay_once.so", "proof.json", "receipt.json", "passport.json", "measured.json"), "crust402": ("workbench.json", "workbench-passport.json", "workbench-passport-2.json", "journal.jsonl")}
PASSPORTS = {"pay_once": ("passport.json",), "crust402": ("workbench-passport-2.json", "workbench-passport.json")}     # the newest first. An earlier one is still found


def _sha(data):
    return sha256(data).hexdigest()


@lru_cache(maxsize=1)
def files():
    """Every file of the evidence folders, read once: {address: bytes}."""
    return {f"/foundry/evidence/{kit}/{file}": (EVIDENCE / kit / file).read_bytes() for kit, names in KITS.items() for file in names}


@lru_cache(maxsize=1)
def by_hash():
    """The same files by their own hash: {SHA-256: (address, bytes)}. Such an address never means another file."""
    return {_sha(data): (address, data) for address, data in files().items()}


@lru_cache(maxsize=1)
def index():
    """What there is. The hashes are worked out here, from the files that this server sends."""
    held, kits = files(), {}
    for kit, names in KITS.items():
        at = f"/foundry/evidence/{kit}/"
        newest, *earlier = PASSPORTS[kit]
        kits[kit] = {"passport_id": _sha(held[at + newest]), "passport": newest, "earlier": {_sha(held[at + f]): f for f in earlier}, "files": {f: {"sha256": _sha(held[at + f]), "bytes": len(held[at + f])} for f in names}}
    catalog = json.loads(CATALOG.read_bytes())
    return {"schema": "crust/foundry-index/draft-1", "status": "preview", "kits": kits, "attempts": json.loads((EVIDENCE / "attempts.json").read_bytes())["attempts"],
            "catalog": {"revision": catalog["evidence_revision"], "license": "Apache-2.0", "target": "Solana sBPF", "programs": [{k: p.get(k) for k in ("id", "title", "summary", "group", "source_sha256", "elf_sha256", "elf_bytes", "reported_byte_rules", "reported_status")} for p in catalog["programs"]]}}


def passport(wanted):
    """The passport with this ID, or None. The ID is the SHA-256 of its file."""
    for kit, row in index()["kits"].items():
        file = {row["passport_id"]: row["passport"], **row["earlier"]}.get(wanted)
        if file:
            return {"id": wanted, "kit": kit, "passport": json.loads(files()[f"/foundry/evidence/{kit}/{file}"]), "proof_run_by_this_call": False}
    return None


def respond(path, signed_in):
    """(status, body, type) for an address below /foundry."""
    path = path.rstrip("/") or "/"
    if not signed_in and not path.startswith(("/foundry/fonts/", "/foundry/tokens.css", "/foundry/home.css", "/foundry/foundry.css", "/foundry/favicon.svg")):
        return 401, (PAGE / "sign-in.html").read_bytes(), TYPES[".html"]
    if path == "/foundry/index.json":
        return 200, json.dumps(index(), ensure_ascii=True).encode(), TYPES[".json"]
    if path in files():
        return 200, files()[path], TYPES[Path(path).suffix]
    wanted = path.removeprefix("/foundry/sha256/")
    if wanted in by_hash():
        address, data = by_hash()[wanted]
        return 200, data, TYPES[Path(address).suffix]
    if path in FILES:
        return 200, FILES[path].read_bytes(), TYPES[FILES[path].suffix]
    return 404, b"Not found.\n", TYPES[".crust"]
