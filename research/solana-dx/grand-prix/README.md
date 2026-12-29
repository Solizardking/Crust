# Developer Experience Grand Prix — M0

This workstream follows #891. It is offline educational research; no new bounty, external affiliation, network use, deployed program, trading, oracle authenticity, or production assurance is claimed.

## Tracks and current evidence

1. Independent replay of the #891 developer templates: independent fresh compiler proof and ordinary VM replay completed on 4/4 template sources. 32/32 written rules, 429 paths, 8,684 solver queries, 22 matched local transactions (11 per lane), four previously generated TypeScript smoke tests passed. Existing wrapper artifacts matched fresh direct builds. No new wrapper creation in the read-only reviewer environment. Blood full 1,000-row receipt independently recalculated; all five reference ELFs rebuilt and matched both recorded hashes, 1,000 fresh reference VM cases matched the recorded outcomes and both CU columns. The independent reviewer did not rerun the Blood compiler itself. See the parent PR for historical and fresh measurements.

2. Anchor comparison: the frozen 105-call Arena rematch is already recorded in #891. The new `anchor_models.rs` is an unbuilt educational starting point for additional accounting templates. It is not a complete or equivalent escrow, swap or lending market benchmark; it needs full state transitions, IDL, local harness, same semantics, pinned compiler/dependency lock, and independent review before measuring. The actual Anchor toolchain is absent on this host. Do not compare this code's counts/size with the SOL-transferring Crust escrow. [Anchor constraint reference](https://www.anchor-lang.com/docs/references/account-constraints).

3. SDK: `sdk_examples.py` provides one local unsigned example checking token-escrow IDL program metadata and existing vault authority against solders' canonical PDA helper. Output in `sdk-receipt.json`. It does not implement arbitrary CPI, token or on-chain account constraints. Extend the existing SDK rather than replacing it; group future changes by supported ABI and validate each separately. `price_fixture.py` provides a Pyth-shaped fictional record adapter preserving mantissa, exponent and confidence in exact integer units, refusing unavailable data and explicitly marking all output unverified. Three Python unit tests passed, including 19 valid exponent values. It does not parse or authenticate a real provider account. [Pyth documentation](https://docs.pyth.network/pro/use-prices-on-blockchain/solana).

4. Blood-hosted compiler: `scalar_extension.crust` is an additional positive, bounded scalar expression; on 200 matched inputs / 400 local VM executions both builds matched each other and exact integer reference results. 1,544 B byte-identical ELF and 36 CU. This extends the **evaluated** shared subset, not the language backend itself. Receipt in `scalar-receipt.json`. Subsequent compiler port should start with well-scoped typed local functions and source/IDL support, independently validate any changed compiler and report unsupported constructs. No private source or compiler binary published.

## Evidence contract wiring (#896)

`evidence_contract.py` is the executable form of the qualification / evidence contract proposed in #896 (`docs/dx-grand-prix.md`, branch `grand-prix/benchmark-contract`). It defines the canonical workload identities (the contract table's positive cases and negative controls for escrow, AMM and fictional lending, plus the remaining #891 starter template), the required evidence fields per workload and implementation, and a fail-closed validator: a missing field, a tampered CU summary, or a workload identity that does not match the canonical case set rejects the record, with every reason named.

Wired in:

- `../runtime_replay.py` runs the full canonical case set for each workload on a fresh local VM (including the negative controls; rejections must leave modeled state unchanged), emits the evidence record automatically — source revision, compiler / runtime versions, build and replay commands, fixture hash, ELF SHA-256 and byte length, raw per-case CU with expected / actual outputs, logs, pre/post state, CU summary, DX timing, SDK gates, Blood parity, proof scope, independent-replay status — and validates it before writing any receipt. A rejected record means no receipt is written and the run exits non-zero.
- `sdk_examples.py` emits the SDK gate block in contract shape (PDA measured against solders; CPI / SPL / offline-Pyth marked `not_run` with reasons) and validates it before writing `sdk-receipt.json`.

Honesty markers, per the contract: human DX timing fields are `not_run` (never invented from CI duration; only the machine-measured wrapper build time is recorded, as `setup_seconds`). Blood has no sBPF program target, so Blood parity for these account-program workloads is `not_applicable` with a reason — no Blood CU figure is ever attached to a program workload; the Blood scalar-subset comparison keeps its own receipt in `../blood-common.py`. A workload with any not-applicable case (AMM: the pinned template has no y-to-x swap; fictional lending: the book has no price input) is marked non-comparable rather than ranked. Independent replay is `not_run` until a reviewer distinct from the author reruns the exact head.

Validate any emitted record with:

```sh
python3 research/solana-dx/grand-prix/evidence_contract.py validate <evidence.json>
```

## Next release gates

- Anchor: build locally under an exact pinned toolchain with identical account state, outputs, message shape and log policy. Record full code, ABI, ELF hashes, matching outcomes and CU; take measurements of time to first successful compile, first proof and test separately.
- SDK: use the native language's existing account types and attach clear diagnostics; scope new general PDA/CPI and SPL support to documented local fixtures with matching independent implementations. Do not imply checking a mock oracle record establishes its authenticity.
- Blood: keep the original compiler and source-license boundaries. Add one real supported feature at a time and check common scalar output parity plus ordinary local execution.
- Independent reviewer reruns from a clean exact head; verify hosted CI status, evidence scope, and no production deployment claims.

No production readiness certification. No payout or funding changes. AI-assisted.