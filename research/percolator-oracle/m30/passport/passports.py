"""Proof passports for prices and market steps, in the format of M33 (crust/percolator-proof-passport/v1).

    python passports.py build PATH/TO/percolator_prog.so > passports.json
    python passports.py check PATH/TO/percolator_prog.so passports.json

``check`` believes nothing that a passport says. It compiles the gate again, runs the recorded price accounts and the local market again, and
accepts a passport only if exactly the same one comes out. A digest that fits its own text is not enough.
"""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
M30, REPO = HERE.parent, HERE.parents[3]
sys.path[:0] = [str(M30 / "gate"), str(REPO)]
import gate_replay as gate                                                                          # noqa: E402

spec = importlib.util.spec_from_file_location("m30_market_replay", M30 / "market/market_replay.py")
market = importlib.util.module_from_spec(spec)
spec.loader.exec_module(market)
SCHEMA = "crust/percolator-proof-passport/v1"
sha = lambda data: hashlib.sha256(data).hexdigest()
when = lambda seconds: datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def digest(record):
    """M33's digest: everything but the digest itself, keys sorted, no spaces."""
    return sha(json.dumps({k: v for k, v in record.items() if k != "digest_sha256"}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())


def seal(**fields):
    record = {"schema": SCHEMA, "is_blanket_certification": False, **fields}
    return {**record, "digest_sha256": digest(record)}


def receipt(path, **wanted):
    """The digest of a receipt that is about the files we have here."""
    raw = (M30 / path).read_bytes()
    found = json.loads(raw)
    for key, value in wanted.items():
        if found.get(key) != value:
            raise ValueError(f"{path}: {key} is not {value}")
    return sha(raw)


def prices():
    """One passport for each price that the gate accepts from the recorded mainnet accounts."""
    elf, source = gate.compile_gate(), sha((M30 / "gate/two_sources.crust").read_bytes())
    proof = json.loads((M30 / "gate/proof.json").read_text())
    if proof["proof"]["status"] != "proved" or proof["elf_sha256"] != sha(elf):
        raise ValueError("the proof is not about these bytes")
    lean = json.loads((M30 / "gate/lean.json").read_text())
    if lean["source_sha256"] != source or lean["verdict"] != "proved" or any(row["outcome"] != "kernel_checked" for row in lean["kernel_evidence"]):
        raise ValueError("the Lean receipt is not about this source")
    receipts = {"proof": receipt("gate/proof.json", elf_sha256=sha(elf)), "lean": receipt("gate/lean.json", source_sha256=source), "litesvm": receipt("gate/receipt.json", elf_sha256=sha(elf), differences=0),
                "agave": receipt("gate/agave-receipt.json", elf_sha256=sha(elf), differences=0)}
    raw = (M30 / "gate/mainnet.json").read_bytes()
    vm, data, last = gate.machine(elf), [None, None], (0, 0)
    for read, (slot, now, *changed) in enumerate(json.loads(raw)["rows"]):
        data = [bytes.fromhex(new) if new else old for new, old in zip(changed, data)]
        call = gate.Call(*data, now, last_pyth=last[0], last_chainlink=last[1])
        (code, answer), units = gate.run(vm, call)
        if (code, answer) != gate.expected(call):
            raise ValueError("the gate and its model differ")
        if code:
            continue
        price, *last = struct.unpack_from("<3Q", answer)
        yield seal(
            kind="oracle_observation", status="reference_only", cluster="mainnet-readonly", commitment="confirmed", slot=slot, timestamp_utc=when(now),
            program_id=str(gate.PROGRAM), program_elf_sha256=sha(elf), abi_version="crust-m30-two-sources-v1", market_id="none",
            policy_id="crust/percolator-m30/two_sources.crust", policy_sha256=source, require_confidence=False,
            source_identities=[{"provider": name, "feed": key, "store": owner, "confidence_available": name == "pyth", "published_at": at, "age_seconds": now - at, "account_sha256": sha(held)}
                               for name, key, owner, at, held in zip(("pyth", "chainlink"), call.keys, call.owners, last, data)],
            payload={"price_e6": str(price), "return_data": answer.hex(), "compute_units": units, "read": read, "recording_sha256": sha(raw), "receipts_sha256": receipts},
            checked_claims=["exact_gate_bytes_run_on_the_recorded_accounts", "separately_written_model_agrees", "z3_proof_is_about_these_gate_bytes", "lean_theorems_are_about_this_source",
                            "both_reports_at_most_30_seconds_old", "both_reports_newer_than_the_last_accepted_ones"],
            evidence_limits=["gate_is_not_deployed_and_feeds_no_market", "recorded_from_one_rpc_server_without_proof_of_inclusion", "providers_and_their_signers_not_authenticated",
                             "chainlink_states_no_confidence", "account_contents_are_not_proof_of_the_market_price", "syscalls_compiler_and_serialization_not_proved"],
            evidence_links=["research/percolator-oracle/m30/gate/" + name for name in ("two_sources.crust", "mainnet.json", "proof.json", "lean.json", "receipt.json", "agave-receipt.json")])


def steps(elf):
    """One passport for each successful step of the local market, from its opening to the last withdrawal. Each names the state before it."""
    pair, _ = market.story(elf)
    modelled = {id(row) for *_, done, _, _, row in pair.calls}
    settings, before = market.with_cap(market.CAP), None
    evidence = receipt("market/receipt.json", elf_sha256=sha(elf), differences=0)
    for number, row in enumerate(pair.link.rows):
        if row["error"] is not None:
            if row["accounts_sha256"] != before:
                raise ValueError("a refused call changed an account")
            continue
        same = id(row) in modelled
        yield seal(
            kind="market_transition", status="verified_scoped" if same else "reference_only", cluster="localnet", commitment="local-litesvm", slot=row["slot"],
            timestamp_utc=when(market.m27.START + row["seconds"]), program_id=str(market.m24.WRAPPER), program_elf_sha256=sha(elf), abi_version="percolator-m27-v3", market_id=str(pair.desk.market),
            policy_id="crust/percolator-m12-settings/funding-cap-1000", policy_sha256=sha(settings), require_confidence=True,
            source_identities=[{"provider": "price written by the test", "feed": str(market.FEED), "store": str(market.m24.RECEIVER), "confidence_available": True}],
            payload={"step": number, "action": row["name"], "accounts_sha256_before": before, "accounts_sha256_after": row["accounts_sha256"], "compute_units": row["units"], "receipt_sha256": evidence},
            checked_claims=["exact_program_bytes_run"] + ["separately_written_model_agrees"] * same,
            evidence_limits=["local_test_only", "made_up_price", "test_tokens", "whole_program_not_proved", "signatures_not_checked"] + ["not_covered_by_the_model"] * (not same),
            evidence_links=["research/percolator-oracle/m30/market/" + name for name in ("market_replay.py", "market_model.py", "receipt.json")])
        before = row["accounts_sha256"]


def build(program):
    return [*prices(), *steps(market.m27.known(program, "v3"))]


def check(published, derived):
    """The problems found, in order. An empty list: every passport came out again, and none is missing."""
    problems = []
    if not isinstance(published, list):
        return ["not a list of passports"]
    if len(published) != len(derived):
        problems.append(f"{len(published)} passports, but the evidence gives {len(derived)}")
    for n, (ours, theirs) in enumerate(zip(derived, published)):
        if not isinstance(theirs, dict):
            problems.append(f"{n}: not an object")
        elif json.dumps(ours, sort_keys=True) != json.dumps(theirs, sort_keys=True):
            problems.append(f"{n}: the evidence gives another " + ", ".join(sorted(k for k in {*ours, *theirs} if json.dumps(ours.get(k)) != json.dumps(theirs.get(k)))))
    return problems


def main(what, program, path=None):
    derived = build(program)
    if what == "build":
        print(json.dumps(derived, indent=1, sort_keys=True))
    elif what == "check":
        problems = check(json.loads(Path(path).read_text()), derived)
        print("\n".join(problems) or f"{len(derived)} passports derived again, all the same")
        raise SystemExit(bool(problems))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(*sys.argv[1:])
