"""RAY-01 follow-ups: checked quote, fee program, Token-2022 inverse fee, Raydium sBPF.

    python3 -B evidence/ray01-exact-out/followup.py

Writes followup.json. Numbers in that file come from this run.
The original exact_out.crust comparison is unchanged.
"""
import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]

import run  # noqa: E402
from compiler.interp import CrustTrap, call, load_module  # noqa: E402
from compiler.sbpf_wide_expr import compile_wide_expr  # noqa: E402
from native.wide_expr_bench import VM  # noqa: E402
from verify.wide_expr import prove  # noqa: E402

OUTS = ["quote", "trade_fee", "protocol_fee", "fund_fee", "creator_fee", "output_reserve_after"]
U = (1 << 64) - 1


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def ceil_div(n, d):
    return (n + d - 1) // d


def inverse_fee(post, rate, cap):
    if post == 0:
        return None
    if rate == 0:
        return 0
    if rate == 10_000:  # pragma: allowlist secret
        return cap
    pre = ceil_div(post * 10_000, 10_000 - rate)  # pragma: allowlist secret
    if pre > U:
        return None
    raw = pre - post
    return raw if raw < cap else cap


def sample_cases():
    rng = random.Random(run.SEED + 7)
    cases = []
    for x in range(1, 8):
        for y in range(1, 8):
            for out in range(1, y + 1):
                for trade, creator in ((0, 0), (2500, 500), (100_000, 50_000)):  # pragma: allowlist secret
                    for on in (0, 1):
                        cases.append((x, y, out, trade, creator, 120_000, 40_000, on, U))
    for _ in range(800):
        x, y = rng.randint(10**6, 10**12), rng.randint(10**6, 10**12)
        cases.append((x, y, rng.randint(1, max(1, y // 5)), rng.choice((0, 100, 500, 2500, 10_000, 999_999)),  # pragma: allowlist secret
                      rng.choice((0, 500, 1000)), 120_000, 40_000, rng.randrange(2), U))  # pragma: allowlist secret
    for _ in range(200):
        def bits():
            return rng.getrandbits(rng.randint(1, 64)) or 1
        x, y, trade = bits(), bits(), rng.randrange(10**6)
        out = rng.randint(1, y)
        creator = rng.randrange(10**6 - trade)
        cases.append((x, y, out, trade, creator, 120_000, 40_000, rng.randrange(2), U))
    # Cases where the input reserve can pass u64, kept visible for the checked mode.
    for x in (U, U - 1, U - 10, 1 << 63):
        cases.append((x, 2, 1, 0, 0, 0, 0, 0, U))
        cases.append((x, 2, 1, 2500, 0, 0, 0, 1, U))  # pragma: allowlist secret
    return cases


def cu_stats(values):
    if not values:
        return {"cases": 0}
    return {"cases": len(values), "mean": round(sum(values) / len(values), 1), "max": max(values)}


def main():
    import os
    import tempfile

    cases = sample_cases()
    with tempfile.TemporaryDirectory() as tmp:
        reference = run.build_reference(Path(tmp))
        answers = run.ask(reference, cases)

    quote_src = (HERE / "exact_out.crust").read_text(encoding="utf-8")
    checked_src = (HERE / "exact_out_checked.crust").read_text(encoding="utf-8")
    fees_src = (HERE / "exact_out_quote.crust").read_text(encoding="utf-8")
    quote_elf = compile_wide_expr(quote_src)
    checked_elf = compile_wide_expr(checked_src)
    fees_elf = compile_wide_expr(fees_src, outputs=OUTS)
    checked_proof = prove(checked_src, checked_elf)

    ray_path = Path(os.environ.get("RAYDIUM_EXACT_OUT_SBF", "/tmp/ray01-exact-out-sbf/raydium_cpmm_sbf_exact_out.so"))
    ray_elf = ray_path.read_bytes() if ray_path.exists() else None

    vm = VM()
    programs = {
        "crust_quote": (vm.deploy(quote_elf), 1),
        "crust_checked": (vm.deploy(checked_elf), 1),
        "crust_fees": (vm.deploy(fees_elf), 6),
    }
    if ray_elf is not None:
        programs["raydium_sbf"] = (vm.deploy(ray_elf), 1)

    tally = {name: {"mismatches": 0, "accepted": 0, "refused": 0, "cu": []} for name in programs}
    overflow_accepted = 0
    checked_refused_overflow = 0
    fee_conservation_failures = 0
    for case, answer in zip(cases, answers):
        want = int(answer.split()[1]) if answer.startswith("ok ") else None
        words7 = [case[0], case[1], case[2], case[3], case[4], case[7], case[8]]
        if want is not None and case[0] + want > U:
            overflow_accepted += 1
        fee_want = None
        if want is not None:
            w = answer.split()
            fee_want = (int(w[1]), int(w[2]), int(w[3]), int(w[4]), int(w[5]), int(w[7]))
            # Protocol and fund shares are taken from the trade fee, each rounded down.
            if fee_want[1] > fee_want[0] or fee_want[2] > fee_want[0]:
                fee_conservation_failures += 1
        for name, (pid, n_out) in programs.items():
            words = list(case) if n_out == 6 or name == "raydium_sbf" else words7
            got, cu = vm.run(pid, words, n_out=n_out)
            expect = fee_want if name == "crust_fees" else want
            if name == "crust_checked" and want is not None and case[0] + want > U:
                expect = None
                if got is None:
                    checked_refused_overflow += 1
            if got != expect:
                tally[name]["mismatches"] += 1
            if expect is None:
                tally[name]["refused"] += 1
            else:
                tally[name]["accepted"] += 1
                tally[name]["cu"].append(cu)

    transfer = load_module((HERE / "exact_out_transfer.crust").read_text(encoding="utf-8"))
    inverse_cases = inverse_bad = 0
    for post in list(range(0, 40)) + [9999, 10000, 10**6, 1 << 63, U]:  # pragma: allowlist secret
        for rate in (0, 1, 25, 100, 500, 9999, 10000):  # pragma: allowlist secret
            for cap in (0, 1, 100, 10**9, U):
                inverse_cases += 1
                want = inverse_fee(post, rate, cap)
                try:
                    got = call(transfer, "inverse_fee", post, rate, cap)
                except CrustTrap:
                    got = None
                inverse_bad += got != want

    result = {
        "schema": "crust/ray01-exact-out-followup/v1",
        "cases": len(cases),
        "overflow_accepted_by_raydium_curve": overflow_accepted,
        "checked_refused_those_overflow_cases": checked_refused_overflow,
        "original_quote_elf": {"bytes": len(quote_elf), "sha256": sha(quote_elf)},
        "checked_quote": {
            "elf_bytes": len(checked_elf),
            "sha256": sha(checked_elf),
            "z3": {k: v for k, v in checked_proof["result"].items() if k != "seconds"},
            "comparison": {},
        },
        "fee_program": {
            "elf_bytes": len(fees_elf),
            "sha256": sha(fees_elf),
            "outputs": OUTS,
            "z3": "unresolved: the six-result proof did not finish",
            "comparison": {
                "mismatches": tally["crust_fees"]["mismatches"],
                "accepted": tally["crust_fees"]["accepted"],
                "refused": tally["crust_fees"]["refused"],
                "compute_units_when_accepted": cu_stats(tally["crust_fees"]["cu"]),
            },
            "fee_conservation_failures_on_host_answers": fee_conservation_failures,
        },
        "crust_quote_comparison": {
            "mismatches": tally["crust_quote"]["mismatches"],
            "accepted": tally["crust_quote"]["accepted"],
            "refused": tally["crust_quote"]["refused"],
            "compute_units_when_accepted": cu_stats(tally["crust_quote"]["cu"]),
        },
        "token2022_inverse_fee": {"cases": inverse_cases, "mismatches": inverse_bad,
                                  "note": "interpreter against the 3d69122 inverse-fee rule; overflow refuses"},
        "raydium_sbf": None if ray_elf is None else {
            "elf_bytes": len(ray_elf),
            "sha256": sha(ray_elf),
            "mismatches": tally["raydium_sbf"]["mismatches"],
            "accepted": tally["raydium_sbf"]["accepted"],
            "refused": tally["raydium_sbf"]["refused"],
            "compute_units_when_accepted": cu_stats(tally["raydium_sbf"]["cu"]),
            "scope": "quote-only swap_base_output math, not the deployed Anchor program",
        },
        "muldiv": {
            "lean": "MulDiv.lean: limb product, fast path, overflow path, base-2^32 schoolbook",
            "still_assumed": [
                "normalisation and Knuth digit correction when the divisor is at least 2^32",
                "that the emitted helper bytes implement emit_muldiv",
            ],
        },
    }
    # flatten checked comparison
    c = tally["crust_checked"]
    result["checked_quote"]["comparison"] = {
        "mismatches": c["mismatches"], "accepted": c["accepted"], "refused": c["refused"],
        "compute_units_when_accepted": cu_stats(c["cu"]),
    }
    (HERE / "followup.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))
    bad = (tally["crust_quote"]["mismatches"] or tally["crust_fees"]["mismatches"]
           or tally["crust_checked"]["mismatches"] or inverse_bad
           or (ray_elf is not None and tally["raydium_sbf"]["mismatches"])
           or checked_proof["result"]["status"] != "proved")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
