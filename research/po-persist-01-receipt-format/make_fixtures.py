"""Build the synthetic fixture set and its receipts, byte for byte.

Every digest in every receipt is computed here from the bytes that were just
written, so no digest is ever typed by hand. Each fixture directory is
self-contained: its bytes sit next to its receipt, and every path in the receipt
is relative to that directory. The script is deterministic.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import shutil

import receipt_core as core

HERE = pathlib.Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"

GENESIS_SIZE = 2048
ELF_OFFSET = 512
ELF_SIZE = 256
STATE_SIZE = 96
ACCOUNT = "market-account"
PROGRAM_ID = core.b58encode(hashlib.sha256(b"crust-persist-fixture-program").digest())
ACCOUNT_ADDRESS = core.b58encode(hashlib.sha256(b"crust-persist-fixture-market").digest())

NOT_RUN = {
    "live_rpc_finality": "the fixture was produced without a validator RPC; finality is not observed here",
    "independent_second_host_execution": "no second host executed the fixture; the receipt records one run",
    "account_layout_decode": "account bytes are compared as opaque blobs, not decoded against the program ABI",
    "public_network_deployment": "no devnet or mainnet deployment is described or implied",
    "production_qualification": "a local fixture is not production qualification",
    "fresh_authenticated_price_delivery": "fixture price fields are rebased; no authenticated source delivered them",
}


def det_bytes(seed: str, size: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < size:
        out += hashlib.sha256(("%s:%d" % (seed, counter)).encode("ascii")).digest()
        counter += 1
    return bytes(out[:size])


def shared_bytes() -> dict:
    wrapper = det_bytes("wrapper-elf", ELF_SIZE)
    filler = det_bytes("genesis-filler", GENESIS_SIZE)
    genesis = filler[:ELF_OFFSET] + wrapper + filler[ELF_OFFSET + ELF_SIZE :]
    before = det_bytes("state-before", STATE_SIZE)
    post = det_bytes("state-post", STATE_SIZE)
    return {
        "genesis.bin": genesis,
        "wrapper.so": wrapper,
        "before.bin": before,
        "post.bin": post,
        "restart.bin": post,
    }


def not_run_block() -> dict:
    return {key: {"status": "not_run", "reason": reason} for key, reason in NOT_RUN.items()}


def artifact_entry(path: str, data: bytes) -> dict:
    return {"path": path, "sha256": core.sha256_hex(data), "size_bytes": len(data)}


def state_entry(path: str, data: bytes) -> dict:
    entry = artifact_entry(path, data)
    entry["account"] = ACCOUNT
    return entry


def base_receipt(name: str, evidence_class: str, description: str, blobs: dict) -> dict:
    artifacts = [artifact_entry(path, blobs[path]) for path in sorted(blobs)]
    return {
        "schema": core.SCHEMA,
        "receipt_id": name,
        "evidence_class": evidence_class,
        "fixture": {
            "id": name,
            "cluster": "localnet",
            "description": description,
            "synthetic": True,
        },
        "genesis": {
            "path": "genesis.bin",
            "sha256": core.sha256_hex(blobs["genesis.bin"]),
            "size_bytes": len(blobs["genesis.bin"]),
            "hash_base58": core.b58encode(hashlib.sha256(blobs["genesis.bin"]).digest()),
        },
        "wrapper": {
            "program_id": PROGRAM_ID,
            "account_address": ACCOUNT_ADDRESS,
            "elf_path": "wrapper.so",
            "elf_sha256": core.sha256_hex(blobs["wrapper.so"]),
            "elf_size_bytes": len(blobs["wrapper.so"]),
            "embedded": {"path": "genesis.bin", "offset": ELF_OFFSET, "length": ELF_SIZE},
        },
        "transition": {
            "commitment": "finalized",
            "slot": 3,
            "signature": core.b58encode(hashlib.sha256(b"crust-persist-fixture-signature").digest()),
            "pre": state_entry("before.bin", blobs["before.bin"]),
            "post": state_entry("post.bin", blobs["post.bin"]),
        },
        "restart": {
            "status": "observed",
            "method": "clean_process_restart",
            "account": ACCOUNT,
            "path": "restart.bin",
            "sha256": core.sha256_hex(blobs["restart.bin"]),
            "size_bytes": len(blobs["restart.bin"]),
            "process_boundary": {"prior_exit_code": 0, "fresh_process": True},
        },
        "claims": {
            "persisted_across_process_restart": True,
            "public_network_used": False,
            "real_funds_used": False,
            "fresh_authenticated_source": False,
        },
        "not_run": not_run_block(),
        "artifacts": artifacts,
    }


def simulation_receipt(name: str, description: str, blobs: dict) -> dict:
    receipt = base_receipt(name, core.CLASS_SIMULATION, description, blobs)
    receipt["transition"]["commitment"] = "simulated"
    receipt["restart"] = {
        "status": "not_run",
        "method": "none",
        "account": None,
        "path": None,
        "sha256": None,
        "size_bytes": None,
        "process_boundary": {"prior_exit_code": None, "fresh_process": False},
    }
    receipt["claims"]["persisted_across_process_restart"] = False
    receipt["artifacts"] = [a for a in receipt["artifacts"] if a["path"] != "restart.bin"]
    return receipt


def plan() -> list:
    """(name, receipt, expected verdict, expected failing check ids, byte overrides)."""
    blobs = shared_bytes()
    entries = []

    def add(name, receipt, verdict, failed, overrides=None):
        entries.append((name, receipt, verdict, failed, overrides or {}))

    add(
        "synthetic-clean-restart",
        base_receipt(
            "synthetic-clean-restart",
            core.CLASS_PERSISTENCE,
            "fixture-only transition plus a clean process restart that returns the finalized post-state bytes",
            blobs,
        ),
        "accept",
        [],
    )

    add(
        "synthetic-simulation-transition",
        simulation_receipt(
            "synthetic-simulation-transition",
            "fixture-only simulated transition with no restart: the class that keeps a simulation out of the persistence column",
            blobs,
        ),
        "accept",
        [],
    )

    torn_blobs = dict(blobs)
    torn_bytes = det_bytes("state-torn-restart", STATE_SIZE)
    torn_blobs["restart.bin"] = torn_bytes
    add(
        "synthetic-torn-restart",
        base_receipt(
            "synthetic-torn-restart",
            core.CLASS_PERSISTENCE,
            "negative control: the restarted ledger returns different bytes from the finalized post-state",
            torn_blobs,
        ),
        "reject",
        ["restart.byte_equality"],
        {"restart.bin": torn_bytes},
    )

    mismatch = base_receipt(
        "synthetic-wrapper-mismatch",
        core.CLASS_PERSISTENCE,
        "negative control: the genesis segment at the claimed offset is not the wrapper the receipt names",
        blobs,
    )
    mismatch["wrapper"]["embedded"]["offset"] = ELF_OFFSET + 8
    add("synthetic-wrapper-mismatch", mismatch, "reject", ["wrapper.embedded_segment"])

    duplicate_blobs = dict(blobs)
    duplicated = bytearray(blobs["genesis.bin"])
    duplicated[1024 : 1024 + ELF_SIZE] = blobs["wrapper.so"]
    duplicate_blobs["genesis.bin"] = bytes(duplicated)
    add(
        "synthetic-duplicate-segment",
        base_receipt(
            "synthetic-duplicate-segment",
            core.CLASS_PERSISTENCE,
            "negative control: the wrapper segment occurs twice, so the wrapper identity is not pinned by the genesis",
            duplicate_blobs,
        ),
        "reject",
        ["wrapper.embedded_unique"],
        {"genesis.bin": bytes(duplicated)},
    )

    omitted = base_receipt(
        "synthetic-omitted-restart",
        core.CLASS_PERSISTENCE,
        "negative control: a persistence receipt that carries no restarted state",
        blobs,
    )
    omitted["restart"] = {
        "status": "not_run",
        "method": "none",
        "account": None,
        "path": None,
        "sha256": None,
        "size_bytes": None,
        "process_boundary": {"prior_exit_code": None, "fresh_process": False},
    }
    omitted["artifacts"] = [a for a in omitted["artifacts"] if a["path"] != "restart.bin"]
    add(
        "synthetic-omitted-restart",
        omitted,
        "reject",
        ["restart.byte_equality", "restart.class_requirement"],
    )

    relabelled = simulation_receipt(
        "synthetic-simulation-claiming-persistence",
        "negative control: a simulation receipt relabelled as persistence, the M14-as-persistence case",
        blobs,
    )
    relabelled["evidence_class"] = core.CLASS_PERSISTENCE
    relabelled["transition"]["commitment"] = "finalized"
    relabelled["claims"]["persisted_across_process_restart"] = True
    add(
        "synthetic-simulation-claiming-persistence",
        relabelled,
        "reject",
        ["restart.byte_equality", "restart.class_requirement"],
    )

    unknown = base_receipt(
        "synthetic-unknown-field",
        core.CLASS_PERSISTENCE,
        "negative control: an extra field the schema does not define",
        blobs,
    )
    unknown["transition"]["observed_by"] = "operator"
    add("synthetic-unknown-field", unknown, "reject", ["receipt.unknown_fields"])

    escape = base_receipt(
        "synthetic-path-escape",
        core.CLASS_PERSISTENCE,
        "negative control: an artifact path that climbs out of the fixture root",
        blobs,
    )
    escape["artifacts"].append({"path": "../outside.bin", "sha256": "0" * 64, "size_bytes": 1})
    add(
        "synthetic-path-escape",
        escape,
        "reject",
        ["artifacts.digests_match", "paths.relative_only", "paths.within_fixture_root"],
    )

    tampered = base_receipt(
        "synthetic-tampered-post-digest",
        core.CLASS_PERSISTENCE,
        "negative control: the recorded post-state digest does not match the post-state bytes",
        blobs,
    )
    tampered["transition"]["post"]["sha256"] = "f" * 64
    add(
        "synthetic-tampered-post-digest",
        tampered,
        "reject",
        ["restart.byte_equality", "transition.post_digest"],
    )

    genesis_tamper = base_receipt(
        "synthetic-genesis-digest-tamper",
        core.CLASS_PERSISTENCE,
        "negative control: the recorded genesis digest does not match the genesis bytes",
        blobs,
    )
    genesis_tamper["genesis"]["sha256"] = "a" * 64
    add("synthetic-genesis-digest-tamper", genesis_tamper, "reject", ["genesis.file_digest"])

    unchanged_blobs = dict(blobs)
    unchanged_blobs["post.bin"] = blobs["before.bin"]
    unchanged_blobs["restart.bin"] = blobs["before.bin"]
    add(
        "synthetic-state-unchanged",
        base_receipt(
            "synthetic-state-unchanged",
            core.CLASS_PERSISTENCE,
            "negative control: the post-state equals the pre-state, so no transition is recorded",
            unchanged_blobs,
        ),
        "reject",
        ["transition.state_changed"],
        {"post.bin": blobs["before.bin"], "restart.bin": blobs["before.bin"]},
    )

    unlisted = base_receipt(
        "synthetic-missing-artifact",
        core.CLASS_PERSISTENCE,
        "negative control: the artifact manifest omits a state the receipt depends on",
        blobs,
    )
    unlisted["artifacts"] = [a for a in unlisted["artifacts"] if a["path"] != "post.bin"]
    add("synthetic-missing-artifact", unlisted, "reject", ["artifacts.manifest_complete"])

    overclaim = base_receipt(
        "synthetic-not-run-overclaim",
        core.CLASS_PERSISTENCE,
        "negative control: a not-run field upgraded to a verified claim with no evidence behind it",
        blobs,
    )
    overclaim["not_run"]["live_rpc_finality"] = {
        "status": "verified",
        "reason": "claimed without any recorded RPC",
    }
    add("synthetic-not-run-overclaim", overclaim, "reject", ["not_run.complete", "not_run.no_overclaim"])

    network = base_receipt(
        "synthetic-public-network-claim",
        core.CLASS_PERSISTENCE,
        "negative control: a receipt that records a public network",
        blobs,
    )
    network["claims"]["public_network_used"] = True
    add("synthetic-public-network-claim", network, "reject", ["claims.no_public_network"])

    authenticated = base_receipt(
        "synthetic-authentication-overclaim",
        core.CLASS_PERSISTENCE,
        "negative control: a receipt that claims fresh authenticated source delivery",
        blobs,
    )
    authenticated["claims"]["fresh_authenticated_source"] = True
    add("synthetic-authentication-overclaim", authenticated, "reject", ["claims.no_authentication_claim"])

    schema_drift = base_receipt(
        "synthetic-schema-mismatch",
        core.CLASS_PERSISTENCE,
        "negative control: a receipt written against a different schema version",
        blobs,
    )
    schema_drift["schema"] = core.SCHEMA + "-v2"
    add("synthetic-schema-mismatch", schema_drift, "reject", ["receipt.schema_version"])

    mainnet = base_receipt(
        "synthetic-mainnet-fixture",
        core.CLASS_PERSISTENCE,
        "negative control: a receipt whose fixture claims a public cluster",
        blobs,
    )
    mainnet["fixture"]["cluster"] = "mainnet-beta"
    add("synthetic-mainnet-fixture", mainnet, "reject", ["fixture.cluster_localnet"])

    unfinalized = base_receipt(
        "synthetic-commitment-not-finalized",
        core.CLASS_PERSISTENCE,
        "negative control: a persistence receipt whose transition was never finalized",
        blobs,
    )
    unfinalized["transition"]["commitment"] = "processed"
    add("synthetic-commitment-not-finalized", unfinalized, "reject", ["transition.commitment_for_class"])

    no_boundary = base_receipt(
        "synthetic-missing-field",
        core.CLASS_PERSISTENCE,
        "negative control: a receipt that omits a required field instead of marking it not run",
        blobs,
    )
    del no_boundary["restart"]["process_boundary"]
    add("synthetic-missing-field", no_boundary, "reject", ["receipt.required_fields"])

    unclaimed = base_receipt(
        "synthetic-persistence-not-claimed",
        core.CLASS_PERSISTENCE,
        "negative control: a persistence receipt that does not actually claim persistence",
        blobs,
    )
    unclaimed["claims"]["persisted_across_process_restart"] = False
    add("synthetic-persistence-not-claimed", unclaimed, "reject", ["claims.persisted_matches_class"])

    non_synthetic = base_receipt(
        "synthetic-fixture-not-declared",
        core.CLASS_PERSISTENCE,
        "negative control: a fixture that does not declare itself synthetic",
        blobs,
    )
    non_synthetic["fixture"]["synthetic"] = False
    add("synthetic-fixture-not-declared", non_synthetic, "reject", ["fixture.synthetic_disclosed"])

    base58_tamper = base_receipt(
        "synthetic-genesis-hash-tamper",
        core.CLASS_PERSISTENCE,
        "negative control: the recorded base58 genesis hash does not recompute from the genesis bytes",
        blobs,
    )
    base58_tamper["genesis"]["hash_base58"] = core.b58encode(hashlib.sha256(b"another genesis").digest())
    add("synthetic-genesis-hash-tamper", base58_tamper, "reject", ["genesis.base58_hash"])

    pre_tamper = base_receipt(
        "synthetic-pre-digest-tamper",
        core.CLASS_PERSISTENCE,
        "negative control: the recorded pre-state digest does not match the pre-state bytes",
        blobs,
    )
    pre_tamper["transition"]["pre"]["sha256"] = "b" * 64
    add("synthetic-pre-digest-tamper", pre_tamper, "reject", ["transition.pre_digest"])

    elf_tamper = base_receipt(
        "synthetic-wrapper-digest-tamper",
        core.CLASS_PERSISTENCE,
        "negative control: the wrapper digest does not match the wrapper bytes or the embedded segment",
        blobs,
    )
    elf_tamper["wrapper"]["elf_sha256"] = "c" * 64
    add(
        "synthetic-wrapper-digest-tamper",
        elf_tamper,
        "reject",
        ["wrapper.elf_digest", "wrapper.embedded_segment"],
    )

    wrong_type = base_receipt(
        "synthetic-field-type",
        core.CLASS_PERSISTENCE,
        "negative control: a field carrying the wrong type for the schema",
        blobs,
    )
    wrong_type["transition"]["slot"] = "3"
    add("synthetic-field-type", wrong_type, "reject", ["receipt.field_types"])

    return entries


def build() -> list:
    if FIXTURES.exists():
        shutil.rmtree(FIXTURES)
    FIXTURES.mkdir(parents=True)
    blobs = shared_bytes()

    expected = []
    for name, receipt, verdict, failed, overrides in plan():
        directory = FIXTURES / name
        directory.mkdir()
        files = dict(blobs)
        files.update(overrides)
        for filename, data in files.items():
            (directory / filename).write_bytes(data)
        body = core.canonical_json(receipt).encode("ascii")
        (directory / "receipt.json").write_bytes(body)
        expected.append(
            {
                "name": name,
                "receipt_id": receipt["receipt_id"],
                "evidence_class": receipt["evidence_class"],
                "receipt_sha256": core.sha256_hex(body),
                "expected_verdict": verdict,
                "expected_failed_checks": sorted(failed),
            }
        )

    write_json(
        FIXTURES / "expected.json",
        {"schema": core.SCHEMA, "checks_per_receipt": len(core.CHECK_IDS), "fixtures": expected},
    )
    return expected


def write_json(path: pathlib.Path, obj) -> bytes:
    body = core.canonical_json(obj).encode("ascii")
    path.write_bytes(body)
    return body


if __name__ == "__main__":
    entries = build()
    print(json.dumps({"fixtures": len(entries)}, indent=2))
