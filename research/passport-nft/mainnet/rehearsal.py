#!/usr/bin/env python3
"""Rehearse scripts/passport_mainnet.py with the real Core program in a local VM. No network, and only fixed test keys that hold nothing.

  python3 research/passport-nft/mainnet/rehearsal.py CORE.so      (needs `solders`, Node and Playwright)
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.pubkey import Pubkey
from solders.rent import Rent
from solders.transaction import VersionedTransaction

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "scripts"))
import passport_mainnet as pm  # noqa: E402

METAPLEX_FEE = 1_500_000  # Core keeps this much in every new card, on top of the rent.
OWNER, OTHER = Keypair.from_seed(bytes([7]) * 32), Keypair.from_seed(bytes([8]) * 32)


class Chain:
    """The few answers that the tool needs, given by a local VM. `mode` breaks one of them."""

    def __init__(self, program, mode):
        self.svm, self.mode, self.sent, self.calls = LiteSVM(), mode, {}, []
        self.svm.set_rent(Rent(2575, 1.0, 50))  # What Mainnet asked on 2026-12-31: 890,950 lamports for this card.
        self.svm.add_program(Pubkey.from_string(pm.CORE), program)
        self.program = program[:-2] + b"\1\1" if mode == "core" else program
        if mode != "poor":
            self.svm.airdrop(OWNER.pubkey(), 10**8)

    def rpc(self, method, *p):
        self.calls.append(method)
        if method == "getGenesisHash":
            return "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG" if self.mode == "genesis" else pm.GENESIS
        if method == "getBalance":
            return {"value": self.svm.get_balance(OWNER.pubkey()) or 0}
        if method == "getLatestBlockhash":
            return {"value": {"blockhash": str(self.svm.latest_blockhash()), "lastValidBlockHeight": 100}}
        if method == "getBlockHeight":
            return 1000 if self.mode == "lost" else 50
        if method == "getAccountInfo":
            data = b"\2\0\0\0" + bytes(OTHER.pubkey()) if p[0] == pm.CORE else bytes(45) + self.program if p[0] == str(OTHER.pubkey()) else None
            if data is None:
                got = self.svm.get_account(Pubkey.from_string(p[0]))
                return {"context": {"slot": 77}, "value": got and {"owner": str(got.owner), "data": [base64.b64encode(bytes(got.data)).decode(), "base64"]}}
            return {"context": {"slot": 77}, "value": {"owner": "", "data": [base64.b64encode(data).decode(), "base64"]}}
        if method == "simulateTransaction":
            tx = VersionedTransaction.from_bytes(base64.b64decode(p[0]))
            if p[1]["sigVerify"]:
                assert all(tx.verify_with_results())
            else:  # The VM always checks signatures, so an unsigned one is priced from the rent rule and the fee.
                size = 1 + 32 + 33 + 4 + len(pm.NAME) + 4 + len(pm.SITE + pm.CARD + ".json") + 1
                left = self.rpc("getBalance")["value"] - self.svm.minimum_balance_for_rent_exemption(size) - METAPLEX_FEE - 10_000 - (10**9 if self.mode == "dear" else 0)
                return {"value": {"err": "AccountNotFound"} if left < 0 and self.mode == "poor" else {"err": None, "accounts": [{"lamports": left}]}}
            r = self.svm.simulate_transaction(tx)
            if hasattr(r, "err"):
                return {"value": {"err": str(r.err())}}
            return {"value": {"err": None, "accounts": [{"lamports": dict(r.post_accounts())[OWNER.pubkey()].lamports}]}}
        if method == "sendTransaction":
            if self.mode == "lost":
                raise pm.Stop("No answer from the network.")
            sig = pm.encode(base64.b64decode(p[0])[1:65])
            if sig not in self.sent:
                assert not hasattr(self.svm.send_transaction(VersionedTransaction.from_bytes(base64.b64decode(p[0]))), "err")
                self.sent[sig] = 0
            if self.mode == "silent":  # It arrived, but the answer was lost.
                raise pm.Stop("No answer from the network.")
            return sig
        if method == "getSignatureStatuses":
            sig = p[0][0]
            if sig not in self.sent:
                return {"value": [None]}
            self.sent[sig] += 1
            return {"value": [{"err": None, "slot": 76, "confirmationStatus": "finalized" if self.sent[sig] > 2 else "confirmed"}]}
        raise AssertionError(method)


def main():
    program = Path(sys.argv[1]).read_bytes()
    for mode, end, sends in (("", "minted", 1), ("silent", "minted", 1), ("reload", "minted", 1), ("refuse", "did not sign", 0), ("tamper", "changed the transaction", 0), ("other", "isn’t the wallet", 0), ("genesis", "not Solana Mainnet", 0),
                             ("core", "changed its Core program", 0), ("files", "different on crust.trade", 0), ("poor", "needs about 0.0024 SOL", 0), ("dear", "more than the limit", 0), ("lost", "never arrived", 0)):
        with tempfile.TemporaryDirectory() as tmp:
            chain, receipt = Chain(program, mode), Path(tmp) / "receipt.json"
            live = lambda name: b"other" if mode == "files" else (pm.ROOT / "site/cards" / name).read_bytes()
            server = pm.serve(pm.Mint(str(OWNER.pubkey()), receipt, chain.rpc, live), 0)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            who = OTHER if mode == "other" else OWNER
            said = subprocess.run(["node", str(HERE / "browser_test.js"), f"http://localhost:{server.server_port}", mode, bytes(who).hex()[:64], str(who.pubkey())], capture_output=True, text=True, timeout=90, env=os.environ)
            server.shutdown()
            assert said.returncode == 0, (mode, said.stderr[-1500:])
            text = said.stdout.strip()
            assert (("The network’s copy matches the card" in text) if end == "minted" else end in text), (mode, text)
            assert len(chain.sent) == sends, (mode, chain.sent)
            assert receipt.exists() == (end == "minted"), mode
            if end == "minted":
                got = json.loads(receipt.read_text())
                assert got["state"] == "finalized" and 10**8 - chain.svm.get_balance(OWNER.pubkey()) == got["cost_lamports"], got
            print(f"{mode or 'mint':8} {text[:150]}")
    print("ok: 3 mints, 9 refusals")


if __name__ == "__main__":
    main()
