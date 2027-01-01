# pantry_counter — Crust Anything showcase (#828)

## Problem
A small inventory counter must never hold more than its shelf capacity
and never go below zero. In ordinary code those two refusals are easy
to forget on one path; here they are stated once as an account
invariant plus explicit `require` guards, and the toolchain proves
the invariant for every instruction.

## Solution
`pantry_counter.crust` (original program, mock data only):

- `account Pantry { capacity, stock, always stock <= capacity; }`
- `open(capacity)` — create with `stock = 0`.
- `add(amount)` — refuses when `stock + amount > capacity`.
- `remove(amount)` — refuses when `amount > stock`.

Unlike `piggy_bank` (add-only), this program exercises both
directions and both boundaries: fill exactly to capacity, empty
exactly to zero, and refusal one unit past each boundary.

## Impact / evidence
Compiled and proved locally at repo pin
`e2af294a9165f9ce19658b58afbaa452c26664f0`, crust 0.1.0, Z3 5.5.0:

```
pantry_counter: PROVED. 3 of 3 rules, 1176 bytes
proved  open:   always stock <= capacity
proved  add:    always stock <= capacity
proved  remove: always stock <= capacity
```

- Source SHA-256: `1ea122da6100606e5a19c7ac28d899a9727da9925b5934208bf9cd50ae702615`
- ELF SHA-256 (1176 bytes): `df3e01e213f0ee026987291badf2ef8787d0f0fdf63b2d2860b1f83cd65fe147`
- Proof receipt: `pantry_counter.proof.json`
  (SHA-256 `3b62f0637798bdd3e75decf124eee6c964dee439b9ac158d3500cbd23cbef95e`)
- IDL: `pantry_counter.idl.json`
  (SHA-256 `30f846e6bbf28b15dd6c6599b9bdd326b72b524146158112073de90858ddf510`)

## Replay (from repo root)
```sh
./crust check examples/programs/pantry_counter/pantry_counter.crust
./crust program examples/programs/pantry_counter/pantry_counter.crust \
    --out-dir /tmp/pantry-out   # needs pinned Z3; see GETTING_STARTED.md
python3 examples/programs/pantry_counter/test_pantry_counter.py
# pantry_counter reference tests: 512 cases, all passed
```

The Python reference model mirrors the `.crust` guards exactly and
sweeps every capacity 0–6, every reachable stock, amounts 0–8, both
operations: accepted iff the guard allows it, refusals leave state
unchanged, invariant checked after every step.

## Honest limits
- Showcase only: no payment promised or claimed (#828), no
  deployment, no real funds, no secrets.
- The proof covers the written rule (`stock <= capacity`) against
  the compiled bytes, within the receipt's stated limits. It is not
  an audit and does not cover compute limits or the loader.
- The Python model is a semantic mirror for boundary testing, not a
  second compiler; the `.crust` proof receipt is the evidence.

## License / disclosure
Apache-2.0, same as the repository. AI-assisted (human-reviewed);
DCO sign-off on the commit.
