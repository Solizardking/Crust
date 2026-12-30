"""Stage C: Cross-implementation all-four-provider parity & fail-closed tests.

Tests stdlib/pq_registry.crust (native front-end + policy) paired with the
bounded verifier-only RustHostProvider (fn-dsa 0.4.0, slh-dsa 0.2.0, ml-dsa 0.1.3)
against all 11 shared vectors in fixtures/pq-registry-intent-v1.json, plus
fail-closed controls for unsupported schemes and unavailable providers.
"""
import json
import os
import subprocess
import time
import unittest
from pathlib import Path

import pq_registry as pr
from tests.test_pq_registry_verifier import load, replay

ROOT = Path(__file__).resolve().parents[1]
PROVIDER_CRATE = ROOT / "research" / "pq-verifier" / "provider_host"
DEFAULT_BIN = Path(os.environ.get("CARGO_TARGET_DIR", str(PROVIDER_CRATE / "target"))) / "release" / "crust-pq-provider-host"


def ensure_provider_bin():
    if DEFAULT_BIN.is_file():
        return DEFAULT_BIN
    return None


class AllFourProviderParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bin_path = ensure_provider_bin()
        cls.provider = pr.RustHostProvider(cls.bin_path) if cls.bin_path else None

    @classmethod
    def tearDownClass(cls):
        if cls.provider is not None:
            cls.provider.close()

    def test_missing_provider_binary_fails_closed_as_unsupported(self):
        doc = load()
        case = next(c for c in doc["cases"] if c["name"] == "fn-dsa-512 ok")
        bad_prov = pr.RustHostProvider("/nonexistent/crust-pq-provider-host")
        rec = pr.Record(
            bytes.fromhex(doc["record"]["authority_hex"]),
            bytes.fromhex(doc["record"]["commitment_hex"]),
            tuple(doc["record"]["scheme_ids"]),
        )
        intent = pr.Intent(
            **{f: bytes.fromhex(case["intent"][f + "_hex"])
               for f in ("genesis", "registry", "verifier", "authority", "commitment", "action_digest")},
            nonce=case["intent"]["nonce"], expires_slot=case["intent"]["expires_slot"],
        )
        expected = pr.Expected(
            **{f: bytes.fromhex(case["expected"][f + "_hex"])
               for f in ("genesis", "registry", "verifier", "authority", "action_digest")},
            current_slot=case["expected"]["current_slot"],
        )
        signed = [
            (doc["keys"][s["key_index"]]["scheme_id"],
             bytes.fromhex(doc["keys"][s["key_index"]]["public_key_hex"]),
             bytes.fromhex(s["proof_hex"]),
             bytes.fromhex(s["signature_hex"]))
            for s in case["signed"]
        ]
        verdict, nonce = pr.verify_all_and_advance(
            intent, expected, rec, signed, case["required_scheme_ids"],
            case["next_nonce"], provider=bad_prov,
        )
        self.assertEqual(verdict, "Unsupported")
        self.assertEqual(nonce, case["next_nonce"])

    def test_all_eleven_shared_vectors_exact_parity(self):
        if self.provider is None:
            self.skipTest("crust-pq-provider-host release binary not built")
        doc = load()
        rec = pr.Record(
            bytes.fromhex(doc["record"]["authority_hex"]),
            bytes.fromhex(doc["record"]["commitment_hex"]),
            tuple(doc["record"]["scheme_ids"]),
        )
        timings_us = {}
        for case in doc["cases"]:
            intent = pr.Intent(
                **{f: bytes.fromhex(case["intent"][f + "_hex"])
                   for f in ("genesis", "registry", "verifier", "authority", "commitment", "action_digest")},
                nonce=case["intent"]["nonce"], expires_slot=case["intent"]["expires_slot"],
            )
            expected = pr.Expected(
                **{f: bytes.fromhex(case["expected"][f + "_hex"])
                   for f in ("genesis", "registry", "verifier", "authority", "action_digest")},
                current_slot=case["expected"]["current_slot"],
            )
            signed = [
                (doc["keys"][s["key_index"]]["scheme_id"],
                 bytes.fromhex(doc["keys"][s["key_index"]]["public_key_hex"]),
                 bytes.fromhex(s["proof_hex"]),
                 bytes.fromhex(s["signature_hex"]))
                for s in case["signed"]
            ]
            t0 = time.perf_counter_ns()
            verdict, nonce = pr.verify_all_and_advance(
                intent, expected, rec, signed, case["required_scheme_ids"],
                case["next_nonce"], provider=self.provider,
            )
            timings_us[case["name"]] = round((time.perf_counter_ns() - t0) / 1000.0, 1)
            want = case["result"]
            with self.subTest(case["name"]):
                self.assertEqual(verdict, want)
                self.assertEqual(nonce, case["next_nonce"] + (want == "ok"))
        self.assertEqual(len(timings_us), 11)

    def test_unsupported_scheme_ids_fail_closed(self):
        if self.provider is None:
            self.skipTest("crust-pq-provider-host release binary not built")
        for bad_id in (0x0002, 0x0021, 0x0030, 0x9999):
            self.assertEqual(self.provider.verify(bad_id, b"pk", b"msg", b"sig"), "unsupported")


if __name__ == "__main__":
    unittest.main()
