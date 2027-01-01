# One look at public data, and what each answer is worth

Ask a Solana server who holds a token, and it gives you a list. Is somebody missing? You cannot see that from the list. **Here the mint's own supply gives it away, and the rule is proved in Lean.**

```text
Devnet, read only, recorded 2027-01-01 15:39:42 UTC from api.devnet.solana.com. Not live.

recomputed   Holders, test dollars of our Percolator market       all 3 holders are here
recomputed   Holders, first test token of our swap pool           all 3 holders are here
recomputed   Holders, second test token of our swap pool          all 3 holders are here
recomputed   Transactions of one block                            7 signatures of 6 transactions are valid, 0 are not
observed     Result and place of that block                       only the server says it
unsupported  Finality                                             a certificate with the stakes of that epoch is needed, and this server gives none
```

It puts together parts that exist already: crustDAS reads the accounts, the observer checks the transactions, and one screen says what was told, what was worked out again and what nobody can say. It needs no key and sends nothing.

## The rule

The token program keeps a mint's supply equal to the sum of all balances. So:

| The list adds up to | We may say |
|---|---|
| the supply | everybody else holds nothing |
| less | whoever is missing holds at most the difference, also all of them together |
| more | something in the list is not a real account of this mint |
| an account is in it twice, the mint changed while we looked, a Token-2022 mint, wrapped SOL | unknown |

`Holders.lean` proves the first three for lists of any length, and that the difference is the best possible bound. It uses only `propext`, `Classical.choice` and `Quot.sound`. Without "counted once" the rule is false, and a small example there shows it.

**What the proof assumes:** the supply and the balances are the chain's own, from one moment, and the token program keeps its sum. A server that changes the supply *and* the list together is not caught.

crustDAS can already prove that nothing was left out of *its index*. It says itself that it cannot see an account that the index never had. For a mint like these, this rule sees it.

## Our decoder beside the server's

`compare` takes token accounts out of new blocks, reads the raw bytes, decodes them with crustDAS and compares every field with the server's own reading. It reads the bytes twice, and drops an account that changed in between. Addresses are not kept.

| January 1, 2027 | Accounts compared | Different | Left out, and why |
|---|---:|---:|---|
| Mainnet | 3,187 | 0 | 494 changed while we looked, 319 were gone or not token accounts |
| Devnet | 580 | 0 | 20 changed while we looked |

The totals are in `compare-mainnet.json` and `compare-devnet.json`.

Extensions such as `TransferHook` or `ConfidentialTransferMint` are named but not read. We compare how many there are, not what is in them. One server gave both readings, so this tests our decoder and not the server.

## Two lookups against an older receipt

`lookup.py` asks for one asset and for the transaction that made it: our first Proof Passport card on Devnet. It compares both with the [receipt](../../passport-nft/evidence/devnet-mint.json) from the day before.

| Asked on January 1, 2027 | Answer |
|---|---|
| The asset today | recomputed: the same bytes and the same program as in the receipt |
| The transaction | recomputed: the same bytes as in the receipt, and both signatures are valid |
| Its slot and result | observed: only the server says it |
| Finality | unsupported |

If the server has nothing, the answer is "unsupported", not "it does not exist".

## Repeat it

```bash
python3 -m pip install solders==0.29.0
cd research/crust-client/look
python3 look.py check recording.json | cmp - receipt.json
python3 look.py screen recording.json
python3 lookup.py check lookup.json | cmp - lookup-receipt.json
python3 -m unittest test_look
```

The tests need Lean 4.36.0. They compare 4,003 lists with the answers of the Lean definition itself. A new recording: `python3 look.py record NEW.json`.

## What this does not show

- **Nothing here is shown to be final.** No finality certificate was checked, and no row can say otherwise. `final` is always `false`.
- The server could leave transactions out of the block. We see only that the signatures of those it gave are right.
- The proof is about lists of numbers, not about this Python program. 4,003 equal answers are a test.
- Not run: ARM64, hosted checks, a second server, a repeat by somebody else.

## Proposed for agents, not built

One read-only tool, `client_look`, that gives back `receipt.json` with its four status words, the slot, the time and the sentence about finality. It would read only committed receipts: no address, server or URL from the caller, and no way to send or sign. It needs a review and the owner's yes before it is hosted.
