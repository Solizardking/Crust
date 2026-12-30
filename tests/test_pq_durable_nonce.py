"""Stage D tests: trusted context isolation & crash-safe durable authority-scoped nonce."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research" / "pq-verifier"))
import durable_nonce as dn  # noqa: E402
import pq_registry as pr  # noqa: E402
from tests.test_pq_registry_verifier import HAVE_MLDSA, load  # noqa: E402


def make_record_bytes(authority: bytes, commitment: bytes, schemes=(0x0001, 0x0010, 0x0011, 0x0020)) -> bytes:
    buf = bytearray(120)
    buf[0:8] = b"CLWDPQKR"
    buf[8] = 1
    buf[9] = len(schemes)
    buf[16:48] = authority
    buf[48:80] = commitment
    for i, s in enumerate(schemes):
        buf[80 + 2 * i:82 + 2 * i] = s.to_bytes(2, "little")
    buf[96:104] = (1_000_000).to_bytes(8, "little")
    buf[104:112] = (500).to_bytes(8, "little")
    buf[112:120] = (900).to_bytes(8, "little")
    return bytes(buf)


class DurableNonceTests(unittest.TestCase):
    def test_untrusted_owner_or_future_slot_rejected(self):
        doc = load()
        auth = bytes.fromhex(doc["record"]["authority_hex"])
        commit = bytes.fromhex(doc["record"]["commitment_hex"])
        rec_bytes = make_record_bytes(auth, commit)
        bad_owner = dn.TrustedContext(
            genesis=b"\x21" * 32,
            registry_program=b"\x22" * 32,
            verifier_program=b"\x23" * 32,
            authority=auth,
            action_digest=b"\x25" * 32,
            current_slot=1000,
            record_account_owner=b"\x99" * 32,
            record_finalized_slot=900,
            record_bytes=rec_bytes,
        )
        with self.assertRaises(ValueError):
            bad_owner.authenticate_record()

        future_slot = dn.TrustedContext(
            genesis=b"\x21" * 32,
            registry_program=b"\x22" * 32,
            verifier_program=b"\x23" * 32,
            authority=auth,
            action_digest=b"\x25" * 32,
            current_slot=800,
            record_account_owner=b"\x22" * 32,
            record_finalized_slot=900,
            record_bytes=rec_bytes,
        )
        with self.assertRaises(ValueError):
            future_slot.authenticate_record()

    @unittest.skipUnless(HAVE_MLDSA, "install requirements-pq.txt")
    def test_atomic_advance_replay_rotation_and_crash_recovery(self):
        doc = load()
        case = next(c for c in doc["cases"] if c["name"] == "ml-dsa-44 ok")
        auth = bytes.fromhex(doc["record"]["authority_hex"])
        commit = bytes.fromhex(doc["record"]["commitment_hex"])
        rec_bytes = make_record_bytes(auth, commit)

        intent = pr.Intent(
            **{f: bytes.fromhex(case["intent"][f + "_hex"])
               for f in ("genesis", "registry", "verifier", "authority", "commitment", "action_digest")},
            nonce=case["intent"]["nonce"], expires_slot=case["intent"]["expires_slot"],
        )
        ctx = dn.TrustedContext(
            genesis=bytes.fromhex(case["expected"]["genesis_hex"]),
            registry_program=bytes.fromhex(case["expected"]["registry_hex"]),
            verifier_program=bytes.fromhex(case["expected"]["verifier_hex"]),
            authority=auth,
            action_digest=bytes.fromhex(case["expected"]["action_digest_hex"]),
            current_slot=case["expected"]["current_slot"],
            record_account_owner=bytes.fromhex(case["expected"]["registry_hex"]),
            record_finalized_slot=900,
            record_bytes=rec_bytes,
        )
        signed = [
            (doc["keys"][s["key_index"]]["scheme_id"],
             bytes.fromhex(doc["keys"][s["key_index"]]["public_key_hex"]),
             bytes.fromhex(s["proof_hex"]),
             bytes.fromhex(s["signature_hex"]))
            for s in case["signed"]
        ]

        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "nonce.sqlite3"
            j = dn.DurableNonceJournal(db)
            j.init_authority(auth, commit, initial_nonce=9)

            # 1. Valid submission advances 9 -> 10
            r1 = j.verify_and_commit(ctx, intent, signed, case["required_scheme_ids"])
            self.assertEqual(r1["verdict"], "ok")
            self.assertEqual(r1["nonce_before"], 9)
            self.assertEqual(r1["nonce_after"], 10)
            self.assertFalse(r1["permits_live_authorization"])

            # 2. Immediate replay rejected with NonceMismatch, stays at 10
            r2 = j.verify_and_commit(ctx, intent, signed, case["required_scheme_ids"])
            self.assertEqual(r2["verdict"], "NonceMismatch")
            self.assertEqual(r2["nonce_after"], 10)
            self.assertEqual(r2["prev_hash"], r1["receipt_hash"])

            # 3. Key commitment rotation does NOT reset nonce
            n_after_rot = j.record_rotation(auth, b"\xaa" * 32)
            self.assertEqual(n_after_rot, 10)
            j.close()

            # 4. Reopen after simulated restart: nonce is still 10, replay still refused
            j2 = dn.DurableNonceJournal(db)
            self.assertEqual(j2.get_nonce(auth), 10)
            r3 = j2.verify_and_commit(ctx, intent, signed, case["required_scheme_ids"])
            self.assertEqual(r3["verdict"], "NonceMismatch")
            self.assertEqual(r3["nonce_after"], 10)
            j2.close()

    def test_u64_max_exhaustion_refused_without_wrap(self):
        doc = load()
        case = next(c for c in doc["cases"] if c["name"] == "ml-dsa-44 ok")
        auth = bytes.fromhex(doc["record"]["authority_hex"])
        commit = bytes.fromhex(doc["record"]["commitment_hex"])
        rec_bytes = make_record_bytes(auth, commit)
        intent = pr.Intent(
            **{f: bytes.fromhex(case["intent"][f + "_hex"])
               for f in ("genesis", "registry", "verifier", "authority", "commitment", "action_digest")},
            nonce=pr.U64_MAX, expires_slot=case["intent"]["expires_slot"],
        )
        ctx = dn.TrustedContext(
            genesis=bytes.fromhex(case["expected"]["genesis_hex"]),
            registry_program=bytes.fromhex(case["expected"]["registry_hex"]),
            verifier_program=bytes.fromhex(case["expected"]["verifier_hex"]),
            authority=auth,
            action_digest=bytes.fromhex(case["expected"]["action_digest_hex"]),
            current_slot=case["expected"]["current_slot"],
            record_account_owner=bytes.fromhex(case["expected"]["registry_hex"]),
            record_finalized_slot=900,
            record_bytes=rec_bytes,
        )
        with tempfile.TemporaryDirectory() as td:
            j = dn.DurableNonceJournal(Path(td) / "nonce.sqlite3")
            j.init_authority(auth, commit, initial_nonce=pr.U64_MAX)
            r = j.verify_and_commit(ctx, intent, [], [pr.ML_DSA_44])
            self.assertEqual(r["verdict"], "NonceExhausted")
            self.assertEqual(r["nonce_after"], pr.U64_MAX)
            self.assertEqual(j.get_nonce(auth), pr.U64_MAX)
            j.close()


if __name__ == "__main__":
    unittest.main()
