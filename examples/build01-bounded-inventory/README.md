# BUILD-01: Bounded inventory counter

Original native `.crust` program for issue #725 (BUILD-01, 0.25 SOL on
documented acceptance, deadline January 6, 2027). Activated for
`tribunshitpost` by the maintainer on 2026-12-26 (comment 8103310868);
this is that account's one active slot. Activation is not acceptance
or a payout.

## What it does

A fictional stock room with three counters: `capacity`, `on_hand`, and
`reserved`. Two account rules hold forever:

- `reserved <= on_hand`
- `on_hand <= capacity`

Instructions: `open` (fixed capacity, empty stock), `restock` (never past
capacity), `reserve` (never more than unreserved stock), `release`
(never more than reserved), and `ship` (removes reserved stock only, so
unreserved stock cannot ship). Every operation refuses a zero quantity,
and a refused operation changes nothing.

Strictly local and fictional: no funds, wallets, signing, broadcasts,
live APIs, or deployment.

## Files

- `bounded_inventory.crust` — the native program and its rules.
- `reference.py` — an independent Python reference model written
  separately from the `.crust` source, from the same plan.
- `expected-results.txt` — synthetic valid/invalid cases with expected
  outcomes stated separately from observed output.
- `bounded_inventory.proof.json` — the proof receipt produced by the
  compiler run below.

## Pinned versions

- Crust `0.1.0`, from fork commit
  `f377f7c4dae99aee0fde3346f27b3b2fba1ac002`
- Compiler source SHA-256 (as recorded in the receipt):
  `8304df7622320aba8c4ee2b3d2ac82412ee2cba75d4164b952d87e075b955ba2`
- Python `3.12.3`
- `z3-solver==5.5.0` (the version pinned in `docs/write-a-program.md`)

## Reproduce

Reference model (Python 3.10+, no dependencies):

```bash
python3 examples/build01-bounded-inventory/reference.py
```

Expected last line: `21/21 reference cases pass`.

Crust compiler/checker (from the repository root):

```bash
python3 -m pip install z3-solver==5.5.0
./crust --version
./crust check examples/build01-bounded-inventory/bounded_inventory.crust
./crust program examples/build01-bounded-inventory/bounded_inventory.crust --out-dir /tmp/build01
./crust program examples/build01-bounded-inventory/bounded_inventory.crust \
  --receipt examples/build01-bounded-inventory/bounded_inventory.proof.json
```

## Observed compiler output (2026-12-27)

```text
$ ./crust --version
crust 0.1.0

$ ./crust check examples/build01-bounded-inventory/bounded_inventory.crust
examples/build01-bounded-inventory/bounded_inventory.crust: ok

$ ./crust program examples/build01-bounded-inventory/bounded_inventory.crust --out-dir /tmp/build01
proved      the compiled bytes do what the source says
proved      open: ensure inventory.on_hand == 0
proved      open: ensure inventory.reserved == 0
proved      open: ensure inventory.capacity == capacity
proved      open: always reserved <= on_hand (inventory: Inventory)
proved      open: always on_hand <= capacity (inventory: Inventory)
proved      restock: ensure inventory.on_hand == old(inventory.on_hand) + quantity
proved      restock: ensure inventory.reserved == old(inventory.reserved)
proved      restock: ensure inventory.capacity == old(inventory.capacity)
proved      restock: always reserved <= on_hand (inventory: Inventory)
proved      restock: always on_hand <= capacity (inventory: Inventory)
proved      reserve: ensure inventory.reserved == old(inventory.reserved) + quantity
proved      reserve: ensure inventory.on_hand == old(inventory.on_hand)
proved      reserve: ensure inventory.capacity == old(inventory.capacity)
proved      reserve: always reserved <= on_hand (inventory: Inventory)
proved      reserve: always on_hand <= capacity (inventory: Inventory)
proved      release: ensure inventory.reserved == old(inventory.reserved) - quantity
proved      release: ensure inventory.on_hand == old(inventory.on_hand)
proved      release: ensure inventory.capacity == old(inventory.capacity)
proved      release: always reserved <= on_hand (inventory: Inventory)
proved      release: always on_hand <= capacity (inventory: Inventory)
proved      ship: ensure inventory.on_hand == old(inventory.on_hand) - quantity
proved      ship: ensure inventory.reserved == old(inventory.reserved) - quantity
proved      ship: ensure inventory.capacity == old(inventory.capacity)
proved      ship: always reserved <= on_hand (inventory: Inventory)
proved      ship: always on_hand <= capacity (inventory: Inventory)
bounded_inventory: PROVED. 25 of 25 rules, 2048 bytes, 1.9 s
Wrote bounded_inventory.idl.json, bounded_inventory.proof.json, bounded_inventory.so to /tmp/build01

$ ./crust program examples/build01-bounded-inventory/bounded_inventory.crust \
    --receipt examples/build01-bounded-inventory/bounded_inventory.proof.json
MATCHES: proved again, 25 rules, the same 2048 bytes
  program 70235709aca8429f5791f10da74ae0b96a469b464bdc2b7a01a4e79fdf852d27
```

Reference model, same day: `21/21 reference cases pass`.

## SHA-256

- `bounded_inventory.crust`:
  `2e9f6d3b39cc7194098d19889de405313e464bcb2f52f855ae597bd56b07dd2c`
- `reference.py`:
  `589ffba47fb56e44bc1ba0a18cd99c7b35245b2e726fb3f1c8d1ec82a9a02763`
- `bounded_inventory.proof.json`:
  `f9175294240bcc8713b1381a7f19eb9970ff27cf5aa5b6b173b0f59d2b4de52b`
- Generated `bounded_inventory.so` (2048 bytes, not committed):
  `70235709aca8429f5791f10da74ae0b96a469b464bdc2b7a01a4e79fdf852d27`
- Generated `bounded_inventory.idl.json` (not committed):
  `9b8f0c7b42f2ae33c818dcbeefa2769fdc57f67235878a19197e62d960587d3e`

## What was not run or proved

- Only the rules written in the source were checked; a rule that was
  not written is not checked. The proof trusts the checker's sBPF
  model, Z3, and Solana's input layout and rollback on error, as the
  receipt itself states. It does not cover compute limits, the
  loader, or whether the specification is what a user wants, and it
  is an automated check, not an audit.
- The generated `.so` was not deployed and was not run on any
  cluster, local validator, or live API. No real funds, wallets, or
  signing were touched.
- The reference model covers the 21 synthetic cases in
  `expected-results.txt` only; it is a cross-check, not a proof.

## Disclosures

- AI assistance: Muse (a Meta AI agent) helped draft and implement
  this; the contributor reviews and checks everything before
  submitting.
- License: Apache 2.0, same as the repository; no third-party code.
- Commits carry a DCO `Signed-off-by` line.
- No payout details in public; claims only via
  https://crust.trade/claim once universally open.
