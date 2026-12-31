"""Build and benchmark the native x86_64 binary compiled from stdlib/pq_registry.crust.

Pipeline:
  stdlib/pq_registry.crust
    -> compiler/codegen_rust.py (checked Rust with Option<T> traps)
    -> rustc -O (native x86_64/arm64 ELF binary)

This tests the exact native-vs-provider boundary:
- NATIVE .crust (interpreted AND compiled to native ELF):
  scheme table & lengths, 120-byte canonical registry account decoder,
  odd-carry Merkle proof shape validator, 32-byte field binding,
  208-byte intent payload serializer, verdict ordering, checked nonce transition.
- HOST CRYPTO PROVIDER (explicit boundary, NOT claimed as native .crust):
  SHA-256 hashing and PQ signature verification (ML-DSA-44 via cryptography;
  all 4 schemes in Stage C via pinned Rust provider ABI).
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import tempfile
import time
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compiler import codegen_rust, interp
import pq_registry as pr
CRUST_SRC_PATH = ROOT / "stdlib" / "pq_registry.crust"
INTENT_FIXTURE = ROOT / "fixtures" / "pq-registry-intent-v1.json"
REGISTRY_FIXTURE = ROOT / "fixtures" / "pq-key-registry-v1.json"

DRIVER_RS = r"""
mod pq_gen;
use std::time::Instant;

fn hex_decode(s: &str) -> Vec<u8> {
    (0..s.len()).step_by(2).map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap()).collect()
}

fn hex_encode(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

fn to_arr32(b: &[u8]) -> [u8; 32] {
    b.try_into().unwrap()
}

fn to_arr120(b: &[u8]) -> [u8; 120] {
    b.try_into().unwrap()
}

fn pct(sorted: &[u64], p: usize) -> u64 {
    if sorted.is_empty() { return 0; }
    sorted[(sorted.len().saturating_sub(1) * p) / 100]
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mode = args.get(1).map(String::as_str).unwrap_or("help");
    match mode {
        "decode120" => {
            let raw = hex_decode(&args[2]);
            if !pq_gen::validate_record_len(raw.len() as u64).unwrap() {
                println!("1");
                return;
            }
            let arr = to_arr120(&raw);
            let code = pq_gen::validate_record_120(arr).unwrap();
            if code != 0 {
                println!("{code}");
                return;
            }
            let n = pq_gen::record_key_count(arr).unwrap();
            let mut schemes = Vec::new();
            for i in 0..n {
                schemes.push(pq_gen::record_scheme_at(arr, i).unwrap().to_string());
            }
            let dep = pq_gen::record_deposit(arr).unwrap();
            let reg = pq_gen::record_registered_slot(arr).unwrap();
            let upd = pq_gen::record_updated_slot(arr).unwrap();
            println!("0|{}|{}|{}|{}|{}", n, schemes.join(","), dep, reg, upd);
        }
        "proof_matrix" => {
            let mut ok_count = 0u64;
            for kc in 1u64..=8 {
                for idx in 0u64..kc {
                    let steps = pq_gen::proof_step_count(kc, idx).unwrap();
                    let mut matched = 0u64;
                    let mut shape_bits = (0u64, 0u64, 0u64);
                    for s0 in 0u64..=1 {
                        for s1 in 0u64..=1 {
                            for s2 in 0u64..=1 {
                                if pq_gen::proof_shape_valid(kc, idx, steps, s0, s1, s2).unwrap() {
                                    matched += 1;
                                    shape_bits = (s0, s1, s2);
                                }
                            }
                        }
                    }
                    assert_eq!(matched, 1, "unique canonical shape for kc={kc} idx={idx}");
                    println!("{kc},{idx},{steps},{},{},{}", shape_bits.0, shape_bits.1, shape_bits.2);
                    ok_count += 1;
                }
            }
            assert_eq!(ok_count, 36);
            assert!(!pq_gen::proof_shape_valid(0, 0, 0, 0, 0, 0).unwrap());
            assert!(!pq_gen::proof_shape_valid(9, 0, 0, 0, 0, 0).unwrap());
            assert!(!pq_gen::proof_shape_valid(4, 4, 2, 0, 0, 0).unwrap());
        }
        "intent_body" => {
            let g = to_arr32(&hex_decode(&args[2]));
            let r = to_arr32(&hex_decode(&args[3]));
            let v = to_arr32(&hex_decode(&args[4]));
            let a = to_arr32(&hex_decode(&args[5]));
            let c = to_arr32(&hex_decode(&args[6]));
            let d = to_arr32(&hex_decode(&args[7]));
            let nonce: u64 = args[8].parse().unwrap();
            let exp: u64 = args[9].parse().unwrap();
            let body = pq_gen::intent_body_bytes(g, r, v, a, c, d, nonce, exp).unwrap();
            println!("{}", hex_encode(&body));
        }
        "policy_matrix" => {
            let mut out = Vec::new();
            for bits in 0u32..256 {
                let binding = (bits & 1) != 0;
                let expired = (bits & 2) != 0;
                let nonce_ok = (bits & 4) != 0;
                let exhausted = (bits & 8) != 0;
                let policy = (bits & 16) != 0;
                let reg = (bits & 32) != 0;
                let sup = (bits & 64) != 0;
                let valid = (bits & 128) != 0;
                let next_nonce = if exhausted { u64::MAX } else { 7 };
                let nonce = if nonce_ok { next_nonce } else { next_nonce ^ 1 };
                let current = if expired { 101 } else { 100 };
                let v = pq_gen::registry_intent_verdict(binding, current, 100, nonce, next_nonce, policy, reg, sup, valid).unwrap();
                let code = pq_gen::registry_intent_verdict_code(binding, current, 100, nonce, next_nonce, policy, reg, sup, valid).unwrap();
                let na = pq_gen::nonce_after(v, next_nonce).unwrap();
                let nac = pq_gen::nonce_after_code(code, next_nonce).unwrap();
                assert_eq!(na, nac);
                assert!(!pq_gen::permits_live_authorization(v).unwrap());
                out.push(format!("{bits}:{v}:{code}:{na}"));
            }
            println!("{}", out.join("\n"));
        }
        "bench" => {
            let raw = to_arr120(&hex_decode(&args[2]));
            let g = to_arr32(&hex_decode(&args[3]));
            let iters: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(1000);
            let mut dec_ns = Vec::with_capacity(iters);
            let mut ser_ns = Vec::with_capacity(iters);
            let mut pol_ns = Vec::with_capacity(iters);
            for i in 0..iters {
                let t0 = Instant::now();
                let c = pq_gen::validate_record_120(raw).unwrap();
                std::hint::black_box(c);
                dec_ns.push(t0.elapsed().as_nanos() as u64);

                let t1 = Instant::now();
                let b = pq_gen::intent_body_bytes(g, g, g, g, g, g, i as u64, 2000).unwrap();
                std::hint::black_box(b);
                ser_ns.push(t1.elapsed().as_nanos() as u64);

                let t2 = Instant::now();
                let v = pq_gen::registry_intent_verdict(true, 1000, 2000, 9, 9, true, true, true, true).unwrap();
                std::hint::black_box(v);
                pol_ns.push(t2.elapsed().as_nanos() as u64);
            }
            dec_ns.sort_unstable();
            ser_ns.sort_unstable();
            pol_ns.sort_unstable();
            println!(
                r#"{{"iters":{iters},"decode120_ns":{{"p50":{},"p95":{},"p99":{}}},"intent_body_ns":{{"p50":{},"p95":{},"p99":{}}},"verdict_ns":{{"p50":{},"p95":{},"p99":{}}}}}"#,
                pct(&dec_ns, 50), pct(&dec_ns, 95), pct(&dec_ns, 99),
                pct(&ser_ns, 50), pct(&ser_ns, 95), pct(&ser_ns, 99),
                pct(&pol_ns, 50), pct(&pol_ns, 95), pct(&pol_ns, 99),
            );
        }
        _ => panic!("unknown mode: {mode}"),
    }
}
"""


def build_native_driver(work_dir: Path) -> dict:
    src = CRUST_SRC_PATH.read_text()
    t0 = time.perf_counter()
    rs = codegen_rust.generate_rust(src)
    gen_ms = (time.perf_counter() - t0) * 1000.0

    gen_path = work_dir / "pq_gen.rs"
    main_path = work_dir / "main.rs"
    bin_path = work_dir / "pq_registry_native"
    gen_path.write_text(rs)
    main_path.write_text(DRIVER_RS)

    t1 = time.perf_counter()
    r = subprocess.run(
        ["rustc", "--edition", "2021", "-O", str(main_path), "-o", str(bin_path)],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"rustc failed:\n{r.stderr}")
    compile_ms = (time.perf_counter() - t1) * 1000.0

    elf_bytes = bin_path.read_bytes()
    return {
        "bin_path": str(bin_path),
        "crust_sha256": hashlib.sha256(src.encode()).hexdigest(),
        "generated_rs_sha256": hashlib.sha256(rs.encode()).hexdigest(),
        "generated_rs_bytes": len(rs.encode()),
        "elf_sha256": hashlib.sha256(elf_bytes).hexdigest(),
        "elf_bytes": len(elf_bytes),
        "codegen_ms": round(gen_ms, 2),
        "rustc_compile_ms": round(compile_ms, 2),
        "arch": platform.machine(),
        "os": platform.system().lower(),
    }


def run_correspondence(iters: int = 500) -> dict:
    mod = interp.load_module(CRUST_SRC_PATH.read_text())
    reg_doc = json.loads(REGISTRY_FIXTURE.read_text())
    intent_doc = json.loads(INTENT_FIXTURE.read_text())

    with tempfile.TemporaryDirectory(prefix="crust-pq-native-") as td:
        info = build_native_driver(Path(td))
        bin_path = info["bin_path"]

        def run_bin(*args: str) -> str:
            r = subprocess.run([bin_path, *args], check=True, capture_output=True, text=True)
            return r.stdout.strip()

        # 1. Registry account vectors (4 valid)
        reg_checked = 0
        for c in reg_doc["cases"]:
            b_hex = c["record"]["bytes_hex"]
            raw = bytes.fromhex(b_hex)
            interp_code = interp.call(mod, "validate_record_120", raw)
            assert interp_code == 0, c["name"]
            out = run_bin("decode120", b_hex)
            parts = out.split("|")
            assert parts[0] == "0", (c["name"], out)
            assert int(parts[1]) == len(c["keys"])
            want_schemes = [str(k["scheme_id"]) for k in c["keys"]]
            assert parts[2].split(",") == want_schemes
            assert int(parts[3]) == c["record"]["deposit_lamports"]
            assert int(parts[4]) == c["record"]["registered_slot"]
            assert int(parts[5]) == c["record"]["updated_slot"]
            reg_checked += 1

        # 2. Negative record mutations (11 cases matching pQ-verifier/tests/record.rs)
        good = bytearray(bytes.fromhex(reg_doc["cases"][3]["record"]["bytes_hex"]))
        n = good[9]
        mutations = [
            ("BadLength_119", lambda b: b[:-1], 1),
            ("BadLength_121", lambda b: b + b"\x00", 1),
            ("BadDiscriminator", lambda b: bytearray([b[0] ^ 1]) + b[1:], 2),
            ("BadVersion", lambda b: b[:8] + bytearray([2]) + b[9:], 3),
            ("BadKeyCount_0", lambda b: b[:9] + bytearray([0]) + b[10:], 4),
            ("BadKeyCount_9", lambda b: b[:9] + bytearray([9]) + b[10:], 4),
            ("NonZeroReserved", lambda b: b[:12] + bytearray([1]) + b[13:], 5),
            ("NonZeroPadding", lambda b: b[:95] + bytearray([1]) + b[96:], 6),
            ("BadSchemes_unsorted", lambda b: b[:80] + b[82:84] + b[80:82] + b[84:], 7),
            ("BadSchemes_mldsa65", lambda b: b[:80 + 2 * (n - 1)] + (0x0021).to_bytes(2, "little") + b[80 + 2 * n:], 7),
            ("SlotOrder", lambda b: b[:104] + (10).to_bytes(8, "little") + (9).to_bytes(8, "little"), 8),
        ]
        neg_checked = 0
        for name, fn, want_code in mutations:
            mut = bytes(fn(bytearray(good)))
            interp_code = 1 if not interp.call(mod, "validate_record_len", len(mut)) else interp.call(mod, "validate_record_120", mut)
            native_code = int(run_bin("decode120", mut.hex()).split("|")[0])
            assert interp_code == want_code == native_code, (name, interp_code, native_code, want_code)
            neg_checked += 1

        # 3. Merkle proof shape matrix (all 36 valid (kc, idx) pairs + invalid controls)
        proof_lines = run_bin("proof_matrix").splitlines()
        assert len(proof_lines) == 36
        for line in proof_lines:
            kc, idx, steps, s0, s1, s2 = map(int, line.split(","))
            py_shape = pr._shape(kc, idx)
            assert len(py_shape) == steps
            want = [int(x) for x in py_shape] + [0] * (3 - len(py_shape))
            assert [s0, s1, s2] == want
            assert interp.call(mod, "proof_shape_valid", kc, idx, steps, s0, s1, s2) is True

        # 4. Intent body serialization (all 11 shared cases)
        intent_checked = 0
        for c in intent_doc["cases"]:
            iv = c["intent"]
            args = [
                iv["genesis_hex"], iv["registry_hex"], iv["verifier_hex"],
                iv["authority_hex"], iv["commitment_hex"], iv["action_digest_hex"],
                str(iv["nonce"]), str(iv["expires_slot"]),
            ]
            native_hex = run_bin("intent_body", *args)
            interp_bytes = bytes(interp.call(
                mod, "intent_body_bytes",
                bytes.fromhex(iv["genesis_hex"]), bytes.fromhex(iv["registry_hex"]),
                bytes.fromhex(iv["verifier_hex"]), bytes.fromhex(iv["authority_hex"]),
                bytes.fromhex(iv["commitment_hex"]), bytes.fromhex(iv["action_digest_hex"]),
                iv["nonce"], iv["expires_slot"],
            ))
            py_bytes = (
                bytes.fromhex(iv["genesis_hex"]) + bytes.fromhex(iv["registry_hex"])
                + bytes.fromhex(iv["verifier_hex"]) + bytes.fromhex(iv["authority_hex"])
                + bytes.fromhex(iv["commitment_hex"]) + bytes.fromhex(iv["action_digest_hex"])
                + iv["nonce"].to_bytes(8, "little") + iv["expires_slot"].to_bytes(8, "little")
            )
            assert native_hex == interp_bytes.hex() == py_bytes.hex(), c["name"]
            intent_checked += 1

        # 5. Full 256-combination policy matrix
        pol_lines = run_bin("policy_matrix").splitlines()
        assert len(pol_lines) == 256
        for line in pol_lines:
            bits_s, nv, ncode_s, nna_s = line.split(":")
            bits = int(bits_s)
            binding = bool(bits & 1)
            expired = bool(bits & 2)
            nonce_ok = bool(bits & 4)
            exhausted = bool(bits & 8)
            policy = bool(bits & 16)
            reg = bool(bits & 32)
            sup = bool(bits & 64)
            valid = bool(bits & 128)
            next_nonce = pr.U64_MAX if exhausted else 7
            nonce = next_nonce if nonce_ok else (next_nonce ^ 1)
            current = 101 if expired else 100
            iv = interp.call(mod, "registry_intent_verdict", binding, current, 100, nonce, next_nonce, policy, reg, sup, valid)
            icode = interp.call(mod, "registry_intent_verdict_code", binding, current, 100, nonce, next_nonce, policy, reg, sup, valid)
            ina = interp.call(mod, "nonce_after", iv, next_nonce)
            assert (iv, icode, ina) == (nv, int(ncode_s), int(nna_s)), bits

        # 6. Native vs Interpreter microbenchmark
        native_bench = json.loads(run_bin("bench", bytes(good).hex(), "21" * 32, str(iters)))
        interp_dec_us = []
        raw_good = bytes(good)
        for _ in range(min(iters, 50)):
            t0 = time.perf_counter_ns()
            interp.call(mod, "validate_record_120", raw_good)
            interp_dec_us.append((time.perf_counter_ns() - t0) / 1000.0)
        interp_dec_us.sort()
        p50 = round(interp_dec_us[len(interp_dec_us) // 2], 1)
        p95 = round(interp_dec_us[(len(interp_dec_us) * 95) // 100], 1)

        return {
            "artifact": info,
            "correspondence": {
                "registry_vectors_matched": reg_checked,
                "negative_record_mutations_matched": neg_checked,
                "proof_shapes_matched": len(proof_lines),
                "intent_bodies_matched": intent_checked,
                "policy_matrix_matched": len(pol_lines),
            },
            "benchmark": {
                "native_x86_64": native_bench,
                "interp_decode120_us": {"samples": len(interp_dec_us), "p50": p50, "p95": p95},
            },
        }


if __name__ == "__main__":
    print(json.dumps(run_correspondence(), indent=2))
