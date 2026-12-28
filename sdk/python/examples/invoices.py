"""Invoices: pay each one once. Prove it, fund it, pay, then try to pay the same invoice again.

    crust python sdk/python/examples/invoices.py
"""
from pathlib import Path

from crust_sdk import LocalVm, prove

SOURCE = Path(__file__).resolve().parents[3] / "examples/programs/pay_once.crust"
SOL = 10**9


def run(say=print):
    fund_program = prove(SOURCE)
    say(f"{fund_program.name}: {len(fund_program.receipt['rules'])} rules proved, {len(fund_program.elf)} bytes")
    vm = LocalVm(fund_program)
    app, owner, supplier = vm.app, vm.wallet("owner"), vm.wallet("supplier")
    fund, first, second = vm.address("fund"), vm.address("invoice 1"), vm.address("invoice 2")

    opened = vm.send(app.create("Fund", fund, payer=owner), app.instruction("open", {"fund": fund, "owner": owner}),
                     app.instruction("deposit", {"fund": fund, "from": owner}, {"amount": 5 * SOL}))
    assert opened.ok, opened.error
    say("open: the fund holds 5.0 SOL")

    def pay(invoice, amount):
        # The SDK adds the account that marks this invoice as paid.
        return vm.send(app.instruction("pay", {"fund": fund, "owner": owner, "to": supplier},
                                       {"invoice": invoice, "amount": amount}))
    before = vm.lamports(supplier)
    done = pay(first, SOL)
    assert done.ok and vm.lamports(supplier) - before == SOL, done.error
    say(f"pay invoice 1: the supplier has 1.0 SOL more, for {done.units} compute units")

    again = pay(first, SOL)
    assert not again.ok and vm.lamports(supplier) - before == SOL
    say(f"pay invoice 1 again: refused, {again.error}")

    other = pay(second, 2 * SOL)
    assert other.ok and vm.read("Fund", fund)["paid"] == 3 * SOL, other.error
    say("pay invoice 2: paid")
    return vm


if __name__ == "__main__":
    run()
