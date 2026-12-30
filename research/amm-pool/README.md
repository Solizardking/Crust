# A pool that holds tokens

A constant-product pool for Solana as a small Rust program, and the page that trades in it. It is meant for **Devnet**.

**Not audited, not formally verified, not for real money.** This follow-up hardens the candidate source and client, but the reported Devnet program still uses the historical artifact. Mainnet is a no-go; public write controls stay disabled until the owner approves independently reviewed requalification.

The other AMM programs of this repository (`examples/amm`, `benchmarks/amm-arena`) keep two numbers and move no tokens. This one moves them. It is written in Rust, because Crust cannot call the token program yet. The proofs of the other programs say nothing about this one.

## On Devnet since 2026-12-30

| | |
|---|---|
| Program | [`86LfvsGXLBti1bwoscppZg2Nn4CfPTGvZPbuNgepxTC3`](https://explorer.solana.com/address/86LfvsGXLBti1bwoscppZg2Nn4CfPTGvZPbuNgepxTC3?cluster=devnet), `7553956ddc93d4280e35f20d1c60c5b5e6b8b48e6ea35a3355bc9605ae02ab23` |
| Who can replace it | the project owner's wallet, [`EVDV9jkJx3E7U2vfsZkKdYjKv7TFBZGUv7ekZQdjnJCe`](https://explorer.solana.com/address/EVDV9jkJx3E7U2vfsZkKdYjKv7TFBZGUv7ekZQdjnJCe?cluster=devnet) |
| Pool | [`DMDx5S4b76G1kM461VU6Gti9gPtfrTvBsmpTHXTMuBtX`](https://explorer.solana.com/address/DMDx5S4b76G1kM461VU6Gti9gPtfrTvBsmpTHXTMuBtX?cluster=devnet), first filled with 100,000 tSOL and 6,000,000 tUSD |
| Tokens | tSOL [`7E3cmmvCHfi63xTBFRkr276U7bUCG7WWVig3e9tPHyTq`](https://explorer.solana.com/address/7E3cmmvCHfi63xTBFRkr276U7bUCG7WWVig3e9tPHyTq?cluster=devnet), tUSD [`3Tvmc4nXrPq1nZ8MdAADLMKpHgVt9ECdogi8dP5wiZQM`](https://explorer.solana.com/address/3Tvmc4nXrPq1nZ8MdAADLMKpHgVt9ECdogi8dP5wiZQM?cluster=devnet). Anybody can mint them, so the price means nothing |

The page made these with a throwaway wallet: test tokens [4Hkz5zfj…](https://explorer.solana.com/tx/4Hkz5zfjCtDMXQjSjt2Jb61k63apJ7mSANppSNw8odpC5zbKcJUr7bVXqCMcsa5uXAfFQCPwev6RxfgbD1xAXcBz?cluster=devnet), swap [3hqL8qfW…](https://explorer.solana.com/tx/3hqL8qfWUqnEKH6e7Kmv3YgVfWVy4LsAS6sMp3uBY8Cky4nRcgmCqffiFbdi3AVzbAZ5BNdBSGkWAc2SpGcMiS8d?cluster=devnet) (quoted and paid 299.08509), swap back [2kh7J2Gw…](https://explorer.solana.com/tx/2kh7J2Gw2Wib2Fbbtj2RR28dmsqX3vYVVEc568kwt742opbRFwFMvRXrh1vEE7iVjsLMq1m2maMmuH1Bq7neB6NS?cluster=devnet), add [4yRvKqCn…](https://explorer.solana.com/tx/4yRvKqCnpp9hBCQPbEXY97fsUYaxC7LmmfQjfyo4b3Ey8bhfQpoX5yUoGRaLzsUPN3gCqjEAJdirN3z8RLoR4tnq?cluster=devnet), remove [46Myb3VV…](https://explorer.solana.com/tx/46Myb3VVsGBHHNdi8p22mgvsc1crC7KjvRFfSMbSh7Lgd9KY7cdBNgG8E5ZrxYefcbGzh2saSXAiXpVLaxeGK2SR?cluster=devnet).

## Rules

All numbers are whole, in the smallest unit of a token. Every division rounds in favour of the pool.

| Call | What happens |
|---|---|
| `0` create | Makes the pool of two mints, its two vaults and the mint of its shares. One pool for a pair |
| `1` add `max_x, max_y, least_shares` | First deposit: `√(x·y) − 1,000` shares. Later: as many shares as both limits allow at the pool's present ratio |
| `2` remove `shares, least_x, least_y` | Burns the shares and pays their part of both tokens |
| `3` swap `amount, least_out` | `net = amount − ⌊amount·3/1000⌋`, `out = ⌊net·reserve_out/(reserve_in + net)⌋`. The fee stays in the pool. The order of the two vaults is the direction |
| `4` test tokens | Only with the feature `test-tokens`: tops up a token account to 1,000 of a test mint whose authority is this program (replenishable, not a wallet/lifetime quota) |

- 1,000 shares always belong to nobody. So the value of a share cannot be pushed up at the cost of the next deposit.
- The pool counts its reserves itself. Tokens sent to a vault by hand change no price, and nobody gets them back.
- Only mints of the SPL Token program are accepted. Token-2022 is refused, because its fees and hooks change amounts.
- There is no owner, no administrator and no pause. Whoever holds the **upgrade key** can replace the program, and with it every rule here.
- A mint with a freeze authority can still have its vault frozen by that authority. The two test tokens have none.

Errors: 101 account, 102 amount, 103 limit, 104 mints, 105 enough test tokens.

## What was checked

| Check | Result |
|---|---|
| Random walks of the compiled program in LiteSVM with the real SPL Token program, compared after each call with a model in Python: every balance, reserve and refusal | 6 walks of 1,000 calls |
| The swap against `benchmarks/amm-arena/oracle.py`, and the page's numbers against the model | 5,000 and 4,000 cases |
| Wrong pools, vaults, mints, owners, signers, programs, lengths; first-deposit attack; gifts; lamports sent ahead | 14 tests |
| Bugs planted in the program to see whether the tests notice | 10 of 10 noticed |
| The real page in Chromium against a private `solana-test-validator`, with a test wallet that signs | 29 of 29 |

A swap costs about 3,900 compute units, of which the token program takes a part; add 16,600, remove 6,000, create 21,900.

**Not run:** real wallet extensions, other browsers, ARM64, fuzzing guided by coverage, an outside review.

## Build and test

```sh
cd research/amm-pool/program
cargo-build-sbf --tools-version v1.58 --arch v3 --features test-tokens   # cargo-build-sbf 4.6.0
sha256sum target/deploy/crust_pool.so                                    # record a new candidate digest

cd .. && pip install -r requirements.txt
# Historical ELF remains tracked only for reproducing the previous receipt.
python -m unittest test_pool
# Fresh candidate: use the independently built local ELF (not the historical file).
CRUST_POOL_CANDIDATE_ELF="$PWD/program/target/deploy/crust_pool.so" python -m unittest test_pool test_pool_hardening
python -m unittest test_setup_guards
node --test test_chain_guards.mjs
```

`setup.py` now requires a fresh candidate ELF plus exact SHA-256. Local operation requires an independently pinned private-validator genesis and rejects known public clusters; Devnet requires the exact official endpoint and explicit flag. It rechecks the network before signing/deployment/sending. Never run it with a public RPC proxy, production credentials or funds. It writes a read-only configuration; enabling writes and changing any deployed program require separate owner approval and evidence.

## The page

`site/amm-swap.html` is the front page of amm.crust.trade; the research console moves to `/research`. The visitor's browser talks to Devnet's public node itself. The server sees no wallet, holds no key and signs nothing. The page defaults to read-only. On a qualified future release the wallet and selected account must support Devnet, the same message is simulated and signed, the Ed25519 signature must verify against that account, and the blockhash must remain current. The page checks canonical PDA derivation, mint owners/authority, vault backing and account layouts. No write controls may be enabled until candidate ELF parity, alias/delta regressions, real-wallet/local browser replay, independent code and Devnet qualification are complete.
