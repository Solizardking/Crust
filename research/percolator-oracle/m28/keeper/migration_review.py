"""Offline carry-in worksheet: validates two recorded finalized-history exports.
Never contacts RPC, reads keys/SQLite, initializes a journal, or authorizes rollout.
"""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path

GENESIS = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
WALLET = "8WmanrF7WhxgmchRc18smXyC5cEYneqe2hnkNN2ZdsiN"
CAP = 400_000_000
OBSERVED_DAY = "2026-12-31"
LOWER_BOUND = 11_720_000
B58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def integer(value):
    return type(value) is int and value >= 0


def signature(value):
    return isinstance(value, str) and 64 <= len(value) <= 88 and set(value) <= B58


def read(path):
    raw = Path(path).read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def review(a, b, legacy, day, min_floor=LOWER_BOUND):
    require(integer(min_floor) and min_floor >= LOWER_BOUND, "floor cannot be below observed lower bound")
    day = date.fromisoformat(day).isoformat()
    require(day == OBSERVED_DAY, "worksheet is only for the observed UTC day; new evidence required")
    require(a["source"] != b["source"], "two independently operated archival RPC exports required")
    normalized = []
    for capture in (a, b):
        require(capture["genesis"] == GENESIS and capture["wallet"] == WALLET, "wrong network or wallet")
        require(capture["commitment"] == "finalized", "non-finalized history")
        require(capture["day"] == day and capture["covers_day_start"] is True, "missing UTC day boundary")
        require(capture["writer_stopped"] is True and capture["captured_after_quiescence"] is True, "writer not quiesced")
        require(integer(capture["finalized_through_slot"]), "missing finalized cutoff")
        entries = {}
        for row in capture["transactions"]:
            sig, slot, timestamp = row["signature"], row["slot"], row["blockTime"]
            require(signature(sig) and sig not in entries, "invalid or duplicate signature")
            require(integer(slot) and slot <= capture["finalized_through_slot"] and integer(timestamp), "invalid finalized slot/time")
            require(datetime.fromtimestamp(timestamp, timezone.utc).date().isoformat() == day, "transaction outside review day")
            require(row["fee_payer"] == WALLET and integer(row["fee"]), "wrong fee payer or missing fee")
            require("err" in row, "missing execution outcome")
            entries[sig] = (slot, timestamp, row["fee"], row["err"])
        normalized.append(entries)
    require(normalized[0] == normalized[1], "archival RPC transaction sets or metadata disagree")
    entries = normalized[0]
    require(legacy["genesis"] == GENESIS and legacy["wallet"] == WALLET and legacy["day"] == day, "legacy identity mismatch")
    require(legacy["complete_submission_inventory"] is True and legacy["existing_journal_absent"] is True, "inventory incomplete or durable journal already exists")
    seen = set()
    for row in legacy["submissions"]:
        sig = row["signature"]
        require(signature(sig) and sig not in seen, "invalid or duplicate legacy signature")
        seen.add(sig)
        if row["status"] == "finalized":
            require(sig in entries, "legacy finalized signature absent from export")
        elif row["status"] == "expired":
            require(sig not in entries, "expired signature appears in finalized history")
            require(row["independent_history_absent"] is True and integer(row["last_valid_block_height"]) and integer(row["finalized_block_height"]) and row["finalized_block_height"] > row["last_valid_block_height"], "expiry evidence incomplete")
            require(row["durable_nonce"] is False, "durable nonce expiration not established")
        else:
            raise ValueError("unresolved legacy submission: no migration")
    amount = sum(row[2] for row in entries.values())
    require(amount >= min_floor, "history below observed counter lower bound")
    require(amount <= CAP, "already above daily cap: no migration")
    return {"status": "worksheet_checks_passed_owner_review_required", "utc_day": day,
            "candidate_carry_in_lamports": amount, "observed_lower_bound_lamports": min_floor,
            "finalized_fee_paying_transactions": len(entries),
            "failed_fee_paying_transactions": sum(row[3] is not None for row in entries.values()),
            "legacy_inventory_entries": len(seen), "unknown_reservations": 0,
            "coverage_independently_proven": False, "migration_authorized": False,
            "live_switch_authorized": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--first", required=True)
    p.add_argument("--second", required=True)
    p.add_argument("--legacy", required=True)
    p.add_argument("--day", required=True)
    p.add_argument("--min-floor", type=int, default=LOWER_BOUND, help="minimum observed counter floor in lamports (>= LOWER_BOUND)")
    args = p.parse_args()
    try:
        a, ah = read(args.first)
        b, bh = read(args.second)
        legacy, lh = read(args.legacy)
        result = review(a, b, legacy, args.day, min_floor=args.min_floor)
        result["input_sha256"] = [ah, bh, lh]
        print(json.dumps(result, indent=2, sort_keys=True))
    except (ValueError, TypeError, KeyError, OverflowError, OSError) as e:
        p.exit(1, f"NO-GO: {e}\n")


if __name__ == "__main__":
    main()
