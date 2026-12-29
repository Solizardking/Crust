"""Deterministic LiteSVM fixtures for the CTC1 native mint/burn slice."""
import argparse, hashlib, json, random, struct
from pathlib import Path
from struct import Struct

MAX = (1 << 64) - 1
CELL = Struct("<4sB3s32s32sQQQ")
MINT_ID = b"m" * 32


def cell(magic, authority, a, nonce, c, mint=MINT_ID):
    return CELL.pack(magic, 0, b"\0" * 3, mint, authority, a, nonce, c)


def model(op, cap, supply, balance, amount, nonce, expected_nonce):
    """Independent model of native/TokenSupply.lean plus the nonce rule."""
    if amount == 0 or nonce != expected_nonce or nonce >= MAX:
        return None
    if op == 1:
        if supply > cap or amount > cap - supply or balance > cap or amount > cap - balance:
            return None
        return supply + amount, balance + amount
    if amount > balance or amount > supply:
        return None
    return supply - amount, balance - amount


def replay(elf):
    from solders import __version__
    from solders.account import Account
    from solders.instruction import AccountMeta, Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import TransactionMetadata
    if __version__ != "0.29.0":
        raise ValueError("use pinned Solders 0.29.0")
    fixed = ["mint-ok", "burn-ok", "zero", "wrong-nonce", "nonce-exhausted", "over-cap",
             "dest-over-cap", "supply-over-cap", "burn-over-balance", "burn-over-supply",
             "missing-signer", "wrong-authority", "wrong-mint", "wrong-owner", "readonly",
             "alias", "bad-op", "swapped-accounts", "short-instruction", "extra-account",
             "short-cell", "bad-header", "zero-epoch-burn"]
    rng = random.Random(0x43545331)
    generated = []
    for _ in range(64):
        cap = rng.randrange(1, 1 << 64)
        supply = rng.randrange(0, cap + 1)
        balance = rng.randrange(0, min(supply, cap) + 1)
        generated.append((1, cap, supply, balance, rng.randrange(0, cap + 2)))
        generated.append((2, cap, supply, balance, rng.randrange(0, supply + 2)))
    rows = []
    for i in range(len(fixed) + len(generated)):
        label = fixed[i] if i < len(fixed) else f"generated-{'mint' if generated[i-len(fixed)][0]==1 else 'burn'}"
        vm = LiteSVM()
        key = lambda r: Keypair.from_seed(hashlib.sha256(f"cts1:{i}:{r}".encode()).digest())
        program, auth, other, payer = (key(r) for r in ("program", "auth", "other", "payer"))
        pid = program.pubkey()
        vm.add_program(pid, elf)
        op, cap, supply, balance, amount = 1, 1000, 100, 40, 30
        nonce = 7
        if label.startswith("burn-ok") or label in ("burn-over-balance", "burn-over-supply", "zero-epoch-burn"):
            op = 2
        if i >= len(fixed):
            op, cap, supply, balance, amount = generated[i - len(fixed)]
        if label == "zero": amount = 0
        if label == "over-cap": amount = 901
        if label == "dest-over-cap": balance = 990
        if label == "supply-over-cap": supply = 1001
        if label == "burn-over-balance": amount = balance + 1
        if label == "burn-over-supply": supply, amount = 20, 21
        if label == "bad-op": op = 3
        if label == "nonce-exhausted": nonce = MAX
        # Only the two happy fixtures and model-approved generated cases may succeed.
        want = model(op, cap, supply, balance, amount, nonce, nonce) \
            if label in ("mint-ok", "burn-ok") or label.startswith("generated") else None
        owner_ok = label != "wrong-owner"
        mk_auth = bytes(auth.pubkey()) if label != "wrong-authority" else bytes(other.pubkey())
        # Layout: mint -> [mint cell (signer), dest cell]; burn -> [source cell (signer), mint cell]
        if op == 1:
            mint_raw = cell(b"CTM1", mk_auth, supply, nonce, cap)
            cell_raw = cell(b"CTC1", bytes(other.pubkey()), balance, 0, 1,
                            mint=b"n" * 32 if label == "wrong-mint" else MINT_ID)
            first, second = (mint_raw, cell_raw)
        else:
            src_epoch = 0 if label == "zero-epoch-burn" else 1
            first = cell(b"CTC1", mk_auth, balance, nonce, src_epoch)
            second = cell(b"CTM1", bytes(other.pubkey()), supply, 0, cap,
                          mint=b"n" * 32 if label == "wrong-mint" else MINT_ID)
        if label == "swapped-accounts": first, second = second, first
        if label == "short-cell": first = first[:-1]
        if label == "bad-header": second = b"XXXX" + second[4:]
        lamports = vm.minimum_balance_for_rent_exemption(96) + 1
        a0, a1 = auth.pubkey(), other.pubkey()
        vm.set_account(a0, Account(lamports, first, Pubkey.default() if not owner_ok else pid))
        vm.set_account(a1, Account(lamports, second, pid))
        vm.airdrop(payer.pubkey(), 1_000_000_000)
        ix_nonce = nonce + 1 if label == "wrong-nonce" else nonce
        ix = struct.pack("<QQQ", amount, ix_nonce, op)
        if label == "short-instruction": ix = ix[:-1]
        signed = label != "missing-signer"
        meta = [AccountMeta(a0, signed, True),
                AccountMeta(a0 if label == "alias" else a1, False, label != "readonly")]
        if label == "extra-account": meta.append(AccountMeta(payer.pubkey(), True, True))
        tx = Transaction.new_signed_with_payer([Instruction(pid, ix, meta)], payer.pubkey(),
                                               [payer, auth] if signed else [payer], vm.latest_blockhash())
        result = vm.send_transaction(tx)
        accept = isinstance(result, TransactionMetadata)
        if (want is not None) != accept or (not accept and "Custom(1)" not in str(result.err())):
            raise RuntimeError(f"{label} unexpected result: {result}")
        after0, after1 = vm.get_account(a0), vm.get_account(a1)
        if accept:
            new_supply, new_balance = want
            if op == 1:
                exp0 = cell(b"CTM1", mk_auth, new_supply, nonce + 1, cap)
                exp1 = cell(b"CTC1", bytes(other.pubkey()), new_balance, 0, 1)
            else:
                exp0 = cell(b"CTC1", mk_auth, new_balance, nonce + 1, 1)
                exp1 = cell(b"CTM1", bytes(other.pubkey()), new_supply, 0, cap)
            if after0.data != exp0 or after1.data != exp1:
                raise RuntimeError(f"{label}: state mismatch")
            if new_supply - new_balance != supply - balance:   # unaffected supply conserved
                raise RuntimeError(f"{label}: supply accounting broke")
        elif (after0.data, after1.data) != (first, second):
            raise RuntimeError(f"{label}: rejected call changed state")
        units = result.compute_units_consumed() if accept else result.meta().compute_units_consumed()
        rows.append({"index": i, "case": label, "accepted": accept, "cu": units})
    ok = [r for r in rows if r["accepted"]]
    return {"cases": rows, "accepted": len(ok), "rejected": len(rows) - len(ok),
            "elf_bytes": len(elf), "elf_sha256": hashlib.sha256(elf).hexdigest(),
            "runtime": "LiteSVM/Solders 0.29.0", "native_pq": False, "deployed": False,
            "executable_refinement_proved": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("elf", type=Path)
    print(json.dumps(replay(p.parse_args().elf.read_bytes()), indent=2))
