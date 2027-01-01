"""Invoices: a fund that pays each invoice once. Prove it, pay one, try to pay it again.

    crust python sdk/python/examples/invoices.py
"""
from pathlib import Path

from crust_sdk import LocalVm, prove

SOURCE = Path(__file__).resolve().parents[3] / "examples/programs/pay_once.crust"
SOL = 10**9


def run(say=print):
    made = prove(SOURCE)
    say(f"{made.name}: {len(made.receipt['rules'])} rules proved, {len(made.elf)} bytes")
    vm = LocalVm(made)
    app, owner, thief, shop = vm.app, vm.wallet("owner"), vm.wallet("thief"), vm.wallet("shop")
    friend = vm.wallet("thief's friend")
    fund, invoice = vm.address("fund"), vm.address("invoice 1")
    opened = vm.send(app.create("Fund", fund, payer=owner), app.instruction("open", {"fund": fund, "owner": owner}),
                     app.instruction("deposit", {"fund": fund, "from": owner}, {"amount": 5 * SOL}))
    assert opened.ok, opened.error
    say("open: the fund has 5 SOL to spend")

    # The SDK works out the address of the mark from the fund and the invoice.
    pay = app.instruction("pay", {"fund": fund, "owner": owner, "to": shop}, {"invoice": invoice, "amount": SOL})
    before = vm.lamports(shop)
    paid = vm.send(pay)
    assert paid.ok and vm.lamports(shop) - before == SOL, paid.error
    say(f"pay: the shop has 1.0 SOL more, for {paid.units} compute units")

    again = vm.send(pay)
    assert again.code == 5 and vm.lamports(shop) - before == SOL
    say(f"the same invoice again: refused, {again.error}")

    robbed = vm.send(app.instruction("pay", {"fund": fund, "owner": thief, "to": friend}, {"invoice": vm.address("invoice 2"), "amount": SOL}))
    assert robbed.code == 6000
    say(f"a thief makes up an invoice: refused, {robbed.error}")

    second = vm.send(app.instruction("pay", {"fund": fund, "owner": owner, "to": shop}, {"invoice": vm.address("invoice 2"), "amount": SOL}))
    assert second.ok and vm.read("Fund", fund)["paid"] == 2 * SOL, second.error
    say("another invoice: paid, so the thief did not use it up")
    return vm


if __name__ == "__main__":
    run()
