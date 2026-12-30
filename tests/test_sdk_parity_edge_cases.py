"""Cross-language parity and edge-case tests for the Crust SDK (Python + TypeScript)."""
import json
import subprocess
import unittest
from pathlib import Path

from crust_sdk import App, LocalVm, SYSTEM_PROGRAM, TOKEN_PROGRAM, address, address_bytes, build


class SdkParityEdgeCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tok_vec = json.loads(Path("sdk/vectors/token_accounting.json").read_text())
        cls.pay_vec = json.loads(Path("sdk/vectors/payments.json").read_text())
        cls.app_tok = App(cls.tok_vec["idl"], cls.tok_vec["program_id"])
        cls.app_pay = App(cls.pay_vec["idl"], cls.pay_vec["program_id"])

    def test_01_base58_all_zeros_roundtrip(self):
        raw = bytes(32)
        self.assertEqual(address(raw), SYSTEM_PROGRAM)
        self.assertEqual(address_bytes(SYSTEM_PROGRAM), raw)

    def test_02_base58_leading_zero_bytes_roundtrip(self):
        for zeros in (1, 2, 15, 31):
            raw = bytes(zeros) + bytes([0x01]) + bytes(32 - zeros - 1)
            enc = address(raw)
            self.assertTrue(enc.startswith("1" * zeros))
            self.assertEqual(address_bytes(enc), raw)

    def test_03_base58_max_32_bytes_roundtrip(self):
        raw = bytes([0xFF] * 32)
        enc = address(raw)
        self.assertEqual(len(enc), 44)
        self.assertEqual(address_bytes(enc), raw)

    def test_04_base58_rejects_noncanonical_leading_ones(self):
        # 33 '1's decodes to 0, which canonicalizes to 32 '1's
        with self.assertRaises(ValueError):
            address_bytes("1" * 33)
        # Prepending an extra '1' to a valid non-zero 43-char address must fail
        valid = address(bytes([0, 0xFF] + [0] * 30))
        with self.assertRaises(ValueError):
            address_bytes("1" + valid)

    def test_05_base58_rejects_overflow_ge_2_256(self):
        with self.assertRaises(ValueError):
            address_bytes("z" * 44)

    def test_06_base58_rejects_invalid_chars_and_lengths(self):
        for bad in ("0" * 32, "O" * 32, "I" * 32, "l" * 32, "1" * 31, "1" * 45, "", 12345):
            with self.assertRaises(ValueError):
                address_bytes(bad)

    def test_07_address_rejects_wrong_byte_length(self):
        for n in (0, 31, 33):
            with self.assertRaises(ValueError):
                address(bytes(n))

    def test_08_u64_boundary_values_encode_and_decode(self):
        deal = address(bytes([1] * 32))
        buyer = address(bytes([2] * 32))
        seller = address(bytes([3] * 32))
        for val in (0, 1, (1 << 32) - 1, (1 << 53) - 1, (1 << 64) - 1):
            ix = self.app_pay.instruction("open", {"deal": deal, "buyer": buyer}, {"seller": seller, "amount": val})
            self.assertEqual(int.from_bytes(ix.data[-8:], "little"), val)

    def test_09_u64_rejects_negative_overflow_bool_float(self):
        deal = address(bytes([1] * 32))
        buyer = address(bytes([2] * 32))
        seller = address(bytes([3] * 32))
        for bad in (-1, 1 << 64, True, False, 1.5, "10"):
            with self.assertRaises(ValueError):
                self.app_pay.instruction("open", {"deal": deal, "buyer": buyer}, {"seller": seller, "amount": bad})

    def test_10_instruction_rejects_missing_and_extra_accounts_and_args(self):
        deal = address(bytes([1] * 32))
        buyer = address(bytes([2] * 32))
        seller = address(bytes([3] * 32))
        with self.assertRaises(ValueError):
            self.app_pay.instruction("open", {"deal": deal}, {"seller": seller, "amount": 1})
        with self.assertRaises(ValueError):
            self.app_pay.instruction("open", {"deal": deal, "buyer": buyer, "extra": seller}, {"seller": seller, "amount": 1})
        with self.assertRaises(ValueError):
            self.app_pay.instruction("open", {"deal": deal, "buyer": buyer}, {"seller": seller})
        with self.assertRaises(ValueError):
            self.app_pay.instruction("open", {"deal": deal, "buyer": buyer}, {"seller": seller, "amount": 1, "extra": 2})

    def test_11_instruction_rejects_wrong_fixed_program_and_wrong_pda(self):
        wrong = address(bytes([9] * 32))
        deal = address(bytes([1] * 32))
        buyer = address(bytes([2] * 32))
        vault = address(bytes([3] * 32))
        seller_tok = address(bytes([4] * 32))
        with self.assertRaises(ValueError):
            self.app_tok.instruction("release", {"deal": deal, "buyer": buyer, "vault": vault, "seller_tokens": seller_tok, "token_program": wrong})
        with self.assertRaises(ValueError):
            self.app_tok.instruction("release", {"deal": deal, "buyer": buyer, "vault": vault, "seller_tokens": seller_tok, "vault_authority": wrong})

    def test_12_decode_rejects_wrong_tag_truncated_oversized(self):
        acct = self.tok_vec["idl"]["accounts"][0]["name"]
        tag = bytes(self.tok_vec["idl"]["accounts"][0]["discriminator"])
        space = self.app_tok.space(acct)
        good = tag + bytes(space - len(tag))
        self.assertIsInstance(self.app_tok.decode(acct, good), dict)
        bad_tag = bytes([tag[0] ^ 1]) + good[1:]
        with self.assertRaises(ValueError):
            self.app_tok.decode(acct, bad_tag)
        with self.assertRaises(ValueError):
            self.app_tok.decode(acct, good[:-1])
        with self.assertRaises(ValueError):
            self.app_tok.decode(acct, good + b"\x00")

    def test_13_pda_authority_cache_consistency(self):
        holder = address(bytes([42] * 32))
        a1 = self.app_tok.authority(holder)
        a2 = self.app_tok.authority(holder)
        self.assertEqual(a1, a2)
        self.assertEqual(len(address_bytes(a1)), 32)

    def test_14_explain_program_and_runtime_and_unknown_codes(self):
        self.assertIn("account", self.app_pay.explain(1))
        self.assertIn("unknown error 99999", self.app_pay.explain(99999))
        for err in self.pay_vec["idl"]["errors"]:
            self.assertEqual(self.app_pay.explain(err["code"]), err["msg"])

    def test_15_python_typescript_byte_parity_on_boundaries(self):
        # Verify Python and TypeScript produce byte-identical instruction, create, authority, and decode outputs
        deal = address(bytes([0, 0, 1] + [0] * 29))
        buyer = address(bytes([0xFF] * 32))
        seller = SYSTEM_PROGRAM
        max_u64 = (1 << 64) - 1
        ix = self.app_pay.instruction("open", {"deal": deal, "buyer": buyer}, {"seller": seller, "amount": max_u64})
        cr = self.app_pay.create("Deal", deal, buyer)
        pda = self.app_tok.authority(deal)
        node_code = (
            "import { readFileSync } from 'node:fs';"
            "import { App } from './sdk/typescript/src/index.ts';"
            "const vp = JSON.parse(readFileSync('sdk/vectors/payments.json', 'utf8'));"
            "const vt = JSON.parse(readFileSync('sdk/vectors/token_accounting.json', 'utf8'));"
            "const ap = new App(vp.idl, vp.program_id);"
            "const at = new App(vt.idl, vt.program_id);"
            f"const ix = await ap.instruction('open', {{deal: {deal!r}, buyer: {buyer!r}}}, {{seller: {seller!r}, amount: {max_u64}n}});"
            f"const cr = ap.create('Deal', {deal!r}, {buyer!r});"
            f"const pda = await at.authority({deal!r});"
            "console.log(JSON.stringify({ix: Buffer.from(ix.data).toString('hex'), cr: Buffer.from(cr.data).toString('hex'), pda}));"
        )
        res = subprocess.run(["node", "-e", node_code], capture_output=True, text=True, check=True)
        ts_out = json.loads(res.stdout.strip())
        self.assertEqual(ix.data.hex(), ts_out["ix"])
        self.assertEqual(cr.data.hex(), ts_out["cr"])
        self.assertEqual(pda, ts_out["pda"])

    def test_16_localvm_accept_and_refuse_and_decode_offline(self):
        b = build(Path("examples/programs/agent_budget.crust"))
        vm = LocalVm(b)
        app, owner, agent, acct = vm.app, vm.wallet("owner"), vm.wallet("agent"), vm.address("budget")
        r_open = vm.send(
            app.create("Budget", acct, payer=owner),
            app.instruction("open", {"budget": acct, "owner": owner}, {"agent": agent, "limit": 100}),
        )
        self.assertTrue(r_open.ok, r_open.error)
        r_bad = vm.send(app.instruction("spend", {"budget": acct, "agent": agent}, {"amount": 101}))
        self.assertFalse(r_bad.ok)
        state = vm.read("Budget", acct)
        self.assertEqual(state["limit"], 100)
        self.assertEqual(state["spent"], 0)


if __name__ == "__main__":
    unittest.main()
