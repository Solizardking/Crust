"""Builds receipt.json from the evidence folder and the stored M24 and M25 files, or checks that it still fits.

    python report.py            # check, needs only Python
    python report.py --write    # after new evidence

It reads files only. Every difference from M24 is listed, none is an error by itself. A result that contradicts M24's model is an error.
"""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORACLE = HERE.parent / "percolator-oracle"
# These files are the same on main as in the two pinned commits.
M24_SHA256 = {"agave-receipt.json": "c788eb40f525e288effd2780cfea094e7e0902ed81000d4bccd56534dabae1fc",
              "receipt.json": "e875dcf3cbff178ead64a0fcf024953672a63ca0405b880f10e74460ed245448"}
M25_SHA256 = "4d7b639630a16258bbf9647fe7c1228e96f8ad45cfc8f7aca839104da9b0c3f4"
ELF = {"bytes": 1_456_680, "sha256": "f6316ec6b4d5c1d57c7ac109aaf49be33fd56539bf02d6ed5be21be528345a8c"}
ELFS = ("elf-arm64-a", "elf-arm64-b", "elf-x86-64")
OWN = "run-arm64-elf"                                                                  # the extra run with the ELF built on ARM64
RUNS = ("run-1", "run-2", OWN)
CATCH_UP = "catch up"                                                                  # how many of these a run needs depends on its clock


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, expected=None):
    raw = path.read_bytes()
    if expected and sha(raw) != expected:
        raise ValueError(f"{path.name} is not the pinned one")
    return json.loads(raw)


def rows(receipt, start):
    """Each transaction with the digests of both accounts before it. A refused one must leave them as they were."""
    before, out = start, []
    for tx in receipt["transactions"]:
        after = {"market": tx["market_sha256"], "portfolio": tx["portfolio_sha256"]}
        if tx["error"] is not None and (after != before or tx["changed"]):
            raise ValueError(f"{tx['name']}: refused, but an account changed")
        out.append({"name": tx["name"], "cranks": tx["cranks"], "slot": tx["slot"], "error": tx["error"], "fee": tx["fee"], "units": tx["units"], "before": before, "after": after})
        before = after
    return out


def beside(new, old):
    """The named transactions of a run next to those of M24. Catch-up transactions are counted, because their number depends on the clock."""
    ours, theirs = ([tx for tx in side if tx["name"] != CATCH_UP] for side in (new, old))
    if [tx["name"] for tx in ours] != [tx["name"] for tx in theirs]:
        raise ValueError("other transactions than M24")
    different = [{"name": a["name"], "field": field, "m24": b[field], "arm64": a[field]} for a, b in zip(ours, theirs) for field in ("cranks", "error", "fee", "units") if a[field] != b[field]]
    return {"compared": len(ours), "different": different, "catch_up_transactions": {"m24": len(old) - len(theirs), "arm64": len(new) - len(ours)}}


def tests(log, own):
    """How many tests each call ran. All must have passed. M24's tests accept no receipt of an ELF that M24 does not know."""
    calls = ("m24_stored_receipts", "m25_stored_receipt_and_negative_controls", *(() if own else ("m24_with_the_new_receipts",)))
    ran = [int(line.split()[1]) for line in log.splitlines() if line.startswith("Ran ")]
    if {len(ran), log.count("\nOK\n"), log.count("\nexit code 0\n")} != {len(calls)} or "skipped" in log:
        raise ValueError("a test did not pass")
    return dict(zip(calls, ran))


def build(evidence=HERE / "evidence"):
    m24, compared = (read(ORACLE / "m24" / name, expected) for name, expected in M24_SHA256.items())
    recorded = read(ORACLE / "m14/market.json")
    start = {name: recorded["genesis_data_sha256"][recorded[key]] for name, key in (("market", "market_group_address"), ("portfolio", "portfolio_address"))}
    elfs, agave = {name: read(evidence / f"{name}.json") for name in ELFS}, read(evidence / "agave.json")
    builds = {name: {"machine": one["machine"]["machine"], "elf_bytes": one["elf_bytes"], "elf_sha256": one["elf_sha256"], "same_as_m24": (one["elf_bytes"], one["elf_sha256"]) == tuple(ELF.values()),
                     "cargo_lock_unchanged": one["cargo_lock_unchanged"]} for name, one in elfs.items()}
    out = {"schema": "crust/po-m24-replay-01/v1", "scope": "isolated ARM64 replay with loopback only, made-up prices, test keys that existed only during a run, nothing public",
           "pins": {"m24": None, "m25": None, "wrapper": elfs[ELFS[0]]["wrapper"], "agave": agave["agave"]}, "expected_elf": ELF, "elf_builds": builds,
           "validator": {key: agave[key] for key in ("validator", "validator_bytes", "validator_sha256")} | {"machine": agave["machine"]["machine"],
                         "m24_validator_sha256": m24["validator_sha256"], "same_file_as_m24": agave["validator_sha256"] == m24["validator_sha256"]}, "runs": {}}
    if any(one["wrapper"] != out["pins"]["wrapper"] for one in elfs.values()):
        raise ValueError("the builds used different sources")
    out["elf_difference"], original = read(evidence / "elf-difference.json"), rows(m24, start)
    if (out["elf_difference"]["elf_sha256"], out["elf_difference"]["other_sha256"]) != (elfs["elf-x86-64"]["elf_sha256"], elfs["elf-arm64-a"]["elf_sha256"]):
        raise ValueError("the comparison of the builds used other files")
    for name in RUNS:
        folder = evidence / name
        receipt, new, again, place = (read(folder / file) for file in ("agave-receipt.json", "compare.json", "compare-original.json", "environment.json"))
        pins = {key: {field: value for field, value in pin.items() if field != "changed_files"} for key, pin in place["sources"].items()}
        if out["pins"]["m24"] is None:
            out["pins"].update(pins)
        wanted = elfs["elf-arm64-a"]["elf_sha256"] if name == OWN else ELF["sha256"]
        if (receipt["validator_sha256"], receipt["elf_sha256"], place["elf_sha256"]) != (agave["validator_sha256"], wanted, wanted) or pins != {key: out["pins"][key] for key in pins} or any(
                pin["changed_files"] for pin in place["sources"].values()) or place["machine"]["machine"] != "aarch64" or place["network"]["interfaces"] != ["lo"]:
            raise ValueError(f"{name}: wrong machine, network or sources")
        mine = rows(receipt, start)
        if new["agave_transactions_repeated"] != len(mine) or again["agave_transactions_repeated"] != len(original) or {new["elf_sha256"], again["elf_sha256"]} != {wanted}:
            raise ValueError(f"{name}: not every transaction was repeated in LiteSVM")
        out["runs"][name] = {
            "machine": place["machine"], "elf_sha256": place["elf_sha256"], "genesis_hash": receipt["genesis_hash"], "genesis_sha256": place["genesis_sha256"],
            "transactions": len(mine), "accepted": sum(tx["error"] is None for tx in mine), "refused": sum(tx["error"] is not None for tx in mine),
            "fees_lamports": sum(tx["fee"] for tx in mine), "accounts_same_after_restart": receipt["accounts_same_after_restart"], "crank_after_restart": mine[-1]["name"] == "a crank after the restart" and mine[-1]["error"] is None,
            "beside_m24": beside(mine, original), "same_in_litesvm": new["agave_transactions_repeated"], "m24_transactions_same_in_litesvm": again["agave_transactions_repeated"],
            "random_cranks": new["random"]["cranks"], "random_result_same_as_m24": new["random"] == again["random"] == compared["random"], "m24_receipt_reproduced_except_elf_hash": {**again, "elf_sha256": 0} == {**compared, "elf_sha256": 0},
            "tests": tests((folder / "tests.log").read_text(), name == OWN), "table": mine}
    held = [read(evidence / name / "m25-controls.json") for name in RUNS]
    read(ORACLE / "m25/devnet-receipt.json", M25_SHA256)
    if any(one != held[0] for one in held) or held[0]["stored_receipt_sha256"] != M25_SHA256 or any(row["status"] != "NO-GO" for row in held[0]["controls"]):
        raise ValueError("the M25 controls do not fit")
    out["m25"] = {"network": "none, stored snapshot only", "status": "NO-GO", "controls": held[0]["controls"]}
    return out


def sums():
    """SHA-256 of every file here but the list itself, in the format of sha256sum."""
    paths = sorted(path for path in HERE.rglob("*") if path.is_file() and "__pycache__" not in path.parts and path.name != "SHA256SUMS")
    return "".join(f"{sha(path.read_bytes())}  {path.relative_to(HERE).as_posix()}\n" for path in paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    receipt = json.dumps(build(), indent=1) + "\n"
    if parser.parse_args().write:
        (HERE / "receipt.json").write_text(receipt)
        (HERE / "SHA256SUMS").write_text(sums())
    if (HERE / "receipt.json").read_text() != receipt or (HERE / "SHA256SUMS").read_text() != sums():
        raise SystemExit("receipt.json or SHA256SUMS does not fit the evidence")
    print("receipt.json and SHA256SUMS fit the evidence")


if __name__ == "__main__":
    main()
