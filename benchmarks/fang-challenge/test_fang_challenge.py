import importlib.util
import hashlib
import sys
import unittest
from pathlib import Path

from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.keypair import Keypair
from solders.account import Account

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import replay_m0 as m0
import verify_upstream as upstream
from compiler.sbpf_draft_amm import compile_draft_amm

ROW = "123 11111111111111111111111111111111 88\n"


class TestPinnedRows(unittest.TestCase):
    def test_blob_identity(self):
        reference = hashlib.sha1(b"blob 3\0abc").hexdigest()
        self.assertTrue(upstream.verify_blob(b"abc", reference))
        self.assertFalse(upstream.verify_blob(b"abd", reference))

    def test_exact_prefix(self):
        a = upstream.hash_rows((ROW + ROW.replace("123", "124")).encode(), 2)
        b = upstream.hash_rows(ROW.encode(), 1)
        self.assertEqual(upstream.compare_rows(a,b,1),88)

    def test_altered_cu_rejected(self):
        a = upstream.hash_rows(ROW.encode(),1)
        b = upstream.hash_rows(ROW.replace("88","89").encode(),1)
        with self.assertRaises(ValueError):
            upstream.compare_rows(a,b,1)

    def test_altered_hash_rejected(self):
        a = upstream.hash_rows(ROW.encode(),1)
        b = upstream.hash_rows(ROW.replace("11111111111111111111111111111111",
                                        "11111111111111111111111111111112").encode(),1)
        with self.assertRaises(ValueError):
            upstream.compare_rows(a,b,1)

    def test_missing_duplicate_unordered_and_malformed_rejected(self):
        for text, n in [(ROW,2), (ROW*2,2), (ROW+ROW.replace("123","122"),2),
                        (ROW.replace("88","-1"),1),(ROW.replace("88","088"),1),
                        (ROW.replace("11111111111111111111111111111111","1"),1)]:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    upstream.hash_rows(text.encode(),n)


class TestLocalM0(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = compile_draft_amm(m0.SOURCE.read_text(encoding="utf-8"))

    def test_signed_replay_and_determinism(self):
        a = m0.run(self.image, 2, 5, 3)
        b = m0.run(self.image, 2, 5, 3)
        for result in [a,b]:
            self.assertEqual(result["transactions"],10)
            self.assertEqual(result["wire_signatures_verified"],10)
            self.assertEqual(result["fee_lamports"],50_000)
            self.assertTrue(result["vm_signature_checks_enabled"])
            self.assertEqual(result["signature_negative"],"rejected_unchanged")
            self.assertEqual(result["duplicate_negative"],"rejected_unchanged")
            self.assertEqual(len(result["batches"]),2)
            self.assertFalse(result["full_solana_bank_hash"])
            self.assertFalse(result["fang_workload_match"])
        for k in ("corpus_digest","elf_sha256","fee_lamports","total_transaction_cu"):
            self.assertEqual(a[k],b[k],k)
        self.assertEqual([r["modeled_digest"] for r in a["batches"]],
                         [r["modeled_digest"] for r in b["batches"]])

    def test_one_pool_contention_baseline(self):
        a = m0.run(self.image, 2, 8, 1)
        self.assertEqual(a["transactions"],16)
        self.assertEqual(a["modeled_accounts"],2)

    def test_tampered_state_refused(self):
        k = m0.pool_key(0)
        payer = Keypair.from_seed(bytes(32))
        vm = m0.new_vm(self.image,[k],payer)
        vm.set_account(k, Account(m0.POOL_LAMPORTS+1,m0.PACK.pack(*m0.START), m0.PROGRAM))
        with self.assertRaises(ValueError):
            m0.live_digest(vm,[k],payer,[m0.START],m0.PAYER_LAMPORTS)

    def test_invalid_size_or_seed_refused(self):
        for params in [(0,1,1,42),(1,0,1,42),(1,1,0,42),(1,1,1,0),(256,4096,1,42)]:
            with self.subTest(params=params):
                with self.assertRaises(ValueError):
                    m0.run(self.image,*params)


if __name__ == "__main__":
    unittest.main()
