# Crust × Blood Solana IDL lab (M0)

Experimental, offline collaboration proposal inspired by [emberet/blood-solana](https://github.com/emberet/blood-solana) v0.3.1 (MIT). Independent projects; no endorsement or partnership is claimed. The public SDK advertises Blood 0.0.23; this initial experiment uses the already-pinned Blood 0.0.22 VM. It does **not** use or vendor upstream Blood Solana code. No wallet, key, network, signing, transaction assembly or deployment.

## Run the proof and fixture

From repository root (Python with Z3 5.5.0 and solders 0.29.0, Blood 0.0.22):

```sh
python3 crust program examples/programs/escrow.crust --out-dir /tmp/crust-idl-build
python3 research/blood-idl/generate.py /tmp/crust-idl-build/escrow.idl.json /tmp/crust-idl-generated.blood
cmp /tmp/crust-idl-generated.blood research/blood-idl/generated.blood
python3 research/blood-idl/check.py --repo .
(cd research/blood-idl && python3 -m unittest test_generate && blood test --engine vm)
```

The generator covers only instruction data for `u64` and `pubkey` arguments using Anchor-style eight-byte instruction discriminators; it does not generate account metas, PDA derivation, account decoders, transactions or RPC. The three source SDK fixture files remain authoritative and are not copied. The checker compares only successful saved local instruction fixtures, account layouts and the SDK PDA results with solders. Blood VM tests exercise generated escrow data, the two argument-free instructions and integer boundaries; the concrete open sample is separately compared with Crust's Python SDK. These are compatibility tests, not a proof of the Blood encoder. The separate escrow proof receipt covers the compiled Crust example's written rules only.

## Results (Dec 27, 2026)

- Blood 0.0.22 VM: 3/3 tests; generator unit tests 8/8.
- Seven successful saved instructions matched bytes and ordered account metas, 3 account decodes and 3 PDAs matched (solders 0.29.0). No fresh SVM replay in this lane. See `receipt.json`.
- Fresh escrow build on Crust checkout `24d6d5b864a57b9c7d0886ad132be549dad73ea9`: 4,656-byte ELF, 9/9 written rules, 163 paths and 4,229 queries, Z3 5.5.0. Source and SDK/vector Git blobs match main at review time. See `escrow.proof.json`; the proof is not a whole-system audit.

## Proposed track

- IDL-01: versioned schema and deterministic canonical byte layouts, strict unsupported-type reporting, golden fixtures and schema compatibility.
- IDL-02: generate typed clients for Blood, Rust, and TypeScript from a single IDL; compare unsigned instruction bytes and ordered account metadata. Extend beyond this limited encoder only after tests.
- IDL-03: bounded PDA/account layout conformance with solders and the upstream Blood core; record exact pins and no network capabilities.
- IDL-04: fictional local escrow example from generated clients, independent LiteSVM replay and exact ELF/IDL/proof hashes. No deployment.
- IDL-05: pin Blood 0.0.23 and blood-solana v0.3.1 after checking toolchain provenance; matched codec microbenchmarks on identical public synthetic corpus; report hardware, repetitions, p50/p90, byte equality and unsupported cases. No speed claim until measured.

No rewards or assignments committed here. Proposed fellowship contribution, not an activated bounty.
