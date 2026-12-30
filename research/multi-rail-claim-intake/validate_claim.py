#!/usr/bin/env python3
"""Offline validator for the proposed multi-rail bounty claim intake.

Proposal only. Standard library only. No network, no storage, no signing, no payout.
It checks a claim *request* file against the canonical ledger and an explicit rail
allowlist, and keeps an in-memory journal so duplicate, replayed and changed claims
can be tested. It never marks anything paid.

Usage:
  python3 validate_claim.py --ledger ../../bounties/ledger.json --rails rails.json \
      --requests examples/requests.json [--journal-out /dev/null]
Exit code 0 when every request got its expected decision (or, without expectations, ran),
1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- base58 / curve
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_B58_IDX = {c: i for i, c in enumerate(_B58)}


def b58decode(text: str) -> bytes | None:
    n = 0
    for ch in text:
        if ch not in _B58_IDX:
            return None
        n = n * 58 + _B58_IDX[ch]
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    pad = len(text) - len(text.lstrip("1"))
    return b"\x00" * pad + raw


_P = 2**255 - 19
_D = (-121665 * pow(121666, _P - 2, _P)) % _P


def _on_curve(b: bytes) -> bool:
    y = int.from_bytes(b, "little") & ((1 << 255) - 1)
    if y >= _P:
        return False
    y2 = y * y % _P
    u = (y2 - 1) % _P
    v = (_D * y2 + 1) % _P
    x2 = u * pow(v, _P - 2, _P) % _P
    if x2 == 0:
        return True
    return pow(x2, (_P - 1) // 2, _P) == 1


def check_solana_address(addr) -> tuple[bool, str, dict]:
    if not isinstance(addr, str) or not (32 <= len(addr) <= 44):
        return False, "solana_address_length", {}
    raw = b58decode(addr)
    if raw is None:
        return False, "solana_address_not_base58", {}
    if len(raw) != 32:
        return False, "solana_address_not_32_bytes", {}
    if raw == b"\x00" * 32:
        return False, "solana_address_is_default_pubkey", {}
    # Off-curve keys (PDAs, program accounts) have no private key; flag for owner review.
    return True, "ok", {"ordinary_wallet": _on_curve(raw)}


# ---------------------------------------------------------------- keccak / EIP-55
_RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
       0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
       0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
       0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
       0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
       0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
_ROT = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61], [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]
_M = (1 << 64) - 1


def _rol(x, n):
    return ((x << n) | (x >> (64 - n))) & _M if n else x


def keccak256(data: bytes) -> bytes:
    rate = 136
    st = [0] * 25
    msg = bytearray(data)
    msg.append(0x01)
    while len(msg) % rate:
        msg.append(0)
    msg[-1] |= 0x80
    for off in range(0, len(msg), rate):
        blk = msg[off:off + rate]
        for i in range(rate // 8):
            st[i] ^= int.from_bytes(blk[i * 8:i * 8 + 8], "little")
        for rc in _RC:
            c = [st[x] ^ st[x + 5] ^ st[x + 10] ^ st[x + 15] ^ st[x + 20] for x in range(5)]
            d = [c[(x - 1) % 5] ^ _rol(c[(x + 1) % 5], 1) for x in range(5)]
            st = [st[i] ^ d[i % 5] for i in range(25)]
            b = [0] * 25
            for x in range(5):
                for y in range(5):
                    b[y + 5 * ((2 * x + 3 * y) % 5)] = _rol(st[x + 5 * y], _ROT[x][y])
            for x in range(5):
                for y in range(5):
                    st[x + 5 * y] = b[x + 5 * y] ^ ((~b[(x + 1) % 5 + 5 * y]) & b[(x + 2) % 5 + 5 * y] & _M)
            st[0] ^= rc
    out = b"".join(st[i].to_bytes(8, "little") for i in range(rate // 8))
    return out[:32]


def eip55(addr_hex: str) -> str:
    a = addr_hex.lower()
    h = keccak256(a.encode()).hex()
    return "0x" + "".join(ch.upper() if ch.isalpha() and int(h[i], 16) >= 8 else ch for i, ch in enumerate(a))


_EVM = re.compile(r"^0x[0-9a-fA-F]{40}$")


def check_evm_address(addr) -> tuple[bool, str, dict]:
    if not isinstance(addr, str) or not _EVM.match(addr):
        return False, "evm_address_format", {}
    body = addr[2:]
    if int(body, 16) == 0:
        return False, "evm_address_is_zero", {}
    if body == body.lower() or body == body.upper():
        # No checksum present: allowed only with explicit owner review.
        return True, "ok", {"eip55_checksum": "absent"}
    if addr != eip55(body):
        return False, "evm_address_bad_eip55_checksum", {}
    return True, "ok", {"eip55_checksum": "valid"}


# ---------------------------------------------------------------- canonical form
def canonical_digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


CLAIM_FIELDS = ("slot_id", "github_id", "rail_id", "chain", "chain_id", "asset", "token_id", "address", "address_type")  # idempotency_key excluded: a replay with a new key is still the same claim


def ledger_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Intake:
    """In-memory model of the proposed intake. Nothing is persisted or paid."""

    def __init__(self, ledger: dict, rails: dict, ledger_hash: str, owners: set[int] | None = None):
        self.slots = {s["slot_id"]: s for s in ledger["slots"]}
        self.rails = {r["rail_id"]: r for r in rails["rails"]}
        self.ledger_hash = ledger_hash
        self.owners = owners or set()
        self.claims: dict[str, dict] = {}        # slot_id -> current claim
        self.idem: dict[str, tuple[str, str]] = {}  # idempotency_key -> (slot_id, digest)
        self.history: list[dict] = []
        self.pending_changes: dict[str, dict] = {}

    # ---- helpers
    def _refuse(self, req, reason, **extra):
        return {"request_id": req.get("request_id"), "slot_id": req.get("slot_id"), "decision": "refused", "reason": reason, **extra}

    def submit(self, req: dict, actor: dict) -> dict:
        missing = [f for f in CLAIM_FIELDS if f not in req]
        if missing:
            return self._refuse(req, "missing_fields", fields=missing)
        slot = self.slots.get(req["slot_id"])
        if slot is None:
            return self._refuse(req, "unknown_slot")
        # Access control: only the awarded GitHub account (numeric ID) may submit for its slot.
        if not isinstance(actor.get("github_id"), int) or actor.get("github_id") != slot.get("contributor_id"):
            return self._refuse(req, "actor_not_slot_contributor")
        if req["github_id"] != slot.get("contributor_id"):
            return self._refuse(req, "github_id_does_not_match_slot")
        if slot.get("status") != "accepted":
            return self._refuse(req, "slot_not_accepted", slot_status=slot.get("status"))
        if slot.get("status") == "paid" or slot.get("tx_signature"):
            return self._refuse(req, "slot_already_paid")
        # Ledger binding: the request must name the ledger snapshot the award was read from.
        if req.get("ledger_sha256") != self.ledger_hash:
            return self._refuse(req, "ledger_snapshot_mismatch")
        # Rail: explicit chain + asset + address type, all must match one enabled allowlist entry.
        rail = self.rails.get(req["rail_id"])
        if rail is None:
            return self._refuse(req, "rail_not_allowlisted")
        if not rail.get("enabled"):
            return self._refuse(req, "rail_disabled_pending_owner_approval")
        for f in ("chain", "chain_id", "asset", "address_type"):
            if req[f] != rail[f]:
                return self._refuse(req, f"rail_{f}_mismatch")
        if (req.get("token_id") or None) != (rail.get("token_id") or None) and \
           not (rail["address_type"] == "evm-eip55" and isinstance(req.get("token_id"), str)
                and isinstance(rail.get("token_id"), str) and req["token_id"].lower() == rail["token_id"].lower()):
            return self._refuse(req, "rail_token_id_mismatch")
        if rail["address_type"] == "solana-base58-32":
            ok, why, info = check_solana_address(req["address"])
        elif rail["address_type"] == "evm-eip55":
            ok, why, info = check_evm_address(req["address"])
        else:
            ok, why, info = False, "unknown_address_type", {}
        if not ok:
            return self._refuse(req, why)
        if req["address_type"] == "solana-base58-32" and isinstance(req["address"], str) and req["address"].startswith("0x"):
            return self._refuse(req, "address_type_mismatch")
        key = req["idempotency_key"]
        if not isinstance(key, str) or not (8 <= len(key) <= 128):
            return self._refuse(req, "bad_idempotency_key")
        body = {f: req.get(f) for f in CLAIM_FIELDS}
        dg = canonical_digest(body)
        if key in self.idem:
            prev_slot, prev_dg = self.idem[key]
            if prev_slot == req["slot_id"] and prev_dg == dg:
                return {"request_id": req.get("request_id"), "slot_id": req["slot_id"], "decision": "duplicate_ignored",
                        "reason": "same_idempotency_key_same_claim", "claim_digest": dg}
            return self._refuse(req, "idempotency_key_reused_for_different_claim")
        cur = self.claims.get(req["slot_id"])
        if cur is not None:
            if cur["digest"] == dg:
                return {"request_id": req.get("request_id"), "slot_id": req["slot_id"], "decision": "duplicate_ignored",
                        "reason": "identical_claim_already_recorded", "claim_digest": dg}
            if cur["status"] == "approved":
                return self._refuse(req, "approved_claim_locked_owner_must_reopen")
            # A different claim for a slot that already has one is a change request, never an overwrite.
            self.pending_changes[req["slot_id"]] = {"digest": dg, "body": body, "requested_by": actor.get("github_id")}
            self.idem[key] = (req["slot_id"], dg)
            return {"request_id": req.get("request_id"), "slot_id": req["slot_id"], "decision": "change_pending_owner_approval",
                    "reason": "different_claim_for_slot_with_existing_claim", "claim_digest": dg}
        review = []
        if info.get("ordinary_wallet") is False:
            review.append("solana_address_off_curve")
        if info.get("eip55_checksum") == "absent":
            review.append("evm_address_without_eip55_checksum")
        # Star/fork: evaluated per slot's original terms; never imposed where the ledger records false.
        star_required = slot.get("claim_require_star_and_fork") is not False
        self.claims[req["slot_id"]] = {"digest": dg, "body": body, "status": "submitted", "star_fork_required": star_required}
        self.idem[key] = (req["slot_id"], dg)
        self.history.append({"slot_id": req["slot_id"], "digest": dg, "event": "submitted"})
        return {"request_id": req.get("request_id"), "slot_id": req["slot_id"], "decision": "accepted_for_owner_review",
                "reason": "ok", "claim_digest": dg, "owner_review_flags": review,
                "star_fork_required_by_original_terms": star_required, "paid": False}

    def approve_change(self, slot_id: str, actor: dict, expected_digest: str) -> dict:
        if actor.get("github_id") not in self.owners or actor.get("role") != "owner":
            return {"slot_id": slot_id, "decision": "refused", "reason": "only_owner_may_approve_change"}
        pc = self.pending_changes.get(slot_id)
        if pc is None:
            return {"slot_id": slot_id, "decision": "refused", "reason": "no_pending_change"}
        if pc["digest"] != expected_digest:
            return {"slot_id": slot_id, "decision": "refused", "reason": "change_digest_mismatch"}
        prev = self.claims.get(slot_id)
        self.claims[slot_id] = {"digest": pc["digest"], "body": pc["body"], "status": "submitted",
                                "star_fork_required": prev["star_fork_required"] if prev else None}
        self.history.append({"slot_id": slot_id, "digest": pc["digest"], "event": "change_approved_by_owner",
                             "previous_digest": prev["digest"] if prev else None})
        del self.pending_changes[slot_id]
        return {"slot_id": slot_id, "decision": "change_approved", "reason": "ok", "paid": False}

    def owner_approve_claim(self, slot_id: str, actor: dict) -> dict:
        if actor.get("github_id") not in self.owners or actor.get("role") != "owner":
            return {"slot_id": slot_id, "decision": "refused", "reason": "only_owner_may_approve_claim"}
        cur = self.claims.get(slot_id)
        if cur is None:
            return {"slot_id": slot_id, "decision": "refused", "reason": "no_claim"}
        cur["status"] = "approved"
        return {"slot_id": slot_id, "decision": "claim_approved_not_paid", "reason": "ok", "paid": False}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--rails", default=str(HERE / "rails.json"))
    ap.add_argument("--requests", required=True, help="JSON list of steps: submit / approve_change / owner_approve_claim")
    ap.add_argument("--owner-id", type=int, action="append", default=[], help="numeric GitHub ID(s) treated as owner in this offline run")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    ledger_path = Path(a.ledger)
    ledger = json.loads(ledger_path.read_text())
    rails = json.loads(Path(a.rails).read_text())
    steps = json.loads(Path(a.requests).read_text())
    intake = Intake(ledger, rails, ledger_sha256(ledger_path), set(a.owner_id))
    results, mismatches = [], 0
    for st in steps:
        op = st.get("op", "submit")
        if op == "submit":
            r = intake.submit(st["request"], st.get("actor", {}))
        elif op == "approve_change":
            r = intake.approve_change(st["slot_id"], st.get("actor", {}), st.get("expected_digest", ""))
        elif op == "owner_approve_claim":
            r = intake.owner_approve_claim(st["slot_id"], st.get("actor", {}))
        else:
            r = {"decision": "refused", "reason": "unknown_op"}
        exp = st.get("expect")
        if exp is not None:
            ok = r["decision"] == exp.get("decision") and ("reason" not in exp or r.get("reason") == exp["reason"])
            r["expected"] = exp
            r["matches_expected"] = ok
            mismatches += 0 if ok else 1
        results.append(r)
    out = {"mode": "offline_proposal_no_network_no_payout", "ledger_sha256": intake.ledger_hash,
           "steps": len(results), "expectation_mismatches": mismatches, "results": results,
           "paid_claims": 0}
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        for r in results:
            flag = "" if "matches_expected" not in r else (" OK" if r["matches_expected"] else " MISMATCH")
            print(f"{r.get('request_id') or '-'}\t{r.get('slot_id')}\t{r['decision']}\t{r.get('reason')}{flag}")
        print(f"steps={len(results)} expectation_mismatches={mismatches} paid_claims=0")
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
