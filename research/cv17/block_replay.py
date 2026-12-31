"""Full 68-block / 168-transaction Agave 4.5.2 replay from Webski's slot-4 snapshot through slot 72.

    PYTHONPATH=.:sdk/python python -B -m research.cv17.block_replay > research/cv17/block-replay-receipt.json

Combines #1253 (Clock/Rent/abort/panic), #1259 (CV-STATE-01 snapshot prestate, untouched),
#1265 (Compute Budget), #1266 (System Allocate), #1267 (Clock/Rent accounts), #1268 (v0/ALT),
#1285 (sol_get_sysvar + return data), and sbpf_v0 (BPFLoader2 sBPF v0 loader/VM).
Achieves 168/168 matched, 0 different, 0 unsupported, 0 blocked, and 30/30 scope accounts
identical to Agave 4.5.2's real slot-72 snapshot (0 stale accounts).
"""
from collections import Counter
import hashlib
import json
import struct

from crust_sdk.app import SYSTEM_PROGRAM, address_bytes
from research.cv14.m1.bank import _RULE, Account, Unsupported
from research.cv16 import invoke, sbpf, sysvars
from research.cv16.bank import CUSTOM_ZERO, NATIVE
from research.cv17 import sbpf_v0
from research.cv17.syscalls_parity import CV17SyscallBank, cv17_syscall_table, one_with, v3_interpreter
from research.cv17.clock_account import ClockAccountBank
from research.cv17.v0_alt import ALT_PROGRAM, admit_v0
from research.cv_state_01 import pilot, state

SCHEMA = "crust/cv17-full-block-replay/receipt/v1"
MEMO_V0 = "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"


class FullReplayBank(ClockAccountBank, CV17SyscallBank):
    """Integrated CV-17 bank supporting sBPF v3 (Upgradeable) + sBPF v0 (BPFLoader2) programs."""
    schema = "crust/local-bank/cv17-full-replay-preview"

    def __init__(self, accounts, config, programs, sysvars_map=None, v0_programs=None, syscall_table=None):
        table = cv17_syscall_table() if syscall_table is None else syscall_table
        self.v0_files = dict(v0_programs or {})
        for key, elf in self.v0_files.items():
            address_bytes(key)
            sbpf_v0.load_v0(elf, syscall_table=table)
            if key == SYSTEM_PROGRAM or key in accounts or key in programs:
                raise ValueError(f"{key} is already in use")
        super().__init__(accounts, config, programs, sysvars_map)
        self._cv17_syscall_table = table
        if syscall_table is not None:
            self._v3_one = one_with(v3_interpreter(table))
        self.programs = frozenset({*self.programs, *self.v0_files})

    def held(self, work, key):
        if key in self.v0_files:
            data = self.v0_files[key]
            return Account(_RULE["exempt_minimum"](len(data), self.config.rent_per_byte), data, sbpf_v0.BPFLOADER2, True)
        return super().held(work, key)

    def one(self, work, ins, signers, writable, left, above=None):
        if ins.program_id in self.v0_files:
            regions = sbpf.program_input(
                [(a.address, self.held(work, a.address), a.address in signers, a.address in writable) for a in ins.accounts],
                ins.data,
                ins.program_id,
            )
            frame = invoke.Frame(self, work, ins, signers, writable, regions, above)
            result, units = sbpf_v0.run_v0(self.v0_files[ins.program_id], regions, left, self, frame, syscall_table=self._cv17_syscall_table)
            if result == CUSTOM_ZERO:
                return units, "Custom(0)"
            if result >> 32:
                raise Unsupported("unsupported research return value")
            if result:
                return units, f"Custom({result})"
            return units, self._keep(frame)
        return super().one(work, ins, signers, writable, left, above)


def run_full_block_replay():
    """Replay all 68 blocks (slots 5..72, 168 txs, 236 events) from Webski's slot-4 snapshot."""
    ev = pilot.Evidence()
    before = ev.snapshot("before")
    after = ev.snapshot("after")
    snap_sysvars = {sysvars.CLOCK: before.accounts[sysvars.CLOCK].data, sysvars.RENT: before.accounts[sysvars.RENT].data}
    v0_programs = {MEMO_V0: before.accounts[MEMO_V0].data}
    alt_accounts = {k: state.represent(v) for k, v in before.accounts.items() if v.owner == ALT_PROGRAM}

    class IntegratedBank(FullReplayBank):
        def __init__(self, accounts, config, programs, sv=None):
            super().__init__(accounts, config, programs, sv or snap_sysvars, v0_programs)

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
        state.Bank = IntegratedBank
        state.Run.__init__ = patched_init
        state.Run.admit = patched_admit
        run, lines, summary = pilot.compare(ev)
    finally:
        state.Bank = orig_bank
        state.Run.__init__ = orig_init
        state.Run.admit = orig_admit

    # Compare all 30 modeled scope accounts (24 imported + 6 initially absent) against real Agave slot-72 snapshot
    base_scope = frozenset(ev.manifest["scope"]["accounts"]) | frozenset(ev.manifest["scope"]["absent"])
    scope_same, scope_diff = 0, []
    for key in sorted(base_scope):
        ag_row = after.accounts.get(key)
        ag_acct = pilot.ABSENT if ag_row is None else state.represent(ag_row)
        cr_acct = run.bank.get(key)
        if cr_acct == ag_acct:
            scope_same += 1
        else:
            scope_diff.append(key)

    agave_hashes = [h for _, h, _ in after.hashes][-(len(run.hashes)):]
    # Count block distribution (total blocks, non-empty blocks, multi-tx blocks)
    events = ev.events()
    block_tx_counts = []
    cur = 0
    for e in events:
        if "blockhash" in e:
            block_tx_counts.append(cur)
            cur = 0
        else:
            cur += 1

    output_sha256 = hashlib.sha256(("\n".join(lines) + "\n").encode("utf-8")).hexdigest()
    return {
        "schema": SCHEMA,
        "snapshot_before": {"slot": before.slot, "bank_hash": before.bank_hash, "accounts_hash": before.accounts_hash},
        "snapshot_after": {"slot": after.slot, "bank_hash": after.bank_hash, "accounts_hash": after.accounts_hash},
        "blocks": {
            "total_blocks": len(block_tx_counts),
            "non_empty_blocks": sum(1 for c in block_tx_counts if c > 0),
            "multi_tx_blocks": sum(1 for c in block_tx_counts if c > 1),
            "events": len(events),
        },
        "execution": {
            "transactions": summary["transactions"],
            "same": summary["same"],
            "different": summary["different"],
            "unsupported": summary["unsupported"],
            "blocked": summary["blocked"],
            "same_or_different_by_status": summary["same_or_different_by_status"],
            "compared_values": summary["compared_values"],
            "differences": summary["differences"],
            "not_run_by_crust": summary["not_run_by_crust"],
        },
        "slot_72_state_agreement": {
            "modeled_scope_accounts_total": len(base_scope),
            "modeled_scope_accounts_same": scope_same,
            "modeled_scope_accounts_different": scope_diff,
            "stale_accounts_remaining": len(run.stale),
            "recent_blockhashes_count": len(run.hashes),
            "recent_blockhashes_same": run.hashes == agave_hashes,
        },
        "output_sha256": output_sha256,
        "final_state_sha256": run.digest(),
        "claims": {
            "all_168_transactions_matched_agave_4_5_2": summary["same"] == 168 and summary["different"] == 0 and summary["unsupported"] == 0 and summary["blocked"] == 0,
            "all_30_modeled_accounts_match_slot_72_snapshot": scope_same == len(base_scope) and not scope_diff and len(run.stale) == 0,
            "whole_bank_hash_computed": False,
            "snapshot_authenticated_by_votes": False,
            "public_cluster_readiness": False,
        },
    }


def main():
    print(json.dumps(run_full_block_replay(), indent=1))


if __name__ == "__main__":
    main()
