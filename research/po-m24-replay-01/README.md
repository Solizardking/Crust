# PO-M24-REPLAY-01: M24 and M25 on ARM64 Linux

A replay of [M24](../percolator-oracle/m24/README.md) and [M25](../percolator-oracle/m25/README.md) on another processor architecture, for [issue #1237](https://github.com/Solizardking/Crust/issues/1237).

Everything ran with loopback only, with made-up prices and a test key that existed only during a run. Nothing was signed for or sent to a public network. **Devnet and mainnet stay NO-GO.**

## Result

| Check | Result on ARM64 |
|---|---|
| Percolator ELF, built on x86-64 | Same as M24: `f6316ec6…`, 1,456,680 bytes |
| Percolator ELF, built on ARM64, two machines | **Not the same as M24**: `39c68662…` both times, also 1,456,680 bytes |
| M24's `local_run.py` in Agave 4.5.2, two runs with M24's ELF | 27 transactions each: 10 accepted, 17 refused. All follow M24's model. |
| Next to M24's stored run | Same error, fee and compute units for all 23 transactions that do not depend on the clock |
| Restart of the same ledger | 16 watched accounts the same, then one more accepted crank |
| M24's `compare.py`, the new transactions | 27 of 27 the same in LiteSVM: errors, compute units, bytes |
| M24's `compare.py`, M24's own 27 transactions and 36,000 random cranks | `receipt.json` of M24 comes out the same, field by field |
| M24's tests, on its stored receipts and on the new ones | 9 of 9, and 9 of 9 |
| M25's tests on its stored snapshot | 9 of 9 |
| 16 more controls for M25 (`controls.py`) | Every answer as M22's rules say. The status is NO-GO each time. |
| One extra run with the ELF built on ARM64 | The same results as the two runs above |

`receipt.json` has every transaction with its error, fee, compute units, and the digests of the market and portfolio account before and after it.

## Pinned files

There are two ELFs from the same source, and they stay two. Neither hash stands in for the other.

| | Canonical release candidate | Kept as a separate result |
|---|---|---|
| Built on | x86-64 | ARM64, on two machines |
| SHA-256 | `f6316ec6b4d5c1d57c7ac109aaf49be33fd56539bf02d6ed5be21be528345a8c` | `39c68662d4bd8702cf1a81a3412dba6c36795a4fb250fb10608cdd81cd5ab283` |
| Size | 1,456,680 bytes | 1,456,680 bytes |
| Used in | `run-1` and `run-2` | `run-arm64-elf` only |

Both come from `percolator-prog` at `121d73ae4320e5539832b96e4b8eb1d0f6c7965d`, its `Cargo.lock`, cargo-build-sbf 4.6.0 and platform tools v1.52. The canonical one is the file that M24 pins. To make it again, build on x86-64 Linux. `receipt.json` holds it as `expected_elf`, and `report.py` refuses evidence in which the two main runs used another file.

"Release candidate" only says which file to compare with. It is not an approval to deploy.

## Findings

**1. The ELF depends on the machine that builds it.** The source, `Cargo.lock`, cargo-build-sbf 4.6.0 and platform tools v1.52 were the same. The compiler inside the platform tools is another program on each architecture (`host: x86_64` and `host: aarch64`). It is an open question which part of the build causes it. What differs, from `evidence/elf-difference.json`:

- 6,999 bytes. The read-only data and the symbols are the same.
- 2,346 of 179,498 instructions. For 761 of them only the target of a call differs.
- The other 1,585 are in three regions. Two regions hold exactly the same instructions in another order. In the third, 2 instructions have no twin.

This looks like functions that changed places. It is not a proof that both files do the same. For anyone who checks a deployed program: a build on ARM64 will not give M24's hash.

**2. M24 refuses the ARM64 build, and that is right.** Its hash is not in M24's list, see `evidence/run-arm64-elf/m24-refusal.log`. For the extra run, `other_elf.py` adds the hash in memory. No file of M24 was changed. That run is a supplement, the two others are the replay.

**3. M24's list of requirements is not complete.** Its scripts also need `cryptography`, through M12. Version 50.0.0 from M12's README works.

**4. There is no ARM64 Linux release of Agave 4.5.2.** The validator was built from `cc3309b573fc46ea7e5beece3bcfb2b455cf3599` and is not the file that M24 used. Its hash is not a fixed point either: an earlier build of mine in another folder gave `aeeee7c2…` instead of `5bec1e00…`.

**5. The last transactions depend on the clock.** M24 needed 4 cranks to catch up, and so did these runs, but at other slots. So their compute units differ a little (446,065 and 446,069, for example). In LiteSVM, at the same slots, they are the same.

## Machine

GitHub-hosted `ubuntu-24.04-arm`: Neoverse-N2, 4 processors, Ubuntu 24.04.5, Python 3.13.18. The replay ran in [this workflow run](https://github.com/webski101/Crust/actions/runs/52879246845), and `runner.yml` is its workflow. Each of the three runs had its own machine and ledger.

M24 warns that the faucet of the test validator listens on all interfaces. So the validator ran in a network namespace where only `lo` exists. `replay.py` stops if there is another interface, or if it can reach an address outside.

## Check it

Python 3.13, nothing to install:

```sh
python -B research/po-m24-replay-01/report.py                                  # the receipt and SHA256SUMS fit the evidence
python -B -m unittest discover -s research/po-m24-replay-01 -p "test_*.py"     # also changes the evidence and expects a refusal
```

## Run it again

Copy `runner.yml` to `.github/workflows/` on a branch of a public fork and change the branch name in it. It took about 15 minutes. By hand, on ARM64 Linux with the packages from `runner.yml` and `requirements.txt`:

```sh
cd research/po-m24-replay-01
python -B replay.py elf --work NEW/ELF --evidence OUT --name elf-arm64-a       # once on x86-64 too, for M24's exact file
python -B replay.py agave --work NEW/AGAVE --evidence OUT
python -B replay.py sources --work NEW/SOURCES
sudo unshare --net ...                                                         # as in runner.yml
python -B replay.py run --work NEW/SOURCES --elf ELF --validator VALIDATOR --evidence OUT --name run-1
```

## What this does not show

- A real or authenticated price. The price accounts were put into the first block by M24's test. M25 was only read from its stored snapshot, so nothing here is a new observation of Devnet.
- Anything beyond M24's fixture: one market with one asset, an empty portfolio, no trades, no liquidation.
- That M24's model is right where the program and the model could be wrong together. The replay uses M24's own scripts, model and LiteSVM version.
- M24's comparison with the M12 and M13 scripts. It was not run again.
- The raw ledgers and binaries are not included. Their SHA-256 values are in the evidence.

Written with AI help (Claude Code), directed and signed off by [@webski101](https://github.com/webski101). No independent review yet. Apache-2.0, like the open source part of Crust.
