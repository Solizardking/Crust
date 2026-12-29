"""Isolated authenticated research-bank interface, not a network validator."""
from research.cv14.m4.bank import Chain
from research.cv15.signature_gate import execute_authenticated

class AuthenticatedBank:
    """Composition keeps the historical unsigned path out of this public API."""
    def __init__(self, accounts, config, programs, leader, blockhash):
        self._chain = Chain(accounts, config, programs, leader, blockhash)

    def submit(self, transaction, blockhash, signed):
        return execute_authenticated(self._chain, transaction, blockhash, signed)

    def account(self, address):
        return self._chain.bank.get(address)

    def end_block(self, blockhash):
        return self._chain.end_block(blockhash)

    def digest(self):
        return self._chain.digest()

    def snapshot(self):
        return self._chain.snapshot()

    @classmethod
    def restore(cls, saved):
        bank = cls.__new__(cls)
        bank._chain = Chain.restore(saved)
        return bank
