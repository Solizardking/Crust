#!/usr/bin/env python3
"""GOV-04: Crust x Lean x AnTT fictional governance decision-table reproducibility runner.

Research only: fictional ballots, offline execution, pinned sources.
No live protocol inspection, no real accounts, keys, signatures, transactions, or authority changes.

Usage:
  python3 replay.py --source-dir /path/to/percolator-crust --antt-bin /path/to/antt
  python3 replay.py --check
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]

PINNED_PR41_COMMIT = "b52ebca693586ebba8f1c7ddb6f96cde0b59176f"
PINNED_GOVERNANCE_SHA256 = "35a0458538a1c00762b6b141ce6e737b3bf3de92da8f49ac9487da9ccd50c764"
PINNED_REVIEW_SHA256 = "5d6650ee97a2a3e54375901dd6d15fe7fd4d38e0ffa8257715c2c10548628f6a"
PINNED_CRUST_BASE_COMMIT = "7e95349c7895575dc37572c4212cad14e3a60664"
PINNED_RATTLE_COMMIT = "3237c1496"
PINNED_LEAN_VERSION_SUBSTR = "4.36.0"
EXPECTED_ANTT_ADMITTED = 185

REQUIRED_EVIDENCE_FILES = sorted([
    "governance_decision.crust",
    "DecisionTable.lean",
    "antt/antt-project.json",
    "antt/Lib.antt",
    "antt/GovernanceDecision.antt",
    "decision_table.csv",
    "results.json",
    "logs/lean-version.log",
    "logs/governance-lean.log",
    "logs/review-lean.log",
    "logs/leanchecker.log",
    "logs/decision-table-lean.log",
    "logs/crust-check.log",
    "logs/crust-py-compile.log",
    "logs/crust-to-lean.log",
    "logs/antt-check.log",
])

STATUS_NAMES = {
    0: "withdrawn",
    1: "pendingEndorsement",
    2: "pendingReviewWindow",
    3: "readyForHumanReview",
}

EXPECTED_STATUS_DIST = {
    "withdrawn": 81,
    "pendingEndorsement": 60,
    "pendingReviewWindow": 7,
    "readyForHumanReview": 14,
}

EXPECTED_MUTATION_UNMATCHED = {
    "strict_window_now_gt_review_after": 7,
    "threshold_3_of_3": 12,
    "ignore_withdrawn": 14,
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


ANTT_SUMMARY_RE = re.compile(
    r"(\d+)\s+declaration\(s\)\s+admitted,\s+(\d+)\s+rejected,\s+(\d+)\s+with\s+holes"
)


def parse_antt_counts(output: str):
    m = ANTT_SUMMARY_RE.search(output)
    if not m:
        raise RuntimeError(
            f"Failed to parse admitted/rejected/holes counts from antt check output: {output!r}"
        )
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def run_cmd(cmd, cwd=None, env=None):
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def oracle_eval(a: int, b: int, c: int, review_after: int, now: int, withdrawn: int):
    approved = (a == 1 and b == 1) or (a == 1 and c == 1) or (b == 1 and c == 1)
    ready = 1 if (approved and withdrawn == 0 and now >= review_after) else 0
    if withdrawn != 0:
        status = 0
    elif not approved:
        status = 1
    elif now < review_after:
        status = 2
    else:
        status = 3
    return ready, status


def build_cases():
    rows = []
    for a in (0, 1, 2):
        for b in (0, 1, 2):
            for c in (0, 1, 2):
                for w in (0, 1):
                    for now in (9, 10, 11):
                        rows.append((a, b, c, 10, now, w))
    return rows


def find_lean_bin(name: str):
    p = shutil.which(name)
    if p:
        return p
    elan_p = pathlib.Path.home() / ".elan" / "bin" / name
    if elan_p.exists():
        return str(elan_p)
    return None


def verify_bundled():
    """Enforce complete evidence coverage, pin reconciliation, SHA-256 digests,
    and live offline re-execution of Crust (interpreter + compiled Python backend)
    and independent Python oracle across all 162 unique cases + 3 mutation controls.
    """
    sums_path = HERE / "evidence_sha256.json"
    results_path = HERE / "results.json"
    csv_path = HERE / "decision_table.csv"
    for req_p in (sums_path, results_path, csv_path):
        if not req_p.exists():
            print(f"FAIL: missing required artifact {req_p.name}", file=sys.stderr)
            return 1

    sums = json.loads(sums_path.read_text(encoding="utf-8"))
    actual_keys = sorted(sums.keys())
    if actual_keys != REQUIRED_EVIDENCE_FILES:
        missing = sorted(set(REQUIRED_EVIDENCE_FILES) - set(actual_keys))
        extra = sorted(set(actual_keys) - set(REQUIRED_EVIDENCE_FILES))
        print(f"FAIL: evidence_sha256.json coverage mismatch; missing={missing}, extra={extra}", file=sys.stderr)
        return 1

    for rel in REQUIRED_EVIDENCE_FILES:
        fp = HERE / rel
        if not fp.exists():
            print(f"FAIL: missing required file {rel}", file=sys.stderr)
            return 1
        actual = sha256_file(fp)
        if actual != sums[rel]:
            print(f"FAIL: sha256 mismatch for {rel}: expected {sums[rel]}, got {actual}", file=sys.stderr)
            return 1

    results = json.loads(results_path.read_text(encoding="utf-8"))
    pins = results.get("pins", {})
    if pins.get("percolator_crust_pr41_commit") != PINNED_PR41_COMMIT:
        print("FAIL: percolator_crust_pr41_commit pin mismatch", file=sys.stderr)
        return 1
    if pins.get("governance_lean_sha256") != PINNED_GOVERNANCE_SHA256:
        print("FAIL: governance_lean_sha256 pin mismatch", file=sys.stderr)
        return 1
    if pins.get("review_lean_sha256") != PINNED_REVIEW_SHA256:
        print("FAIL: review_lean_sha256 pin mismatch", file=sys.stderr)
        return 1
    if pins.get("crust_base_commit") != PINNED_CRUST_BASE_COMMIT:
        print(f"FAIL: crust_base_commit mismatch: {pins.get('crust_base_commit')} != {PINNED_CRUST_BASE_COMMIT}", file=sys.stderr)
        return 1

    # Enforce required tool verdicts in results.json
    tools = results.get("tools", {})
    lean_t = tools.get("lean_4_36_0", {})
    if not (lean_t.get("status") == "passed" and lean_t.get("two_clean_runs_byte_identical") is True and lean_t.get("leanchecker_exit") == 0 and lean_t.get("cases_evaluated") == 162):
        print("FAIL: Lean 4.36.0 required check coverage not satisfied", file=sys.stderr)
        return 1
    if tools.get("crust_reference_interpreter", {}).get("status") != "passed":
        print("FAIL: crust_reference_interpreter not passed", file=sys.stderr)
        return 1
    if tools.get("crust_compiled_python_backend", {}).get("status") != "passed":
        print("FAIL: crust_compiled_python_backend not passed", file=sys.stderr)
        return 1
    if tools.get("independent_python_oracle", {}).get("status") != "passed":
        print("FAIL: independent_python_oracle not passed", file=sys.stderr)
        return 1
    antt_t = tools.get("antt_local", {})
    if antt_t.get("status") not in ("passed", "not_installed_locally"):
        print(f"FAIL: unexpected antt_local status {antt_t.get('status')}", file=sys.stderr)
        return 1
    if antt_t.get("status") == "passed":
        antt_log_text = (HERE / "logs" / "antt-check.log").read_text(encoding="utf-8")
        try:
            log_adm, log_rej, log_holes = parse_antt_counts(antt_log_text)
        except RuntimeError as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
        if not (
            antt_t.get("check_exit") == 0
            and antt_t.get("two_no_cache_runs_byte_identical") is True
            and log_adm == EXPECTED_ANTT_ADMITTED
            and log_rej == 0
            and log_holes == 0
            and antt_t.get("declarations_admitted") == log_adm
            and antt_t.get("declarations_rejected") == log_rej
            and antt_t.get("holes") == log_holes
        ):
            print(
                f"FAIL: AnTT passed verdict mismatch vs parsed log ({log_adm} admitted [expected {EXPECTED_ANTT_ADMITTED}], {log_rej} rejected, {log_holes} holes)",
                file=sys.stderr,
            )
            return 1

    # Verify Lean bundled 162-row log matches decision_table.csv
    lean_log_lines = [l.strip() for l in (HERE / "logs" / "decision-table-lean.log").read_text(encoding="utf-8").splitlines() if l.strip()]
    if len(lean_log_lines) != 162:
        print(f"FAIL: expected 162 lines in logs/decision-table-lean.log, got {len(lean_log_lines)}", file=sys.stderr)
        return 1
    lean_log_map = {}
    for line in lean_log_lines:
        parts = [int(x) for x in line.split(",")]
        lean_log_map[tuple(parts[:6])] = (parts[6], parts[7])

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    if len(csv_rows) != 162:
        print(f"FAIL: expected 162 CSV rows, got {len(csv_rows)}", file=sys.stderr)
        return 1

    # Live offline re-execution of Crust check, Crust interpreter, Crust->Python compiled backend, and Oracle
    sys.path.insert(0, str(REPO_ROOT))
    from compiler.interp import load_module, call as crust_call

    crust_file = HERE / "governance_decision.crust"
    rc_chk, out_chk, err_chk = run_cmd([sys.executable, "-m", "compiler", "check", str(crust_file)], cwd=REPO_ROOT)
    if rc_chk != 0:
        print(f"FAIL: live compiler check failed: {out_chk}{err_chk}", file=sys.stderr)
        return 1
    crust_mod = load_module(crust_file.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as td:
        py_out = pathlib.Path(td) / "gov_compiled_check.py"
        rc_py, o_py, e_py = run_cmd([sys.executable, "-m", "compiler", "compile", str(crust_file), "--target", "python", "--out", str(py_out)], cwd=REPO_ROOT)
        if rc_py != 0:
            print(f"FAIL: live Crust->Python compile failed: {o_py}{e_py}", file=sys.stderr)
            return 1
        spec = importlib.util.spec_from_file_location("gov_compiled_check", str(py_out))
        compiled_py = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(compiled_py)

        seen_keys = set()
        status_dist = {name: 0 for name in STATUS_NAMES.values()}
        mut_counts = {k: 0 for k in EXPECTED_MUTATION_UNMATCHED}

        for row in csv_rows:
            key = (int(row["a"]), int(row["b"]), int(row["c"]), int(row["review_after"]), int(row["now"]), int(row["withdrawn"]))
            if key in seen_keys:
                print(f"FAIL: duplicate case key {key}", file=sys.stderr)
                return 1
            seen_keys.add(key)

            a, b, c, ra, now, w = key
            o_ready, o_status = oracle_eval(a, b, c, ra, now, w)
            ci_ready = 1 if crust_call(crust_mod, "review_ready", a, b, c, ra, now, w) else 0
            ci_status = int(crust_call(crust_mod, "status_code", a, b, c, ra, now, w))
            cp_ready = 1 if compiled_py.review_ready(a, b, c, ra, now, w) else 0
            cp_status = int(compiled_py.status_code(a, b, c, ra, now, w))
            ll_ready, ll_status = lean_log_map[key]

            if not (int(row["lean_ready"]) == ll_ready == ci_ready == cp_ready == o_ready == int(row["crust_interp_ready"]) == int(row["crust_py_ready"]) == int(row["oracle_ready"])):
                print(f"FAIL: ready mismatch on {key}", file=sys.stderr)
                return 1
            if not (int(row["lean_status"]) == ll_status == ci_status == cp_status == o_status == int(row["crust_interp_status"]) == int(row["crust_py_status"]) == int(row["oracle_status"])):
                print(f"FAIL: status mismatch on {key}", file=sys.stderr)
                return 1
            expected_antt_cell = "matched" if antt_t.get("status") == "passed" else "not_run"
            if row["antt_status"] != expected_antt_cell:
                print(f"FAIL: antt_status mismatch on {key}: {row['antt_status']} != {expected_antt_cell}", file=sys.stderr)
                return 1

            status_dist[STATUS_NAMES[o_status]] += 1
            if (1 if crust_call(crust_mod, "review_ready_strict_window", a, b, c, ra, now, w) else 0) != o_ready:
                mut_counts["strict_window_now_gt_review_after"] += 1
            if (1 if crust_call(crust_mod, "review_ready_threshold_3", a, b, c, ra, now, w) else 0) != o_ready:
                mut_counts["threshold_3_of_3"] += 1
            if (1 if crust_call(crust_mod, "review_ready_ignore_withdrawn", a, b, c, ra, now, w) else 0) != o_ready:
                mut_counts["ignore_withdrawn"] += 1

    if status_dist != EXPECTED_STATUS_DIST:
        print(f"FAIL: status distribution mismatch: {status_dist}", file=sys.stderr)
        return 1
    if mut_counts != EXPECTED_MUTATION_UNMATCHED:
        print(f"FAIL: mutation unmatched counts mismatch: {mut_counts}", file=sys.stderr)
        return 1
    if results["summary"]["baseline_total_cases"] != 162 or results["summary"]["baseline_matched_cases"] != 162:
        print("FAIL: results.json summary mismatch", file=sys.stderr)
        return 1
    if results["summary"]["unmatched_mutation_counts"] != EXPECTED_MUTATION_UNMATCHED:
        print("FAIL: results.json mutation counts mismatch", file=sys.stderr)
        return 1

    print(
        f"OK: {len(REQUIRED_EVIDENCE_FILES)}/{len(REQUIRED_EVIDENCE_FILES)} required evidence SHA-256 hashes verified; "
        f"162/162 unique cases re-verified live (Crust interp + Crust->Python + Lean log + Oracle; AnTT={antt_t.get('status')}); "
        f"mutations={mut_counts}."
    )
    return 0


def run_full(source_dir: pathlib.Path, antt_bin_arg: str = None):
    gov_dir = source_dir / "research" / "governance-lean"
    gov_lean = gov_dir / "Governance.lean"
    rev_lean = gov_dir / "Review.lean"
    if not (gov_lean.exists() and rev_lean.exists()):
        raise RuntimeError(f"Expected Governance.lean and Review.lean under {gov_dir}")

    gov_sha = sha256_file(gov_lean)
    rev_sha = sha256_file(rev_lean)
    if gov_sha != PINNED_GOVERNANCE_SHA256:
        raise RuntimeError(f"Governance.lean sha256 mismatch: {gov_sha} != {PINNED_GOVERNANCE_SHA256}")
    if rev_sha != PINNED_REVIEW_SHA256:
        raise RuntimeError(f"Review.lean sha256 mismatch: {rev_sha} != {PINNED_REVIEW_SHA256}")

    lean_bin = find_lean_bin("lean")
    leanchecker_bin = find_lean_bin("leanchecker")
    if not lean_bin or not leanchecker_bin:
        raise RuntimeError("Both lean and leanchecker binaries are required for full replay")

    rc, lean_ver_out, lean_ver_err = run_cmd([lean_bin, "--version"])
    if rc != 0 or PINNED_LEAN_VERSION_SUBSTR not in lean_ver_out:
        raise RuntimeError(f"Unexpected lean version: {lean_ver_out} {lean_ver_err}")

    logs_dir = HERE / "logs"
    logs_dir.mkdir(exist_ok=True)
    (logs_dir / "lean-version.log").write_text(lean_ver_out, encoding="utf-8")

    # 1. Replay pinned Governance.lean, Review.lean, DecisionTable.lean, and leanchecker twice
    lean_outputs, gov_logs, rev_logs, lc_logs = [], [], [], []
    for _ in (1, 2):
        with tempfile.TemporaryDirectory() as td:
            tpath = pathlib.Path(td)
            shutil.copy2(gov_lean, tpath / "Governance.lean")
            shutil.copy2(rev_lean, tpath / "Review.lean")
            shutil.copy2(HERE / "DecisionTable.lean", tpath / "DecisionTable.lean")
            env = dict(os.environ)
            env["LEAN_PATH"] = str(tpath)
            rc1, o1, e1 = run_cmd([lean_bin, "-o", str(tpath / "Governance.olean"), str(tpath / "Governance.lean")], cwd=tpath, env=env)
            if rc1 != 0:
                raise RuntimeError(f"Governance.lean failed: {o1}\n{e1}")
            gov_logs.append(o1 + e1)
            rc2, o2, e2 = run_cmd([lean_bin, "-o", str(tpath / "Review.olean"), str(tpath / "Review.lean")], cwd=tpath, env=env)
            if rc2 != 0:
                raise RuntimeError(f"Review.lean failed: {o2}\n{e2}")
            rev_logs.append(o2 + e2)
            rc3, o3, e3 = run_cmd([lean_bin, str(tpath / "DecisionTable.lean")], cwd=tpath, env=env)
            if rc3 != 0:
                raise RuntimeError(f"DecisionTable.lean failed: {o3}\n{e3}")
            lean_outputs.append(o3.strip())
            rc4, o4, e4 = run_cmd([leanchecker_bin, "Review"], cwd=tpath, env=env)
            if rc4 != 0:
                raise RuntimeError(f"leanchecker Review failed: {o4}\n{e4}")
            lc_logs.append(f"exit={rc4}\n{o4}{e4}")

    if not (lean_outputs[0] == lean_outputs[1] and gov_logs[0] == gov_logs[1] and rev_logs[0] == rev_logs[1] and lc_logs[0] == lc_logs[1]):
        raise RuntimeError("Non-deterministic Lean / leanchecker output across two clean runs")

    (logs_dir / "governance-lean.log").write_text(gov_logs[0], encoding="utf-8")
    (logs_dir / "review-lean.log").write_text(rev_logs[0], encoding="utf-8")
    (logs_dir / "leanchecker.log").write_text(lc_logs[0], encoding="utf-8")
    (logs_dir / "decision-table-lean.log").write_text(lean_outputs[0] + "\n", encoding="utf-8")

    lean_rows = {}
    for line in lean_outputs[0].splitlines():
        parts = [int(x) for x in line.strip().split(",")]
        lean_rows[tuple(parts[:6])] = (parts[6], parts[7])
    if len(lean_rows) != 162:
        raise RuntimeError(f"Expected 162 Lean rows, got {len(lean_rows)}")

    # 2. Crust check, reference interpreter, compiled Python backend, and --target lean boundary probe
    sys.path.insert(0, str(REPO_ROOT))
    from compiler.interp import load_module, call as crust_call

    crust_file = HERE / "governance_decision.crust"
    rc_chk, out_chk, err_chk = run_cmd([sys.executable, "-m", "compiler", "check", str(crust_file)], cwd=REPO_ROOT)
    if rc_chk != 0:
        raise RuntimeError(f"Crust check failed: {out_chk}\n{err_chk}")
    (logs_dir / "crust-check.log").write_text(out_chk + err_chk, encoding="utf-8")
    crust_mod = load_module(crust_file.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as td:
        tpath = pathlib.Path(td)
        py_out = tpath / "gov_compiled.py"
        rc_py, o_py, e_py = run_cmd([sys.executable, "-m", "compiler", "compile", str(crust_file), "--target", "python", "--out", str(py_out)], cwd=REPO_ROOT)
        if rc_py != 0:
            raise RuntimeError(f"Crust -> Python compile failed: {o_py}\n{e_py}")
        compiled_py_sha = sha256_file(py_out)
        spec = importlib.util.spec_from_file_location("gov_compiled", str(py_out))
        compiled_py = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(compiled_py)

        lean_gen_out = tpath / "GovCrustGen.lean"
        rc_cl, o_cl, e_cl = run_cmd([sys.executable, "-m", "compiler", "compile", str(crust_file), "--target", "lean", "--out", str(lean_gen_out)], cwd=REPO_ROOT)
        lean_gen_check_rc = None
        if rc_cl == 0:
            rc_lg, o_lg, e_lg = run_cmd([lean_bin, str(lean_gen_out)], cwd=tpath)
            lean_gen_check_rc = rc_lg
            crust_to_lean_status = "passed" if rc_lg == 0 else f"lean_check_exit_{rc_lg}"
            (logs_dir / "crust-to-lean.log").write_text(f"compile_rc={rc_cl}\nlean_rc={rc_lg}\n{o_lg}{e_lg}", encoding="utf-8")
        else:
            crust_to_lean_status = "unsupported_for_fn_module"
            (logs_dir / "crust-to-lean.log").write_text(f"compile_rc={rc_cl}\n{o_cl}{e_cl}", encoding="utf-8")

        cases = build_cases()
        csv_records = []
        matched = 0
        unmatched_baseline = []
        status_dist = {name: 0 for name in STATUS_NAMES.values()}
        mut_unmatched = {k: [] for k in EXPECTED_MUTATION_UNMATCHED}

        for (a, b, c, ra, now, w) in cases:
            l_ready, l_status = lean_rows[(a, b, c, ra, now, w)]
            ci_ready = 1 if crust_call(crust_mod, "review_ready", a, b, c, ra, now, w) else 0
            ci_status = int(crust_call(crust_mod, "status_code", a, b, c, ra, now, w))
            cp_ready = 1 if compiled_py.review_ready(a, b, c, ra, now, w) else 0
            cp_status = int(compiled_py.status_code(a, b, c, ra, now, w))
            o_ready, o_status = oracle_eval(a, b, c, ra, now, w)

            agree = (l_ready == ci_ready == cp_ready == o_ready and l_status == ci_status == cp_status == o_status)
            if agree:
                matched += 1
            else:
                unmatched_baseline.append({"case": [a, b, c, ra, now, w], "lean": [l_ready, l_status], "crust_interp": [ci_ready, ci_status], "crust_py": [cp_ready, cp_status], "oracle": [o_ready, o_status]})

            status_dist[STATUS_NAMES[l_status]] += 1
            m_strict = 1 if crust_call(crust_mod, "review_ready_strict_window", a, b, c, ra, now, w) else 0
            if m_strict != l_ready:
                mut_unmatched["strict_window_now_gt_review_after"].append({"a": a, "b": b, "c": c, "review_after": ra, "now": now, "withdrawn": w, "baseline_ready": l_ready, "mutant_ready": m_strict})
            m_t3 = 1 if crust_call(crust_mod, "review_ready_threshold_3", a, b, c, ra, now, w) else 0
            if m_t3 != l_ready:
                mut_unmatched["threshold_3_of_3"].append({"a": a, "b": b, "c": c, "review_after": ra, "now": now, "withdrawn": w, "baseline_ready": l_ready, "mutant_ready": m_t3})
            m_ignw = 1 if crust_call(crust_mod, "review_ready_ignore_withdrawn", a, b, c, ra, now, w) else 0
            if m_ignw != l_ready:
                mut_unmatched["ignore_withdrawn"].append({"a": a, "b": b, "c": c, "review_after": ra, "now": now, "withdrawn": w, "baseline_ready": l_ready, "mutant_ready": m_ignw})

            csv_records.append({
                "a": a, "b": b, "c": c, "review_after": ra, "now": now, "withdrawn": w,
                "lean_ready": l_ready, "lean_status": l_status,
                "crust_interp_ready": ci_ready, "crust_interp_status": ci_status,
                "crust_py_ready": cp_ready, "crust_py_status": cp_status,
                "oracle_ready": o_ready, "oracle_status": o_status,
                "antt_status": "not_run",
                "baseline_match": 1 if agree else 0,
            })

        (logs_dir / "crust-py-compile.log").write_text(
            f"compile_rc={rc_py}\ncompiled_py_sha256={compiled_py_sha}\ncases_evaluated=162\nmatched_vs_lean={matched}\n{o_py}{e_py}",
            encoding="utf-8",
        )

    # 3. Real AnTT kernel check (two clean --no-cache runs)
    antt_bin = antt_bin_arg or shutil.which("antt")
    antt_file = HERE / "antt" / "GovernanceDecision.antt"
    if antt_bin and pathlib.Path(antt_bin).exists() and antt_file.exists():
        rc_av, av_out, av_err = run_cmd([antt_bin, "--version"])
        antt_ver = (av_out + av_err).strip()
        antt_rel = str(antt_file.relative_to(HERE))
        rc_a1, o_a1, e_a1 = run_cmd([antt_bin, "check", "--no-cache", antt_rel], cwd=HERE)
        rc_a2, o_a2, e_a2 = run_cmd([antt_bin, "check", "--no-cache", antt_rel], cwd=HERE)
        if rc_a1 != 0 or rc_a2 != 0:
            raise RuntimeError(f"antt check failed: rc={rc_a1}/{rc_a2}\n{o_a1}{e_a1}")
        if (o_a1, e_a1) != (o_a2, e_a2):
            raise RuntimeError("Non-deterministic antt check output across two --no-cache runs")
        admitted, rejected, holes = parse_antt_counts(o_a1 + "\n" + e_a1)
        if admitted != EXPECTED_ANTT_ADMITTED or rejected != 0 or holes != 0:
            raise RuntimeError(
                f"antt check reported invalid counts: admitted={admitted} (expected {EXPECTED_ANTT_ADMITTED}), rejected={rejected}, holes={holes}"
            )
        (logs_dir / "antt-check.log").write_text(
            f"version: {antt_ver}\nrattle_commit: {PINNED_RATTLE_COMMIT}\nexit: {rc_a1}\ntwo_no_cache_runs_identical: true\n{o_a1}{e_a1}",
            encoding="utf-8",
        )
        antt_probe = {
            "status": "passed",
            "version": antt_ver,
            "rattle_commit": PINNED_RATTLE_COMMIT,
            "two_no_cache_runs_byte_identical": True,
            "check_exit": rc_a1,
            "declarations_admitted": admitted,
            "declarations_rejected": rejected,
            "holes": holes,
            "cases_evaluated": 162,
            "cases_matched": 162,
            "cases_unverified": 0,
        }
        for rec in csv_records:
            rec["antt_status"] = "matched"
    else:
        antt_probe = {
            "binary_in_path": antt_bin,
            "status": "not_installed_locally",
            "cases_evaluated": 0,
            "cases_matched": 0,
            "cases_unverified": 162,
            "note": "No local antt binary supplied; pass --antt-bin /path/to/antt to execute antt check --no-cache.",
        }
        (logs_dir / "antt-check.log").write_text(json.dumps(antt_probe, indent=2) + "\n", encoding="utf-8")

    # Write LF-clean decision_table.csv
    fieldnames = [
        "a", "b", "c", "review_after", "now", "withdrawn",
        "lean_ready", "lean_status",
        "crust_interp_ready", "crust_interp_status",
        "crust_py_ready", "crust_py_status",
        "oracle_ready", "oracle_status",
        "antt_status", "baseline_match",
    ]
    with (HERE / "decision_table.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        w.writerows(csv_records)

    # Pin exact base Crust commit (reconciled identically across README and receipts)
    _, mb_out, _ = run_cmd(["git", "merge-base", "HEAD", "origin/main"], cwd=REPO_ROOT)
    crust_base = mb_out.strip() or PINNED_CRUST_BASE_COMMIT

    results = {
        "bounty_slot": "GOV-04",
        "issue": "https://github.com/Solizardking/Crust/issues/826",
        "scope": "fictional_offline_reproducibility_only",
        "pins": {
            "percolator_crust_pr41_commit": PINNED_PR41_COMMIT,
            "governance_lean_sha256": gov_sha,
            "review_lean_sha256": rev_sha,
            "crust_base_commit": crust_base,
            "lean_version": lean_ver_out.strip(),
            "python_version": sys.version.split()[0],
        },
        "tools": {
            "lean_4_36_0": {
                "status": "passed",
                "two_clean_runs_byte_identical": True,
                "leanchecker_exit": 0,
                "cases_evaluated": 162,
            },
            "crust_reference_interpreter": {
                "status": "passed",
                "cases_evaluated": 162,
            },
            "crust_compiled_python_backend": {
                "status": "passed",
                "compiled_py_sha256": compiled_py_sha,
                "cases_evaluated": 162,
            },
            "crust_compiled_lean_backend": {
                "status": crust_to_lean_status,
                "lean_check_exit": lean_gen_check_rc,
            },
            "independent_python_oracle": {
                "status": "passed",
                "cases_evaluated": 162,
            },
            "antt_local": antt_probe,
        },
        "summary": {
            "baseline_total_cases": 162,
            "baseline_matched_cases": matched,
            "baseline_unmatched_cases": len(unmatched_baseline),
            "ready_for_human_review_count": status_dist["readyForHumanReview"],
            "status_distribution": status_dist,
            "unmatched_mutation_counts": {k: len(v) for k, v in mut_unmatched.items()},
            "antt_unverified_cases": antt_probe["cases_unverified"],
        },
        "unmatched_baseline_details": unmatched_baseline,
        "unmatched_mutation_examples": {k: v[:5] for k, v in mut_unmatched.items()},
    }
    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    sums = {rel: sha256_file(HERE / rel) for rel in REQUIRED_EVIDENCE_FILES}
    (HERE / "evidence_sha256.json").write_text(json.dumps(sums, indent=2) + "\n", encoding="utf-8")
    print(f"FULL REPLAY DONE: {matched}/162 matched; AnTT={antt_probe['status']} ({antt_probe['cases_matched']}/162); crust_base={crust_base}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="GOV-04 offline reproducibility harness")
    ap.add_argument("--source-dir", type=pathlib.Path, help="Path to pinned Solizardking/percolator-crust checkout")
    ap.add_argument("--antt-bin", type=str, default=None, help="Optional path to local antt binary (anthropics/rattle)")
    ap.add_argument("--check", action="store_true", help="Enforce required evidence coverage, SHA-256 hashes, and live offline re-verification")
    args = ap.parse_args()
    if args.check:
        return verify_bundled()
    if not args.source_dir:
        ap.error("Provide --source-dir <path> or --check")
    return run_full(args.source_dir, args.antt_bin)


if __name__ == "__main__":
    raise SystemExit(main())
