"""Reads the stored results again. No network, validator or ELF is needed."""
import importlib.util
import json
from pathlib import Path
import struct
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "m23"), str(HERE.parents[2] / "sdk" / "python"), str(HERE.parents[2])]
import evidence                                                                                                     # noqa: E402  (M23)
_spec = importlib.util.spec_from_file_location("m26_relay", HERE / "relay.py")
relay = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(relay)
RUN, V3, PLAN = (json.loads((HERE / name).read_text(encoding="utf-8")) for name in ("rehearsal.json", "v3-receipt.json", "devnet-manifest.json"))
SIGNERS = evidence.signer_set(bytes.fromhex(json.loads((HERE.parent / "m23" / "capture.json").read_text())["accounts"]["signers"]["data"]))


class M26(unittest.TestCase):
    def row(self, name):
        return next(tx for tx in RUN["transactions"] if tx["name"] == name)

    def test_the_live_prices_were_signed(self):
        for name in ("first", "second"):
            signed = RUN["signed_prices"][name]
            write, post = (bytes.fromhex(signed[k]) for k in ("write_encoded_vaa", "post_update"))
            _, payload, who = evidence.signed(write, *SIGNERS[:2])
            message = evidence.priced(post, payload)
            self.assertEqual((message["feed"], message["publish_time"], len(who)), (evidence.FEED, signed["publish_time"], 3))
            crank = self.row({"first": "crank with the live price", "second": "crank with the second price"}[name])
            self.assertEqual((crank["error"], crank["price_e6"], crank["publish_time"]), (None, message["price"] // 100, message["publish_time"]))
            self.assertTrue(0 <= crank["unix_time"] - message["publish_time"] <= 30)
            with self.assertRaises(evidence.Refused):
                evidence.signed(write[:-1] + bytes([write[-1] ^ 1]), *SIGNERS[:2])

    def test_what_had_to_be_refused_was_refused(self):
        self.assertEqual(self.row("sBPF v0 file of M24: deploy")["error"], "InvalidAccountData")
        self.assertEqual(self.row("a changed message: signatures")["error"], 7800)
        old = self.row("set the feed, with Devnet's own old price")
        self.assertEqual(old["error"], 27)
        self.assertGreater(old["price_age"], 30)
        inside, later, live = (self.row(f"crank with {n}") for n in ("a price that is too old, inside 60 slots", "a price that is too old, after 60 slots", "the live price"))
        self.assertEqual((inside["error"], later["error"], later["publish_time"]), (27, None, live["publish_time"]))                    # it goes on without a new price
        self.assertGreater(later["unix_time"] - later["publish_time"], 30)
        self.assertEqual(self.row("crank after the program was closed")["error"], "UnsupportedProgramId")

    def test_all_results_are_about_one_file(self):
        self.assertEqual({RUN["elf"]["sha256"], V3["elf"]["sha256"], PLAN["program"]["elf_sha256"]}, {PLAN["program"]["elf_sha256"]})
        self.assertEqual(RUN["refused_elf"]["sha256"], PLAN["not_deployable"]["elf_sha256"])
        self.assertIn(PLAN["program"]["elf_sha256"], (HERE / "RUNBOOK.md").read_text(encoding="utf-8"))
        self.assertEqual((V3["m24_transactions_repeated"], V3["random"]["cranks"]), (27, 36_000))
        self.assertEqual(RUN["accounts_bytes"]["program data"], RUN["elf"]["bytes"] + 45)

    def test_the_plan_claims_nothing_that_did_not_happen(self):
        self.assertEqual(PLAN["verdict"], "NO-GO")
        self.assertTrue(all(value is None for value in PLAN["observed"].values()))
        self.assertTrue(any(gate["status"] != "passed" for gate in PLAN["gates"].values()))
        for gate in PLAN["gates"].values():
            self.assertIn(gate["status"], {"passed", "not_met", "not_run", "not_given"})
            self.assertTrue(gate["status"] != "passed" or gate["evidence"])

    def test_the_relay_only_reads(self):
        for method in ("sendTransaction", "requestAirdrop", "simulateTransaction"):
            with self.assertRaises(ValueError):
                relay.ask(method)
        self.assertNotIn("sendTransaction", (HERE / "relay.py").read_text(encoding="utf-8"))
        self.assertNotIn("Keypair", (HERE / "relay.py").read_text(encoding="utf-8"))

    def test_the_rehearsal_sends_only_to_this_computer(self):
        text = (HERE / "rehearse.py").read_text(encoding="utf-8")
        self.assertEqual(text.count("http://"), 2)
        self.assertEqual(text.count("http://127.0.0.1:"), 2)
        self.assertEqual(text.count("https://"), 1)                                             # Devnet, for the validator to copy from

    def test_the_signed_message_is_handed_on_unchanged(self):
        signed, (a, b) = RUN["signed_prices"]["first"], (relay.Pubkey(bytes([n]) * 32) for n in (1, 2))
        made = relay.store_message(signed, a, b, 5)
        self.assertEqual(bytes(made[2].data).hex(), signed["write_encoded_vaa"])
        post = bytes.fromhex(signed["post_update"])
        self.assertEqual(bytes(relay.push(signed, a, b).data)[8:], post[8:] + struct.pack("<H", 0) + evidence.FEED)
        self.assertEqual(relay.message_size(signed), 46 + len(bytes.fromhex(signed["write_encoded_vaa"])) - 16)

    def test_an_old_price_is_not_handed_on(self):
        import base64
        capture = json.loads((HERE.parent / "m23" / "capture.json").read_text())
        account = {"value": {"data": [base64.b64encode(bytes.fromhex(capture["accounts"]["price"]["data"])).decode()]}}
        with mock.patch.object(relay, "ask", return_value=account) as asked, mock.patch.object(relay.time, "sleep"), self.assertRaises(RuntimeError):
            relay.newest(patience=.05)
        self.assertEqual({call.args[0] for call in asked.call_args_list}, {"getAccountInfo"})

    def test_the_checksums(self):
        import hashlib
        sums = dict(reversed(line.split("  ")) for line in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines())
        self.assertEqual(sums.pop("percolator_prog.so"), PLAN["program"]["elf_sha256"])
        self.assertEqual(sums, {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in ("devnet-manifest.json", "rehearsal.json", "v3-receipt.json")})

    def test_nothing_private_is_stored(self):
        for name in ("rehearsal.json", "v3-receipt.json", "devnet-manifest.json"):
            text = (HERE / name).read_text(encoding="utf-8").lower()
            for word in ("/home/", "/tmp/", "/root/", "api-key", "api_key", "bearer", "secret"):
                self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
