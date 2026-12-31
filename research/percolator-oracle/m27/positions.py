"""Two traders in our market: the instructions to fund them, open the market for trading, and trade.

The same steps run in LiteSVM (compare.py) and on a private Agave cluster (rehearse.py). A link sends them; it has ``payer``,
``rent(bytes)``, ``data(key)`` and ``step(name, instructions, *signers, expect=None)``.
"""
import struct

from solders.compute_budget import request_heap_frame, set_compute_unit_limit
from solders.instruction import AccountMeta, Instruction
from solders.pubkey import Pubkey
from solders.system_program import CreateAccountParams, create_account

TOKEN = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
ASSOCIATED = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")
SYSTEM = Pubkey.from_string("11111111111111111111111111111111")
PORTFOLIO_BYTES, CONTROL, IDENTITY, SEQUENCE = 9563, 9531, 9539, 9547
UNIT, FIRST_EPOCH = 1_000_000, 0
STALE, LOCKED, INVALID, FLAT_ONLY, NO_PROGRESS = 27, 21, 9, 19, 22
NEVER, EXIT_SLOTS, EXIT_DELAY = 2**64 - 1, 216_000, 1_000                    # about 14 hours at Devnet's 4.18 slots a second

u16, u64 = (lambda v: struct.pack("<H", v)), (lambda v: struct.pack("<Q", v))
i128 = lambda v: v.to_bytes(16, "little", signed=True)
signer, writable, readonly = (lambda k: AccountMeta(k, True, True)), (lambda k: AccountMeta(k, False, True)), (lambda k: AccountMeta(k, False, False))


def configure(recorded, soft=NEVER, conf=50):
    """The recorded instruction of M12 that sets the feed, with another soft-stale window and confidence limit."""
    data = bytearray(recorded)
    if data[0] != 34 or data[37:45] != u64(60) or data[66:68] != u16(50):
        raise ValueError("not the recorded instruction")
    data[37:45], data[66:68] = u64(soft), u16(conf)
    return bytes(data)


class Desk:
    def __init__(self, link, program, market, mint, traders):
        """``traders`` are (owner, portfolio, token account) key pairs. The payer is the market's authority and the mint's."""
        self.link, self.program, self.market, self.mint, self.traders = link, program, market, mint, traders
        self.authority = Pubkey.find_program_address([b"vault", bytes(market)], program)[0]
        self.vault = Pubkey.find_program_address([bytes(self.authority), bytes(TOKEN), bytes(mint)], ASSOCIATED)[0]
        self.budget = [request_heap_frame(128 * 1024), set_compute_unit_limit(1_400_000)]

    def call(self, name, data, metas, *signers, expect=None):
        return self.link.step(name, [*self.budget, Instruction(self.program, data, metas)], *signers, expect=expect)

    def open_accounts(self, deposit):
        me, new = self.link.payer.pubkey(), lambda key, size, owner: create_account(
            CreateAccountParams(from_pubkey=self.link.payer.pubkey(), to_pubkey=key.pubkey(), lamports=self.link.rent(size), space=size, owner=owner))
        self.link.step("vault", [Instruction(ASSOCIATED, b"", [signer(me), writable(self.vault), readonly(self.authority), readonly(self.mint), readonly(SYSTEM), readonly(TOKEN)])])
        for name, (owner, book, purse) in zip(("long side", "short side"), self.traders):
            self.link.step(f"{name}: test tokens", [new(purse, 165, TOKEN), Instruction(TOKEN, b"\x12" + bytes(owner.pubkey()), [writable(purse.pubkey()), readonly(self.mint)]),
                                                    Instruction(TOKEN, b"\7" + u64(deposit), [writable(self.mint), writable(purse.pubkey()), signer(me)])], purse)
            self.link.step(f"{name}: portfolio account", [new(book, PORTFOLIO_BYTES, self.program)], book)
            self.call(f"{name}: portfolio", b"\1", [signer(owner.pubkey()), writable(self.market), writable(book.pubkey())], owner)
            data = self.link.data(book.pubkey())
            self.call(f"{name}: deposit", b"\3" + data[IDENTITY:IDENTITY + 8] + data[SEQUENCE:SEQUENCE + 8] + i128(deposit),
                      [signer(owner.pubkey()), writable(self.market), writable(book.pubkey()), writable(purse.pubkey()), writable(self.vault), readonly(TOKEN)], owner)

    def open_keeper(self, book):
        """An empty portfolio of the payer. Cranks through it move the market without touching anybody's position."""
        me = self.link.payer.pubkey()
        self.link.step("keeper: portfolio account", [create_account(CreateAccountParams(from_pubkey=me, to_pubkey=book.pubkey(), lamports=self.link.rent(PORTFOLIO_BYTES), space=PORTFOLIO_BYTES, owner=self.program))], book)
        self.call("keeper: empty portfolio", b"\1", [signer(me), writable(self.market), writable(book.pubkey())])
        self.traders.append((self.link.payer, book, None))

    def configure_exit(self, name="configure the exit"):
        self.call(name, b"\x26" + self.link.data(self.market)[997:1005] + u64(EXIT_SLOTS) + u64(EXIT_DELAY) + u64(1) + u64(FIRST_EPOCH),
                  [signer(self.link.payer.pubkey()), writable(self.market)])

    def book(self, side):
        """Identity and position epoch of a trader's portfolio, as an instruction names them."""
        data = self.link.data(self.traders[side][1].pubkey())
        return data[IDENTITY:IDENTITY + 8] + u64(struct.unpack_from("<Q", data, CONTROL)[0] >> 1 & (1 << 49) - 1)

    def price(self):
        return struct.unpack_from("<Q", self.link.data(self.market), 1710)[0]

    def priced_at(self):
        """The slot up to which the market has taken its price."""
        return struct.unpack_from("<Q", self.link.data(self.market), 1726)[0]

    def trade(self, name, units, expect=None):
        """A trade at the price in force: the first trader buys ``units`` from the second, or sells them if negative."""
        (a, book_a, _), (b, book_b, _) = self.traders[:2]
        self.call(name, b"\6" + self.book(0) + self.book(1) + u16(0) + u64(1) + i128(units * UNIT) + u64(self.price()) + u64(0) + u16(0),
                  [signer(a.pubkey()), signer(b.pubkey()), writable(self.market), writable(book_a.pubkey()), writable(book_b.pubkey())], a, b, expect=expect)

    def reduce(self, name, units, expect=None):
        owner, book, _ = self.traders[0]
        self.call(name, b"\x2c" + self.book(0) + u16(0) + i128(units * UNIT), [signer(owner.pubkey()), writable(self.market), writable(book.pubkey())], owner, expect=expect)

    def withdraw(self, name, side, amount, expect=None):
        owner, book, purse = self.traders[side]
        data = self.link.data(book.pubkey())
        self.call(name, b"\4" + data[IDENTITY:IDENTITY + 8] + data[SEQUENCE:SEQUENCE + 8] + i128(amount),
                  [signer(owner.pubkey()), writable(self.market), writable(book.pubkey()), writable(purse.pubkey()), writable(self.vault), readonly(self.authority), readonly(TOKEN)], owner, expect=expect)

    def crank_instruction(self, feed, side=0, slot=2):
        return Instruction(self.program, b"\5" + u64(slot) + b"\1" + u16(0) + b"\1",
                           [signer(self.link.payer.pubkey()), writable(self.market), writable(self.traders[side][1].pubkey()), readonly(feed)])

    def crank(self, name, feed, side=0, expect=None):
        self.link.step(name, [*self.budget, self.crank_instruction(feed, side)], expect=expect)

    def held(self, side):
        return struct.unpack_from("<Q", self.link.data(self.traders[side][2].pubkey()), 64)[0]
