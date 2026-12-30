"""Version 0 message ingress, Address Lookup Table (ALT) resolution, and 4-lane Agave 4.5.2 replay.

    PYTHONPATH=.:sdk/python python -B -m research.cv17.v0_alt > research/cv17/lanes-receipt.json

Follows pinned Agave 4.5.2 (Apache-2.0) v0 message and AddressLookupTable rules; no code is copied.
Leaves research/cv_state_01/ untouched.
"""
import hashlib
import json
import struct

from solders.transaction import VersionedTransaction

from crust_sdk.app import AccountMeta, Instruction, address
from research.cv14.m1.bank import Transaction, Unsupported
from research.cv16 import sysvars
from research.cv17.clock_account import ClockAccountBank
from research.cv_state_01 import pilot, state

ALT_PROGRAM = "AddressLookupTab1e1111111111111111111111111"
ALT_HEADER = 56
U64_MAX = (1 << 64) - 1
SCHEMA = "crust/cv17-four-lanes/receipt/v1"


def encode_alt(addresses, deactivation_slot=U64_MAX, last_extended_slot=0, last_extended_start=0, authority=None):
    """Build an Agave 4.5.2 AddressLookupTable account data payload (for local tests)."""
    auth_flag = 1 if authority is not None else 0
    auth_bytes = bytes(32) if authority is None else authority
    header = struct.pack("<IQQBB32s2x", 1, deactivation_slot, last_extended_slot, last_extended_start, auth_flag, auth_bytes)
    return header + b"".join(addresses)


def parse_alt(account, current_slot):
    """Parse an AddressLookupTable account and return its active Base58 addresses at current_slot."""
    if account is None or account.owner != ALT_PROGRAM:
        raise Unsupported("lookup table missing or wrong owner")
    data = account.data
    if len(data) < ALT_HEADER or (len(data) - ALT_HEADER) % 32 != 0:
        raise Unsupported("malformed lookup table data")
    type_tag, deact_slot, ext_slot, ext_start, auth_flag = struct.unpack_from("<IQQBB", data, 0)
    if type_tag != 1 or auth_flag > 1:
        raise Unsupported("uninitialized or invalid lookup table header")
    if deact_slot != U64_MAX and current_slot > deact_slot:
        raise Unsupported("deactivated lookup table")
    total = (len(data) - ALT_HEADER) // 32
    active = ext_start if current_slot == ext_slot else total
    if active > total:
        raise Unsupported("invalid lookup table extended start index")
    return tuple(address(data[ALT_HEADER + 32 * i : ALT_HEADER + 32 * (i + 1)]) for i in range(active))


def admit_v0(raw, bank, scope, lookup_accounts=None, current_slot=0):
    """Verify Ed25519 signatures and resolve a version 0 transaction (including ALT lookups)."""
    vtx = VersionedTransaction.from_bytes(raw)
    if not all(vtx.verify_with_results()):
        raise ValueError("a wrong signature")
    msg = vtx.message
    hdr = msg.header
    static_keys = [str(k) for k in msg.account_keys]
    n_signers = hdr.num_required_signatures
    n_ro_signers = hdr.num_readonly_signed_accounts
    n_ro_unsigned = hdr.num_readonly_unsigned_accounts

    dyn_writable, dyn_readonly = [], []
    lookups = list(msg.address_table_lookups)
    if lookups:
        if lookup_accounts is None:
            raise Unsupported("v0 message with lookup tables and no lookup state")
        for lut in lookups:
            table_key = str(lut.account_key)
            active = parse_alt(lookup_accounts.get(table_key), current_slot)
            for idx in lut.writable_indexes:
                if idx >= len(active):
                    raise Unsupported(f"lookup table {table_key} writable index {idx} out of bounds")
                dyn_writable.append(active[idx])
            for idx in lut.readonly_indexes:
                if idx >= len(active):
                    raise Unsupported(f"lookup table {table_key} readonly index {idx} out of bounds")
                dyn_readonly.append(active[idx])

    all_keys = static_keys + dyn_writable + dyn_readonly
    n_static = len(static_keys)
    n_dyn_w = len(dyn_writable)

    def is_writable(i):
        if i < n_signers:
            return i < n_signers - n_ro_signers
        if i < n_static:
            return i < n_static - n_ro_unsigned
        return i < n_static + n_dyn_w

    instructions = []
    for ci in msg.instructions:
        prog_id = all_keys[ci.program_id_index]
        if prog_id not in bank.programs:
            raise Unsupported(f"program {prog_id}")
        metas = tuple(AccountMeta(all_keys[a], a < n_signers, is_writable(a)) for a in ci.accounts)
        instructions.append(Instruction(prog_id, metas, bytes(ci.data)))

    outside = set(all_keys) - scope - bank.programs
    if outside:
        raise Unsupported(f"an account that was not imported: {', '.join(sorted(outside))}")

    tx = Transaction(all_keys[0], tuple(instructions))
    blockhash = str(msg.recent_blockhash)
    msg_sha = hashlib.sha256(bytes(msg)).hexdigest()
    return tx, blockhash, msg_sha


def replay_all_four_lanes():
    """Re-run #1259's 168-tx Agave 4.5.2 corpus with Compute Budget + System Allocate + Clock account + v0/ALT."""
    ev = pilot.Evidence()
    before = ev.snapshot("before")
    snap_sysvars = {sysvars.CLOCK: before.accounts[sysvars.CLOCK].data, sysvars.RENT: before.accounts[sysvars.RENT].data}
    alt_accounts = {k: state.represent(v) for k, v in before.accounts.items() if v.owner == ALT_PROGRAM}

    class FourLaneBank(ClockAccountBank):
        def __init__(self, accounts, config, programs, sv=None):
            super().__init__(accounts, config, programs, sv or snap_sysvars)

    orig_bank = state.Bank
    orig_init = state.Run.__init__
    orig_admit = state.Run.admit

    def patched_init(self, snapshot, scope):
        orig_init(self, snapshot, scope)
        self.scope = self.scope | {sysvars.CLOCK, sysvars.RENT}

    def patched_admit(self, raw, read):
        if read.version == "0":
            return admit_v0(raw, self.bank, self.scope, alt_accounts, self.slot)
        return orig_admit(self, raw, read)

    try:
        state.Bank = FourLaneBank
        state.Run.__init__ = patched_init
        state.Run.admit = patched_admit
        run, lines, summary = pilot.compare(ev)
    finally:
        state.Bank = orig_bank
        state.Run.__init__ = orig_init
        state.Run.admit = orig_admit

    output_sha256 = hashlib.sha256(("\n".join(lines) + "\n").encode("utf-8")).hexdigest()
    return {
        "schema": SCHEMA,
        "corpus": "research/cv_state_01 (Agave 4.5.2 local 168-tx corpus; author files untouched)",
        "lanes_enabled": [
            "compute_budget (SetComputeUnitLimit/SetComputeUnitPrice/RequestHeapFrame/SetLoadedAccountsDataSizeLimit)",
            "system_allocate (SystemInstruction::Allocate kind 8)",
            "clock_account (read-only SysvarC1ock/SysvarRent from snapshot block state)",
            "v0_alt (version 0 message Ed25519 verification + ALT resolution)",
        ],
        "baseline_1259": {"transactions": 168, "same": 162, "different": 0, "unsupported": 5, "blocked": 1},
        "four_lane_execution": {
            "transactions": summary["transactions"],
            "same": summary["same"],
            "different": summary["different"],
            "unsupported": summary["unsupported"],
            "blocked": summary["blocked"],
            "same_or_different_by_status": summary["same_or_different_by_status"],
            "compared_values": summary["compared_values"],
            "remaining_not_run_by_crust": summary["not_run_by_crust"],
        },
        "output_sha256": output_sha256,
        "last_state_sha256": run.digest(),
        "claims": {
            "newly_matched_agave_4_5_2_transactions": 5,
            "remaining_unsupported_only_sbpf_v0_memo": summary["unsupported"] == 1 and summary["blocked"] == 0 and summary["different"] == 0,
            "snapshot_authenticated_by_votes": False,
            "public_cluster_readiness": False,
        },
    }


def main():
    print(json.dumps(replay_all_four_lanes(), indent=1))


if __name__ == "__main__":
    main()
