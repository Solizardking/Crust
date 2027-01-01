# Crust402 settlement gate

[Crust402](../README.md) decides if a payment may be made. This is the step after it: a transfer is there, does it really pay this invoice, and may the service hand over? **Test only.** Names and amounts are made up. There is no key, no network and no way to pay in this folder, and no genuine payment has been made with it.

```text
invoice ──► waiting ──► settled ──► delivered
               │    a final transfer that fits     once
               └──► released    nothing came, and nothing can come any more
```

- **The invoice names its transfer.** On Solana the ID of a transaction is a hash of the unsigned message, so it is known before anybody signs. One transfer can pay one invoice, and never two.
- **Everything has to fit:** network, ID, payer, service, asset and the exact amount, and the transfer has to be final and not failed.
- **No early release.** The money of an invoice goes back to the permission only after the last height at which the network can still take the transaction.
- **Late money** is not handed over for by itself. A person has to look.

## What is proved, what was run

[`Settlement.lean`](Settlement.lean), Lean 4.36.0, for every order of events:

| Theorem | In words |
|---|---|
| `always` | the money left and the money held are together what the permission was, no invoice number and no transfer is there twice, and everything paid has its evidence |
| `never_over_the_permission` | all that waits, is paid or is handed over fits in the permission |
| `one_transfer_one_invoice` | two invoices with the same transfer are the same invoice |
| `delivered_was_seen` | what was handed over has evidence of a final transfer that fits in all six things |
| `refusal_changes_nothing` | a refused event changes nothing |
| `not_released_early` | as long as the transfer can still arrive, a release is refused |
| `the_story` | one small story ends as it should, so the others are not about nothing |

They use only Lean's standard axioms. They are about numbers in a model. **The evidence is believed:** the model does not know if a network really said it, or if it is true.

[`settlement.py`](settlement.py) has the same rules in Python. 400 random runs with 16,000 events went through both, with 0 different answers, and each of the 15 reasons to refuse came up. 12 wrong rules were put in, one at a time, and each was noticed. That is a test, not a proof.

## Run it

```sh
python3 settlement.py demo
python3 settlement.py record | cmp - receipt.json     # needs Lean 4.36.0; on another machine `machine` and `python` may differ
python3 -m unittest -v test_settlement
```

## One payment on one page

`python3 view.py` shows a payment from the permission to the delivery, and what each step rests on:

```text
permission  simulated   1,000 in all, at most 600 for one invoice
program     not run     no compiled program is part of this payment
invoice     simulated   250 for resource 42: done
transfer    simulated   final, and it fits in all six things
delivery    simulated   handed over once. 750 left in the permission
```

There are four words: `simulated`, `seen on a test network`, `repeated by somebody else` and `not run`. The view works them out. An input that brings its own status is refused, and so is a payment that is not made up, because nothing here can read a real network's answer yet.

## NOT RUN

A payment on any network, a signature check in this folder, ARM64, hosted CI, and a repeat or a review by somebody else.

Before one test payment: a payer's tool that signs exactly the message of the invoice and shows its ID first, state that survives a crash, a second reader of the network, an outside review, and the owner's yes. Before real money: **NO-GO**, and one good test payment would not change that.
