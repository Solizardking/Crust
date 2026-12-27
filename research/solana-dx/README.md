# Crust Solana developer experience M0

Goal: Anchor-class developer ergonomics, native Crust output without an additional framework-wide on-chain runtime, and optional independent compiler cross-checks using Blood. No superiority or zero-overhead claim until measured on matched workloads. Research preview, no deployment or real assets.

## Working now

Use the local quickstart to create a project, build (proof by default), generate ABI-derived TypeScript/Rust/CPI client files, and run the generated TypeScript smoke test. Python 3.10+, Node 22.18+, installed Crust prerequisites, Z3 for default proving. From the checkout:

```sh
python3 research/solana-dx/quickstart.py starter /tmp/my-crust-project
python3 research/solana-dx/quickstart.py escrow /tmp/my-escrow
python3 research/solana-dx/quickstart.py swap /tmp/my-swap
python3 research/solana-dx/quickstart.py lending /tmp/my-lending
```

Paths must not exist. It never signs or deploys. `--compile-only` explicitly skips proof; generated client smoke testing is not VM runtime testing. The lending template models fictional units in one bookkeeping record, not a real lending market. Neither the swap accounting template nor the lending book transfers assets. The escrow source is a local educational example only, unaudited.

Local M0 smoke results (Python and Node 24.24.0; checkout base 24d6d5b, key compiler/CLI blobs matched main d801cae): four of four compile-only builds and generated TypeScript smoke tests succeeded. Existing output directory was refused. The initial compile-only run had no Z3 or runtime replay. See receipt.json for that historical snapshot. A subsequent matched local LiteSVM run, below, independently proved and exercised all four examples; no Blood or Anchor comparison was run. The wrapper invokes the existing CLI and does not modify code generation.

## Existing foundations and next work

| Feature | Existing | Next gate |
| --- | --- | --- |
| Declarative account validation | [Program parameters, typed accounts, signer/writable and token checks](../../docs/write-a-program.md) | Unify account constraint diagnostics and preserve all checks with reproducible ordinary fixtures |
| PDA/CPI | Dedicated native PDA/CPI target and vault helpers; generated no_std CPI client | General program-level declarative accounts and documented invocation APIs, scoped local compatibility and proof assumptions |
| SPL Token | Token-account declarations, token escrow and SDK authority helper | Expand typed helper surface with local test matrices and exact ABI parity; Token-2022 separately scoped |
| Pyth | No general supported SDK price adapter confirmed | Document official pinned interface, mock benign fictional price records, unit/scale/freshness handling and explicit unknown outcomes; no live oracle integration claimed |
| CLI | Existing new/program/client-gen; M0 wrapper | First-class CLI workflow, real runtime test stage, isolated fixtures, clean-checkout installer onboarding |
| Reference apps | Existing escrow and swap model; M0 fictional lending bookkeeping | Source, independent receipts, client walkthrough and reliable proof/runtime checks; no live lending/trading/custody |
| Blood | A distinct tested compiler implementation for supported scalar functions | A separately pinned optional compiler comparison on common supported pure code; unsupported program constructs must be reported explicitly, never silently lowered |
| Crust Anything | Existing ten-lane source migration research | Route supported pure translated functions through the common pinned comparison; respect licensing and honest per-body denominators |

Developer acceptance: five independent builders using one command; median setup/build/proof/client times reported separately from VM CU. Measure same input, output, checks, runtime, compiler flags, ELF sizes, and CU distributions against reviewed equivalent local baselines. No reduction of required validation to achieve a number. Publish fail/pass/not-run independently; no claims of complete Anchor or Blood replacement or EdgeNet production readiness.

AI-assisted. Reuses existing Apache-2.0 Crust source and tooling. No third-party code included. No bounty or monetary commitment added.

## M1 local matched runtime results

Run `python3 research/solana-dx/runtime_replay.py --repo . --out /tmp/crust-dx-vm.json` with the pinned Z3 5.5.0 and solders 0.29.0 dependencies plus Node. The wrapper and direct compiler outputs match byte-for-byte for all four examples. Both runs independently prove 32 written rules across four artifacts, and all 11 benign transaction steps match outcome, account state and compute units. The two VM runs have signature verification disabled by the existing local SDK; no live network.

| Fixture | Rules | ELF bytes | Matched CU (wrapper/direct) |
| --- | ---: | ---: | --- |
| Agent budget | 9 | 1,744 | open 217; spend 73 |
| Escrow | 9 | 4,656 | open 1,420; release 135 |
| Swap accounting | 5 | 2,568 | create 211; swap 172 |
| Fictional lending book | 9 | 2,728 | open 203; supply 67; borrow 88; repay 100; withdraw 118 |

Open/create entries include the account-create instruction in the same local transaction. Zero measured CU overhead **relative to the same Crust compiler and these cases**; not an Anchor or Blood comparison or a claim about network fees. See [runtime_receipt.json](runtime_receipt.json). No asset deployment or production assurance.

## M2 fresh Anchor AMM cross-check

Separate workload from M1: replay the pinned Arena Crust and Anchor artifacts with solders 0.29.0 in one runtime. `python3 research/solana-dx/anchor-replay_common.py --repo . --out /tmp/crust-anchor-common.json` produces the [per-call receipt](anchor-receipt.json). Both lanes matched 105/105 frozen ordinary calls against the integer oracle (including accepted/refused outcome, reserves and numeric log output). Anchor-specific error codes and ABI discriminators differ. Across 100 accepted swaps, Crust 295.50 logged mean CU (95.50 non-log) and Anchor 2099.98 logged mean CU (1799.98 non-log); 3,288 B and 102,616 B respectively. Pinned existing binary hashes matched; no Anchor source rebuild in this run. No new boundary or exploit testing, no production claims. Blood is evaluated in a distinct scalar-subset comparison below; there are no new three-way numbers. Earlier dual-compiler evidence is separate from this AMM comparison.

## M3 Blood-hosted Crust scalar common subset

Official Blood 0.0.22 Linux x86-64 archive verified against the upstream SHA-256 and used with Clang 23.1.3; the ten required Crust-in-Blood source files were fetched at the merged compiler revision and checked against their Git blobs. A fresh local compiler produced byte-identical sBPF with the reference Crust backend on five ordinary arithmetic kernels; 200 inputs each, 1,000 matched input pairs / 2,000 VM executions with identical independent integer outputs and CU. Addition 27 CU, multiply 30, divide 27, pro-rata 34, fee 39; both compilers mean 31.4 CU across this balanced corpus. These are local scalar-kernel observations, not a full program or framework race. The Blood-hosted implementation does not yet support the full account-program templates from M1. See [summary](blood-summary.json), [per-input receipt](blood-receipt.json) and [replay harness](blood-common.py). No private compiler source or proprietary binary is included in this public research PR. No claim of beating Blood: exact common-subset parity is the result.

Run with pinned authorized compiler available locally: `python3 research/solana-dx/blood-common.py --repo . --blood-compiler /path/to/crust-blood --out /tmp/blood-crust-comparison.json`.

## M4 independent reproduction (2026-12-27)

Independent reviewer tested exact head `aab9dd502317157a471ecdc674756723799cf0e7` and the existing artifacts with Solders 0.29.0 and Z3 5.5.0. No fresh installs or live network use.

- Four fresh direct compiler outputs and IDLs matched the wrapper artifacts and the committed receipts; 32/32 written rules proved, 429 paths, 8,684 solver queries. Eleven benign steps per lane (22 actual transactions total) matched receipt outcomes, account states and CU; all four existing generated TypeScript smoke tests passed. Wrapper project creation was not rerun in the read-only review environment.
- Anchor and Crust's committed, hash-pinned AMM artifacts ran in the same local VM. All 210 receipt rows (105 per lane) matched oracle states, logged numeric values and CU exactly. Among 100 successful swaps per lane: Crust 295.50 mean logged CU / 95.50 non-log CU, 3,288 B; Anchor 2,099.98 mean logged CU / 1,799.98 non-log CU, 102,616 B. Anchor source rebuild was not performed in the independent review. This is a matched synthetic workload, with different ABI discriminators/error-code conventions, not a whole-framework ranking.
- Blood: all 1,000 receipt rows were independently recalculated and all five fresh reference Crust ELFs matched both recorded compiler hashes. All 1,000 fresh reference VM executions agreed with the integer oracle and both recorded CU columns; 31.4 mean CU. The original Blood-hosted build and runtime run were performed in M3; the reviewer did not recompile Blood or rerun that separate compiler lane. This confirms the recorded common-subset parity, not native Blood or general program support.

Independent review comment: [#891](https://github.com/Solizardking/Crust/pull/891#issuecomment-8130221659). Follow-up Grand Prix master tracking issue [#895](https://github.com/Solizardking/Crust/issues/895), draft benchmark contract [#896](https://github.com/Solizardking/Crust/pull/896) and M0 follow-up draft [#894](https://github.com/Solizardking/Crust/pull/894). This update records existing evidence, not a new test run, deployment, or production-readiness assertion.
