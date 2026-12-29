"""Bounded local ordinary transaction replay from a single initial snapshot.

Only fixed-config synthetic compiled fictional inventory calls with disposable in-memory
identities; no network, real assets, vote, or general validator claim.
"""
import argparse
import base64
import hashlib
import json
import struct

from solders.keypair import Keypair
from solders.hash import Hash
from solders.message import Message
from solders.transaction import Transaction as Signed
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import SOL, name
from research.cv14.m3.cases import stock, bin_account
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain, message
from research.cv15.authenticated_bank import AuthenticatedBank
from research.cv15.agave_runtime_observation import SLOTS
from research.cv15.bounded_sysvar_bytes import CLOCK, HISTORY, clock_bytes, history_bytes
from research.cv15.bounded_hash_sysvars import RECENT, SLOT_HASHES, recent_bytes, slot_hash_bytes
from research.cv15.initial_snapshot_replay import account_map, address_bytes, with_data
from research.cv15.snapshot_bank_hash import lattice
from research.cv15.checkpoint_roundtrip import roundtrip

PER_BLOCK = 5


def run(program, checkpoints=()):
    app, elf = stock()
    payer = Keypair()
    p = str(payer.pubkey())
    x, y = name("cv15 snapshot inventory x"), name("cv15 snapshot inventory y")
    genesis = {p: Account(20*SOL), x: bin_account(app, 1000), y: bin_account(app, 1000),
               ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}
    programs = {app.program_id: elf}
    wire = Chain(genesis, m4.CONFIG, programs, ledger.LEADER, ledger.blockhash(0))
    blocks = [[] for _ in range(SLOTS+1)]
    signed_blocks = []
    for n in range(1, SLOTS+1):
        h = ledger.blockhash(n-1)
        signed_rows = []
        for i in range(PER_BLOCK):
            src, dst = (x, y) if (n+i)%2 else (y, x)
            ins = app.instruction("relocate", {"src": src, "dst": dst}, {"count": i+1})
            tx = Transaction(p, (ins,))
            signed = Signed([payer], Message.from_bytes(message(wire.bank, tx, h)), Hash.from_bytes(h))
            blocks[n].append((f"ordinary inventory {n}/{i}", tx, h))
            signed_rows.append(signed)
        signed_blocks.append(signed_rows)
    req = m4.request(genesis, programs, blocks, wire)
    req["watch"] = list(genesis)
    for block, signed_rows in zip(req["blocks"], signed_blocks, strict=True):
        block["transactions"] = [base64.b64encode(bytes(s)).decode() for s in signed_rows]
        block["touched"] = list(genesis)
    reference = m4.agave(program, req)[:-1]
    if len(reference) != SLOTS+1:
        raise AssertionError("unexpected reference count")
    state = account_map(reference[0]["reference_inputs"]["snapshot_accounts"])
    for key, expected in genesis.items():
        row = state[key]
        actual = Account(row["lamports"], base64.b64decode(row["data"]),
                         str(type(payer.pubkey()).from_bytes(bytes(row["owner"]))), row["executable"])
        if actual != expected:
            raise AssertionError("initial named state mismatch")
    candidate = AuthenticatedBank(genesis, m4.CONFIG, programs, ledger.LEADER, ledger.blockhash(0))
    raw = base64.b64decode(state[RECENT]["data"], validate=True)
    count = struct.unpack_from("<Q", raw)[0]
    if len(raw) != 6008 or count not in (1, 2) or SLOT_HASHES in state:
        raise ValueError("unexpected initial fixture")
    seed = [raw[8+i*40:48+i*40] for i in range(count)]
    parent, parents = bytes(32), []
    matching_hashes = compared_accounts = restored_count = 0
    for slot, row in enumerate(reference):
        if row["slot"] != slot:
            raise AssertionError("slot ordering")
        signatures = 0
        if slot:
            for (_, tx, h), signed in zip(blocks[slot], signed_blocks[slot-1], strict=True):
                if candidate.submit(tx,h,signed).status != "processed":
                    raise AssertionError("candidate ordinary inventory call failed")
                signatures += len(signed.signatures)
            candidate.end_block(ledger.blockhash(slot))
            for key in genesis:
                account = candidate.account(key)
                state[key] = {**with_data(state[key], account.data), "lamports": account.lamports,
                              "owner": address_bytes(account.owner), "executable": account.executable}
            for key, data in ((CLOCK, clock_bytes(slot)), (HISTORY, history_bytes(slot)),
                              (RECENT, recent_bytes(seed, slot, m4.CONFIG.lamports_per_signature))):
                state[key] = with_data(state[key], data)
            data = slot_hash_bytes(parents)
            state[SLOT_HASHES] = {"key": address_bytes(SLOT_HASHES),
                                  "lamports": (128+len(data))*m4.CONFIG.rent_per_byte,
                                  "owner": list(state[CLOCK]["owner"]), "executable": False,
                                  "data": base64.b64encode(data).decode()}
        words = lattice(state.values())
        outer = hashlib.sha256(parent+struct.pack("<Q", signatures)+ledger.blockhash(slot)).digest()
        digest = hashlib.sha256(outer+struct.pack("<1024H", *words)).digest()
        fields = row["reference_inputs"]
        if fields["signature_count"] != signatures:
            raise AssertionError(f"slot {slot}: signature count differs")
        expected = account_map(fields["snapshot_accounts"])
        if state != expected:
            different = sorted(k for k in state.keys() | expected.keys() if state.get(k) != expected.get(k))
            raise AssertionError(f"slot {slot}: represented state differs: {different}")
        if digest != bytes(fields["bank_hash"]):
            raise AssertionError(f"slot {slot}: bounded commitment differs")
        if slot and (len(row["results"]) != PER_BLOCK or any(r[0] is not None for r in row["results"])):
            raise AssertionError("reference ordinary inventory call failed")
        prior_parent = parent
        parent = digest
        parents.append(digest)
        if slot in checkpoints:
            candidate, state, seed, parents = roundtrip(candidate, state, seed, parents, slot,
                                                          prior_parent, signatures, ledger.blockhash(slot))
            parent = parents[-1]
            restored_count += 1
        matching_hashes += 1
        compared_accounts += len(state)
    return {"checkpoint_roundtrips": restored_count, "schema": "crust/cv15/initial-snapshot-program-replay/v1",
            "ordinary_signed_program_calls": SLOTS*PER_BLOCK, "synthetic_blocks": SLOTS,
            "bank_hash_matches": matching_hashes, "represented_account_comparisons": compared_accounts,
            "initial_reference_snapshot": True, "later_reference_state_used_for_execution": False,
            "later_reference_parent_hashes_used_for_execution": False,
            "full_runtime_execution": False, "independent_full_bank_hash_parity": False, "voting": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave", required=True)
    print(json.dumps(run(p.parse_args().agave), sort_keys=True, indent=2))
