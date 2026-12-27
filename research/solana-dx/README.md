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

Local M0 smoke results (Python and Node 24.24.0; checkout base 24d6d5b, key compiler/CLI blobs matched main d801cae): four of four compile-only builds and generated TypeScript smoke tests succeeded. Existing output directory was refused. Z3 not installed; proofs, VM replay, CU and Blood build not run. No comparison with Anchor measured. See receipt.json for artifact sizes and hashes. The wrapper invokes the existing CLI and does not modify code generation or emitted ELF. The actual equality of CU with a direct build is a future measured gate.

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
