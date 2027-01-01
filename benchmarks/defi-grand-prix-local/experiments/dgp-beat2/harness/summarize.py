import json, os, statistics, hashlib, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_grand_prix import elf_path, IMPLS
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
raw = json.load(open(os.path.join(ROOT, "harness", "raw-results.json")))
# primary measured action per lane (successful calls), plus refusal set
PRIMARY = {
    "spl_transfer": lambda c: c.startswith("transfer ") and c not in ("transfer 0", "transfer by non-owner", "transfer to different mint", "transfer more than balance"),
    "escrow": lambda c: c in ("release deal1 by buyer", "refund deal2 by seller"),
    "vesting": lambda c: c.startswith("withdraw") and "non-beneficiary" not in c,
    "staking": lambda c: c.startswith(("stake", "unstake", "claim")),
    "lp": lambda c: c.startswith(("initial_deposit", "deposit", "redeem")) and "wrong" not in c,
}
summary = {}
for lane, lanes in raw["results"].items():
    summary[lane] = {}
    for impl in IMPLS:
        rows = lanes.get(impl)
        if rows is None:
            summary[lane][impl] = {"status": "not run", "reason": raw["not_run"].get(lane, {}).get(impl)}
            continue
        p = elf_path(impl, lane)
        ok = [r for r in rows if r["expect_ok"] and r["ok"]]
        bad = [r for r in rows if not r["expect_ok"]]
        prim = [r["cu"] for r in ok if PRIMARY[lane](r["case"])]
        ref = [r["cu"] for r in bad if not r["ok"]]
        summary[lane][impl] = {
            "status": "measured",
            "elf": os.path.relpath(p, "/tmp") if p.startswith("/tmp") else os.path.relpath(p, ROOT),
            "elf_bytes": os.path.getsize(p),
            "elf_sha256": hashlib.sha256(open(p, "rb").read()).hexdigest(),
            "cases": len(rows), "passed": sum(r["pass"] for r in rows),
            "expected_success": sum(r["expect_ok"] for r in rows), "success_ok": len(ok),
            "expected_refusal": len(bad), "refusal_ok": sum((not r["ok"]) and r["state_ok"] and r["unchanged_on_refusal"] for r in bad),
            "primary_action_cu_mean": round(statistics.mean(prim), 2) if prim else None,
            "primary_action_cu_min": min(prim) if prim else None, "primary_action_cu_max": max(prim) if prim else None,
            "primary_action_calls": len(prim),
            "all_success_cu_mean": round(statistics.mean([r["cu"] for r in ok]), 2) if ok else None,
            "refusal_cu_mean": round(statistics.mean(ref), 2) if ref else None,
            "refusal_cu_min": min(ref) if ref else None, "refusal_cu_max": max(ref) if ref else None,
            "per_case": [{"case": r["case"], "expect_ok": r["expect_ok"], "ok": r["ok"], "code": r["code"], "cu": r["cu"], "pass": r["pass"]} for r in rows],
        }
json.dump(summary, open(os.path.join(ROOT, "summary-beat2.json"), "w"), indent=1)
for lane, d in summary.items():
    print("==", lane)
    for impl, v in d.items():
        if v["status"] != "measured":
            print(f"  {impl}: not run"); continue
        print(f"  {impl:10s} elf={v['elf_bytes']:7d} pass={v['passed']}/{v['cases']} succ={v['success_ok']}/{v['expected_success']} refuse={v['refusal_ok']}/{v['expected_refusal']} primary_cu={v['primary_action_cu_mean']} ({v['primary_action_cu_min']}-{v['primary_action_cu_max']}, n={v['primary_action_calls']}) all_ok_cu={v['all_success_cu_mean']} refusal_cu={v['refusal_cu_mean']} ({v['refusal_cu_min']}-{v['refusal_cu_max']})")
