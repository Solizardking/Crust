# Crust Math Lab M0: from mathematical claims to measured execution
Pinned OpenAI Math upstream: a2bbc6fd79ca59f967fa6599169d1e688ca75185. Pinned Crust base: c6cca119e4ade44472b2cafcabd8febe999e191e.
Independent research; no affiliation. Upstream root license Apache-2.0; retain notices and check file-specific terms before copying. No upstream code vendored.

## Research inventory
- December 31 release: families 388 (Navier–Stokes), 389 (arithmetic tensor curve), 390 (vacuum collapse), 391 (Newtonian computation). These announced manuscripts are raw research, not established consensus/security results or production code.
- Integer multiplication / division: https://github.com/openai/math/blob/a2bbc6fd79ca59f967fa6599169d1e688ca75185/lean/docs/109.md — multitape worst-case asymptotic upper bound, lower bound conditional on Weak ETH. NOT an sBPF cost bound or a fixed-size implementation.
- Exact Fourier / batch transforms: https://github.com/openai/math/blob/a2bbc6fd79ca59f967fa6599169d1e688ca75185/lean/docs/130.md — weighted linear gate complexity in admissible fields. Investigate finite-size exact polynomial arithmetic, never assume asymptotics translate to host time or CU.
- Matrix multiplications: https://github.com/openai/math/blob/a2bbc6fd79ca59f967fa6599169d1e688ca75185/lean/docs/107.md — division-free formal polynomial circuit scope. Benchmark Crust.cpp and off-chain prover alternatives before any speed claim.
- Comparator independent-check workflow: https://github.com/openai/math/blob/a2bbc6fd79ca59f967fa6599169d1e688ca75185/lean/ComparatorChallenges/README.md. Upstream Lean 4.34.1; Crust 4.36.0. Preserve separate environments, exact source and mathlib lock, verify statements and axioms, run small curated Comparator configurations in isolated offline lab after dependency acquisition. Do not silently update dependencies or run the entire library. Upstream formal proof replay NOT RUN in M0.
- SVM Notes is the bridge: use native semantics, exact source and ELF, receipt and separately labeled model/execution proof. Existing SVMN-0333 fee rounding and SVMN-0334 checked arithmetic notes are particularly relevant.

## First executable experiment
Two .crust fee arithmetic kernels use the existing source-driven sbpf-wide-expr target and identical local VM ABI. The split is elementary quotient/remainder arithmetic, **not an implementation of OpenAI's asymptotic algorithm**. It is a modest baseline experiment for the research lane. Scope includes every u64 input in the mathematical reasoning, not only real basis-point rates.

For a,b unsigned 64-bit and D=10000, write a=qD+r with 0<=r<D. Then floor(ab/D)=qb+floor(rb/D). Each term is nonnegative, so if the final result fits u64 both individual terms do. If it does not, the checked multiplication, muldiv or addition refuses. This argument is mathematical reasoning, not a kernel-checked proof of the compiler. Receipt tests compare both compiled variants against Python unbounded integers; the VM harness checks output bytes outside the result and unchanged data on rejection.

Results, 12,100 paired cases, zero mismatches, two identical receipts:
- Wide-bps cases (3,000 accepted): mean 82.9833→51 CU, candidate wins 2,999/3,000. One loss.
- Everyday (3,000 accepted): 33→51 CU, all lose.
- Arbitrary u64 (3,000 refused): 63→34 CU.
- Boundary and arbitrary accepted lanes are reported in receipt.json, including losses.
- ELF 1,520→1,664 bytes. This is **not a general speed/size win**. Keep baseline; next study guarded selection in compiler or specialize bounded projected workloads only with exact equivalence tests. No production changes.
- Existing native wide-expression regression suite: 7/7 pass.
- Python 3.12.16 x86_64, Solders 0.29.0. No Lean kernel, exact ELF refinement certificate, ARM64, hosted CI, or independent rerun. No real transaction, market, network, or deployment.

Reproduce from exact Crust base with existing authorized dependencies:
```sh
PYTHONPATH=.:sdk/python python3 research/math-lab/replay.py > /tmp/math-lab-replay.json
cmp research/math-lab/receipt.json /tmp/math-lab-replay.json
PYTHONPATH=.:sdk/python python3 -m unittest discover -s tests -p test_native_wide_expr.py -v
```
Cross-host compare stable result/corpus and artifact hashes separately from platform metadata.

## Next tasks
1. Add a checked Lean theorem of the quotient/remainder identity including u64 refusal equivalence; audit axioms and independent kernel. Bind compiler output to actual theorem scope; no claim until checked.
2. Inspect existing specialization in compiler/sbpf_finance_wide.py; avoid duplicate integration. Evaluate a guarded hybrid baseline vs split in exact native bytes with all input classes; compare same ABI and counts and optimize only without unacceptable regressions.
3. Pin upstream comparator challenge statements and implementations for integer multiplication, exact Fourier, then matrix exponent. Check theorems, axioms, dependency/TCB, runtime and RSS on small portions. Record changes or failures. No adopting speculative theorem as financial/consensus assumption.
4. SVM Notes formal/evidence register and Proof Passport adapter: keep model, compiled-byte, runtime and independent replay statuses distinct. Add read-only MCP plans only from trusted curated sources; no arbitrary proof commands executed remotely.
5. Extend to checked AMM fee, Percolator funding arithmetic, stake calculations, polynomial proof acceleration only after local correctness and matched workloads. Publish exact independent review and reproducible receipts; no automatic bounty rewards or claims.

No signing on public networks, deployment, live trading, payments or production changes. Owner review and genuine DCO required.
