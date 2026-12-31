"""Offline arithmetic evidence only. Does not authenticate BLS, stake or finality."""
from __future__ import annotations
import hashlib, json, re

MAX_U64 = (1 << 64) - 1
MAX_SIGNERS = 2000
HEX = re.compile(r"[0-9a-f]{64}\Z")

class Refusal(ValueError):
    pass

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def exact(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise Refusal("unexpected fields")

def u64(value):
    if type(value) is not int or not 0 <= value <= MAX_U64:
        raise Refusal("invalid u64")
    return value

def hex32(value):
    if type(value) is not str or not HEX.fullmatch(value):
        raise Refusal("expected lowercase 32-byte hex")
    return value

def stake_table(snapshot):
    exact(snapshot, ("genesis", "epoch", "validators"))
    hex32(snapshot["genesis"]); u64(snapshot["epoch"])
    rows = snapshot["validators"]
    if type(rows) is not list or not 1 <= len(rows) <= MAX_SIGNERS:
        raise Refusal("invalid validator count")
    table, identities = {}, set()
    previous = -1
    for row in rows:
        exact(row, ("index", "identity", "weight"))
        index = u64(row["index"])
        ident = hex32(row["identity"])
        weight = u64(row["weight"])
        if index <= previous or ident in identities or weight == 0:
            raise Refusal("duplicate, noncanonical or zero stake entry")
        previous = index
        table[index] = weight
        identities.add(ident)
    total = sum(table.values())
    if total > MAX_U64:
        raise Refusal("total stake exceeds u64")
    return table, total

def evaluate(snapshot, candidate, *, expected_snapshot_sha256, expected_genesis, expected_epoch, expected_slot, expected_block):
    """Caller pins trusted *expected* context for this offline exercise; output is never authenticated."""
    table, total = stake_table(snapshot)
    exact(candidate, ("genesis", "epoch", "slot", "block", "kind", "indices", "snapshot_sha256"))
    pinned = hex32(expected_snapshot_sha256)
    if digest(snapshot) != pinned or candidate["snapshot_sha256"] != pinned:
        raise Refusal("stake pin mismatch")
    if hex32(snapshot["genesis"]) != hex32(expected_genesis) or snapshot["epoch"] != u64(expected_epoch):
        raise Refusal("snapshot context mismatch")
    if (hex32(candidate["genesis"]), u64(candidate["epoch"]), u64(candidate["slot"]), hex32(candidate["block"])) != (expected_genesis, expected_epoch, u64(expected_slot), hex32(expected_block)):
        raise Refusal("candidate context mismatch")
    kind = candidate["kind"]
    if type(kind) is not str or kind not in ("abstract_80", "abstract_60"):
        raise Refusal("unknown arithmetic profile")
    indices = candidate["indices"]
    if type(indices) is not list or not 1 <= len(indices) <= len(table):
        raise Refusal("invalid signer count")
    for idx in indices:
        u64(idx)
    if indices != sorted(set(indices)) or any(idx not in table for idx in indices):
        raise Refusal("noncanonical, duplicate or unknown signer")
    weight = sum(table[idx] for idx in indices)
    numerator = 4 if kind == "abstract_80" else 3
    return {"schema":"crust/afterglow/abstract-quorum/v1", "candidate_sha256":digest(candidate),
            "stake_snapshot_sha256":pinned, "signed_weight":weight, "total_weight":total,
            "arithmetic_threshold_met":5 * weight >= numerator * total,
            "cryptographic_signatures_verified":False, "stake_authenticated":False,
            "finality_verified":False, "voting_authorized":False,
            "scope":"fictional weighted-set arithmetic only; not a Votor certificate"}
