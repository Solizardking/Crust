"""Bounded, read-only views of the Proof Explorer and Passport card artifacts.

Catalog provenance and a content hash are not a proof replay, an audit, a
chain authentication or an issued NFT. Never execute catalog commands here.
"""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path

from studio import proof_passports
from scripts import passport_card

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://crust.trade"
HEX = re.compile(r"[0-9a-f]{64}")
MAX_INDEX = 2_000_000
DIGEST = {"type": "string", "pattern": "^[0-9a-f]{64}$"}


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(path):
    try:
        with path.open("rb") as f:
            raw = f.read(MAX_INDEX + 1)
        if len(raw) > MAX_INDEX:
            raise ValueError("Passport catalog exceeds bound.")
        obj = json.loads(raw, object_pairs_hook=passport_card.once)
        if type(obj) is not dict:
            raise ValueError("Invalid passport catalog.")
        return obj, _sha(raw)
    except (OSError, UnicodeError, ValueError, RecursionError):
        raise ValueError("Passport catalog unavailable or malformed.") from None


def _catalog():
    data, digest = _json(ROOT / "site/proofs.json")
    rows = data.get("passports")
    revoked = data.get("revoked")
    if data.get("schema") != "crust/proof-explorer/v1" or type(rows) is not list or type(revoked) is not dict or len(rows) > 500 or data.get("count") != len(rows):
        raise ValueError("Invalid passport catalog.")
    ids = set()
    for row in rows:
        if type(row) is not dict or type(row.get("id")) is not str or not HEX.fullmatch(row["id"]) or row["id"] in ids:
            raise ValueError("Invalid or duplicate passport ID.")
        ids.add(row["id"])
    return data, digest


def _digest(s):
    if type(s) is not str or not HEX.fullmatch(s):
        raise ValueError("Expected a full lowercase SHA-256.")
    return s


def _text(s):
    if type(s) is not str or not 1 <= len(s) <= 120 or any(ord(c) < 32 for c in s):
        raise ValueError("Invalid search text.")
    return s.casefold()


def _integer(n, lo, hi):
    if type(n) is not int or not lo <= n <= hi:
        raise ValueError("Integer argument outside bounds.")
    return n


def _row(data, ident):
    ident = _digest(ident)
    if ident in data["revoked"]:
        raise ValueError("Passport revoked; consult the Explorer history.")
    row = next((r for r in data["passports"] if r["id"] == ident), None)
    if row is None:
        raise ValueError("Unknown passport.")
    return row


def _identity(row):
    ident = {"adapter": row["adapter"], "key": row["key"], "revision": row["revision"],
             "evidence": [[f["path"], f["sha256"]] for f in row["evidence"]],
             "artifact": row["artifact"] and row["artifact"]["sha256"]}
    return _sha(json.dumps(ident, sort_keys=True, separators=(",", ":")).encode())


def _result(digest, **fields):
    return {"schema": "crust/mcp-passport/v1", "read_only": True,
            "catalog_sha256": digest, "proof_reexecuted": False,
            "authenticated_chain_state": False, **fields}


def _summary(row):
    return {k: row[k] for k in ("id", "title", "kind", "track", "network", "claim", "artifact", "status", "as_of")} | {
        "url": SITE + "/proofs#" + row["id"]}


def _receipts(row):
    out = [{"sha256": e["sha256"], "bytes": e["bytes"], "listed": e["served"]}
           for e in row["evidence"]]
    if row.get("replay"):
        out.append({"sha256": row["replay"]["review_sha256"], "bytes": None, "listed": True})
    return out


def _check(row, digest):
    items = []
    for entry in _receipts(row):
        found = proof_passports.receipt(entry["sha256"]) if entry["listed"] else None
        match = found is not None and _sha(found[0]) == entry["sha256"] and (entry["bytes"] is None or len(found[0]) == entry["bytes"])
        items.append({**entry, "hash_matches": match,
                      "receipt_url": SITE + proof_passports.PREFIX + entry["sha256"] if match else None})
    listed = [i["hash_matches"] for i in items if i["listed"]]
    identity_matches = _identity(row) == row["id"]
    return _result(digest, passport_id=row["id"], identity_matches=identity_matches,
                   evidence=items, all_listed_receipts_match=all(listed) if listed else None,   # None: this passport lists no receipt, which is not a mismatch
                   recorded_status=row["status"], limitations=row["not_shown"],
                   scope="Checks catalog identity and available receipt bytes only; does not execute Lean, Z3, Solana or verify an issued NFT.")


def _card(row, digest):
    index, _ = _json(ROOT / "site/cards/index.json")
    entry = index.get("cards", {}).get(row["id"]) if index.get("schema") == "crust/passport-cards/v1" else None
    if type(entry) is not dict:
        raise ValueError("Card unavailable.")
    meta_id, art_id = _digest(entry.get("card")), _digest(entry.get("art"))
    meta = proof_passports.read("site/cards/" + meta_id + ".json", meta_id)
    art = proof_passports.read("site/cards/" + art_id + ".svg", art_id)
    if meta is None or art is None or len(meta) > passport_card.MOST or len(art) > passport_card.MOST:
        raise ValueError("Card bytes unavailable or mismatched.")
    try:
        expected_meta, expected_art = passport_card.of_passport(row)
        commitment, regenerated_art = passport_card.verify(meta)
    except (ValueError, TypeError, KeyError):
        raise ValueError("Card is not the canonical catalog preview.") from None
    if (meta, art) != (expected_meta, expected_art) or regenerated_art != art or commitment["passport"].hex() != row["id"]:
        raise ValueError("Card contents do not match this passport.")
    return _result(digest, passport_id=row["id"], card_sha256=meta_id, art_sha256=art_id,
                   metadata_url=SITE + "/cards/" + meta_id + ".json", art_url=SITE + "/cards/" + art_id + ".svg",
                   metadata=json.loads(meta), preview_matches=True, official_issuance_established=False,
                   mint_performed=False, unsigned_transaction=None,
                   issuance_limit="Card preview only. An issuer registry and authorized on-chain readback are required for official issuance.")


def tools(tool):
    return [
        tool("crust_passport_search", "Search canonical Proof Explorer records. Status is recorded evidence, not a fresh proof or live claim.",
             {"query": {"type": "string", "minLength": 1, "maxLength": 120}, "track": {"type": "string", "minLength": 1, "maxLength": 120},
              "limit": {"type": "integer", "minimum": 1, "maximum": 20}, "offset": {"type": "integer", "minimum": 0, "maximum": 500}}),
        tool("crust_passport_get", "Get one exact passport, claims, assumptions, receipts and limitations by full ID.", {"passport_id": DIGEST}, ["passport_id"]),
        tool("crust_passport_verify", "Rehash the canonical identity and referenced public receipt bytes. Does NOT rerun the proof.", {"passport_id": DIGEST}, ["passport_id"]),
        tool("crust_passport_receipt", "Get a verified receipt download URL and hash from this active passport; never accepts paths or URLs.",
             {"passport_id": DIGEST, "sha256": DIGEST}, ["passport_id", "sha256"]),
        tool("crust_passport_reproduce_plan", "Get pinned source and recorded reproduction commands for review and execution in your own isolated environment. Never executes commands.",
             {"passport_id": DIGEST}, ["passport_id"]),
        tool("crust_passport_card", "Get the canonical Metaplex card preview, verifying exact metadata/art bytes. No mint, ownership or live-chain certification.",
             {"passport_id": DIGEST}, ["passport_id"]),
    ]


def call(name, args):
    data, digest = _catalog()
    if name == "crust_passport_search":
        q = _text(args["query"]) if "query" in args else None
        t = _text(args["track"]) if "track" in args else None
        limit = _integer(args.get("limit", 10), 1, 20)
        offset = _integer(args.get("offset", 0), 0, 500)
        rows = [r for r in data["passports"] if r["id"] not in data["revoked"] and
                (t is None or t == r["track"].casefold()) and
                (q is None or q in " ".join(str(r.get(k) or "") for k in ("id","key","title","track","claim","revision","artifact")).casefold())]
        return _result(digest, total=len(rows), results=[_summary(r) for r in rows[offset:offset+limit]],
                       next_offset=offset+limit if offset+limit < len(rows) else None)
    row = _row(data, args["passport_id"])
    if _identity(row) != row["id"]:
        raise ValueError("Passport identity mismatch.")
    if name == "crust_passport_get":
        return _result(digest, passport=row, url=SITE+"/proofs#"+row["id"])
    if name == "crust_passport_verify":
        return _check(row, digest)
    if name == "crust_passport_receipt":
        wanted = _digest(args["sha256"])
        entry = next((e for e in _receipts(row) if e["sha256"] == wanted and e["listed"]), None)
        if entry is None:
            raise ValueError("Receipt is not listed for this passport.")
        found = proof_passports.receipt(wanted)
        if found is None or _sha(found[0]) != wanted or (entry["bytes"] is not None and len(found[0]) != entry["bytes"]):
            raise ValueError("Receipt unavailable or changed.")
        return _result(digest, passport_id=row["id"], sha256=wanted, bytes=len(found[0]),
                       content_type=found[1], receipt_url=SITE+proof_passports.PREFIX+wanted)
    if name == "crust_passport_reproduce_plan":
        return _result(digest, passport_id=row["id"], revision=row["revision"], source=row["source"],
                       artifact=row["artifact"], commands=row["commands"], assumptions=row["assumptions"],
                       tool=row["tool"], limitations=row["not_shown"], receipt_checks=_check(row,digest)["evidence"],
                       notice="Recorded commands are data for review; run only in a pinned isolated environment. No proof was executed.")
    if name == "crust_passport_card":
        return _card(row,digest)
    raise ValueError("Unknown passport tool.")
