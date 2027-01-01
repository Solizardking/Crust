# M2 proof bridge: model and exact sBPF scalar example

This isolated educational experiment is not a complete array/record lowering. The fixed-byte-array host feature of #1033 and this proof experiment are separate. The sBPF canary uses three existing scalar account fields, not the new `[u8; N]` type. The source describes an inert fictional label, no asset operations. No live data, signing, deployment or real funds.

- `FixedArrayModel.lean`: independent mathematical immutable array model, three kernel-checked theorems (two axiom-free; extensionality uses Quot.sound). This proves the listed mathematical statements only, not compiler correctness or correspondence.
- `inert_label.crust`: scalar record example compiled by the existing sBPF backend on base `8fdf4a189479780afd08364ab29a29ede780ae99` with Crust 0.1.0 / compiler SHA `b1eef74c507092b239e5efc691868be360a9d2f5381a7f3ec807530655e41583`. The compiled artifact and proof receipt are included for inspection.
- Exact ELF: 568 bytes, SHA-256 `fe9629e107ae8de1871422ce2efca7eb86da085ef1932afd495e2d31a70f9c99`. Z3 5.5.0 proved four written rules on the exact compiled bytes (26 paths, 313 queries). Two fresh compilations produced identical bytes and proof receipts except wall-clock time.

## Replay

Use the pinned compiler checkout and Lean 4.36.0. Copy the two sources to a local directory and from that checkout run:

    lean /path/to/FixedArrayModel.lean
    ./crust program /path/to/inert_label.crust --out-dir /tmp/crust-label --json
    sha256sum /tmp/crust-label/inert_label.so

Compare the exact SHA-256 and the scoped proof receipt, ignoring only elapsed time. The proof relies on the existing sBPF semantics, solver and loader assumptions named in the receipt. No claim of unbounded source-to-machine refinement, array codegen correctness or native runtime replay is made. Independent re-execution, actual typed-array/record lowering and correspondence proof remain separate gates.
