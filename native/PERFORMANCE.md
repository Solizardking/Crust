# Crust performance preview

Compile from Crust source. Replay locally with pinned LiteSVM. Do not compare
compute consumption across different program behaviors, validator versions or
feature sets.

| Workload | Local runtime evidence | Proof boundary |
| --- | --- | --- |
| Hello: one `Hello, world!` log, no accounts or instruction data | 232 B, 105 CU, 10/10 | Runtime replay, not bytecode proof |
| Counter: one signed writable eight-byte counter, checked increment | 272 B, 19 CU on success, 9/9 behavior and state checks | Runtime replay; Solana enforces account ownership |
| Checked debit: six parameter layouts | 232 B each; 1,230/1,230 verdict matches; success 12 CU, rejects 6–12 CU | Scoped exact theorem for the reference ELF only |
| AMM | No native build or CU claim | Lean model checks authorization, slippage and accounting |

Numbers above are Linux x86-64 with Solders 0.29.0 (LiteSVM). They do not
establish a win over Rattle, Rust or Anchor. The Counter is a benchmark, not a
deployment template: only the increment operation exists, and instruction
bytes are ignored. The AMM is a fee-free mathematical model, not a token
custody program. The Light preview constructs unsigned instructions only.

## Reproduce

From the repository root with the pinned Lean toolchain and Python on PATH:

```sh
python3 -m venv .venv-replay
. .venv-replay/bin/activate
python -m pip install --only-binary=:all: -r native/requirements-replay.txt
out=$(mktemp -d)
for demo in hello counter; do
  python -m crustcli compile "native/examples/$demo.crust" --target "sbpf-$demo" --out "$out/$demo.so" || exit 1
  python -m "native.${demo}_replay" "$out/$demo.so" > "$out/$demo.json" || exit 1
done
python -m native.reference_differential > "$out/checked-debit.json"
python -m crustcli compile native/examples/checked_debit.crust --target sbpf-canary --out "$out/checked-debit.so"
lean --run native/ExactCanary.lean "$out/checked-debit.so"
lean native/AmmModel.lean
```

The differential reports nearest-rank p95 and separates success from reject
paths. All runtime replays here are in-process with ephemeral test keys and no
RPC or broadcast.

## What qualifies a comparison

Run both builds on the same pinned runtime and features with identical inputs,
including account layout and instruction data, and compare full observable
behavior before calculating a speed or size claim. Report whole ELF bytes,
successful and rejected CU separately, exact artifact hashes, and the scoped
prover verdict when one exists. The official-validator Hello/Counter replay and
a compatible Rattle benchmark artifact are still required for a leaderboard
claim. Beating a validator client requires a separate block-replay benchmark.
