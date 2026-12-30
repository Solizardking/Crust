# M23: who signed the stored price

M22 checks a price account, but not who made the price. M23 takes one real SOL/USD price from Solana mainnet and checks its signatures offline. It reads public data only. Nothing is signed, sent, published or deployed.

Pyth has two products, and this folder keeps them apart.

## Core: the stored price

One transaction wrote the price account that M18 to M22 use. [capture.json](capture.json) holds the signed message from it, the accounts, and the place of the transaction. [evidence.py](evidence.py) checks, without a network:

1. Each signature, with Solana's own secp256k1 program in LiteSVM.
2. The sender of the message, which must be the only one in the receiver's settings.
3. The path from the price to the signed root.
4. That the account holds exactly the signed price.

| Fact from this capture | Value |
|---|---|
| Finalized slot of the accounts | 487,739,774 |
| Transaction | `4smQMgDvKihQ7gQpyFM5rpUKXWBh4VojqRpvZS5CGVtTonL7aQWp8ZvuH73KZoSiVgTiKMM7Bmc79me63v6kg1T3`, slot 487,739,623 |
| Published | Dec 30, 2026 09:11:20 UTC (1798621880) |
| Signers | 3 of 5 |
| Age when it was read | 35 seconds |

**`Full` does not mean two thirds.** The usual Wormhole rule needs 4 of 5 signatures. The program that the receiver uses now, `HDwcJBJXjL9FpJ7UBsYBtaDjsBUhuLCUYoz3zr8SWWaQ`, accepted 3, and the receiver marked the price `Full`. A gate that reads `Full` relies on the rule of that program.

**The age matters for M22.** Its gate takes prices up to 30 seconds old, so it would have refused this one. Pyth's [table](https://docs.pyth.network/pro/sponsored-feeds) says that this feed is updated every 60 seconds, or when the price moves by 0.5%. So the gate must be expected to refuse it regularly in a quiet market. That is the safe answer, but not a usable market. The owner has to choose between a longer limit, own updates, and Pyth Pro.

A stored price is history. `check(capture, now=...)` refuses it after 30 seconds, and no code here moves its time.

## Pro: the key rotation on January 7, 2027

Pyth [announced](https://dev-forum.pyth.network/t/pyth-pro-price-update-signing-key-rotation-jan-7-2027/964) that Pyth Pro starts to sign with a new key at 15:00 UTC. The notice says that users of the Core API are not affected. Users of the official Pro contract do not need to act either: the notice is for systems that check signatures themselves.

| Key | Current | New | In the official program at slot 487,739,774 |
|---|---|---|---|
| Ed25519 | `9gKEEcFzSd1PDYBKWAKZi4Sq4ZCUaVX5oTr8kEjdwsfR` | `8W7MwR5vzbNqPzZ3ez41XXJ9ShUskRpTfZQkbXNBvPc6` | current only |
| ECDSA | `0x26fb61a864c758ae9fba027a96010480658385b9` | `0x35B21bBbeadd1DFf080eDa65335aBE20e35d343b` | current only |

The new key was **not yet** in the program 8 days before the change. Read it again before January 7. Our own code should ask the official program and hold no key and no date of its own. The dates and keys in `evidence.py` only name what the program holds. An unknown key is refused.

No signed Pro message was checked. That needs an API key.

## What is still trusted

| Not checked | Why |
|---|---|
| The accounts, the slot, the clock and the signer set | One public RPC server said so. A second server or our own node must confirm them |
| That the three programs match Pyth's source | Only their hashes are recorded. The rule for 3 of 5 is seen, not read in source |
| That the programs stay the same | One address, `6oXTdojyfDS8m5VtTaYB9xRCxpKGSvKJFndLUPV3V3wT`, can change all three. It also controls the receiver's settings |
| That the price is right | Signatures show who said it, not that it is true |

`https://hermes.pyth.network` answered 401 without a key on Dec 30, 2026. It now needs one, so no Hermes answer is stored here.

## Run it

Python 3.13, `solders` 0.29.0, `pycryptodome` 3.23.0.

```sh
export PYTHONPATH=.:sdk/python
python -m unittest research/percolator-oracle/m23/test_m23.py
python research/percolator-oracle/m23/evidence.py research/percolator-oracle/m23/capture.json
python research/percolator-oracle/m23/capture.py > new.json     # asks a public server, reads only
```

## Sources

- Receiver and message format: `pyth-crosschain` at `22d153271b63d1fd78a5d25ed8f29487ec7bc62b`, and `pythnet-sdk` 2.3.1.
- Pro settings: `pyth-lazer-solana-contract` 0.11.0, SHA-256 `ea3c3aa96a899e42887261ca632bd5b1a1b6a381cb33b4e61a5d92f31c76b28d`.
- [Contract addresses](https://docs.pyth.network/pro/contract-addresses), [Core upgrade](https://docs.pyth.network/pro/pyth-core-upgrade) and the rotation notice, all read on Dec 30, 2026.

No independent review yet. Devnet and mainnet stay **NO-GO**.
