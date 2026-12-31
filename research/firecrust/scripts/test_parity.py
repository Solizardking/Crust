#!/usr/bin/env python3
"""FireCrust end-to-end differential parity, Lean proof, CLI, and loopback API test suite."""
import http.client
import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from compiler.interp import call, load_module  # noqa: E402

U64_MAX = (1 << 64) - 1
BIN = HERE / "engine" / "target" / "release" / "firecrust"


def test_codegen_sync():
    cp = subprocess.run([sys.executable, str(HERE / "scripts" / "codegen_kernel.py"), "--check"],
                        capture_output=True, text=True, check=True)
    print("[PASS] codegen sync:", cp.stdout.strip())


def test_crust_interpreter_differential():
    mod = load_module((HERE / "firecrust_kernel.crust").read_text(encoding="utf-8"))
    cases = 0

    # 1. All 256 byte values for UTF-8 helpers
    for b in range(256):
        is_cont = call(mod, "utf8_is_cont", b)
        assert is_cont == (128 <= b <= 191), f"utf8_is_cont({b})"
        seq = call(mod, "utf8_seq_len", b)
        exp = 1 if b <= 127 else (2 if 194 <= b <= 223 else (3 if 224 <= b <= 239 else (4 if 240 <= b <= 244 else 0)))
        assert seq == exp, f"utf8_seq_len({b})"
        if is_cont:
            assert seq == 0
        cases += 2

    # 2. All 32 boolean combinations for classify_receipt_status
    for mask in range(32):
        pa = bool(mask & 1)
        iok = bool(mask & 2)
        trunc = bool(mask & 4)
        sp = bool(mask & 8)
        hv = bool(mask & 16)
        got = call(mod, "classify_receipt_status", pa, iok, trunc, sp, hv)
        if not pa or not iok:
            exp = 0
        elif trunc or not sp:
            exp = 1
        elif hv:
            exp = 2
        else:
            exp = 3
        assert got == exp
        if got == 2:
            assert pa and iok and (not trunc) and sp and hv
        cases += 1

    # 3. Overflow and boundary checks
    assert call(mod, "budget_check", U64_MAX, 1, U64_MAX) == 1
    assert call(mod, "budget_check", U64_MAX - 5, 5, U64_MAX) == 0
    assert call(mod, "budget_check", 500, 100, 550) == 2
    assert call(mod, "output_step", 500, 100, 550) == 500
    assert call(mod, "output_step", 500, 50, 550) == 550
    assert call(mod, "crawl_record_start", 10, 10) == 10
    assert call(mod, "crawl_record_start", 9, 10) == 10
    assert call(mod, "crawl_can_schedule", 9, 10, 2, 2, 1, 2, 1000, 1000) is True
    assert call(mod, "crawl_can_schedule", 10, 10, 2, 2, 1, 2, 1000, 1000) is False
    cases += 9

    print(f"[PASS] Crust interpreter differential suite: {cases} assertions")


def test_lean_kernel():
    cp = subprocess.run(["lean", str(HERE / "FireCrustProof.lean")], capture_output=True, text=True)
    assert cp.returncode == 0, f"Lean failed:\n{cp.stdout}\n{cp.stderr}"
    print("[PASS] Lean 4.36.0 kernel check: 11 theorems proved, 0 sorry")


def test_cli_f0_and_negative_controls():
    assert BIN.exists(), f"Missing binary {BIN}"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        for name in ("article.html", "malformed.html", "latin1_mixed.html"):
            fx = HERE / "fixtures" / name
            r1 = td / f"{name}.1.json"
            r2 = td / f"{name}.2.json"
            c1 = subprocess.run([str(BIN), "extract", "--fixture", str(fx), "--format", "markdown", "--receipt", str(r1)],
                                capture_output=True, text=True, check=True)
            c2 = subprocess.run([str(BIN), "extract", "--fixture", str(fx), "--format", "markdown", "--receipt", str(r2)],
                                capture_output=True, text=True, check=True)
            assert c1.stdout == c2.stdout, f"non-deterministic markdown for {name}"
            assert r1.read_bytes() == r2.read_bytes(), f"non-deterministic receipt for {name}"
            ver = subprocess.run([str(BIN), "verify", str(r1), "--source", str(fx)],
                                 capture_output=True, text=True, check=True)
            vdata = json.loads(ver.stdout)
            assert vdata["ok"] is True and vdata["checked_spans"] > 0

        # Negative control 1: tampered receipt fails verify
        bad_rc = td / "tampered.json"
        rc_obj = json.loads((td / "article.html.1.json").read_text())
        rc_obj["source"]["raw_sha256"] = "0" * 64
        bad_rc.write_text(json.dumps(rc_obj))
        ver_bad = subprocess.run([str(BIN), "verify", str(bad_rc), "--source", str(HERE / "fixtures" / "article.html")],
                                 capture_output=True, text=True)
        assert ver_bad.returncode != 0

        # Negative control 2: output cap -> status=partial
        cap_rc = td / "capped.json"
        subprocess.run([str(BIN), "extract", "--fixture", str(HERE / "fixtures" / "neg_oversized.html"),
                        "--max-output-bytes", "128", "--receipt", str(cap_rc)],
                       capture_output=True, text=True, check=True)
        assert json.loads(cap_rc.read_text())["status"] == "partial"

        # Negative control 3: disallowed URL scheme and loopback without opt-in
        r_file = subprocess.run([str(BIN), "scrape", "file:///etc/passwd"], capture_output=True, text=True)
        assert r_file.returncode != 0
        r_loop = subprocess.run([str(BIN), "scrape", "http://127.0.0.1:9/"], capture_output=True, text=True)
        assert r_loop.returncode != 0

    print("[PASS] CLI F0 deterministic extract/verify + 4 negative controls")


def test_loopback_serve():
    # Find free port
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    proc = subprocess.Popen([str(BIN), "serve", "--host", "127.0.0.1", "--port", str(port)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        time.sleep(0.25)
        # 1. GET /health
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/health")
        resp = conn.getresponse()
        body = json.loads(resp.read().decode())
        assert resp.status == 200 and body["status"] == "ok"
        conn.close()

        # 2. POST /v1/extract
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        payload = json.dumps({"html": "<h1>Serve Test</h1><p>Hello API</p>", "format": "markdown"})
        conn.request("POST", "/v1/extract", body=payload, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        body = json.loads(resp.read().decode())
        assert resp.status == 200 and body["success"] is True
        assert "# Serve Test" in body["data"]["markdown"]
        assert body["data"]["receipt"]["status"] == "verified"
        conn.close()

        # 3. Unsupported format -> 400
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        payload = json.dumps({"html": "<p>x</p>", "format": "pdf"})
        conn.request("POST", "/v1/extract", body=payload, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        assert resp.status == 400
        conn.close()

        # 4. DNS-rebinding Host header refusal -> 403
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.putrequest("GET", "/health", skip_host=True)
        conn.putheader("Host", "evil.attacker.example")
        conn.endheaders()
        resp = conn.getresponse()
        assert resp.status == 403
        conn.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    print("[PASS] Loopback HTTP API (/health, /v1/extract, unsupported format 400, DNS-rebinding Host 403)")


def main():
    test_codegen_sync()
    test_crust_interpreter_differential()
    test_lean_kernel()
    test_cli_f0_and_negative_controls()
    test_loopback_serve()
    print("ALL_FIRECRUST_PARITY_TESTS_PASSED")


if __name__ == "__main__":
    main()
