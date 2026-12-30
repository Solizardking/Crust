"""Local reference checks for bundled SPL programs, unrelated to CTC1 format."""
import json
import struct

from solders.account import Account
from solders.instruction import AccountMeta as M, Instruction
from solders.pubkey import Pubkey
from native.cv06 import PAYER, digest, execute, key, machine, pack, require

ATA = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")
TOKENS = {
    "token": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
    "token_2022": "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
}


def amounts(data, amount):
    return data[:64] + pack(amount) + data[72:]


def reference(program):
    vm = machine()
    mint = key("spl-fixture-mint")
    vm.set_account(mint, Account(10000000, bytes(36)+pack(100)+bytes([6, 1])+bytes(36), program))
    owners = [PAYER, key("spl-recipient")]
    accounts = []
    for owner in owners:
        address, _ = Pubkey.find_program_address([bytes(owner), bytes(program), bytes(mint)], ATA)
        metas = [M(PAYER, True, True), M(address, False, True), M(owner, False, False),
                 M(mint, False, False), M(Pubkey.default(), False, False), M(program, False, False)]
        ix = Instruction(ATA, b"\x01", metas)
        execute(vm, ix, None, {})
        acc = vm.get_account(address)
        require(acc.owner == program and acc.data[:72] == bytes(mint)+bytes(owner)+pack(0)
                and acc.data[108] == 1, "unexpected ATA")
        execute(vm, ix, None, {address: acc})
        accounts.append(address)
    src, dst = accounts

    def balance(address, value):
        a = vm.get_account(address)
        return Account(a.lamports, amounts(a.data, value), program, a.executable, a.rent_epoch)

    vm.set_account(src, balance(src, 100))
    metas = [M(src, False, True), M(mint, False, False), M(dst, False, True), M(PAYER, True, False)]
    for value, code in [(30, None), (71, 1)]:
        ix = Instruction(program, struct.pack("<BQB", 12, value, 6), metas)
        execute(vm, ix, code, {src: balance(src, 70), dst: balance(dst, 30),
                               mint: vm.get_account(mint)})
    return dict(program=str(program), ata_creations=2, idempotent_repeats=2,
                transfer_checked=True, overdraft_unchanged=True,
                account_bytes=len(vm.get_account(src).data),
                program_account_sha256=digest(vm.get_account(program).data),
                ata_account_sha256=digest(vm.get_account(ATA).data))


if __name__ == "__main__":
    print(json.dumps({n: reference(Pubkey.from_string(p)) for n, p in TOKENS.items()},
                     indent=2, sort_keys=True))
