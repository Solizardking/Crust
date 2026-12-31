"""A strict reader for proof passports. It needs only this file, the passports and the evidence they point to.

    python strict.py passports.json

`passports.py check` runs everything again and is the real test. This one runs nothing, so it is for the places that cannot: a page, a client, a
review. It accepts only what is listed here. A field, a claim, a source or a program that it does not know is refused, not ignored.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

REPO = Path(__file__).resolve().parents[4]
SCHEMA = "crust/percolator-proof-passport/v1"
MOST_AGE = 30
HEX = re.compile(r"[0-9a-f]{64}")
TIME = "%Y-%m-%dT%H:%M:%SZ"
FIELDS = {"schema", "kind", "status", "is_blanket_certification", "cluster", "program_id", "program_elf_sha256", "abi_version", "market_id", "source_identities",
          "policy_id", "policy_sha256", "require_confidence", "slot", "commitment", "timestamp_utc", "payload", "checked_claims", "evidence_limits", "evidence_links", "digest_sha256"}

PYTH = {"provider": "pyth", "feed": "7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE", "store": "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ", "confidence_available": True}
CHAINLINK = {"provider": "chainlink", "feed": "CH31Xns5z3M1cTAbKW34jcxPPciazARpijcHj9rxtemt", "store": "HEvSKofvBgfaexv23kMabbYqxasxU3mQ4ibBMEmJWHny", "confidence_available": False}
MADE_UP = PYTH | {"provider": "price written by the test"}
GATE, MARKET = "research/percolator-oracle/m30/gate/", "research/percolator-oracle/m30/market/"
ACTIONS = [
    "mint", "market account", "init market", "feed", "vault", "configure the exit", "open", "crank", "close", "after the close", "gain to capital", "winner", "loser",
    "long side: test tokens", "long side: portfolio account", "long side: portfolio", "long side: deposit",
    "short side: test tokens", "short side: portfolio account", "short side: portfolio", "short side: deposit",
    "keeper: portfolio account", "keeper: empty portfolio",
]

# The only two things that have passports. Everything in one entry belongs together; nothing of one may stand in the other.
CONTEXTS = {
    "oracle_observation": {
        "fixed": {
            "cluster": "mainnet-readonly", "commitment": "confirmed", "abi_version": "crust-m30-two-sources-v1", "market_id": "none", "require_confidence": False,
            "program_id": "36VASLSKLFD2KokjXG7V28veZvXEsyHRKefLonPaAKzv", "program_elf_sha256": "69bf1ef6de4a0afc9ae3eaedcaa6e54431086222ad6c40f656b7a92c409255b4",
            "policy_id": "crust/percolator-m30/two_sources.crust", "policy_sha256": "7d68397195e6ab82054203ae705662041dad150351bdb29bd192b9af7bfa6af3",
        },
        "sources": [PYTH, CHAINLINK], "source_fields": {"published_at", "age_seconds", "account_sha256"},
        "payload": {"price_e6", "return_data", "compute_units", "read", "recording_sha256", "receipts_sha256"},
        "links": [GATE + n for n in ("two_sources.crust", "mainnet.json", "proof.json", "lean.json", "receipt.json", "agave-receipt.json")],
        "claims": ["exact_gate_bytes_run_on_the_recorded_accounts", "separately_written_model_agrees", "z3_proof_is_about_these_gate_bytes", "lean_theorems_are_about_this_source",
                   "both_reports_at_most_30_seconds_old", "both_reports_newer_than_the_last_accepted_ones"],
        "limits": ["gate_is_not_deployed_and_feeds_no_market", "recorded_from_one_rpc_server_without_proof_of_inclusion", "providers_and_their_signers_not_authenticated",
                   "chainlink_states_no_confidence", "account_contents_are_not_proof_of_the_market_price", "syscalls_compiler_and_serialization_not_proved"],
    },
    "market_transition": {
        "fixed": {
            "cluster": "localnet", "commitment": "local-litesvm", "abi_version": "percolator-m27-v3", "market_id": "de4TSA7aZjiqvS6hDPXQXHCLNDczDNTZpgtr4HHe6nJ", "require_confidence": True,
            "program_id": "5oEzAP4izB65uRm2yDAEf9oALGwHpWkDfyKb8zBY3euC", "program_elf_sha256": "0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63",
            "policy_id": "crust/percolator-m12-settings/funding-cap-1000", "policy_sha256": "1a398710973fb9d96f9971391ad6132976acba6b669d1da3d7d4b00bb1323551",
        },
        "sources": [MADE_UP], "source_fields": set(),
        "payload": {"step", "action", "accounts_sha256_before", "accounts_sha256_after", "compute_units", "receipt_sha256"},
        "links": [MARKET + n for n in ("market_replay.py", "market_model.py", "receipt.json")],
        "claims": ["exact_program_bytes_run"],
        "limits": ["local_test_only", "made_up_price", "test_tokens", "whole_program_not_proved", "signatures_not_checked"],
    },
}


def same(a, b):
    """Equal in value and in kind: 1 is not True, and 1.0 is not 1."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(map(same, a, b))
    return a == b


def whole(value, least=0):
    return type(value) is int and least <= value < 2**64


def hashed(value):
    """A digest, and none that somebody typed: `aaaa…` is no hash of anything."""
    return isinstance(value, str) and bool(HEX.fullmatch(value)) and len(set(value)) > 4


def digest(record):
    body = {k: v for k, v in record.items() if k != "digest_sha256"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def file_sha256(root, link):
    return hashlib.sha256((root / link).read_bytes()).hexdigest()


def problems(record, root=REPO):
    """What is wrong with one passport. An empty list: nothing that can be seen without running it again."""
    if not isinstance(record, dict):
        return ["not an object"]
    if record.keys() != FIELDS:
        return [f"{word} field: {name}" for word, names in (("missing", FIELDS - record.keys()), ("unknown", record.keys() - FIELDS)) for name in sorted(map(str, names))]
    found = []
    wrong = found.append
    if record["schema"] != SCHEMA:
        return ["another schema"]
    context = CONTEXTS.get(record["kind"]) if isinstance(record["kind"], str) else None
    if context is None:
        return ["another kind"]
    if record["is_blanket_certification"] is not False:
        wrong("it certifies everything")
    for name, value in context["fixed"].items():
        if not same(record[name], value):
            wrong(f"{name} is not the one of this kind")
    if not whole(record["slot"], 1):
        wrong("slot")
    try:
        at = int(datetime.strptime(record["timestamp_utc"], TIME).replace(tzinfo=timezone.utc).timestamp())
        if datetime.fromtimestamp(at, timezone.utc).strftime(TIME) != record["timestamp_utc"]:
            raise ValueError
    except (TypeError, ValueError):
        at = None
        wrong("timestamp_utc")

    sources, payload = record["source_identities"], record["payload"]
    if not isinstance(sources, list) or len(sources) != len(context["sources"]) or not all(isinstance(s, dict) and s.keys() == k.keys() | context["source_fields"] for s, k in zip(sources, context["sources"])):
        wrong("source_identities: another number of sources or other fields")
        sources = None
    elif not all(same({k: s[k] for k in known}, known) for s, known in zip(sources, context["sources"])):
        wrong("a source that is not the one of this kind, or that says something else about its confidence")
    if not isinstance(payload, dict) or payload.keys() != context["payload"]:
        wrong("payload: missing or unknown fields")
        payload = None
    links = context["links"]
    if record["evidence_links"] != links:
        wrong("evidence_links are not those of this kind")

    modelled = True
    if record["kind"] == "oracle_observation":
        if sources and payload:
            found += price_problems(sources, payload, at, root)
    else:
        modelled = "separately_written_model_agrees" in record["checked_claims"] if isinstance(record["checked_claims"], list) else False
        if payload:
            found += step_problems(payload, root)
    claims = context["claims"] + ["separately_written_model_agrees"] * (modelled and record["kind"] == "market_transition")
    limits = context["limits"] + ["not_covered_by_the_model"] * (not modelled)
    if not same(record["checked_claims"], claims):
        wrong("a claim is missing or is not one that was checked")
    if not same(record["evidence_limits"], limits):
        wrong("a limit is missing or unknown")
    # A price from a gate that is deployed nowhere is only for reference, and so is a step that the model does not cover.
    if record["status"] != ("verified_scoped" if modelled and record["kind"] == "market_transition" else "reference_only"):
        wrong("status says more or less than the claims")
    if record["digest_sha256"] != digest(record):
        wrong("digest")
    return found


def price_problems(sources, payload, at, root):
    for source in sources:
        if not (whole(source["published_at"], 1) and whole(source["age_seconds"]) and hashed(source["account_sha256"])):
            yield "a source without a time or an account"
        elif at is not None and source["published_at"] + source["age_seconds"] != at:
            yield "the age is not the time since the report"
        elif source["age_seconds"] > MOST_AGE:
            yield "a report is too old"
    if not (whole(payload["compute_units"], 1) and whole(payload["read"])):
        yield "compute_units or read"
    data = payload["return_data"]
    if not (isinstance(data, str) and re.fullmatch(r"[0-9a-f]{64}", data)):
        yield "return_data"
    else:
        price, *times, status = struct.unpack("<4Q", bytes.fromhex(data))
        if not price or status != 1 or payload["price_e6"] != str(price) or times != [s["published_at"] for s in sources]:
            yield "return_data says another price or other times"
    files = {"proof": "proof.json", "lean": "lean.json", "litesvm": "receipt.json", "agave": "agave-receipt.json"}
    if payload["receipts_sha256"] != {name: file_sha256(root, GATE + file) for name, file in files.items()}:
        yield "a receipt is missing or is not the one in the evidence"
    if payload["recording_sha256"] != file_sha256(root, GATE + "mainnet.json"):
        yield "another recording"


def step_problems(payload, root):
    before, after = payload["accounts_sha256_before"], payload["accounts_sha256_after"]
    if not (whole(payload["step"]) and whole(payload["compute_units"], 1) and payload["action"] in ACTIONS):
        yield "step, action or compute_units"
    if not (hashed(after) and (before is None or hashed(before))):
        yield "accounts before or after"
    if payload["receipt_sha256"] != file_sha256(root, MARKET + "receipt.json"):
        yield "another receipt"


def all_problems(records, root=REPO):
    """The problems of a list, with the place of each: also passports that do not follow from one another."""
    if not isinstance(records, list) or not records:
        return ["not a list of passports"]
    found = [f"{n}: {what}" for n, record in enumerate(records) for what in problems(record, root)]
    if found:
        return found
    if len({r["digest_sha256"] for r in records}) != len(records):
        found.append("the same passport twice")
    last = [0, 0]
    for r in records:
        if r["kind"] == "oracle_observation":
            times = [s["published_at"] for s in r["source_identities"]]
            if not all(a < b for a, b in zip(last, times)):
                found.append("a report that is not newer than the one before")
            last = times
    steps = [r["payload"] | {"slot": r["slot"], "at": r["timestamp_utc"]} for r in records if r["kind"] == "market_transition"]
    if steps and steps[0]["accounts_sha256_before"] is not None:
        found.append("the first step of the market is missing")
    for a, b in zip(steps, steps[1:]):
        if b["step"] <= a["step"] or b["accounts_sha256_before"] != a["accounts_sha256_after"] or b["slot"] < a["slot"] or b["at"] < a["at"]:
            found.append(f"step {b['step']} does not follow from step {a['step']}")
    return found


def once(pairs):
    """An object that names a field twice is refused: two readers could each see another one."""
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError("a field twice")
    return dict(pairs)


def read(text):
    return json.loads(text, object_pairs_hook=once, parse_constant=lambda word: (_ for _ in ()).throw(ValueError(word)))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    try:
        said = all_problems(read(Path(sys.argv[1]).read_text("utf-8")))
    except (ValueError, RecursionError) as error:
        said = [f"not readable: {error}"]
    print("\n".join(said) or "nothing wrong that can be seen without running it again")
    raise SystemExit(bool(said))
