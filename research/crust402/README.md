# Crust402: payments that an agent can be allowed, and that can be checked

**Test only.** No money, no wallet, no signature, no network. Nothing here is deployed or reviewed by somebody else.

An agent wants a paid report from a service. Crust402 is about the questions around that payment: did the owner allow it, is it the right price for the right service, was it paid only once, and does the
receipt belong to exactly the thing that was handed over?

```bash
cd research/crust402
python crust402.py demo
```

```text
refused  The service is asked for report 42 before it was paid: no receipt for exactly this quote
done     Pay 250 for report 42
done     Hand over report 42
refused  Pay for the same quote again: this quote or this transfer was used before
refused  Pay 900 for report 43: more than one payment may be
```

## What is proved

The payer sets a permission once: which service, which asset, how much at most in one payment, how much in all, and until when. [`Crust402.lean`](Crust402.lean) then proves for **every** run, in whatever
order an agent asks for payments and deliveries:

| Theorem | In words |
|---|---|
| `all_money_stays` | What the payer loses, the service gets. Nothing appears or is lost |
| `never_over_the_permission` | All payments together never pass the limit |
| `one_receipt_for_one_quote` | Two receipts with the same quote number are the same receipt |
| `delivered_was_paid` | What was handed over has a receipt for exactly that quote: same service, asset, price, thing and time limit, paid in full |
| `stage_never_goes_back` | Asked, paid, delivered. A quote never goes back |
| `refusal_changes_nothing` | A refused step leaves everything as it was |
| `settlement_model_agrees` | Every payment that is accepted here is also accepted by the older [settlement model](../../docs/x402-settlement.md), with the same list of used numbers |
| `money_after` | The older [policy model](../../native/PaymentPolicy.lean) moves the money, and really does |
| `always` | All of that holds together after every run. The others follow from it |
| `the_story` | A small run that pays and delivers, so the theorems are not about nothing |

Lean 4.36.0, without `sorry` and without new axioms (only `propext`, `Classical.choice`, `Quot.sound`).

**A model is not a program.** These theorems are about numbers on paper. To narrow that gap, the simulator [`crust402.py`](crust402.py) and Lean itself walk through the same 400 random runs: 16,000 events, every
answer and every balance the same, and all 14 reasons to refuse came up. 17 wrong rules were put into the simulator one at a time, and each was noticed. That is a test, not a proof about the Python code.

The step after the payment, which transfer really paid which invoice, has its own model in [`settlement`](settlement/README.md).

## What Crust has on x402

[`evidence.json`](evidence.json) lists every piece with its files, hashes, checker, assumptions and limits. `python evidence.py` checks that it still matches. All of it was run by its author.

| | Kind | Result |
|---|---|---|
| A whole run keeps to the permission | Lean model | 10 theorems: all money stays, never over the permission, one receipt for one quote, a delivery was paid, no step goes back. |
| The simulator answers like the Lean model | Run locally | 16,000 events in 400 random runs, 0 different, every one of the 14 reasons to refuse seen. |
| Hand over only what a final transfer paid | Lean model | 7 theorems: never over the permission, one transfer for one invoice, nothing handed over without a fitting final transfer, money not released while the transfer can still arrive. |
| The gate in Python answers like Lean | Run locally | 16,000 events in 400 random runs, 0 different, every one of the 15 reasons to refuse seen. |
| Escrow and exact payment, one step each | Lean model | An escrow pays out exactly what it holds, a payment number works once, a refund only after the time limit. |
| One payment against an allowance | Lean model | A payment keeps the money and never raises the allowance, and a failed one changes nothing. |
| The compiled escrow release | These exact bytes | 8/8 rules proved, and the 6,776 bytes follow them on all 59 paths. |
| The same program, run | Run locally | 22 of 22 cases in litesvm 0.18.4, with the real SPL Token program. |
| Rust and TypeScript pack the same bytes | Run locally | The generated clients agree on the release instruction. |

Not done. Nothing may be concluded about these:

| | What it needs |
|---|---|
| A program on Devnet or Mainnet | The other four instructions, an outside review, and the owner's yes |
| A payment with a real x402 service | A legal and security review, and the owner's yes |
| Who signed a payment | A reviewed signature check, joined to the model |
| A receipt made from a real transfer | Authenticated chain data, not an answer of one server |
| One genuine payment on a test network | A payer's tool that signs the exact invoice, an outside review, and the owner's yes |
| Hiding who paid whom, or how much | A design with reviewed, standard cryptography. Nothing here hides anything |
| All of this on an ARM64 Mac | One run on such a machine |
| A review by somebody else | A volunteer with time |

## Next to the public x402 standard

Read on January 1, 2027, in the public repository ([protocol, version 2](https://github.com/coinbase/x402/blob/main/specs/x402-specification-v2.md), [exact scheme on Solana](https://github.com/coinbase/x402/blob/main/specs/schemes/exact/scheme_exact_svm.md),
Apache-2.0). Nothing was copied, and there is no affiliation.

| | x402 version 2 | Crust402 |
|---|---|---|
| Price, asset, who is paid | `amount`, `asset`, `payTo` | the same three, compared exactly |
| What is bought | `resource` | the receipt is tied to it |
| How much an agent may spend in all | "Client-side budget management" is out of scope | **the permission, and it is what the proof is about** |
| Paying more than the price | the Solana scheme tolerates it | refused |
| Number of a quote | none in the message itself | a number in `extra`, used once |
| Signature | part of the payment | none here. "The payer agreed" is a yes or no that the model is given |

`crust402.py` writes its quote as an x402 version 2 message on a network called `crust402:simulation`, which does not exist, and refuses every other network.

## What "private" would need

Nothing here hides anything. An ordinary payment on Solana shows who paid, who was paid, how much and when, to everybody. To change that is a goal, and it needs reviewed, standard cryptography, a written
list of who can still see what, and an outside review. Crust402 has none of these yet and makes no claim about it. It builds no cryptography of its own.

## For agents

[`mcp_preview.py`](mcp_preview.py) is a local MCP server with four read-only tools. They are not in the hosted list.

| Tool | Gives |
|---|---|
| `crust402_list` | every piece of evidence in one line |
| `crust402_evidence` | one piece with its hashes, worked out at that moment |
| `crust402_example` | the story above, step by step |
| `crust402_preview` | would these made-up numbers fit a permission? |

None of them pays, signs, sends, runs a proof, takes a path or opens an address.

## Check it

```bash
cd research/crust402
python -m unittest -v test_crust402                     # with Lean 4.36.0 it asks Lean again, without it that one test is skipped
python crust402.py record > /tmp/c402.json && cmp /tmp/c402.json receipt.json        # only `machine` and `python` may differ
python evidence.py
```

## Before any of this meets real money

1. Somebody else repeats the checks, and reviews the theorems as statements.
2. The other four escrow instructions get programs, proofs about their bytes, and tests.
3. A reviewed signature check says who agreed. Until then "agreed" is only an input.
4. Receipts come from authenticated chain data.
5. Licenses and terms of every outside service are read, and a security review is done.
6. The owner says yes. Nothing in this folder can pay, and that stays so.
