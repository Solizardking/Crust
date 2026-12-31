"""S6 tests: Observer SQLite shadow wiring + Rust/Python differential CLI."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

PKG_PARENT = Path(__file__).resolve().parents[1]
if str(PKG_PARENT) not in sys.path:
    sys.path.insert(0, str(PKG_PARENT))

from diff_cli import run_differential_fixture  # noqa: E402
from epoch_stakes import encode_snapshot  # noqa: E402
from epoch_stakes.observer_runner import (  # noqa: E402
    ObserverShadowStore,
    rpc_call_readonly,
    run_observer_shadow_transcript,
)
from epoch_stakes.schema import pubkey_to_base58  # noqa: E402

HAS_CARGO = shutil.which("cargo") is not None


def _key(b: int) -> bytes:
    return bytes([b]) + b"\x66" * 31


class S6ObserverAndDiffCliTests(unittest.TestCase):
    def test_observer_sqlite_multi_epoch_and_fail_closed_genesis(self) -> None:
        raw800 = encode_snapshot(epoch=800, entries=[(_key(1), 600), (_key(2), 400)])
        raw801 = encode_snapshot(epoch=801, entries=[(_key(1), 700), (_key(2), 300)])
        raw801_bad = encode_snapshot(epoch=801, entries=[(_key(1), 699), (_key(2), 301)])

        records = [
            {
                "cluster_genesis": "obs-genesis-0001",
                "epoch": 800,
                "slot": 345_600_005,
                "sample_utc": "2026-12-31T16:00:00Z",
                "local_raw_hex": raw800.hex(),
                "rpc_samples": [{"source_id": "rpc-1", "raw_hex": raw800.hex(), "rpc_lag_slots": 1}],
            },
            {
                "cluster_genesis": "obs-genesis-0001",
                "epoch": 801,
                "slot": 346_032_005,
                "sample_utc": "2026-12-31T16:05:00Z",
                "local_raw_hex": raw801.hex(),
                "rpc_samples": [{"source_id": "rpc-1", "raw_hex": raw801_bad.hex(), "rpc_lag_slots": 2}],
            },
            {
                # Wrong genesis -> must fail closed (paused_unqualified)!
                "cluster_genesis": "WRONG-GENESIS-9999",
                "epoch": 802,
                "slot": 346_464_005,
                "sample_utc": "2026-12-31T16:10:00Z",
                "local_raw_hex": raw801.hex(),
                "rpc_samples": [{"source_id": "rpc-1", "raw_hex": raw801.hex()}],
            },
        ]

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "observer.sqlite"
            html_path = Path(tmp) / "shadow.html"
            reports = run_observer_shadow_transcript(
                records=records,
                db_path=db_path,
                expected_genesis="obs-genesis-0001",
                html_out=html_path,
            )
            self.assertEqual(len(reports), 3)
            self.assertEqual(reports[0].status, "matched")
            self.assertEqual(reports[1].status, "disagreement_alert")
            self.assertTrue(reports[1].preview_paused)
            self.assertEqual(reports[2].status, "paused_unqualified")
            self.assertTrue(reports[2].preview_paused)
            self.assertTrue(html_path.is_file())
            self.assertIn("authorization: false", html_path.read_text(encoding="utf-8"))

            store = ObserverShadowStore(db_path)
            rows = store.fetch_all()
            store.close()
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(r["authorization"] == 0 and r["consensus_finalized"] == 0 for r in rows))

        # Verify non-read-only RPC methods are strictly refused.
        with self.assertRaises(ValueError):
            rpc_call_readonly("http://127.0.0.1:8899", "sendTransaction", [])

    def test_differential_cli_synthetic_fixture(self) -> None:
        fixture = {
            "source": "synthetic-s6-test",
            "epoch": 1124,
            "vote_accounts_total": 4,
            "staked": [
                [pubkey_to_base58(_key(1)), 50_000_000],
                [pubkey_to_base58(_key(2)), 25_000_000],
                [pubkey_to_base58(_key(3)), 15_000_000],
                [pubkey_to_base58(_key(4)), 10_000_000],
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "fixture.json"
            fp.write_text(json.dumps(fixture), encoding="utf-8")
            rep = run_differential_fixture(fp, use_rust=HAS_CARGO)
            self.assertEqual(rep["disagreements"], 0)
            self.assertEqual(rep["cases_executed"], 7)
            self.assertFalse(rep["authorization"])


if __name__ == "__main__":
    unittest.main()
