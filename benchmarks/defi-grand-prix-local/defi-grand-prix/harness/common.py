#!/usr/bin/env python3
"""Track G local harness helpers (solders 0.29.0 LiteSVM). Offline synthetic only."""
import hashlib, json, re, struct
from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import TransactionMetadata

TOKEN = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
SYSTEM = Pubkey(bytes(32))
PAYER = Keypair.from_seed(b"g" * 32)


def key(n):
    return Pubkey(bytes([n]) * 32)


def new_vm(programs):
    vm = LiteSVM().with_sigverify(False).with_mainnet_features()
    for pid, elf in programs.items():
        vm.add_program(pid, elf)
    vm.airdrop(PAYER.pubkey(), 10**14)
    return vm


def put(vm, addr, lamports, data, owner):
    vm.set_account(addr, Account(lamports, bytes(data), owner, False, 0))


def snap(vm, addrs):
    out = []
    for a in addrs:
        acc = vm.get_account(a)
        if acc is None:
            out.append(None)
        else:
            out.append((bytes(acc.data), acc.lamports, bytes(acc.owner)))
    return out


KEYS = {PAYER.pubkey(): PAYER}


def signer_key(n):
    k = Keypair.from_seed(bytes([n]) * 32)
    KEYS[k.pubkey()] = k
    return k.pubkey()


def send(vm, pid, metas, data, watch):
    """metas: list of (pubkey, signer, writable). Returns dict with ok, code, cu, logs, unchanged."""
    before = snap(vm, watch)
    ix = Instruction(pid, bytes(data), [AccountMeta(m[0], m[1], m[2]) for m in metas])
    vm.expire_blockhash()
    msg = Message.new_with_blockhash([ix], PAYER.pubkey(), vm.latest_blockhash())
    n = msg.header.num_required_signatures
    sigs = [KEYS[k].sign_message(bytes(msg)) for k in msg.account_keys[:n]]
    res = vm.send_transaction(Transaction.populate(msg, sigs))
    after = snap(vm, watch)
    if isinstance(res, TransactionMetadata):
        meta = res
        ok = True
        code = 0
    else:
        meta = res.meta() if hasattr(res, "meta") else None
        ok = False
        m = re.search(r"Custom\((\d+)\)", str(res.err()) if hasattr(res, "err") else str(res))
        code = int(m.group(1)) if m else str(res.err() if hasattr(res, "err") else res)
    cu = None
    logs = []
    if meta is not None:
        try:
            cu = meta.compute_units_consumed
            cu = cu() if callable(cu) else cu
            lg = meta.logs
            logs = list(lg() if callable(lg) else lg)
            pass
        except Exception:
            pass
    return {"ok": ok, "code": code, "cu": cu, "logs": logs, "unchanged": before == after, "after": after}


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()
