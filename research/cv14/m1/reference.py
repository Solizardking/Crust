"""The pinned reference: Agave's transaction code, run in memory by LiteSVM through solders.

It runs unsigned local transactions with placeholder signatures. Running it is not a Crust result, so
nothing here feeds bank.py except the published fee and rent settings.
"""
from solders import __version__ as SOLDERS
from solders.account import Account as RawAccount
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction as RawInstruction
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import Transaction as RawTransaction
from solders.transaction_metadata import TransactionMetadata

from crust_sdk.app import address_bytes
from .bank import ABSENT, Account, Config, Outcome

PIN = "0.29.0"
FEE_PER_SIGNATURE = 5000


def key(text):
    return Pubkey(address_bytes(text))


def _error(err):
    """The reference's error in the words of the interface."""
    name = type(err).__name__
    if name == "TransactionErrorInstructionError":
        inner = err.err
        what = f"Custom({inner.code})" if type(inner).__name__ == "InstructionErrorCustom" else str(inner).split(".")[-1]
        return f"InstructionError({err.index}, {what})"
    if name == "TransactionErrorInsufficientFundsForRent":
        return f"InsufficientFundsForRent({err.account_index})"
    return str(err).split(".")[-1]


class Reference:
    def __init__(self, accounts):
        if SOLDERS != PIN:
            raise RuntimeError(f"the reference is pinned to solders {PIN}, not {SOLDERS}")
        self.vm = LiteSVM().with_sigverify(False).with_blockhash_check(False).with_transaction_history(0)
        for k, a in accounts.items():
            self.vm.set_account(key(k), RawAccount(a.lamports, a.data, key(a.owner), a.executable, 0))
        self.config = Config(FEE_PER_SIGNATURE, self.vm.minimum_balance_for_rent_exemption(0) // 128)

    def get(self, k):
        found = self.vm.get_account(key(k))
        return ABSENT if found is None else Account(found.lamports, bytes(found.data), str(found.owner), found.executable)

    def execute(self, tx):
        message = Message.new_with_blockhash([RawInstruction(key(i.program_id), i.data, [
            AccountMeta(key(a.address), a.signer, a.writable) for a in i.accounts]) for i in tx.instructions],
            key(tx.payer), Hash.default())
        before = self.get(tx.payer).lamports
        signatures = message.header.num_required_signatures
        answer = self.vm.send_transaction(RawTransaction.populate(message, [Signature.default()] * signatures))
        if isinstance(answer, TransactionMetadata):
            return Outcome("processed", None, signatures * FEE_PER_SIGNATURE, answer.compute_units_consumed())
        # The fee of a failed transaction is measured, because that decides failed or rejected.
        kept = before - self.get(tx.payer).lamports
        return Outcome("failed" if kept else "rejected", _error(answer.err()), kept, answer.meta().compute_units_consumed())
