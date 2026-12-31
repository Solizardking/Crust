"""Controlled local Agave replay for M29 durable keeper fee accounting.

Boots an isolated loopback solana-test-validator with the exact M27 compiled ELF
(0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63), synthetic test SOL
only, and exercises real Fees + Operator.reconcile() against finalized Agave meta.fee
(both succeeded and failed fee-paying transactions). Never touches Devnet or Mainnet.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent / "m27")]
from fees import Fees
import keeper
from solders.hash import Hash
from solders.instruction import Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.system_program import TransferParams, transfer
from solders.transaction import Transaction

EXPECTED_ELF_SHA256 = "0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63"
EXPECTED_ELF_BYTES = 1_361_688


class LocalLink(keeper.Link):
    def __init__(self, payer, url):
        super().__init__(payer)
        self.url = url

    def rpc(self, method, *params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(self.url, body, {"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as reply:
            answer = json.load(reply)
        if "error" in answer:
            raise keeper.Refused(json.dumps(answer["error"])[:300])
        return answer["result"]


def wait_for_rpc(link, timeout=30.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if link.rpc("getHealth") == "ok":
                return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("local Agave validator did not become healthy in time")


def wait_finalized(link, sigs, timeout=45.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        statuses = link.rpc("getSignatureStatuses", sigs, {"searchTransactionHistory": True})["value"]
        if all(isinstance(s, dict) and s.get("confirmationStatus") == "finalized" for s in statuses):
            return statuses
        time.sleep(0.5)
    raise RuntimeError(f"transactions did not finalize within {timeout}s")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--elf", required=True, type=Path)
    parser.add_argument("--validator-bin", default=shutil.which("solana-test-validator") or "solana-test-validator")
    parser.add_argument("--rpc-port", type=int, default=18899)
    parser.add_argument("--faucet-port", type=int, default=19900)
    args = parser.parse_args()

    elf_bytes = args.elf.read_bytes()
    elf_sha = hashlib.sha256(elf_bytes).hexdigest()
    if len(elf_bytes) != EXPECTED_ELF_BYTES or elf_sha != EXPECTED_ELF_SHA256:
        raise SystemExit(f"ELF mismatch: got {len(elf_bytes)} B / {elf_sha}")

    version = subprocess.check_output([args.validator_bin, "--version"], text=True).strip()
    program_kp = Keypair()
    program_id = str(program_kp.pubkey())
    url = f"http://127.0.0.1:{args.rpc_port}"

    with tempfile.TemporaryDirectory(prefix="m29-agave-") as tmp:
        tmp_path = Path(tmp)
        ledger = tmp_path / "ledger"
        data_dir = tmp_path / "keeper-data"
        data_dir.mkdir()
        payer = keeper.wallet(data_dir)
        link = LocalLink(payer, url)

        cmd = [
            args.validator_bin,
            "--ledger", str(ledger),
            "--bind-address", "127.0.0.1",
            "--rpc-port", str(args.rpc_port),
            "--faucet-port", str(args.faucet_port),
            "--bpf-program", program_id, str(args.elf),
            "--reset",
            "--quiet",
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            wait_for_rpc(link)
            genesis = link.rpc("getGenesisHash")
            # Verify exact ELF loaded as executable program in local Agave
            prog_info = link.rpc("getAccountInfo", program_id, {"encoding": "base64", "commitment": "finalized"})["value"]
            if not prog_info or not prog_info.get("executable"):
                raise RuntimeError("M27 ELF not loaded as executable program")

            # Synthetic airdrop (local validator only)
            airdrop_sig = link.rpc("requestAirdrop", str(payer.pubkey()), 1_000_000_000)
            wait_finalized(link, [airdrop_sig])

            fees = Fees(data_dir / "fees.sqlite3", f"localnet:{genesis}:{payer.pubkey()}", keeper.MOST_A_DAY, initialize=True)
            names = json.loads((HERE / "market.json").read_text())
            names["program"] = program_id
            op = keeper.Operator(link, names, fees)

            # Build 2 real transactions:
            # 1) Succeeding self-transfer (0 lamports) -> finalized err=None, pays real meta.fee
            # 2) Failing call into the exact M27 ELF with invalid 1-byte payload -> finalized err!=None, STILL pays real meta.fee
            latest = Hash.from_string(link.rpc("getLatestBlockhash", {"commitment": "finalized"})["value"]["blockhash"])
            msg_ok = Message.new_with_blockhash(
                [transfer(TransferParams(from_pubkey=payer.pubkey(), to_pubkey=payer.pubkey(), lamports=0))],
                payer.pubkey(),
                latest,
            )
            msg_fail = Message.new_with_blockhash(
                [Instruction(program_kp.pubkey(), b"\xff", [])],
                payer.pubkey(),
                latest,
            )
            tx_ok = Transaction([payer], msg_ok, latest)
            tx_fail = Transaction([payer], msg_fail, latest)

            batch = []
            for tx, msg in ((tx_ok, msg_ok), (tx_fail, msg_fail)):
                q = link.rpc("getFeeForMessage", base64.b64encode(bytes(msg)).decode(), {"commitment": "finalized"})["value"]
                if type(q) is not int or q <= 0:
                    raise RuntimeError(f"unexpected fee quote: {q}")
                batch.append((str(tx.signatures[0]), max(keeper.FEE, q)))

            bal = link.balance()
            fees.reserve_batch(batch, bal, keeper.FLOOR)
            pending_before = fees.totals()

            sigs = []
            for tx in (tx_ok, tx_fail):
                s = link.rpc("sendTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "skipPreflight": True})
                sigs.append(s)

            statuses = wait_finalized(link, sigs)
            # Independent meta.fee readback directly from Agave
            runtime_fees = []
            for s in sigs:
                t = link.rpc("getTransaction", s, {"commitment": "finalized", "encoding": "json", "maxSupportedTransactionVersion": 0})
                runtime_fees.append({"signature": s, "fee": t["meta"]["fee"], "err": t["meta"]["err"], "slot": t["slot"]})

            # Reconcile via real Operator.reconcile()
            op.reconcile()
            settled_after, pending_after = fees.totals()
            expected_total = sum(r["fee"] for r in runtime_fees)
            if settled_after != expected_total or pending_after != 0:
                raise RuntimeError(f"fee mismatch: journal=({settled_after},{pending_after}) vs runtime={expected_total}")

            # Verify crash/restart continuity on the same SQLite journal
            fees.close()
            reopened = Fees(data_dir / "fees.sqlite3", f"localnet:{genesis}:{payer.pubkey()}", keeper.MOST_A_DAY)
            reopened_totals = reopened.totals()
            reopened.close()
            if reopened_totals != (expected_total, 0):
                raise RuntimeError(f"restart continuity mismatch: {reopened_totals}")

            report = {
                "status": "PASS",
                "validator": version,
                "elf_sha256": elf_sha,
                "elf_bytes": len(elf_bytes),
                "program_id_ephemeral": program_id,
                "reserved_before_send": pending_before[1],
                "runtime_finalized_fees": runtime_fees,
                "journal_settled_after_reconcile": settled_after,
                "journal_pending_after_reconcile": pending_after,
                "journal_after_restart": list(reopened_totals),
                "exact_meta_fee_parity": settled_after == expected_total,
                "failed_tx_charged": runtime_fees[1]["err"] is not None and runtime_fees[1]["fee"] > 0,
            }
            print(json.dumps(report, indent=2))
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
