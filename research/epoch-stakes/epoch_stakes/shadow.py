"""S3 read-only Observer / Lean client / SDK shadow integration.

Compares independently reconstructed epoch stakes (local replay) against
RPC-observed PDA bytes. Emits disagreement alerts and pauses previews on
unsupported feature sets, stale/frozen RPC, skipped epochs, conflicting RPC
samples, missing completeness, or failed integrity.

Strictly read-only: never authorizes votes, never signs, never cranks.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import html
from typing import Any

from .adapter import compare_epoch_sets, decode_snapshot, preview_quorum, verify_snapshot
from .schema import (
    SCHEMA_VERSION,
    ComparisonResult,
    SnapshotContext,
    VerificationEnvelope,
)

SUPPORTED_FEATURE_SETS = ("agave-4.0-epoch-stake-v1", "agave-4.5-epoch-stake-v1")


@dataclass(frozen=True)
class RpcObservation:
    """A single read-only RPC observation of the epoch-stakes PDA."""

    source_id: str
    raw_bytes: bytes
    context: SnapshotContext
    observed_slot: int
    clock_epoch: int
    feature_set: str
    sample_utc: str
    rpc_lag_slots: int = 0
    stalled: bool = False


@dataclass(frozen=True)
class ShadowAlert:
    code: str
    severity: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "severity": self.severity, "detail": self.detail}


@dataclass(frozen=True)
class ShadowReport:
    schema_version: str
    status: str  # "matched" | "disagreement_alert" | "paused_unqualified"
    preview_paused: bool
    cluster_genesis: str
    epoch: int | None
    observed_slot: int | None
    reference_pin: str
    local_count: int | None
    rpc_count: int | None
    local_total_stake: int | None
    rpc_total_stake: int | None
    thresholds: dict[str, int] | None
    comparison: ComparisonResult | None
    alerts: tuple[ShadowAlert, ...]
    last_sample_utc: str | None
    max_rpc_lag_slots: int | None
    missing_data: tuple[str, ...]
    source_labels: dict[str, str]
    unsafe_or_unverified: bool = True
    consensus_finalized: bool = False
    authorization: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "preview_paused": self.preview_paused,
            "cluster_genesis": self.cluster_genesis,
            "epoch": self.epoch,
            "observed_slot": self.observed_slot,
            "reference_pin": self.reference_pin,
            "local_count": self.local_count,
            "rpc_count": self.rpc_count,
            "local_total_stake": self.local_total_stake,
            "rpc_total_stake": self.rpc_total_stake,
            "thresholds": self.thresholds,
            "comparison": self.comparison.to_dict() if self.comparison else None,
            "alerts": [a.to_dict() for a in self.alerts],
            "last_sample_utc": self.last_sample_utc,
            "max_rpc_lag_slots": self.max_rpc_lag_slots,
            "missing_data": list(self.missing_data),
            "source_labels": self.source_labels,
            "unsafe_or_unverified": self.unsafe_or_unverified,
            "consensus_finalized": False,
            "authorization": False,
        }


def compute_read_only_backoff_ms(consecutive_failures: int, base_ms: int = 1000, cap_ms: int = 30_000) -> int:
    """Bounded exponential backoff for read-only polling (independent design, zero cranking)."""
    if consecutive_failures <= 0:
        return base_ms
    shift = min(consecutive_failures, 16)
    return min(base_ms * (1 << shift), cap_ms)


class ShadowMonitor:
    """Read-only Observer/Lean-client shadow comparator across epoch boundaries."""

    def __init__(self, *, max_allowed_lag_slots: int = 64) -> None:
        self.max_allowed_lag_slots = max_allowed_lag_slots
        self._last_epoch: dict[str, int] = {}
        self._consecutive_failures: int = 0

    def evaluate(
        self,
        *,
        local_replay: VerificationEnvelope | None,
        rpc_observations: list[RpcObservation],
    ) -> ShadowReport:
        alerts: list[ShadowAlert] = []
        missing_data: list[str] = []
        source_labels: dict[str, str] = {}

        if local_replay is None or not local_replay.valid or local_replay.snapshot is None or local_replay.digest is None:
            missing_data.append("independently_replayed_local_snapshot")
            alerts.append(
                ShadowAlert("missing_or_invalid_local_replay", "critical", "Local replay snapshot is absent or failed verification")
            )
            source_labels["local"] = "unavailable"
        else:
            source_labels["local"] = f"independently_replayed:{local_replay.provenance_class}"

        if not rpc_observations:
            missing_data.append("rpc_pda_observations")
            alerts.append(ShadowAlert("missing_rpc_observations", "critical", "No RPC PDA samples provided"))

        rpc_envelopes: list[tuple[RpcObservation, VerificationEnvelope]] = []
        for obs in rpc_observations:
            source_labels[obs.source_id] = f"external_rpc:{obs.context.provenance_class}"
            if obs.feature_set not in SUPPORTED_FEATURE_SETS:
                alerts.append(
                    ShadowAlert(
                        "unsupported_feature_set",
                        "critical",
                        f"RPC {obs.source_id} reported unsupported feature_set {obs.feature_set!r}",
                    )
                )
            if obs.stalled:
                alerts.append(
                    ShadowAlert("stalled_rpc", "critical", f"RPC {obs.source_id} is stalled/frozen")
                )
            if obs.rpc_lag_slots > self.max_allowed_lag_slots:
                alerts.append(
                    ShadowAlert(
                        "stale_rpc_lag",
                        "critical",
                        f"RPC {obs.source_id} lag {obs.rpc_lag_slots} > max {self.max_allowed_lag_slots}",
                    )
                )
            env = verify_snapshot(obs.raw_bytes, context=obs.context)
            if not env.valid or env.snapshot is None:
                alerts.append(
                    ShadowAlert(
                        "rpc_integrity_failed",
                        "critical",
                        f"RPC {obs.source_id} snapshot failed canonical verification: {'; '.join(env.errors)}",
                    )
                )
            else:
                if env.snapshot.epoch != obs.clock_epoch:
                    alerts.append(
                        ShadowAlert(
                            "rpc_epoch_lag_or_mismatch",
                            "critical",
                            f"RPC {obs.source_id} snapshot epoch {env.snapshot.epoch} != clock epoch {obs.clock_epoch}",
                        )
                    )
                rpc_envelopes.append((obs, env))

        # Detect conflicting RPC observations across multiple endpoints.
        if len(rpc_envelopes) >= 2:
            first_obs, first_env = rpc_envelopes[0]
            assert first_env.snapshot is not None
            for other_obs, other_env in rpc_envelopes[1:]:
                assert other_env.snapshot is not None
                if first_env.snapshot.payload_sha256 != other_env.snapshot.payload_sha256:
                    alerts.append(
                        ShadowAlert(
                            "conflicting_rpc_samples",
                            "critical",
                            f"RPC conflict: {first_obs.source_id} ({first_env.snapshot.payload_sha256[:12]}) "
                            f"!= {other_obs.source_id} ({other_env.snapshot.payload_sha256[:12]})",
                        )
                    )

        # Check epoch skip across evaluations for the same genesis.
        genesis = (
            local_replay.digest.cluster_genesis
            if (local_replay and local_replay.digest)
            else (rpc_observations[0].context.cluster_genesis if rpc_observations else "unknown")
        )
        cur_epoch = local_replay.snapshot.epoch if (local_replay and local_replay.snapshot) else None
        if cur_epoch is not None and genesis in self._last_epoch:
            prev_ep = self._last_epoch[genesis]
            if cur_epoch > prev_ep + 1:
                alerts.append(
                    ShadowAlert(
                        "skipped_epoch_detected",
                        "warning",
                        f"Epoch jumped from {prev_ep} to {cur_epoch}; prior epoch PDA must be zeroed/unavailable",
                    )
                )
            elif cur_epoch < prev_ep:
                alerts.append(
                    ShadowAlert(
                        "epoch_regression_or_reorg",
                        "critical",
                        f"Observed epoch {cur_epoch} < last seen {prev_ep}",
                    )
                )

        comparison: ComparisonResult | None = None
        if local_replay and local_replay.valid and local_replay.snapshot and rpc_envelopes:
            _, primary_rpc_env = rpc_envelopes[0]
            assert primary_rpc_env.snapshot is not None
            comparison = compare_epoch_sets(local_replay.snapshot, primary_rpc_env.snapshot)
            if not comparison.match:
                alerts.append(
                    ShadowAlert(
                        "local_vs_rpc_disagreement",
                        "critical",
                        "Independently replayed epoch stakes disagree with RPC-observed PDA bytes",
                    )
                )

        has_critical = any(a.severity == "critical" for a in alerts)
        if has_critical:
            self._consecutive_failures += 1
        else:
            self._consecutive_failures = 0
            if cur_epoch is not None:
                self._last_epoch[genesis] = cur_epoch

        if missing_data or any(
            a.code in ("unsupported_feature_set", "stalled_rpc", "stale_rpc_lag", "rpc_integrity_failed", "epoch_regression_or_reorg")
            for a in alerts
        ):
            status = "paused_unqualified"
            preview_paused = True
        elif any(a.code in ("local_vs_rpc_disagreement", "conflicting_rpc_samples", "rpc_epoch_lag_or_mismatch") for a in alerts):
            status = "disagreement_alert"
            preview_paused = True
        else:
            status = "matched"
            preview_paused = False

        thresholds_dict = None
        if local_replay and local_replay.thresholds:
            thresholds_dict = {
                "ag_slow_index": local_replay.thresholds.ag_slow_index,
                "supermajority_index": local_replay.thresholds.supermajority_index,
                "ag_fast_index": local_replay.thresholds.ag_fast_index,
            }

        last_sample = max((o.sample_utc for o in rpc_observations), default=None)
        max_lag = max((o.rpc_lag_slots for o in rpc_observations), default=None)
        primary_rpc_snap = rpc_envelopes[0][1].snapshot if rpc_envelopes else None

        return ShadowReport(
            schema_version=SCHEMA_VERSION,
            status=status,
            preview_paused=preview_paused,
            cluster_genesis=genesis,
            epoch=cur_epoch,
            observed_slot=rpc_observations[0].observed_slot if rpc_observations else None,
            reference_pin=local_replay.digest.reference_pin if (local_replay and local_replay.digest) else "unknown",
            local_count=local_replay.snapshot.count if (local_replay and local_replay.snapshot) else None,
            rpc_count=primary_rpc_snap.count if primary_rpc_snap else None,
            local_total_stake=local_replay.snapshot.total_stake if (local_replay and local_replay.snapshot) else None,
            rpc_total_stake=primary_rpc_snap.total_stake if primary_rpc_snap else None,
            thresholds=thresholds_dict,
            comparison=comparison,
            alerts=tuple(alerts),
            last_sample_utc=last_sample,
            max_rpc_lag_slots=max_lag,
            missing_data=tuple(missing_data),
            source_labels=source_labels,
            unsafe_or_unverified=True,
            consensus_finalized=False,
            authorization=False,
        )

    @property
    def consecutive_failures(self) -> int:
        return self._consecutive_failures


def render_shadow_preview_html(report: ShadowReport) -> str:
    """Honest local HTML preview: displays lag, missing data, alerts, and non-finality notice."""
    esc = html.escape
    alerts_html = "".join(
        f"<li><strong>[{esc(a.severity)}] {esc(a.code)}</strong>: {esc(a.detail)}</li>"
        for a in report.alerts
    ) or "<li>None</li>"
    missing_html = ", ".join(esc(m) for m in report.missing_data) or "None"
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<title>Crust Epoch-Stakes Read-Only Shadow Preview</title></head><body>"
        "<h1>Crust Epoch-Stakes Read-Only Shadow Preview</h1>"
        "<p><strong>NOTICE:</strong> Read-only independent research preview. "
        "Not affiliated with Blueshift or Solana. Does NOT establish consensus finality "
        "and NEVER authorizes votes or transactions (<code>authorization: false</code>).</p>"
        f"<ul>"
        f"<li>Status: <code>{esc(report.status)}</code> (preview_paused={report.preview_paused})</li>"
        f"<li>Cluster Genesis: <code>{esc(report.cluster_genesis)}</code></li>"
        f"<li>Epoch: <code>{esc(str(report.epoch))}</code> | Observed Slot: <code>{esc(str(report.observed_slot))}</code></li>"
        f"<li>Last Sample UTC: <code>{esc(str(report.last_sample_utc))}</code> | Max RPC Lag (slots): <code>{esc(str(report.max_rpc_lag_slots))}</code></li>"
        f"<li>Local Count / Total: <code>{esc(str(report.local_count))}</code> / <code>{esc(str(report.local_total_stake))}</code></li>"
        f"<li>RPC Count / Total: <code>{esc(str(report.rpc_count))}</code> / <code>{esc(str(report.rpc_total_stake))}</code></li>"
        f"<li>Missing Data: <code>{missing_html}</code></li>"
        f"</ul>"
        f"<h2>Alerts</h2><ul>{alerts_html}</ul>"
        "</body></html>"
    )


def mcp_tool_specs() -> list[dict[str, Any]]:
    """Read-only MCP/SDK tool specifications (zero signing/wallet/write tools)."""
    return [
        {
            "name": "stake_decode_snapshot",
            "read_only": True,
            "authorization": False,
            "description": "Structurally decode raw epoch-stakes PDA bytes (Layer 1 only).",
        },
        {
            "name": "stake_verify_snapshot",
            "read_only": True,
            "authorization": False,
            "description": "Canonically verify epoch-stakes bytes and context with explicit provenance (Layer 2).",
        },
        {
            "name": "stake_compare_epoch_sets",
            "read_only": True,
            "authorization": False,
            "description": "Diff two decoded epoch-stake snapshots and report exact disagreements.",
        },
        {
            "name": "stake_preview_quorum",
            "read_only": True,
            "authorization": False,
            "description": "Compute read-only threshold quorum over a verified snapshot, bitmap, and authorized_voters.",
        },
        {
            "name": "stake_shadow_status",
            "read_only": True,
            "authorization": False,
            "description": "Compare local replay snapshot against RPC PDA observations and report lag/alerts.",
        },
    ]


def invoke_readonly_tool(name: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Dispatch strictly read-only MCP/SDK tool calls; fail closed on any write/unknown tool."""
    if name == "stake_decode_snapshot":
        raw = bytes.fromhex(payload["raw_hex"])
        return decode_snapshot(raw, slot_kind=payload.get("slot_kind", "current")).to_dict()
    if name == "stake_verify_snapshot":
        raw = bytes.fromhex(payload["raw_hex"])
        ctx = SnapshotContext(**payload["context"])
        return verify_snapshot(raw, context=ctx).to_dict()
    if name == "stake_compare_epoch_sets":
        left = decode_snapshot(bytes.fromhex(payload["left_hex"]))
        right = decode_snapshot(bytes.fromhex(payload["right_hex"]))
        if not left.ok or not right.ok or left.snapshot is None or right.snapshot is None:
            return {"ok": False, "error": "failed to decode one or both snapshots", "authorization": False}
        return compare_epoch_sets(left.snapshot, right.snapshot).to_dict()
    if name == "stake_preview_quorum":
        raw = bytes.fromhex(payload["raw_hex"])
        ctx = SnapshotContext(**payload["context"])
        env = verify_snapshot(raw, context=ctx)
        bm = bytes.fromhex(payload["bitmap_hex"])
        sigs = (
            {k: bytes.fromhex(v) for k, v in payload["signatures_hex"].items()}
            if payload.get("signatures_hex") is not None
            else None
        )
        return preview_quorum(
            env,
            bm,
            cluster_genesis=payload["cluster_genesis"],
            message=bytes.fromhex(payload["message_hex"]),
            authorized_voters=payload.get("authorized_voters"),
            signatures=sigs,
            require_signatures=payload.get("require_signatures", True),
        ).to_dict()
    return {
        "ok": False,
        "error": f"refused unsupported or non-read-only tool: {name!r}",
        "authorization": False,
    }
