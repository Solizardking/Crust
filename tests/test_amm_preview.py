import copy
import hashlib
import importlib.util
import json
import random
import subprocess
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


oracle = _load("benchmarks/amm-arena/oracle.py", "amm_oracle")
gen = _load("scripts/generate_amm_evidence.py", "amm_evidence_gen")


class AmmPreviewTests(unittest.TestCase):
    def test_quote_matches_oracle_including_fee_out_and_boundaries(self):
        rng = random.Random(1269)
        m = oracle.MASK64
        # Explicit boundary & edge cases
        rows = [
            [10**12, 5 * 10**12, 1, 10**6, 0],
            [10**12, 5 * 10**12, 2, 5 * 10**9, 0],
            [10**12, 5 * 10**12, 1, 10**6, m],
            [1000, 1000, 1, 1, 0],           # small rounding
            [m, 200, 1, 1, 0],               # reserve overflow
            [m - 1, 200, 1, 2, 0],           # exact u64 overflow boundary
            [0, 200, 1, 10, 0],              # zero reserve X
            [200, 0, 1, 10, 0],              # zero reserve Y
            [0, 0, 1, 10, 0],                # both reserves zero
            [10, 10, 1, 0, 0],               # zero amount in
            [10, 10, 2, 0, 0],               # zero amount in reversed
            [1, 1, 1, 1, 0],                 # minimal reserves
            [1, 2, 1, 10**6, 0],             # out == rout - 1
            [10**9, 10**9, 1, 999, 0],       # fee boundary < 1000
            [10**9, 10**9, 1, 1000, 0],      # fee boundary == 1000
            [10**9, 10**9, 1, 1001, 0],      # fee boundary > 1000
        ]
        # Exact min_out == out (accepted) and min_out == out + 1 (slippage refusal)
        for tag in (1, 2):
            code, _, nums = oracle.process((1, 10**12, 5 * 10**12), tag, 10**7, 0)
            self.assertEqual(code, 0)
            exact_out = nums[1]
            rows.append([10**12, 5 * 10**12, tag, 10**7, exact_out])
            rows.append([10**12, 5 * 10**12, tag, 10**7, exact_out + 1])

        vals = [0, 1, 999, 1000, 1001, 10**12, m, m - 1]
        for _ in range(520):
            rows.append([rng.choice(vals), rng.choice(vals), rng.choice([1, 2]), rng.choice(vals), rng.choice(vals)])
        for _ in range(520):
            rows.append([rng.randrange(1, m), rng.randrange(1, m), rng.choice([1, 2]), rng.randrange(1, m), rng.randrange(0, m)])

        program = (
            'const fs=require("node:fs"), {quote,u64}=require("./site/amm.js");'
            'const rows=JSON.parse(fs.readFileSync(0,"utf8"));'
            'const out=rows.map(([x,y,t,a,b])=>quote(u64(x),u64(y),t,u64(a),u64(b)));'
            'console.log(JSON.stringify(out,(_,v)=>typeof v==="bigint"?String(v):v));'
        )
        data = [[str(x), str(y), t, str(a), str(b)] for x, y, t, a, b in rows]
        run = subprocess.run(["node", "-e", program], input=json.dumps(data), text=True, capture_output=True, check=True, cwd=ROOT)
        results = json.loads(run.stdout)
        self.assertEqual(len(rows), len(results))
        accepted_checked = 0
        for (x, y, t, a, b), result in zip(rows, results):
            try:
                code, state, nums = oracle.process((1, x, y), t, a, b)
            except oracle.Abort:
                code, state, nums = "abort", (1, x, y), None
            self.assertEqual((result["code"], int(result["x"]), int(result["y"])), (code, state[1], state[2]))
            self.assertEqual(result["changed"], code == 0)
            if code == 0:
                accepted_checked += 1
                expected_fee = (a // 1000) * 3 + ((a % 1000) * 3) // 1000
                self.assertEqual(int(result["out"]), nums[1])
                self.assertEqual(int(result["fee"]), expected_fee)
                self.assertGreaterEqual(int(result["x"]) * int(result["y"]), x * y)
            elif code == oracle.SLIPPAGE:
                self.assertEqual(int(result["out"]), nums[0])
        self.assertGreater(accepted_checked, 100)

    def test_pinned_evidence_matches_generator_and_rejects_tampering(self):
        committed = json.loads((ROOT / "site/amm-evidence.json").read_text(encoding="utf-8"))
        gen.validate_payload(committed)
        self.assertEqual(
            (ROOT / "site/amm-evidence.json").read_text(encoding="utf-8"),
            gen.render_json(gen.build_payload()),
        )
        self.assertFalse(committed["deployed"])
        self.assertFalse(committed["independent_review"])
        self.assertFalse(committed["devnet_qualified"])
        self.assertFalse(committed["mainnet_ready"])
        self.assertEqual(committed["linked"]["calls"], 500)
        self.assertEqual((committed["baseline"]["nolog"], committed["candidate"]["nolog"]), (95.5, 67.5))
        self.assertEqual(committed["proof"]["total"] - committed["proof"]["checked"], 17)

        gen.validate_browser_pin((ROOT / "site/amm-evidence.json").read_bytes())
        # Canonical manifest re-hashing is NOT sufficient to replace the raw pin.
        repinned = copy.deepcopy(committed)
        repinned["linked"]["calls"] = 999
        del repinned["manifest_sha256"]
        repinned["manifest_sha256"] = hashlib.sha256(
            json.dumps(repinned, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        gen.validate_payload(repinned)
        with self.assertRaises(ValueError):
            gen.validate_browser_pin(gen.render_json(repinned).encode())

        # Negative generator validation cases
        bad_extra = copy.deepcopy(committed)
        bad_extra["unexpected_key"] = True
        with self.assertRaises(ValueError):
            gen.validate_payload(bad_extra)

        bad_digest = copy.deepcopy(committed)
        bad_digest["manifest_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            gen.validate_payload(bad_digest)

    def test_js_evidence_validator_fail_closed(self):
        valid = json.loads((ROOT / "site/amm-evidence.json").read_text(encoding="utf-8"))
        bad_cases = []
        for flag in ("deployed", "independent_review", "devnet_qualified", "mainnet_ready"):
            c = copy.deepcopy(valid)
            c[flag] = True
            bad_cases.append((f"flag_{flag}", c))
        c = copy.deepcopy(valid); c["schema"] = "crust/other/v1"; bad_cases.append(("bad_schema", c))
        c = copy.deepcopy(valid); c["baseline"]["nolog"] = 0; bad_cases.append(("zero_baseline", c))
        c = copy.deepcopy(valid); c["candidate"]["nolog"] = -1; bad_cases.append(("neg_candidate", c))
        c = copy.deepcopy(valid); c["candidate"]["nolog"] = 999; bad_cases.append(("cand_gt_base", c))
        c = copy.deepcopy(valid); c["proof"]["checked"] = 99; bad_cases.append(("checked_gt_total", c))
        c = copy.deepcopy(valid); c["sources"][0]["url"] = "https://github.com/Solizardking/Crust/blob/main/foo"; bad_cases.append(("unpinned_url", c))
        c = copy.deepcopy(valid); c["sources"][0]["sha256"] = "not-a-hash"; bad_cases.append(("bad_sha", c))
        c = copy.deepcopy(valid); c["manifest_sha256"] = "short"; bad_cases.append(("bad_manifest", c))

        c = copy.deepcopy(valid); c["competitors"][2]["nolog"] = -1; bad_cases.append(("negative_competitor", c))
        c = copy.deepcopy(valid); c["proof"]["uncovered"] = 16; bad_cases.append(("wrong_uncovered", c))
        c = copy.deepcopy(valid); c["gates"][-1]["state"] = "local_passed"; bad_cases.append(("mainnet_passed", c))
        c = copy.deepcopy(valid); c["runtime_lanes"][-1]["status"] = "local_checked"; bad_cases.append(("oracle_passed", c))
        c = copy.deepcopy(valid); c["linked"]["calls"] = -1; bad_cases.append(("negative_calls", c))
        c = copy.deepcopy(valid); c["linked"]["calls"] = "500"; bad_cases.append(("string_calls", c))
        c = copy.deepcopy(valid); c["linked"]["receipt_sha256"] = "0" * 64; bad_cases.append(("wrong_receipt", c))
        c = copy.deepcopy(valid); c["candidate"]["secret"] = True; bad_cases.append(("unknown_nested_key", c))
        c = copy.deepcopy(valid); c["compiler_lane"]["candidate_ms"] = 0; bad_cases.append(("zero_compile_time", c))
        c = copy.deepcopy(valid); c["candidate"]["bytes"] = 1.1; bad_cases.append(("fractional_size", c))
        c = copy.deepcopy(valid); c["competitors"][0]["bytes"] = 1; bad_cases.append(("mismatched_summary", c))

        program = (
            'const fs=require("node:fs"), {validateEvidence}=require("./site/amm.js");'
            'const {valid, bad}=JSON.parse(fs.readFileSync(0,"utf8"));'
            'validateEvidence(valid);'
            'const passedBad=[];'
            'for (const [name, payload] of bad) {'
            '  try { validateEvidence(payload); passedBad.push(name); } catch {}'
            '}'
            'console.log(JSON.stringify({passedBad}));'
        )
        run = subprocess.run(
            ["node", "-e", program],
            input=json.dumps({"valid": valid, "bad": bad_cases}),
            text=True,
            capture_output=True,
            check=True,
            cwd=ROOT,
        )
        out = json.loads(run.stdout)
        self.assertEqual(out["passedBad"], [])


    def test_pinned_source_reader_refuses_absent_or_changed_objects(self):
        data = gen.build_payload()
        with patch.object(gen.subprocess, "check_output", side_effect=subprocess.CalledProcessError(128, "git")):
            with self.assertRaisesRegex(ValueError, "Missing pinned source"):
                gen.verify_pinned_sources(data)
        with patch.object(gen.subprocess, "check_output", return_value=b"wrong bytes"):
            with self.assertRaisesRegex(ValueError, "Pinned source digest mismatch"):
                gen.verify_pinned_sources(data)

    def test_browser_raw_bytes_and_rendering_fail_closed(self):
        # Execute the same asynchronous pipeline the page uses. The DOM double
        # deliberately contains stale data so a failing second load cannot leave
        # the first load's metrics, proof badge, gate rows or links visible.
        program = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const crypto = require("node:crypto");
const { populateEvidence } = require("./site/amm.js");
const good = fs.readFileSync("site/amm-evidence.json");
const original = JSON.parse(good);
const clone = () => structuredClone(original);
function fakeEl() {
  return { textContent: "", className: "", style: {width: ""}, children: [],
    append(...xs) { this.children.push(...xs); },
    replaceChildren(...xs) { this.children = xs; } };
}
const nodes = new Map();
const by = id => {
  if (!nodes.has(id)) nodes.set(id, fakeEl());
  return nodes.get(id);
};
const doc = { createElement: fakeEl };
function response(bytes, ok = true) {
  return async (url, opts) => {
    assert.equal(url, "/amm-evidence.json");
    assert.equal(opts.cache, "no-store");
    assert.equal(opts.credentials, "omit");
    assert.equal(opts.redirect, "error");
    return {ok, arrayBuffer: async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)};
  };
}
const encoded = d => Buffer.from(JSON.stringify(d, null, 2) + "\n");
const canonical = d => {
  if (Array.isArray(d)) return "[" + d.map(canonical).join(",") + "]";
  if (d && typeof d === "object") return "{" + Object.keys(d).sort().map(k => JSON.stringify(k)+":"+canonical(d[k])).join(",") + "}";
  return JSON.stringify(d);
};
function rehash(d) {
  // Python and JS differ in integer-vs-float formatting; first construct the
  // digest in the original generator via Python in the separate generator test.
  // This test models an attacker changing the self-reported digest as well.
  delete d.manifest_sha256;
  d.manifest_sha256 = crypto.createHash("sha256").update(canonical(d)).digest("hex");
  return d;
}
const invalid = [];
for (const change of [
  d => d.linked.calls = 1234, d => d.competitors[2].nolog = -5,
  d => d.proof.uncovered = 0, d => d.gates[5].state = "local_passed",
  d => d.runtime_lanes[3].status = "local_checked", d => d.manifest_sha256 = "0".repeat(64),
  d => d.sources[0].sha256 = "a".repeat(64), d => d.baseline.logged = 1,
  d => d.proof.checked = 96, d => d.candidate.elf_sha256 = "b".repeat(64),
]) {
  const d = clone(); change(d); invalid.push(response(encoded(d)));
}
const forged = clone(); forged.linked.calls = 501; invalid.push(response(encoded(rehash(forged))));
invalid.push(
  response(Buffer.concat([good, Buffer.from(" ")])),
  response(Buffer.from("not JSON")),
  response(Buffer.alloc(65537)),
  response(good, false),
  async () => { throw Error("fetch failed"); },
);
(async () => {
  for (const failure of invalid) {
    assert.equal(await populateEvidence(by, doc, response(good), crypto.webcrypto), true);
    assert.equal(by("candidate-nolog").textContent, "67.50");
    assert.equal(by("proof-chip").textContent, "79 / 96 PATHS");
    assert.equal(by("bench-rows").children.length, 6);
    assert.equal(await populateEvidence(by, doc, failure, crypto.webcrypto), false);
    assert.equal(by("evidence-status").textContent, "EVIDENCE UNAVAILABLE");
    for (const id of ["baseline-nolog", "candidate-nolog", "bar-base-val", "bar-cand-val",
      "logged", "paths", "calls", "paths-note", "bench-scope", "comp-base", "comp-cand", "comp-note",
      "proof-summary", "proof-checked", "proof-uncovered", "proof-breakdown", "proof-boundary"]) {
      assert.equal(by(id).textContent, "—", id);
    }
    for (const id of ["bench-rows", "tradeoffs-list", "sources", "runtime-lanes", "gates-rows"]) {
      assert.equal(by(id).children.length, 0, id);
    }
    for (const id of ["bar-base-fill", "bar-cand-fill"]) assert.equal(by(id).style.width, "0%");
    assert.equal(by("proof-chip").className, "chip bad");
    assert.match(by("saving").textContent, /no fallback values shown/);
  }
  assert.equal(await populateEvidence(by, doc, response(good), {}), false);
  assert.equal(by("evidence-status").textContent, "EVIDENCE UNAVAILABLE");
  // Simulate a render failure after hero values have been written.
  assert.equal(await populateEvidence(by, {createElement() { throw Error("render failed"); }},
    response(good), crypto.webcrypto), false);
  assert.equal(by("candidate-nolog").textContent, "—");
  assert.equal(by("proof-chip").textContent, "EVIDENCE UNAVAILABLE");
  console.log(JSON.stringify({invalid: invalid.length + 2}));
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
        run = subprocess.run(["node", "-e", program], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), {"invalid": 18})

    def test_initial_html_has_no_unverified_proof_or_benchmark_values(self):
        html = (ROOT / "site/amm.html").read_text(encoding="utf-8")
        self.assertIn('id="proof-chip">LOADING…', html)
        self.assertIn('id="paths-note">Loading pinned proof scope…', html)
        self.assertNotIn('>79 / 96 PATHS<', html)
        self.assertNotIn('>17 wide-div', html)
        self.assertIn('.bar-fill.base{background:var(--line-strong);width:0%}',
                      (ROOT / "site/amm.css").read_text(encoding="utf-8"))
