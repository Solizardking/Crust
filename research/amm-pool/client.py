"""Addresses, instructions and accounts of the pool program. It holds no key and sends nothing."""
import struct

from solders.instruction import AccountMeta, Instruction
from solders.pubkey import Pubkey

TOKEN = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
SYSTEM = Pubkey.from_string("11111111111111111111111111111111")
ASSOCIATED = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")
POOL_BYTES, MAGIC = 192, b"CRUSTP01"


def wallet_account(owner, mint):
    return Pubkey.find_program_address([bytes(owner), bytes(TOKEN), bytes(mint)], ASSOCIATED)[0]


class Pool:
    def __init__(self, program, mint_a, mint_b):
        self.program = program
        self.x, self.y = sorted((mint_a, mint_b), key=bytes)
        at = lambda *seeds: Pubkey.find_program_address(list(seeds), program)[0]
        self.key = at(b"pool", bytes(self.x), bytes(self.y))
        self.vault_x, self.vault_y, self.shares = at(b"vault", bytes(self.key), bytes(self.x)), at(b"vault", bytes(self.key), bytes(self.y)), at(b"shares", bytes(self.key))

    def build(self, data, signer, *rest):
        writable = lambda key: AccountMeta(key, False, key not in (TOKEN, SYSTEM, self.x, self.y))
        return Instruction(self.program, data, [AccountMeta(signer, True, True), *map(writable, rest)])

    def create(self, payer):
        return self.build(b"\0", payer, self.key, self.x, self.y, self.vault_x, self.vault_y, self.shares, TOKEN, SYSTEM)

    def both(self, tag, numbers, owner):
        return self.build(struct.pack("<BQQQ", tag, *numbers), owner, self.key, self.vault_x, self.vault_y, self.shares, *(wallet_account(owner, mint) for mint in (self.x, self.y, self.shares)), TOKEN)

    def add(self, owner, max_x, max_y, least=1):
        return self.both(1, (max_x, max_y, least), owner)

    def remove(self, owner, shares, least_x=1, least_y=1):
        return self.both(2, (shares, least_x, least_y), owner)

    def swap(self, trader, amount, least, x_to_y):
        a, b = (self.x, self.vault_x), (self.y, self.vault_y)
        (mint_in, vault_in), (mint_out, vault_out) = (a, b) if x_to_y else (b, a)
        return self.build(struct.pack("<BQQ", 3, amount, least), trader, self.key, vault_in, vault_out, wallet_account(trader, mint_in), wallet_account(trader, mint_out), TOKEN)


def test_authority(program):
    return Pubkey.find_program_address([b"test"], program)[0]


def test_tokens(program, owner, mint):
    return Instruction(program, b"\4", [AccountMeta(owner, True, True), AccountMeta(mint, False, True), AccountMeta(wallet_account(owner, mint), False, True), AccountMeta(test_authority(program), False, False), AccountMeta(TOKEN, False, False)])


def open_account(payer, owner, mint):
    """The associated token program's own instruction, which does nothing if the account is there."""
    return Instruction(ASSOCIATED, b"\1", [AccountMeta(payer, True, True), AccountMeta(wallet_account(owner, mint), False, True), AccountMeta(owner, False, False), AccountMeta(mint, False, False), AccountMeta(SYSTEM, False, False), AccountMeta(TOKEN, False, False)])


def reserves(data):
    if len(data) != POOL_BYTES or data[:8] != MAGIC:
        raise ValueError("not a pool")
    return struct.unpack_from("<QQ", data, 176)
