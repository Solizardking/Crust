# M30: the gate, a populated market and passports

What this adds to the policy in [README.md](README.md): a compiled two-source gate, runs of a market with positions in it, and passports that
can be derived again. Everything here is local or read-only. Nothing is deployed, and the gate feeds no market.
**For mainnet the answer is NO-GO**; the reasons are below.

## `gate/`: two sources, in compiled code

`two_sources.crust` with its adapter `sources_gate.py` compiles to 3,160 bytes (`69bf1ef6…55b4`). It reads the clock from the runtime and accepts
one price from Pyth and Chainlink SOL/USD accounts only if both have the exact address, owner and layout, both are at most 30 seconds old, each is
newer than the last one accepted **from that source**, Pyth's confidence is within 0.5%, and the two are at most 1% apart.

| Check | Result | Evidence |
|---|---|---|
| Lean 4.36.0, about the policy source | 2 of 2 theorems, standard axioms | `lean.json` |
| z3, about the exact bytes, for every input | proved: 73 exits, 2 accepting | `proof.json` |
| LiteSVM against a separately written model | 6,000 random calls and every named case, 0 differences | `receipt.json` |
| Agave 4.5.2 bank, one process | 110 calls, 0 differences; error and compute units as in LiteSVM | `agave-receipt.json` |
| Accepted call | 529 compute units (the most in the random calls: 530) | `receipt.json` |

z3 also proved or refuted copies of the gate with one instruction changed. Of 262 copies, 233 were refuted and 2 stayed undecided. The other 27
still give the right answer for every input: they touch checks that another check repeats.

**Real accounts** (`mainnet.json`: 100 reads in 595 seconds from one public RPC server, none missed):

| | Pyth | Chainlink |
|---|---|---|
| Age, middle value | 27 s | 90 s |
| Oldest | 52 s | 182 s |
| Reads at most 30 s old | 57 | 14 |

Both were fresh in 8 of the 100 reads, and 3 prices were accepted. This pair is too slow for a market with a 30-second rule. The rule stays.

**A gap in the policy of #1351.** `policy_ref.py` keeps one time for both sources, the older of the two. The newer source can therefore be used again
with the same report. `test_a_report_is_used_once` shows it: the policy accepts, the gate refuses with 7209.

## `market/`: positions, funding, liquidation, settlement

`market_replay.py` runs M27's exact program (`0b123066…8e63`) with two traders and compares it with `market_model.py` after every call: price,
target, both sides' indices, open units, and each trader's units, deposit, gain, funding, cover and margin. The model is separate code, but its rules
were learned by reading and running the program. It shows that we understand what the program does, not that the program is right.

| Check | Result |
|---|---|
| 1,200 made-up price paths | 0 differences; 6 paths were stopped when a loss passed the deposit |
| Calls in them | 6,990 market steps, 23,136 account checks, 458 liquidations, 12,615 refusals |
| Paths with funding | 603 |
| From open to withdrawal, price up 70% | 3 liquidations, both sides withdrew all, 4 millionths of a token left in the vault |
| Same market in an Agave 4.5.2 bank | 3 markets, 165 calls: errors, fees, compute units and all account bytes the same |

Two things we learned matter for the live test market:

1. **Its funding is always zero.** It was opened with a funding cap of 0, and we read the same 0 from Devnet. The funding tests here use a cap of 1000.
2. **An account can be checked or liquidated only in a slot in which a new report arrived.** One slot later the program answers with error 22. This is a
   rule of the program and not a bug, but a keeper that only moves the market never liquidates anyone. It has to check the accounts in that same slot.

When nobody checks the accounts in time and the loss passes the deposit, the winner gets the loser's whole deposit and no more. This is one
observed run and not part of the model.

## `passport/`: one passport for each accepted price and each step

`passports.json` holds 45 passports in the format of #1353: 3 prices and 42 steps of the local market. Each step names the accounts' digest before and
after it. #1353's validator checks the shape and the passport's own digest, so it accepts a well-formed passport with invented results.
`passports.py check` compiles and runs everything again and accepts only what comes out the same.

`strict.py` is for a page or a client, which cannot run anything. It accepts only the programs, sources, claims and limits that it lists, and
refuses a missing or unknown field, a typed hash such as `aaaa…`, a wrong confidence flag, a price older than 30 seconds, and steps that do not
follow from one another. All 45 passports pass. Both samples of #1353 are refused; their policy hashes are 64 times one letter. What it cannot
see is listed in `test_strict.py`: compute units, slots, account digests and the like need `passports.py check`.

Prices are `reference_only`. A step is `verified_scoped` only if the model covers it, and its cluster is always `localnet`. No passport is published.

## Run it

```bash
python research/percolator-oracle/m30/gate/gate_replay.py
```

```bash
M27_ELF=PATH/TO/percolator_prog.so python -m unittest research/percolator-oracle/m30/test_evidence.py -v
```

```bash
python research/percolator-oracle/m30/passport/passports.py check PATH/TO/percolator_prog.so research/percolator-oracle/m30/passport/passports.json
```

```bash
python research/percolator-oracle/m30/passport/strict.py research/percolator-oracle/m30/passport/passports.json
```

```bash
(cd research/percolator-oracle/m30 && python -m unittest test_strict -v)
```

Without `M27_ELF`, 4 of the 11 tests are skipped. `gate/prove.py` repeats the proof. The Agave runs need the program in `research/cv14/m4/agave`.

## Not shown here

- Pyth's and Chainlink's signers are not authenticated. The gate trusts the owner program of each account. One server gave the recording, without proof.
- Chainlink states no confidence, so only Pyth's is checked.
- The compiler, the runtime's input layout and the system calls are not proved. The Percolator program is not proved.
- The gate is not connected to a market. That would change the market program and needs its own review.
- More than two traders, several assets, insurance payouts and fees above zero are not tested.
- All runs are by the author, on x86-64. ARM64: NOT RUN. Independent review: open.
