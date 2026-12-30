# CV-16 Compute Budget: explicit unit limit pilot

Stacked on #1220 at 8ab0d944729b5a83d448b2b72388da49adeabf26. This opt-in local subclass leaves historical receipts and the previous bank untouched.

The pinned Agave 4.5.2 source at cc3309b573fc46ea7e5beece3bcfb2b455cf3599
([instruction details](https://github.com/anza-xyz/agave/blob/cc3309b573fc46ea7e5beece3bcfb2b455cf3599/compute-budget-instruction/src/compute_budget_instruction_details.rs),
[builtin](https://github.com/anza-xyz/agave/blob/cc3309b573fc46ea7e5beece3bcfb2b455cf3599/programs/compute-budget/src/lib.rs))
scans all settings before execution and clamps the requested limit. The Compute
Budget builtin itself costs 150 CU. The ordinal-2 variant is the little-endian
u32 limit; the pinned deserializer permits trailing bytes.

This pilot handles ordinary SetComputeUnitLimit only with no account metas.
No price, heap-frame changes, loaded-account data limit, fee-distribution
changes, admission/rejection classification or network ingress is established.
Duplicate, malformed and other variants are unsupported, not asserted to be
Agave-equivalent. Tests cover bounded success cases, capped limit, placement,
trailing bytes, and restoration. Existing #1220 fault semantics are inherited;
new explicit-limit exhaustion behavior is not qualified by these success cases.

Run from checkout:
```sh
PYTHONPATH=.:sdk/python python3 -B -m unittest research.cv16.test_compute_budget
PYTHONPATH=.:sdk/python python3 -B -m research.cv16.compute_budget_reference
PYTHONPATH=.:sdk/python python3 -B -m research.cv16.compute_budget_reference --agave /path/to/pinned/crust-cv14-m4-agave
```

This draft is a source-inspected implementation and replay harness; fresh local
and pinned Agave reference results must be recorded before any claim of parity.
No signatures, live transactions, deployment or voting. Full runtime remains NO-GO.
