#!/usr/bin/env python3
"""S6 Read-only Observer / Lean-client shadow runner for Crust Epoch-Stakes.

Wires ShadowMonitor into an Observer-compatible SQLite database and emits
solana-evidence/v1 receipts plus an honest local HTML preview.

Supports:
  1. Multi-epoch offline transcript replay (deterministic JSONL/JSON records)
  2. Multi-epoch local Agave JSON-RPC read-only polling (getGenesisHash,
     getEpochInfo, getVoteAccounts — strictly read-only, zero transactions,
     zero signing, zero votes; explicitly labeled as getVoteAccounts candidate
     data, NOT frozen sol_get_epoch_stake consensus proof).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
import time
from typing import Any
import urllib.request

HERE = Path(__file__).resolve().parent
PKG_PARENT = HERE.parent
REPO_ROOT = PKG_PARENT.parents[1]
for p in (str(REPO_ROOT), str(PKG_PARENT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from epoch_stakes import (  # noqa: E402
    CURRENT_PDA,
    PROGRAM_ID,
    SCHEMA_VERSION,
    SnapshotContext,
    encode_snapshot,
    verify_snapshot,
)
from epoch_stakes.shadow import (  # noqa: E402
    RpcObservation,
    ShadowMonitor,
    ShadowReport,
    compute_read_only_backoff_ms,
    render_shadow_preview_html,
)

OBSERVER_READONLY_METHODS = frozenset({"getGenesisHash", "getEpochInfo", "getVoteAccounts", "getAccountInfo"})


class ObserverShadowStore:
    """SQLite store compatible with research/observer/observer.py data directories."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS epoch_stakes_shadow (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sample_utc TEXT NOT NULL,
                cluster_genesis TEXT NOT NULL,
                epoch INTEGER,
                observed_slot INTEGER,
                status TEXT NOT NULL,
                preview_paused INTEGER NOT NULL,
                local_count INTEGER,
                rpc_count INTEGER,
                local_total_stake INTEGER,
                rpc_total_stake INTEGER,
                max_rpc_lag_slots INTEGER,
                alerts_json TEXT NOT NULL,
                missing_data_json TEXT NOT NULL,
                source_labels_json TEXT NOT NULL,
                consensus_finalized INTEGER NOT NULL CHECK (consensus_finalized = 0),
                authorization INTEGER NOT NULL CHECK (authorization = 0)
            )
            """
        )
        self.conn.commit()

    def record(self, report: ShadowReport) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO epoch_stakes_shadow (
                sample_utc, cluster_genesis, epoch, observed_slot, status, preview_paused,
                local_count, rpc_count, local_total_stake, rpc_total_stake, max_rpc_lag_slots,
                alerts_json, missing_data_json, source_labels_json, consensus_finalized, authorization
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0)
            """,
            (
                report.last_sample_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                report.cluster_genesis,
                report.epoch,
                report.observed_slot,
                report.status,
                1 if report.preview_paused else 0,
                report.local_count,
                report.rpc_count,
                report.local_total_stake,
                report.rpc_total_stake,
                report.max_rpc_lag_slots,
                json.dumps([a.to_dict() for a in report.alerts], sort_keys=True),
                json.dumps(list(report.missing_data)),
                json.dumps(report.source_labels, sort_keys=True),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def fetch_all(self) -> list[dict[str, Any]]:
        cur = self.conn.execute(
            "SELECT id, sample_utc, cluster_genesis, epoch, observed_slot, status, preview_paused, "
            "local_count, rpc_count, local_total_stake, rpc_total_stake, max_rpc_lag_slots, "
            "alerts_json, consensus_finalized, authorization FROM epoch_stakes_shadow ORDER BY id ASC"
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def close(self) -> None:
        self.conn.close()


def rpc_call_readonly(url: str, method: str, params: list[Any] | None = None, timeout: float = 5.0) -> Any:
    """Strictly read-only JSON-RPC call restricted to OBSERVER_READONLY_METHODS."""
    if method not in OBSERVER_READONLY_METHODS:
        raise ValueError(f"refused non-read-only RPC method: {method!r}")
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        data = json.loads(resp.read().decode("utf-8"))
    if "error" in data and data["error"] is not None:
        raise RuntimeError(f"RPC error for {method}: {data['error']}")
    return data["result"]


def sample_local_agave_epoch(
    rpc_url: str,
    *,
    expected_genesis: str | None = None,
    feature_set: str = "agave-4.0-epoch-stake-v1",
) -> tuple[str, int, int, bytes]:
    """Read genesis, epoch info, and vote accounts from a local Agave validator.

    NOTE: getVoteAccounts activatedStake is a realistic local-lab candidate set,
    NOT an exact frozen sol_get_epoch_stake runtime syscall capture.
    """
    genesis = str(rpc_call_readonly(rpc_url, "getGenesisHash"))
    if expected_genesis is not None and genesis != expected_genesis:
        raise RuntimeError(f"genesis mismatch: observed {genesis} != expected {expected_genesis}")
    ep_info = rpc_call_readonly(rpc_url, "getEpochInfo")
    epoch = int(ep_info["epoch"])
    slot = int(ep_info["absoluteSlot"])
    va = rpc_call_readonly(rpc_url, "getVoteAccounts")
    entries: list[tuple[str, int]] = []
    for bucket in ("current", "delinquent"):
        for item in va.get(bucket, []):
            stake = int(item.get("activatedStake", 0))
            if stake > 0:
                entries.append((str(item["votePubkey"]), stake))
    if not entries:
        raise RuntimeError("no positive-stake vote accounts observed on local validator")
    raw = encode_snapshot(epoch=epoch, entries=entries)
    return genesis, epoch, slot, raw


def run_observer_shadow_transcript(
    *,
    records: list[dict[str, Any]],
    db_path: Path,
    expected_genesis: str,
    max_allowed_lag_slots: int = 64,
    html_out: Path | None = None,
) -> list[ShadowReport]:
    """Run fail-closed multi-epoch shadow evaluation over recorded epoch samples."""
    store = ObserverShadowStore(db_path)
    mon = ShadowMonitor(max_allowed_lag_slots=max_allowed_lag_slots)
    reports: list[ShadowReport] = []
    try:
        for rec in records:
            genesis = str(rec["cluster_genesis"])
            epoch = int(rec["epoch"])
            slot = int(rec["slot"])
            sample_utc = str(rec.get("sample_utc", "2026-12-31T15:00:00Z"))
            feature_set = str(rec.get("feature_set", "agave-4.0-epoch-stake-v1"))

            # Fail closed on genesis mismatch before accepting any sample.
            if genesis != expected_genesis:
                local_env = None
                rpc_obs: list[RpcObservation] = []
                rep = mon.evaluate(local_replay=local_env, rpc_observations=rpc_obs)
                store.record(rep)
                reports.append(rep)
                continue

            local_raw = bytes.fromhex(rec["local_raw_hex"]) if rec.get("local_raw_hex") else None
            local_env = (
                verify_snapshot(
                    local_raw,
                    context=SnapshotContext(
                        cluster_genesis=genesis,
                        slot_kind="current",
                        expected_epoch=epoch,
                        observed_slot=slot,
                        account_address=CURRENT_PDA,
                        owner_program=PROGRAM_ID,
                        provenance_class="independently_replayed",
                        timestamp_utc=sample_utc,
                    ),
                )
                if local_raw is not None
                else None
            )

            rpc_obs = []
            for r in rec.get("rpc_samples", []):
                rpc_obs.append(
                    RpcObservation(
                        source_id=str(r["source_id"]),
                        raw_bytes=bytes.fromhex(r["raw_hex"]),
                        context=SnapshotContext(
                            cluster_genesis=str(r.get("cluster_genesis", genesis)),
                            slot_kind="current",
                            expected_epoch=epoch,
                            observed_slot=int(r.get("observed_slot", slot)),
                            account_address=CURRENT_PDA,
                            owner_program=PROGRAM_ID,
                            provenance_class="live_rpc_observed",
                            timestamp_utc=sample_utc,
                        ),
                        observed_slot=int(r.get("observed_slot", slot)),
                        clock_epoch=int(r.get("clock_epoch", epoch)),
                        feature_set=str(r.get("feature_set", feature_set)),
                        sample_utc=sample_utc,
                        rpc_lag_slots=int(r.get("rpc_lag_slots", 0)),
                        stalled=bool(r.get("stalled", False)),
                    )
                )

            rep = mon.evaluate(local_replay=local_env, rpc_observations=rpc_obs)
            store.record(rep)
            reports.append(rep)
            if html_out is not None:
                html_out.write_text(render_shadow_preview_html(rep), encoding="utf-8")
    finally:
        store.close()
    return reports


def poll_local_agave_multi_epoch(
    *,
    rpc_url: str,
    db_path: Path,
    target_epochs: int = 2,
    timeout_sec: float = 45.0,
    html_out: Path | None = None,
) -> list[ShadowReport]:
    """Poll an isolated local Agave validator across multiple epoch boundaries (read-only)."""
    store = ObserverShadowStore(db_path)
    mon = ShadowMonitor(max_allowed_lag_slots=64)
    seen_epochs: set[int] = set()
    pinned_genesis: str | None = None
    reports: list[ShadowReport] = []
    deadline = time.monotonic() + timeout_sec
    failures = 0

    try:
        while len(seen_epochs) < target_epochs and time.monotonic() < deadline:
            try:
                genesis, epoch, slot, raw = sample_local_agave_epoch(rpc_url, expected_genesis=pinned_genesis)
                if pinned_genesis is None:
                    pinned_genesis = genesis
                if epoch not in seen_epochs:
                    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    local_env = verify_snapshot(
                        raw,
                        context=SnapshotContext(
                            cluster_genesis=genesis,
                            slot_kind="current",
                            expected_epoch=epoch,
                            observed_slot=slot,
                            account_address=CURRENT_PDA,
                            owner_program=PROGRAM_ID,
                            provenance_class="live_rpc_observed",
                            timestamp_utc=now_utc,
                        ),
                    )
                    obs = RpcObservation(
                        source_id="local-agave-rpc",
                        raw_bytes=raw,
                        context=SnapshotContext(
                            cluster_genesis=genesis,
                            slot_kind="current",
                            expected_epoch=epoch,
                            observed_slot=slot,
                            account_address=CURRENT_PDA,
                            owner_program=PROGRAM_ID,
                            provenance_class="live_rpc_observed",
                            timestamp_utc=now_utc,
                        ),
                        observed_slot=slot,
                        clock_epoch=epoch,
                        feature_set="agave-4.0-epoch-stake-v1",
                        sample_utc=now_utc,
                        rpc_lag_slots=0,
                    )
                    rep = mon.evaluate(local_replay=local_env, rpc_observations=[obs])
                    store.record(rep)
                    reports.append(rep)
                    seen_epochs.add(epoch)
                    if html_out is not None:
                        html_out.write_text(render_shadow_preview_html(rep), encoding="utf-8")
                failures = 0
                time.sleep(0.4)
            except Exception:
                failures += 1
                time.sleep(compute_read_only_backoff_ms(failures, base_ms=200, cap_ms=2000) / 1000.0)
    finally:
        store.close()
    return reports


def main() -> int:
    ap = argparse.ArgumentParser(description="Crust Epoch-Stakes read-only Observer shadow runner (S6).")
    ap.add_argument("--rpc-url", help="Local Agave JSON-RPC URL (read-only polling)")
    ap.add_argument("--db", required=True, help="Path to Observer SQLite database")
    ap.add_argument("--epochs", type=int, default=2, help="Number of distinct epochs to observe")
    ap.add_argument("--timeout", type=float, default=45.0, help="Polling timeout in seconds")
    ap.add_argument("--html-out", help="Optional path for honest local HTML preview")
    args = ap.parse_args()

    if not args.rpc_url:
        print("Pass --rpc-url for local Agave read-only shadow polling", file=sys.stderr)
        return 2

    reports = poll_local_agave_multi_epoch(
        rpc_url=args.rpc_url,
        db_path=Path(args.db),
        target_epochs=args.epochs,
        timeout_sec=args.timeout,
        html_out=Path(args.html_out) if args.html_out else None,
    )
    print(
        json.dumps(
            {
                "schema": SCHEMA_VERSION,
                "epochs_observed": len(reports),
                "reports": [r.to_dict() for r in reports],
                "authorization": False,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0 if len(reports) >= args.epochs else 1


if __name__ == "__main__":
    raise SystemExit(main())
