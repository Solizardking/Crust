# The oracle adapter of percolator-lean before and after #464

[percolator-lean](https://github.com/aeyakovenko/percolator-lean) changed the account layout and the first
instruction of its oracle adapter in its change #464 (commit `c1b05746`, parent `081c049c`). This folder builds
both versions from unchanged source, runs them next to each other, and says what the change means for Crust.

We are independent and not affiliated with upstream. Nothing here was sent upstream or to a public network.

## What changed

| | before (`081c049c`) | after (`c1b05746`) |
|---|---|---|
| data of `init` | 101 bytes | 100 bytes: the byte `hybrid` at 84 is gone, `alphaBps` and `maxDevBps` are one byte earlier |
| record | 464 bytes | 456 bytes: `movedAt` at 304 is gone, everything behind it is 8 bytes earlier |
| mark `OADP`, version | the same mark, no version | the same mark, no version |
| "after hours" mode | yes | no |

[`abi.json`](abi.json) has every field of both.

## What we found

Both programs ran in LiteSVM on the same Core (`c1b05746`), with synthetic feeds: 220 cases in
[`receipt.json`](receipt.json).

**1. The removed mode did not fit our 30 seconds.** With `hybrid` on and a limit of 30 s, the old adapter still
gave the market a price when the last publication was 31 s, 60 s, 3,000 s and 30,000 s old, up to 50 slots after the
last change. In both plain and smoothed mode both versions refuse at 31 s (error 300). #464 leaves only those.

**2. Neither version reads a record of the other.** `look`, `crank` and a second `init` are all refused
(`InvalidAccountData`), and the record stays as it was. Of all tried lengths, 98 to 103 bytes of data and 455 to 465
bytes of account, each version takes only its own.

**3. The length is the only thing that tells them apart.** An old record cut to 456 bytes passes the new
program's checks and is read 8 bytes off. `look` writes into it. `crank` then refuses (error 110), because
the DEX in the record is not the market's, and the market's price does not move. So this stops safely, but nobody
should rely on it: records must not be cut or converted.

**4. Two limits add up.** The adapter's limit is in seconds since publication, the market's own in slots since the
last report. A price sent at 30 s can still be traded on until the market's limit ends. One slot later larger
positions are refused (error 106), and closing still works. Both versions do the same. A total of 30 s
needs both limits set for it.

**5. A price may be dated up to 30 s ahead.** Both versions take it, so with a limit of 30 s it is heard for up
to 60 s after it arrived. From 31 s ahead both refuse.

**6. `init` takes a limit from 1 to 9,000 s.** The 30 s are our choice and must be checked by whoever creates or
lists a market.

The smoothed average is the same in both, and the same as one worked out separately in wider numbers (5 settings, 100
prices each). The new version uses 19 to 50 compute units less per step, except for `init` (9 less).

## What Crust should do

- Use new accounts with the new version. Never cut, extend or convert an old record.
- Choose the layout by the program's bytes (its SHA-256), never by the account's length.
- Refuse any market whose adapter has `maxFeedAge` over 30, and count the market's own limit on top.
- The Percolator test on Devnet is another program (the Rust `percolator-prog`) and is not changed by this.

Compared with [#1361](https://github.com/Solizardking/Crust/pull/1361): that is a policy for the Rust program, where
an old price leaves only "reduce". percolator-lean has the same idea in its Core (finding 4), and also lets anybody
wind down a market that got no price for long. Neither policy is a reason to loosen the other.

## Programs

Built with Lean 4.36.0 and Lean-SVM `8393f43f` as pinned by each commit, on Linux x86-64. Every file has the size and
SHA-256 that upstream lists in `programs.json`.

| | `a6c7e9d1` (our earlier pin) | `081c049c` | `c1b05746` |
|---|---|---|---|
| `oracle_adapter.so` | 64,976 `045b7e75…` | 64,976 `3d9febbb…` | 63,808 `28f6d70a…` |
| `ewma_oracle.so` | 51,408 `d8ef5918…` | 51,408 `6cb95ba6…` | the same |
| `propamm.so` | 19,584 `14b7c4ad…` | the same | 19,584 `51367094…` |
| `percolator.so` | | | 260,608 `1c5840cd…` |

What the certifier said of each: lowering, optimization and refinement certified, **read bounds not certified**. A
check in Lean's kernel was **not run** on these bytes, so there is no proof from source to bytes here. Earlier
certificates are for other bytes and do not carry over.

Upstream has moved on: its main (`8935543e`) has other bytes for the EWMA oracle and the reward program. Those are not
covered here.

## Run it

Linux or Mac, with Lean 4.36.0, Rust 1.100.1 and Python 3. About 20 minutes and 3 GB.

```bash
git clone https://github.com/aeyakovenko/percolator-lean
git clone https://github.com/aeyakovenko/lean-svm && git -C lean-svm checkout 8393f43f591e5caf7a0b4e68725d0d231bc7bc44
(cd lean-svm && lake build && lake build lean-svm)
(cd percolator-lean/svm-runner && cargo fetch --locked)
python3 -B ab.py build --upstream percolator-lean --lean-svm lean-svm --work work
python3 -B ab.py try --upstream percolator-lean --work work --out new-receipt.json
```

**Not run:** the kernel check, ARM64, Agave itself, any public network, Chainlink, Switchboard and custom feeds,
upstream's full test suite (only its tests of old prices and of the adapter's rent).

## A note for upstream, not sent

> We rebuilt the adapter before and after #464 from unchanged source on x86-64 and got the bytes in
> `programs.json`. In 220 LiteSVM cases both refuse each other's records and lengths, both refuse at 31 s with a limit
> of 30 s, and the averages are identical. Two small things you may want to write down: the record has no version, so its
> length alone tells the layouts apart (an old record cut to 456 bytes is taken by `look` and refused by `crank` with
> 110), and a Pyth price dated 30 s ahead extends the feed limit by those 30 s. We did not run the kernel check.
