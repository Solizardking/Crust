# M1 fixed-fee scalar native ELF

Stacked on M0. This is **only a fixed 30 bps fee arithmetic kernel**, not a
complete AMM hook or token-moving program. Built using existing wide-expression
lowering without changes to the compiler.

Locally checked on Linux x86_64 against Crust
69e50b904809702a056ae5f2b307ee19c3cb7bc8, solders 0.29.0, Z3 4.15.4.
Two reproductions produced identical receipt bytes. 2,010/2,010 actual
LiteSVM runs match the independently computed integer fee, including u64
boundaries; 31 CU median, 31–81 CU range; 1,512 byte ELF.

The existing exact-byte symbolic verifier reports 10 paths proved (2 accept,
8 reject), under its recorded sBPF model, loader and serialization assumptions
and the muldiv helper contract. Changing the fee source to 31 bps without
changing the ELF is rejected. This is not full executable formal verification,
not a dynamic fee or CPI authority proof.

Replay from a checkout of the pinned compiler:
```sh
python3 -m venv /tmp/crust-hook-venv
/tmp/crust-hook-venv/bin/pip install solders==0.29.0 z3-solver==4.15.4.0
PYTHONPATH=/path/to/crust /tmp/crust-hook-venv/bin/python -B replay.py > /tmp/hook-receipt.json
cmp receipt.json /tmp/hook-receipt.json
sha256sum -c SHA256SUMS
```

Next: native configurable fee cap, versioned PDA authorization from runtime,
validated clock if price-dependent, atomic token CPI/post-balance verification,
full swap invariant and independent Agave/ARM64 replay. No caller-supplied
authority. No live pool or public network changes.
