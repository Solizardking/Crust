#!/usr/bin/env python3
"""Generate deterministic synthetic fixtures, OpenRPC method vectors, and FIXTURE-MANIFEST.json."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))
import importlib.util

# Load schema from research/crust-das (hyphenated dir)
sys.path.insert(0, str(ROOT.parent / "lib-02-solana-spl-types"))
from solana_spl_types import U64_MAX, pubkey_from_base58, pubkey_to_base58  # type: ignore  # noqa: E402
SPL_TOKEN_PROGRAM_ID = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
SPL_TOKEN_2022_PROGRAM_ID = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
SYSTEM_PROGRAM_ID = "11111111111111111111111111111111"
def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

FIXTURES_DIR = ROOT / "fixtures"
OPENRPC_PATH = Path("/workspace/crust-das/upstream/metaplex-das-api.json")


def det_pubkey(label: str) -> str:
    return pubkey_to_base58(hashlib.sha256(f"crust-das:pubkey:{label}".encode()).digest())


def pack_coption_pubkey(pk: str | None) -> bytes:
    if pk is None:
        return struct.pack("<I", 0) + b"\x00" * 32
    return struct.pack("<I", 1) + pubkey_from_base58(pk)


def pack_coption_u64(val: int | None) -> bytes:
    if val is None:
        return struct.pack("<IQ", 0, 0)
    return struct.pack("<IQ", 1, val)


def pack_mint(mint_auth: str | None, supply: int, decimals: int, freeze_auth: str | None) -> bytes:
    return (
        pack_coption_pubkey(mint_auth)
        + struct.pack("<QBB", supply, decimals, 1)
        + pack_coption_pubkey(freeze_auth)
    )


def pack_account(
    mint: str,
    owner: str,
    amount: int,
    delegate: str | None = None,
    state: int = 1,
    is_native: int | None = None,
    delegated_amount: int = 0,
    close_authority: str | None = None,
) -> bytes:
    return (
        pubkey_from_base58(mint)
        + pubkey_from_base58(owner)
        + struct.pack("<Q", amount)
        + pack_coption_pubkey(delegate)
        + struct.pack("<B", state)
        + pack_coption_u64(is_native)
        + struct.pack("<Q", delegated_amount)
        + pack_coption_pubkey(close_authority)
    )


def pack_tlv(ext_type: int, payload: bytes) -> bytes:
    return struct.pack("<HH", ext_type, len(payload)) + payload


def pack_borsh_str(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack("<I", len(b)) + b


def make_event(
    genesis_hash: str,
    slot: int,
    wv: int,
    pubkey: str,
    owner: str,
    data: bytes,
    *,
    lamports: int = 2_039_280,
    step: str = "",
    rooted: bool = True,
    is_tombstone: bool = False,
) -> dict:
    bh = det_pubkey(f"blockhash-{slot}")
    pbh = det_pubkey(f"blockhash-{max(0, slot - 1)}")
    return {
        "step": step,
        "genesis_hash": genesis_hash,
        "slot": slot,
        "blockhash": bh,
        "parent_blockhash": pbh,
        "session_id": "synthetic-session-1",
        "write_version": wv,
        "pubkey": pubkey,
        "owner": owner,
        "lamports": 0 if is_tombstone else lamports,
        "executable": False,
        "rent_epoch": 0,
        "data_b64": "" if is_tombstone else base64.b64encode(data).decode("ascii"),
        "data_sha256": sha256_hex(b"" if is_tombstone else data),
        "tx_signature": None,
        "rooted": rooted,
        "is_tombstone": is_tombstone,
    }


def build_synthetic_fixture() -> dict:
    genesis = det_pubkey("synthetic-genesis-v1")
    auth = det_pubkey("mint-authority")
    freeze_auth = det_pubkey("freeze-authority")
    owner_alice = det_pubkey("owner-alice")
    owner_bob = det_pubkey("owner-bob")
    owner_carol = det_pubkey("owner-carol")
    delegate_dan = det_pubkey("delegate-dan")

    mint_legacy = det_pubkey("mint-legacy-usdc-sim")
    acct_alice_1 = det_pubkey("acct-alice-legacy-1")
    acct_bob_1 = det_pubkey("acct-bob-legacy-1")
    acct_carol_1 = det_pubkey("acct-carol-legacy-1")

    mint_t22 = det_pubkey("mint-t22-extended")
    acct_alice_t22 = det_pubkey("acct-alice-t22")
    acct_bob_conf = det_pubkey("acct-bob-t22-confidential")

    events = []
    wv = 1
    # 1. Legacy mint created at slot 100
    events.append(make_event(genesis, 100, wv, mint_legacy, SPL_TOKEN_PROGRAM_ID, pack_mint(auth, 0, 6, freeze_auth), step="create_legacy_mint")); wv += 1
    # 2. Mint u64 boundary supply (U64_MAX) split across Alice and Bob
    events.append(make_event(genesis, 101, wv, mint_legacy, SPL_TOKEN_PROGRAM_ID, pack_mint(auth, U64_MAX, 6, freeze_auth), step="mint_u64_max_supply")); wv += 1
    events.append(make_event(genesis, 101, wv, acct_alice_1, SPL_TOKEN_PROGRAM_ID, pack_account(mint_legacy, owner_alice, U64_MAX - 1000), step="alice_initial_balance")); wv += 1
    events.append(make_event(genesis, 101, wv, acct_bob_1, SPL_TOKEN_PROGRAM_ID, pack_account(mint_legacy, owner_bob, 1000), step="bob_initial_balance")); wv += 1
    # 3. Transfer 500 from Bob to Carol, delegate 250 on Alice, freeze Bob
    events.append(make_event(genesis, 102, wv, acct_bob_1, SPL_TOKEN_PROGRAM_ID, pack_account(mint_legacy, owner_bob, 500, state=2), step="bob_transfer_and_freeze")); wv += 1
    events.append(make_event(genesis, 102, wv, acct_carol_1, SPL_TOKEN_PROGRAM_ID, pack_account(mint_legacy, owner_carol, 500), step="carol_receive_500")); wv += 1
    events.append(make_event(genesis, 102, wv, acct_alice_1, SPL_TOKEN_PROGRAM_ID, pack_account(mint_legacy, owner_alice, U64_MAX - 1000, delegate=delegate_dan, delegated_amount=250), step="alice_delegate_250")); wv += 1
    # 4. Carol returns 500 to Alice and closes Carol's account (tombstone)
    events.append(make_event(genesis, 103, wv, acct_alice_1, SPL_TOKEN_PROGRAM_ID, pack_account(mint_legacy, owner_alice, U64_MAX - 500, delegate=delegate_dan, delegated_amount=250), step="alice_receive_from_carol")); wv += 1
    events.append(make_event(genesis, 103, wv, acct_carol_1, SYSTEM_PROGRAM_ID, b"", step="carol_close_tombstone", is_tombstone=True)); wv += 1

    # 5. Token-2022 mint with MetadataPointer (18) + TokenMetadata (19) + TransferFeeConfig (1) + NonTransferable (9)
    t22_mint_base = pack_mint(auth, 1_000_000, 9, None) + b"\x00" * (165 - 82) + bytes([1])
    meta_ptr_payload = pubkey_from_base58(auth) + pubkey_from_base58(mint_t22)
    token_meta_payload = (
        pubkey_from_base58(auth)
        + pubkey_from_base58(mint_t22)
        + pack_borsh_str("Crust Synthetic T22")
        + pack_borsh_str("CST22")
        + pack_borsh_str("https://example.invalid/cst22.json")
        + struct.pack("<I", 1)
        + pack_borsh_str("tier")
        + pack_borsh_str("das-1")
    )
    fee_cfg_payload = (
        pubkey_from_base58(auth)
        + pubkey_from_base58(auth)
        + struct.pack("<Q", 42)
        + struct.pack("<QQH", 0, 50_000, 100)
        + struct.pack("<QQH", 10, 50_000, 150)
    )
    t22_mint_bytes = (
        t22_mint_base
        + pack_tlv(18, meta_ptr_payload)
        + pack_tlv(19, token_meta_payload)
        + pack_tlv(1, fee_cfg_payload)
        + pack_tlv(9, b"")
    )
    events.append(make_event(genesis, 104, wv, mint_t22, SPL_TOKEN_2022_PROGRAM_ID, t22_mint_bytes, step="create_t22_mint")); wv += 1

    # 6. Token-2022 normal account (ImmutableOwner + MemoTransfer + TransferFeeAmount)
    t22_acct_bytes = (
        pack_account(mint_t22, owner_alice, 1_000_000)
        + bytes([2])
        + pack_tlv(7, b"")
        + pack_tlv(8, b"\x01")
        + pack_tlv(2, struct.pack("<Q", 12))
    )
    events.append(make_event(genesis, 104, wv, acct_alice_t22, SPL_TOKEN_2022_PROGRAM_ID, t22_acct_bytes, step="create_alice_t22_acct")); wv += 1

    # 7. Token-2022 confidential transfer account (extension 5): plaintext balance must be refused (amount=None)
    t22_conf_bytes = (
        pack_account(mint_t22, owner_bob, 0)
        + bytes([2])
        + pack_tlv(5, b"\xaa" * 64)
    )
    events.append(make_event(genesis, 104, wv, acct_bob_conf, SPL_TOKEN_2022_PROGRAM_ID, t22_conf_bytes, step="create_bob_t22_confidential")); wv += 1

    return {
        "schema_version": "crust/das-fixture/v1",
        "fixture_id": "synthetic-das1-lifecycle-v1",
        "trust_level": "fixture_replay",
        "source": {
            "genesis_hash": genesis,
            "network": "synthetic-offline",
            "complete_domain": True,
        },
        "accounts": {
            "mint_authority": auth,
            "freeze_authority": freeze_auth,
            "owner_alice": owner_alice,
            "owner_bob": owner_bob,
            "owner_carol": owner_carol,
            "delegate_dan": delegate_dan,
            "mint_legacy": mint_legacy,
            "acct_alice_1": acct_alice_1,
            "acct_bob_1": acct_bob_1,
            "acct_carol_1": acct_carol_1,
            "mint_t22": mint_t22,
            "acct_alice_t22": acct_alice_t22,
            "acct_bob_conf": acct_bob_conf,
        },
        "events": events,
    }


def build_openrpc_vectors() -> dict:
    spec = json.loads(OPENRPC_PATH.read_text(encoding="utf-8"))
    spec_sha = sha256_hex(OPENRPC_PATH.read_bytes())
    methods = []
    for m in spec["methods"]:
        ps = m["params"][0]["schema"]
        methods.append({
            "name": m["name"],
            "summary": m.get("summary", ""),
            "required_params": ps.get("required", []),
            "all_params": sorted(ps.get("properties", {}).keys()),
            "result_name": m["result"]["name"],
        })
    return {
        "schema_version": "crust/das-openrpc-vectors/v1",
        "upstream_repo": "https://github.com/metaplex-foundation/digital-asset-standard-api",
        "upstream_commit": "13b853f52a7236896e3adfdcff3f02810555788e",
        "upstream_license": "Apache-2.0",
        "openrpc_version": spec.get("openrpc"),
        "api_version": spec.get("info", {}).get("version"),
        "spec_sha256": spec_sha,
        "methods": methods,
    }


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    syn_path = FIXTURES_DIR / "synthetic_lifecycle.json"
    syn_raw = json.dumps(build_synthetic_fixture(), indent=2, sort_keys=True) + "\n"
    syn_path.write_text(syn_raw, encoding="utf-8")

    vec_path = FIXTURES_DIR / "openrpc_method_vectors.json"
    vec_raw = json.dumps(build_openrpc_vectors(), indent=2, sort_keys=True) + "\n"
    vec_path.write_text(vec_raw, encoding="utf-8")

    manifest_files = {}
    for p in sorted(FIXTURES_DIR.glob("*.json")):
        if p.name == "FIXTURE-MANIFEST.json":
            continue
        b = p.read_bytes()
        manifest_files[p.name] = {
            "bytes": len(b),
            "sha256": sha256_hex(b),
        }

    manifest = {
        "schema_version": "crust/das-fixture-manifest/v1",
        "files": manifest_files,
    }
    man_path = FIXTURES_DIR / "FIXTURE-MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("Generated fixtures and manifest:")
    for k, v in manifest_files.items():
        print(f"  {k}: {v['bytes']} bytes, sha256={v['sha256']}")


if __name__ == "__main__":
    main()
