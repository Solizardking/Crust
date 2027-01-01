"""Real programs in the old sBPF v0 format, run in the Crust bank and in Agave 4.5.2's bank: SPL Token, the associated token account program and Memo.

The files are the ones in Anza's package solana-program-binaries 4.5.1 (Apache-2.0). Token and Memo are byte for byte what Devnet runs, see `coverage-receipt.json`. They
are not copied into this repository. Made-up wallets do ordinary things with a made-up token, in random order and sometimes with the wrong owner or too much.
Both banks must agree on the exact error, fee, compute units, every named account after each block, and the total of all lamports.

    python -m research.cv17.old_programs_reference --agave PATH --programs FOLDER        # PATH: cargo build ... --bin old_programs
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import struct

from compiler.pda import find_program_address
from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction, address, address_bytes
from research.cv14.m1.bank import _RULE, Account, Transaction
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain
from research.cv16 import fault_reference as faults, sysvars
from research.cv16.syscalls_reference import DATA, FINISH, STACK, START, call, file, keep
from research.cv17.old_programs import OldProgramBank
from research.cv17.sbpf_v0 import BPFLOADER2

TOKEN, ASSOCIATED, MEMO = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL", "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"
FILES = {TOKEN: ("spl_p_token-1.0.0.so", "8190d3f7ceb6cb7a"), ASSOCIATED: ("spl_associated_token_account-1.1.1.so", "e5e7aed11ad3969e"), MEMO: ("spl_memo-3.0.0.so", "f520eaf096361abb")}
RESTART, WORLDS, STEPS, PER_BLOCK = 0x1122334455667788, 40, 50, 50
MINT_SIZE, HOLDER_SIZE = 82, 165
u64 = lambda n: struct.pack("<Q", n)


def programs(folder):
    out = {}
    for key, (title, digest) in FILES.items():
        raw = (Path(folder) / title).read_bytes()
        if sha256(raw).hexdigest()[:16] != digest:
            raise SystemExit(f"{title} is another file")
        out[key] = raw
    return out


def exempt(size):
    return _RULE["exempt_minimum"](size, m4.CONFIG.rent_per_byte)


class World:
    """One made-up token, four wallets with two accounts each, and the instructions that they give."""

    def __init__(self, n):
        self.n, self.rng = n, random.Random(f"crust cv17 old programs {n}")
        key = lambda what: name(f"cv17 old programs {n} {what}")
        self.people, self.mint = [key(f"wallet {i}") for i in range(4)], key("mint")
        self.boss, self.holders = self.people[0], [(key(f"holder {i}"), self.people[i % 4]) for i in range(8)]
        self.start = {p: Account(SOL) for p in self.people} | {self.mint: Account(exempt(MINT_SIZE), bytes(MINT_SIZE), TOKEN)}
        self.start |= {h: Account(exempt(HOLDER_SIZE), bytes(HOLDER_SIZE), TOKEN) for h, _ in self.holders}

    def token(self, data, *metas):
        """``metas``: an address, and "w" for writable, "s" for a signer."""
        return Instruction(TOKEN, tuple(AccountMeta(k, "s" in how, "w" in how) for k, how in metas), data)

    def associated(self, person, tag):
        place, _ = find_program_address([address_bytes(person), address_bytes(TOKEN), address_bytes(self.mint)], address_bytes(ASSOCIATED))
        place = place if isinstance(place, str) else address(place)
        return Instruction(ASSOCIATED, (AccountMeta(self.boss, True, True), AccountMeta(place, False, True), AccountMeta(person, False, False), AccountMeta(self.mint, False, False),
                                        AccountMeta(SYSTEM_PROGRAM, False, False), AccountMeta(TOKEN, False, False)), tag)

    def steps(self):
        yield "make the token", self.boss, [self.token(b"\x14\6" + address_bytes(self.boss) + b"\1" + address_bytes(self.boss), (self.mint, "w"))]
        for holder, owner in self.holders[:7]:
            yield "open a token account", owner, [self.token(b"\x12" + address_bytes(owner), (holder, "w"), (self.mint, ""))]
        for _ in range(STEPS - 8):
            title, payer, instructions = self.rng.choice((self.pay, self.pay, self.pay, self.make, self.burn, self.allow, self.freeze, self.close, self.open, self.note, self.reopen, self.owner))()
            yield title, payer, instructions

    def some(self):
        return self.rng.choice((0, 1, 1_000, self.rng.randrange(10**6), self.rng.randrange(10**9), (1 << 64) - 1) if self.rng.random() < .3 else (self.rng.randrange(1, 5_000),))

    def signer(self, owner):
        return owner if self.rng.random() < .9 else self.rng.choice(self.people)

    def pay(self):
        (a, owner), (b, _) = self.rng.choice(self.holders), self.rng.choice(self.holders)
        who, amount = self.signer(owner), self.some()
        if self.rng.random() < .5:
            return "transfer", who, [self.token(b"\3" + u64(amount), (a, "w"), (b, "w"), (who, "s"))]
        return "transfer, checked", who, [self.token(b"\x0c" + u64(amount) + bytes([self.rng.choice((6, 6, 6, 9))]), (a, "w"), (self.mint, ""), (b, "w"), (who, "s"))]

    def make(self):
        who = self.signer(self.boss)
        return "mint", who, [self.token(b"\7" + u64(self.some() % 10**12), (self.mint, "w"), (self.rng.choice(self.holders)[0], "w"), (who, "s"))]

    def burn(self):
        holder, owner = self.rng.choice(self.holders)
        who = self.signer(owner)
        return "burn", who, [self.token(b"\x08" + u64(self.some()), (holder, "w"), (self.mint, "w"), (who, "s"))]

    def allow(self):
        (a, owner), (b, _), friend = self.rng.choice(self.holders), self.rng.choice(self.holders), self.rng.choice(self.people)
        who = self.signer(owner)
        if self.rng.random() < .3:
            return "take back a permission", who, [self.token(b"\5", (a, "w"), (who, "s"))]
        return "permit, and use it", who, [self.token(b"\4" + u64(self.some()), (a, "w"), (friend, ""), (who, "s")), self.token(b"\3" + u64(self.some()), (a, "w"), (b, "w"), (friend, "s"))]

    def freeze(self):
        who, on = self.signer(self.boss), self.rng.random() < .4
        return "freeze" if on else "thaw", who, [self.token(b"\x0a" if on else b"\x0b", (self.rng.choice(self.holders)[0], "w"), (self.mint, ""), (who, "s"))]

    def close(self):
        holder, owner = self.rng.choice(self.holders)
        who = self.signer(owner)
        return "close a token account", who, [self.token(b"\x09", (holder, "w"), (who, "w"), (who, "s"))]

    def reopen(self):
        holder, owner = self.rng.choice(self.holders)
        return "open a token account", owner, [self.token(b"\x12" + address_bytes(owner), (holder, "w"), (self.mint, ""))]

    def owner(self):
        holder, owner = self.rng.choice(self.holders)
        who = self.signer(owner)
        return "new owner for an empty account, and back", who, [self.token(b"\6\2\1" + address_bytes(self.boss), (holder, "w"), (who, "s")), self.token(b"\6\2\1" + address_bytes(owner), (holder, "w"), (self.boss, "s"))]

    def open(self):
        return "associated token account", self.boss, [self.associated(self.rng.choice(self.people), self.rng.choice((b"", b"\0", b"\1", b"\1")))]

    def note(self):
        text = self.rng.choice(("hello", "", "lobster \U0001f99e", "x" * 300)).encode() + (b"\xff" if self.rng.random() < .2 else b"")
        return "memo", self.boss, [Instruction(MEMO, tuple(AccountMeta(p, True, False) for p in self.people[:self.rng.randrange(3)]), text)]


def restart_cases():
    """(title, program file) for sol_get_last_restart_slot. What must come out is Agave's answer."""
    ask = lambda to: call("sol_get_last_restart_slot", to)
    good = {"to the stack": [*ask(STACK + 8), *call("sol_memcpy_", DATA, STACK + 8, 8)], "to the heap": [*ask((3 << 32) + 16), *call("sol_memcpy_", DATA, (3 << 32) + 16, 8)], "twice": [*ask(STACK + 8), *ask(STACK + 16), *call("sol_memcpy_", DATA, STACK + 8, 16)]}
    bad = {"to an account": ask(DATA), "to an odd address": ask(STACK + 9), "to read-only data": ask(0), "to the code": ask(1 << 32), "nowhere": ask(1 << 63), "past the heap": ask((3 << 32) + 32 * 1024 - 4)}
    for title, parts in {**good, **bad}.items():
        yield f"last restart, {title}", file([[*START, *parts, *keep(0, 1), *FINISH]])


def fixtures():
    genesis, v3, rows, names, seen = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS)}, {}, [], Counter(), set()
    for world in map(World, range(WORLDS)):
        genesis |= world.start
        for n, (title, payer, instructions) in enumerate(world.steps()):
            tx = Transaction(payer, tuple(instructions))
            if tx in seen:                              # the same transaction twice with one blockhash cannot be in a block
                continue
            seen.add(tx)
            names[title] += 1
            rows.append((f"{title} ({world.n}.{n})", tx))
    for title, elf in restart_cases():
        payer, key, pid = (name(f"cv17 old programs {what} {title}") for what in ("payer", "data", "program"))
        v3[pid] = elf
        names["last restart slot"] += 1
        genesis |= {payer: Account(SOL), key: Account(SOL, b"\x55" * 1024, pid)}
        rows.append((title, Transaction(payer, (Instruction(pid, (AccountMeta(key, False, True),), b""),))))
    blocks = [[]]
    for at in range(0, len(rows), PER_BLOCK):
        blocks.append([(*row, ledger.blockhash(len(blocks) - 1)) for row in rows[at:at + PER_BLOCK]])
    return genesis, v3, blocks, names


def local(files, make=OldProgramBank, restart=RESTART):
    genesis, v3, blocks, names = fixtures()
    chain = Chain(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0))
    chain.bank = make(genesis, m4.CONFIG, v3, {sysvars.RENT: sysvars.rent(m4.CONFIG.rent_per_byte)}, {k: files[k] for k in (ASSOCIATED, MEMO)}, {TOKEN: files[TOKEN]}, restart)
    return genesis, v3, blocks, names, chain, m4.run(chain, blocks, only_included=True)


def request(files, genesis, v3, blocks, chain):
    asked = m4.request(genesis, {**v3, TOKEN: files[TOKEN]}, blocks, chain)
    asked |= {"watch": [k for k in asked["watch"] if k not in chain.bank.programs], "sysvars": [], "last_restart_slot": RESTART,
              "loader2_programs": {k: m4.b64(files[k]) for k in (ASSOCIATED, MEMO)}}
    for block in asked["blocks"]:
        block["clock"], block["touched"] = [5, 0, 0, 0, 0], [k for k in block["touched"] if k not in chain.bank.programs]
    return asked


def replay(runner, folder):
    files = programs(folder)
    genesis, v3, blocks, names, chain, results = local(files)
    count, end, facts = m4.check(blocks, genesis, results, m4.agave(runner, request(files, genesis, v3, blocks, chain)))
    watched = [(outcomes, digest, {k: a for k, a in accounts.items() if k not in chain.bank.programs}, total) for outcomes, digest, accounts, total in results]
    mine = faults.summary(blocks, {}, watched)
    if facts != mine["facts_sha256"] or end != chain.bank.accounts:
        raise AssertionError("the final accounts differ")
    answers = Counter(outcome.error or "done" for outcomes, *_ in results for outcome in outcomes)
    return {"schema": "crust/cv17-old-programs-reference/v1", "reference": "Agave 4.5.2", "reference_executable_sha256": sha256(Path(runner).read_bytes()).hexdigest(),
            "programs": {k: {"file": FILES[k][0], "sha256": sha256(raw).hexdigest(), "loader": BPFLOADER2 if k != TOKEN else "upgradeable"} for k, raw in files.items()},
            "transactions_by_name": dict(sorted(names.items())), "answers": dict(sorted(answers.items())), "account_comparisons": count, "differences": 0,
            **mine, "signatures_checked": False, "full_runtime_execution": False, "voting": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    parser.add_argument("--programs", required=True)
    args = parser.parse_args()
    print(json.dumps(replay(args.agave, args.programs), indent=2))
