"""Issue #108, Tier 3: does the replay adapter implement OrderAdmission.State?

`admission_replay.model_step` keeps state as a dict of accounts and a set of used
(authority, market, nonce) keys. `OrderAdmission.lean` keeps total functions
`collateral`, `reserved : Nat -> Nat` and `used : Nat -> Nat -> Nat -> Bool`.
The abstraction is

    abs(d).collateral a = d.accounts.get(a, (0, 0))[0]
    abs(d).reserved a   = d.accounts.get(a, (0, 0))[1]
    abs(d).used a m n   = (a, m, n) in d.used

This script checks, exhaustively over a bounded domain, that one adapter step
commutes with Lean's `step`:  abs(model_step(d, i)) == step(abs(d), i), with the
same code, for both Crust backends (interpreter and generated Python). Lean's
`step` is evaluated by Lean itself (`lean --run`), not by a Python transcription.
Because the check covers every dict state of the domain, not only reachable ones,
sequences follow by induction on the steps.

It also checks dict hygiene that the abstraction cannot see: a refusal returns an
equal dict (no new entry for an unknown authority), the `used.discard` branch never
removes a key that was present, and `post_reserved` never traps on acceptance.
Negative controls edit the adapter; each edit must be detected.

`AdapterAbstraction.lean` states the same commutation as a theorem over all Nat inputs
(`adapter_refines_step`), for a Lean transcription of the adapter's update rules; this
script checks it with Lean and requires standard axioms only. The bounded check links
that transcription to the real Python adapter.

Usage, from the repository root (Lean 4.36.0):
    CRUST_LEAN="$(elan which lean)" PYTHONPATH=. python3 examples/private-perps/adapter_check.py
"""
import copy
import hashlib
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import admission_replay as ar  # noqa: E402

U64_MAX = ar.U64_MAX
AUTHS = (1, 2, 3)            # 3 never has an account entry
MARKETS = (7, 8)             # cfg market is 7
NONCES = (1, 2)
KEYS = list(itertools.product(AUTHS, MARKETS, NONCES))

ACCOUNT_VALUES = [None, (0, 0), (1, 0), (1, 2), (5000, 0), (U64_MAX, 0),
                  (U64_MAX, U64_MAX - 1), (U64_MAX, U64_MAX)]          # None: no dict entry
OTHER_ACCOUNT = [None, (U64_MAX, 0)]
USED_SETS = [frozenset(), frozenset({(1, 7, 1)}), frozenset({(2, 7, 1)}),
             frozenset({(1, 7, 2), (1, 8, 1)})]
SIZE_PRICE = [(0, 1), (1, 0), (1, 1), (10, 1001), (2**32, 2**32), (2**32, 2**32 - 1),
              (1, U64_MAX), (U64_MAX, U64_MAX)]
IMR_BPS = [0, 1, 1000, 10_000, 10_001]
GATE_FAILS = [{}, {"envelope_ok": False}, {"scope": (9, 7)}, {"epoch": 2}, {"slot": 121},
              {"price_slot": 120}, {"collateral_evidence": False}]


def cases():
    for a1, a2, used, imr in itertools.product(ACCOUNT_VALUES, OTHER_ACCOUNT, USED_SETS, IMR_BPS):
        accounts = {a: v for a, v in ((1, a1), (2, a2)) if v is not None}
        cfg = dict(ar.CFG, imr_bps=imr)
        for auth, mkt, nonce, (size, price) in itertools.product(AUTHS, MARKETS, NONCES, SIZE_PRICE):
            gates = GATE_FAILS if (size, price) == (10, 1001) else GATE_FAILS[:1]
            for g in gates:
                it = ar.intent(authority=auth, market=mkt, nonce=nonce, size=size, price=price, **g)
                if "scope" not in g:
                    it["scope"] = (auth, mkt)
                yield cfg, {"accounts": accounts, "used": set(used)}, it


def abstract(state):
    rows = [state["accounts"].get(a, (0, 0)) for a in AUTHS]
    return tuple(rows), tuple(k in state["used"] for k in KEYS)


# ---- Lean reference: OrderAdmission.step on the abstract pre-state ---------------------

def lean_source(batch):
    model = (HERE / "OrderAdmission.lean").read_text(encoding="utf-8")
    model = "\n".join(l for l in model.splitlines() if not l.startswith("#print"))
    lines = [model, "", "def mkState (acc : List (Nat × Nat × Nat)) (used : List (Nat × Nat × Nat)) : State :=",
             "  { collateral := fun a => match acc.find? (·.1 = a) with | some (_, c, _) => c | none => 0",
             "    reserved := fun a => match acc.find? (·.1 = a) with | some (_, _, r) => r | none => 0",
             "    used := fun a m n => used.contains (a, m, n) }",
             "", "def render (s : State) (code : Nat) : String :=",
             f"  let auths : List Nat := {list(AUTHS)}",
             "  let keys : List (Nat × Nat × Nat) := [" + ", ".join(f"({a}, {m}, {n})" for a, m, n in KEYS) + "]",
             "  toString code ++ \";\" ++ \",\".intercalate (auths.map fun a => toString (s.collateral a) ++ \":\" ++ toString (s.reserved a))",
             "    ++ \";\" ++ String.ofList (keys.map fun (a, m, n) => if s.used a m n then '1' else '0')",
             "", "set_option maxRecDepth 200000 in", "def cases : List (Cfg × List (Nat × Nat × Nat) × List (Nat × Nat × Nat) × Intent) := ["]
    rows = []
    for cfg, state, it in batch:
        acc = ", ".join(f"({a}, {c}, {r})" for a, (c, r) in sorted(state["accounts"].items()))
        used = ", ".join(f"({a}, {m}, {n})" for a, m, n in sorted(state["used"]))
        b = lambda v: "true" if v else "false"
        rows.append(
            f"  ({{ market := {cfg['market']}, imrBps := {cfg['imr_bps']}, maxAge := {cfg['max_age']}, epoch := {cfg['epoch']} }}, "
            f"[{acc}], [{used}], {{ authority := {it['authority']}, market := {it['market']}, nonce := {it['nonce']}, "
            f"size := {it['size']}, price := {it['price']}, slot := {it['slot']}, expires := {it['expires']}, "
            f"priceSlot := {it['price_slot']}, epoch := {it['epoch']}, scopeAuthority := {it['scope'][0]}, "
            f"scopeMarket := {it['scope'][1]}, envelopeOk := {b(it['envelope_ok'])}, "
            f"collateralEvidence := {b(it['collateral_evidence'])} }})")
    lines.append(",\n".join(rows))
    lines += ["]", "", "def main : IO Unit := do",
              "  for (c, acc, used, i) in cases do",
              "    let (s, code) := step c (mkState acc used) i",
              "    IO.println (\"ROW \" ++ render s code)"]
    return "\n".join(lines) + "\n"


def lean_results(all_cases, lean, chunk=1000):
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for start in range(0, len(all_cases), chunk):
            path = Path(tmp) / f"Check{start}.lean"
            path.write_text(lean_source(all_cases[start:start + chunk]), encoding="utf-8")
            p = subprocess.run([lean, "--run", str(path)], capture_output=True, text=True, timeout=1800)
            if p.returncode:
                raise RuntimeError("lean failed: " + (p.stderr or p.stdout)[-2000:])
            out += [l[4:] for l in p.stdout.splitlines() if l.startswith("ROW ")]
    if len(out) != len(all_cases):
        raise RuntimeError(f"lean returned {len(out)} rows for {len(all_cases)} cases")
    return out


def parse(row):
    code, accs, bits = row.split(";")
    rows = tuple(tuple(int(x) for x in pair.split(":")) for pair in accs.split(","))
    return int(code), (rows, tuple(b == "1" for b in bits))


# ---- the adapter under test ------------------------------------------------------------

def check(step_fn, calls, all_cases, expected):
    """Return (summary, list of failures) for one adapter implementation."""
    fails, tally = [], {}
    for n, ((cfg, state, it), (want_code, want_abs)) in enumerate(zip(all_cases, expected)):
        for b, call in enumerate(calls):
            pre = copy.deepcopy(state)
            try:
                code, post = step_fn(call, cfg, pre, it)
            except Exception as e:  # a trap inside the model or adapter
                fails.append((n, b, "trap: " + str(e)[:80]))
                continue
            if pre != state:
                fails.append((n, b, "adapter mutated its input state"))
            if code != want_code:
                fails.append((n, b, f"code {code} vs lean {want_code}"))
            elif abstract(post) != want_abs:
                fails.append((n, b, "abstract state differs from lean step"))
            if code and post != state:
                fails.append((n, b, "refusal changed the dict state"))
            if not state["used"] <= post["used"]:
                fails.append((n, b, "a used nonce was removed"))
            if it["authority"] not in state["accounts"] and code and it["authority"] in post["accounts"]:
                fails.append((n, b, "refusal created an account entry"))
            if b == 0:
                tally[ar.CODES[code]] = tally.get(ar.CODES[code], 0) + 1
    return tally, fails


def broken_default(call, cfg, state, it):
    """Negative control: unknown authorities default to (1, 0) instead of (0, 0)."""
    s = copy.deepcopy(state)
    s["accounts"].setdefault(it["authority"], (1, 0))
    return ar.model_step(call, cfg, s, it)


def broken_discard(call, cfg, state, it):
    """Negative control: the nonce is kept only on acceptance (a refused replay discards it)."""
    code, post = ar.model_step(call, cfg, state, it)
    if code:
        post["used"].discard((it["authority"], it["market"], it["nonce"]))
    return code, post


def broken_write(call, cfg, state, it):
    """Negative control: the adapter always writes an account entry, also on refusal."""
    code, post = ar.model_step(call, cfg, state, it)
    post["accounts"].setdefault(it["authority"], (0, 0))
    return code, post


def broken_reserve(call, cfg, state, it):
    """Negative control: the adapter ignores post_reserved and keeps the old reservation."""
    code, post = ar.model_step(call, cfg, state, it)
    if not code:
        coll, res = state["accounts"].get(it["authority"], (0, 0))
        post["accounts"][it["authority"]] = (coll, res)
    return code, post


NEGATIVE_CONTROLS = [("unknown authority defaults to (1, 0)", broken_default),
                     ("refused replay discards the nonce", broken_discard),
                     ("refusal writes an account entry", broken_write),
                     ("post_reserved ignored", broken_reserve)]


PROOF_THEOREMS = ["adapter_refines_step", "adapter_refusal_keeps_used", "adapter_refusal_keeps_accounts",
                  "adapter_accept_accounts", "unknown_authority_refused"]


def check_proofs(lean):
    """Check AdapterAbstraction.lean appended to OrderAdmission.lean; standard axioms only."""
    text = (HERE / "OrderAdmission.lean").read_text(encoding="utf-8") + "\n" + \
        (HERE / "AdapterAbstraction.lean").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Adapter.lean"
        path.write_text(text, encoding="utf-8")
        p = subprocess.run([lean, str(path)], capture_output=True, text=True, timeout=600)
    log = p.stdout + p.stderr
    allowed = {"propext", "Classical.choice", "Quot.sound"}
    axioms = {}
    for name in PROOF_THEOREMS:
        line = next((l for l in log.splitlines() if l.startswith(f"'{name}' depends on axioms")), None)
        if line is None:
            raise RuntimeError(f"no axiom report for {name}")
        axioms[name] = sorted(x.strip() for x in line.split("[", 1)[1].rstrip("]").split(",") if x.strip())
    if p.returncode or " error" in log or any(set(a) - allowed for a in axioms.values()):
        raise RuntimeError("Lean proof check failed:\n" + log[-2000:])
    return axioms


def main():
    lean = os.environ.get("CRUST_LEAN") or shutil.which("lean") or sys.exit("set CRUST_LEAN to Lean 4.36.0")
    version = subprocess.run([lean, "--version"], capture_output=True, text=True).stdout.strip()
    proofs = check_proofs(lean)
    source = ar.SOURCE.read_text()
    calls = ar.load(source)
    all_cases = list(cases())
    expected = [parse(r) for r in lean_results(all_cases, lean)]
    tally, fails = check(ar.model_step, calls, all_cases, expected)
    if fails:
        print(json.dumps(fails[:10], indent=2))
        sys.exit(f"{len(fails)} adapter mismatches")
    unknown_accepted = sum(1 for (c, s, i), (code, _) in zip(all_cases, expected)
                           if code == 0 and i["authority"] not in s["accounts"])
    controls = {}
    for name, fn in NEGATIVE_CONTROLS:
        _, f = check(fn, calls, all_cases, expected)
        controls[name] = f"rejected: {len(f)} failures, first: {f[0][2]}" if f else "accepted"
    if any(v == "accepted" for v in controls.values()):
        print(json.dumps(controls, indent=2))
        sys.exit("a negative control was not rejected")
    print(json.dumps({
        "scope": "bounded exhaustive check of the replay adapter against OrderAdmission.step",
        "lean": version,
        "admission_crust_sha256": hashlib.sha256(source.encode()).hexdigest(),
        "order_admission_lean_sha256": hashlib.sha256((HERE / "OrderAdmission.lean").read_bytes()).hexdigest(),
        "adapter_sha256": hashlib.sha256((HERE / "admission_replay.py").read_bytes()).hexdigest(),
        "cases": len(all_cases), "backends": 2, "checks": len(all_cases) * 2,
        "outcomes": dict(sorted(tally.items())),
        "unknown_authority_accepted": unknown_accepted,
        "proved_over_all_nat_inputs": proofs,
        "negative_controls": controls, "live_execution": False}, indent=2))


if __name__ == "__main__":
    main()
