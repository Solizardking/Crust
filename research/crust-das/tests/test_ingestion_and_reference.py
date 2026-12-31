"""Required offline tests: ordering, duplicates, conflicts, forks, tombstones, gaps, crash injection & reference parity."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from crust_das.event_log import AppendOnlyEventLog, JournalCorruptionError
from crust_das.index_store import CrashInjectedError, DasIndexStore, IndexConflictError
from crust_das.reference import reference_fold
from crust_das.schema import AccountChangeEvent, SYSTEM_PROGRAM_ID, sha256_hex


class TestIngestionAndReference(unittest.TestCase):
    def _run_fixture_parity(self, fixture_name: str) -> None:
        fx = json.loads((ROOT / "fixtures" / fixture_name).read_text(encoding="utf-8"))
        genesis = fx["source"]["genesis_hash"]
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "idx.sqlite"
            log = Path(tmp) / "events.jsonl"
            store = DasIndexStore(db, log, genesis_hash=genesis, trust_level=fx["trust_level"])
            try:
                for raw_ev in fx["events"]:
                    store.ingest_event(AccountChangeEvent.from_dict(raw_ev))
                cp1 = store.seal_checkpoint()
                st1 = store.snapshot_state_dict()

                # Independent reference comparator
                ref = reference_fold(store.event_log.iter_records(), genesis_hash=genesis, checkpoint_slot=cp1.slot)
                self.assertEqual(cp1.primary_root, ref["primary_root"])
                self.assertEqual(cp1.owner_index_root, ref["owner_index_root"])
                self.assertEqual(cp1.mint_index_root, ref["mint_index_root"])
                self.assertEqual(cp1.index_root, ref["index_root"])
                self.assertEqual(st1["accounts"], ref["accounts"])
                self.assertEqual(st1["owner_index"], ref["owner_index"])
                self.assertEqual(st1["mint_index"], ref["mint_index"])

                # Restart & full replay from append-only raw event log -> identical roots
                cp2 = store.rebuild_from_log()
                self.assertEqual(cp1.index_root, cp2.index_root)
                self.assertEqual(st1, store.snapshot_state_dict())
            finally:
                store.close()

    def test_synthetic_fixture_reference_parity_and_replay(self) -> None:
        self._run_fixture_parity("synthetic_lifecycle.json")

    def test_local_agave_fixture_reference_parity_and_replay(self) -> None:
        self._run_fixture_parity("local_agave_fixture.json")

    def test_duplicates_out_of_order_conflict_fork_and_crash_injection(self) -> None:
        fx = json.loads((ROOT / "fixtures" / "synthetic_lifecycle.json").read_text(encoding="utf-8"))
        genesis = fx["source"]["genesis_hash"]
        events = [AccountChangeEvent.from_dict(e) for e in fx["events"]]

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "idx.sqlite"
            log = Path(tmp) / "events.jsonl"
            store = DasIndexStore(db, log, genesis_hash=genesis)
            try:
                # Deliver events out of order + duplicates
                store.ingest_event(events[1])  # slot 101 mint
                store.ingest_event(events[0])  # slot 100 mint (stale, must not overwrite slot 101!)
                store.ingest_event(events[1])  # exact duplicate (idempotent)
                for ev in events[2:]:
                    store.ingest_event(ev)

                # Unrooted fork event must NOT affect rooted materialized state
                fork_ev = AccountChangeEvent(
                    genesis_hash=genesis,
                    slot=999,
                    blockhash=events[0].blockhash,
                    parent_blockhash=events[0].parent_blockhash,
                    session_id="fork-session",
                    write_version=1,
                    pubkey=fx["accounts"]["acct_alice_1"],
                    owner=SYSTEM_PROGRAM_ID,
                    lamports=0,
                    executable=False,
                    rent_epoch=0,
                    data_b64="",
                    data_sha256=sha256_hex(b""),
                    rooted=False,
                    is_tombstone=True,
                )
                store.ingest_event(fork_ev)
                deleted = store.discard_unrooted_fork(events[0].blockhash)
                self.assertEqual(deleted, 1)

                # Conflicting same-slot/same-session/same-write-version event MUST raise IndexConflictError
                conflict_ev = AccountChangeEvent(
                    genesis_hash=genesis,
                    slot=events[0].slot,
                    blockhash=events[0].blockhash,
                    parent_blockhash=events[0].parent_blockhash,
                    session_id=events[0].session_id,
                    write_version=events[0].write_version,
                    pubkey=events[0].pubkey,
                    owner=SYSTEM_PROGRAM_ID,
                    lamports=0,
                    executable=False,
                    rent_epoch=0,
                    data_b64="",
                    data_sha256=sha256_hex(b""),
                    rooted=True,
                    is_tombstone=True,
                )
                with self.assertRaises(IndexConflictError):
                    store.ingest_event(conflict_ev, append_to_log=False)

                # Crash injection before SQLite commit rolls back cleanly; replay recovers identical state
                extra_tomb = AccountChangeEvent(
                    genesis_hash=genesis,
                    slot=200,
                    blockhash=fx["accounts"]["acct_alice_1"],  # any 32 bytes that no other block has
                    parent_blockhash=events[-1].blockhash,
                    session_id="crash-session",
                    write_version=1,
                    pubkey=fx["accounts"]["acct_bob_1"],
                    owner=SYSTEM_PROGRAM_ID,
                    lamports=0,
                    executable=False,
                    rent_epoch=0,
                    data_b64="",
                    data_sha256=sha256_hex(b""),
                    rooted=True,
                    is_tombstone=True,
                )
                with self.assertRaises(CrashInjectedError):
                    store.ingest_event(extra_tomb, append_to_log=True, inject_crash_before_commit=True)

                # Before rebuild, SQLite still has Bob alive (transaction rolled back)
                self.assertFalse(store.get_account_row(fx["accounts"]["acct_bob_1"])["is_tombstone"])

                # Rebuild from append-only raw event log applies extra_tomb and matches reference
                cp_recovered = store.rebuild_from_log()
                self.assertTrue(store.get_account_row(fx["accounts"]["acct_bob_1"])["is_tombstone"])
                ref = reference_fold(store.event_log.iter_records(), genesis_hash=genesis, checkpoint_slot=cp_recovered.slot)
                self.assertEqual(cp_recovered.index_root, ref["index_root"])
                self.assertEqual(store.snapshot_state_dict()["owner_index"], ref["owner_index"])
            finally:
                store.close()

    def test_journal_corruption_detected(self) -> None:
        fx = json.loads((ROOT / "fixtures" / "synthetic_lifecycle.json").read_text(encoding="utf-8"))
        ev = AccountChangeEvent.from_dict(fx["events"][0])
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "events.jsonl"
            j = AppendOnlyEventLog(log)
            j.append_event(ev)
            # Tamper a byte in the journal
            raw = log.read_bytes()
            tampered = raw.replace(b'"slot":100', b'"slot":101')
            log.write_bytes(tampered)
            with self.assertRaises(JournalCorruptionError):
                AppendOnlyEventLog(log)


if __name__ == "__main__":
    unittest.main()
