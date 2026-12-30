"""Composed exact-ELF Vault Coverage proof against the unchanged wide-sum spec.

The monolithic query timed out. Prove small universal BV lemmas, instantiate
only those lemmas whose negations were UNSAT, prove the new spec is identical
to the original, then use the existing bytecode model to check the new spec.
No domain restrictions or assumptions are passed to the ELF proof.
"""
import hashlib
import json
from pathlib import Path

import z3
from compiler.sbpf_finance_full import full_image
from dispatch import candidate, sha
from verify.finance_spec import spec_for
from verify.sbpf import prove

U64 = 2**64 - 1
TIMEOUT_MS = 60000


def widen(x):
    return z3.ZeroExt(128, x)


def fit(x, a, b, c):
    return z3.And(z3.ULE(a, x), z3.ULE(b, x-a), z3.ULE(c, x-a-b))


def chain_spec(op, v):
    x, a, b, c, y, d, e, f, _ = v
    one, zero = z3.BitVecVal(1, 64), z3.BitVecVal(0, 64)
    return z3.And(fit(x, a, b, c), fit(y, d, e, f)), [one, x-a-b-c, y-d-e-f, zero, zero, zero]


def prove_spec_equivalence():
    # Free bit-vector constants in a refutation query are unconstrained. UNSAT
    # establishes universal validity. A theorem is eligible for instantiation
    # only after its standalone query is UNSAT; UNKNOWN is never treated as proof.
    x, a, b, c = z3.BitVecs("lemma_x lemma_a lemma_b lemma_c", 64)
    tail = z3.BitVec("lemma_tail", 192)
    bounded = lambda t: z3.ULE(t, z3.BitVecVal(2*U64, 192))
    obligations = (
        ("two_widened_terms_fit_192_bits", bounded(widen(b)+widen(c))),
        ("peel_one_term_from_bounded_wide_sum",
         z3.Implies(bounded(tail), z3.ULE(widen(a)+tail, widen(x)) ==
                    z3.And(z3.ULE(a, x), z3.ULE(tail, widen(x-a))))),
        ("two_term_wide_fit_equals_checked_subtraction",
         z3.ULE(widen(b)+widen(c), widen(x)) ==
         z3.And(z3.ULE(b, x), z3.ULE(c, x-b))),
        ("low64_remainder_matches_modular_subtraction",
         z3.Extract(63, 0, widen(x)-(widen(a)+widen(b)+widen(c))) == x-a-b-c),
    )
    results = []

    def establish(name, formula, theorems=()):
        solver = z3.Solver()
        solver.set(timeout=TIMEOUT_MS)
        solver.add(*theorems)
        solver.add(z3.Not(formula))
        verdict = solver.check()
        result = {"obligation": name, "result": str(verdict)}
        if verdict == z3.unknown:
            result["reason"] = solver.reason_unknown()
        results.append(result)
        return verdict == z3.unsat

    if not all(establish(name, formula) for name, formula in obligations):
        return {"status": "not_proved", "checks": results}

    bound, peel, two_fit, remainder = (f for _, f in obligations)
    # The two groups use exactly the corresponding original specification words.
    v = z3.BitVecs("v1 v2 v3 v4 v5 v6 v7 v8 v9", 64)
    facts = []
    for base, first, second, third in (v[:4], v[4:8]):
        subst = lambda theorem, *pairs: z3.substitute(theorem, *pairs)
        facts.extend((
            subst(bound, (b, second), (c, third)),
            subst(peel, (x, base), (a, first), (tail, widen(second)+widen(third))),
            subst(two_fit, (x, base-first), (b, second), (c, third)),
            subst(remainder, (x, base), (a, first), (b, second), (c, third)),
        ))
    # Do not redeclare the original spec: import the exact function used in
    # verify/finance_spec.py. Check the accept decision and ALL six words (even
    # stronger than needed on rejection) for all nine unconstrained inputs.
    old_ok, old_out = spec_for(10)(10, v)
    chain_ok, chain_out = chain_spec(10, v)
    equivalent = z3.And(old_ok == chain_ok, *[a == b for a,b in zip(old_out,chain_out)])
    assert len(old_out) == len(chain_out) == 6
    passed = establish("original_full_spec_equals_chain_spec", equivalent, facts)
    return {"status": "proved" if passed else "not_proved", "checks": results}


def recheck():
    original = full_image()
    image, _ = candidate(original)
    proof = prove_spec_equivalence()
    result = []
    if proof["status"] == "proved":
        for op in (10,14,None):
            checked = prove(image, op, chain_spec if op == 10 else spec_for(op), timeout_ms=TIMEOUT_MS)
            checked.pop("seconds", None)
            checked["method"] = "unrestricted checked-subtraction equivalence then bytecode" if op == 10 else "direct original specification"
            result.append(checked)
    root = Path(__file__).resolve().parents[2]
    return {"schema": "crust/finance-dispatch-composed-proof/v1",
            "status": "proved" if proof["status"] == "proved" and len(result)==3 and all(r["status"] == "proved" for r in result) else "not_proved",
            "scope": "exact candidate ELF and original Finance specifications in existing sBPF model, canonical ABI; no timing, full compiler or other opcode proof",
            "baseline_elf_sha256": sha(original), "candidate_elf_sha256": sha(image),
            "solver": z3.get_version_string(), "timeout_ms_per_query": TIMEOUT_MS,
            "original_spec_sha256": hashlib.sha256((root/"verify/finance_spec.py").read_bytes()).hexdigest(),
            "bytecode_model_sha256": hashlib.sha256((root/"verify/sbpf.py").read_bytes()).hexdigest(),
            "composition": proof, "results": result}


if __name__ == "__main__":
    receipt = recheck()
    print(json.dumps(receipt, indent=2))
    raise SystemExit(0 if receipt["status"] == "proved" else 1)
