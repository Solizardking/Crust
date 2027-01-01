# SPDX-License-Identifier: Apache-2.0
"""Read-only farming education preview and DEFAI-06 provenance contracts.

No RPC, live network calls, keys, credentials, transaction construction,
order placement, strategies, or trade execution.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

CONTRACT_VERSION = "crust-defai-farm-preview/v2"
PROVENANCE_CONTRACT = "crust-defai-provenance/v1"
ROOT = Path(__file__).resolve().parents[1]
FIXTURES_PATH = ROOT / "research" / "defai" / "mcp-conformance" / "fixtures" / "local_fixtures.json"

PINNED_DOCS_CAPTURED_UTC = "2026-12-27T00:00:00Z"
DEFAULT_AS_OF_UTC = "2026-12-27T12:00:00Z"
DEFAULT_MAX_AGE_SECONDS = 86400

ALLOWED_CLUSTERS = ("local_fixture", "documentation_only")
FORBIDDEN_TOKENS = (
    "order", "trade", "swap", "strategy", "credential", "secret",
    "wallet", "private_key", "seed", "sign", "broadcast", "rpc_url",
)

PROVIDERS = {
    "raydium": {
        "name": "Raydium",
        "docs": "https://docs.raydium.io/user-flows/add-remove-liquidity",
        "kind": "LP staking and liquidity rewards",
    },
    "orca": {
        "name": "Orca",
        "docs": "https://docs.orca.so/liquidity/getting-started/beginner-guide",
        "kind": "Concentrated liquidity and pool rewards",
    },
}
MAX = 2**64 - 1


class FarmPreviewError(ValueError):
    """Typed fail-closed error (subclass of ValueError for backward compatibility)."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def _parse_utc(ts: str) -> datetime:
    if not isinstance(ts, str) or not ts.endswith("Z"):
        raise FarmPreviewError("INVALID_TIMESTAMP", "Timestamp must be an ISO-8601 UTC string ending with 'Z'.")
    try:
        dt = datetime.fromisoformat(ts[:-1] + "+00:00")
    except ValueError as exc:
        raise FarmPreviewError("INVALID_TIMESTAMP", f"Malformed UTC timestamp: {ts}") from exc
    return dt.astimezone(timezone.utc)


def _load_fixture_bundle() -> tuple[dict, str]:
    try:
        raw = FIXTURES_PATH.read_bytes()
    except OSError as exc:
        raise FarmPreviewError("OFFLINE_FAILURE", "Local fixture bundle is unreadable.") from exc
    digest = hashlib.sha256(raw).hexdigest()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise FarmPreviewError("ALTERED_EVIDENCE", "Local fixture bundle is corrupt JSON.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("fixtures"), dict):
        raise FarmPreviewError("ALTERED_EVIDENCE", "Local fixture bundle schema is invalid.")
    return data, digest


def _provenance_card(
    *,
    source: str | None,
    provider: str | None,
    cluster: str | None,
    captured_at_utc: str | None,
    as_of_utc: str,
    max_age_seconds: int,
    freshness: str,
    evidence_sha256: str | None,
    proof_status: str | None,
    scope_limitations: str,
) -> dict:
    return {
        "contract": PROVENANCE_CONTRACT,
        "source": source if isinstance(source, str) and source else "unknown",
        "provider": provider if isinstance(provider, str) and provider else "unknown",
        "cluster": cluster if isinstance(cluster, str) and cluster else "unknown",
        "captured_at_utc": captured_at_utc if isinstance(captured_at_utc, str) and captured_at_utc else "unknown",
        "as_of_utc": as_of_utc,
        "max_age_seconds": max_age_seconds,
        "freshness": freshness if freshness in ("fresh", "stale", "clock_skew", "unknown") else "unknown",
        "evidence_sha256": evidence_sha256 if isinstance(evidence_sha256, str) and evidence_sha256 else "unknown",
        "proof_status": proof_status if proof_status in ("documentation_only", "not_established", "unknown") else "unknown",
        "live_network_called": False,
        "scope_limitations": scope_limitations,
    }


def _evaluate_freshness(captured_at_utc: str | None, as_of_utc: str, max_age_seconds: int) -> str:
    if not captured_at_utc:
        return "unknown"
    captured = _parse_utc(captured_at_utc)
    now = _parse_utc(as_of_utc)
    delta = (now - captured).total_seconds()
    if delta < 0:
        return "clock_skew"
    if delta > max_age_seconds:
        return "stale"
    return "fresh"


def tools():
    def tool(name, desc, props, required):
        return {
            "name": name,
            "description": desc,
            "inputSchema": {
                "type": "object",
                "properties": props,
                "required": required,
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": True, "openWorldHint": False},
        }

    provider = {"type": "string", "enum": list(PROVIDERS)}
    cluster = {"type": "string", "enum": list(ALLOWED_CLUSTERS)}
    as_of_utc = {"type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"}
    fixture_id = {"type": "string", "pattern": r"^[a-z0-9_]{1,64}$"}
    value = {
        "type": "string",
        "pattern": "^(0|[1-9][0-9]{0,19})$",
        "description": "Synthetic integer units, as a decimal string.",
    }
    return [
        tool(
            "crust_farm_discover",
            "Browse supported provider documentation with provenance card. Not a live farm or yield list.",
            {"cluster": cluster, "as_of_utc": as_of_utc},
            [],
        ),
        tool(
            "crust_farm_permissions",
            "Read a general permission-review checklist for a provider with provenance card. No live account verification.",
            {"provider": provider, "cluster": cluster, "as_of_utc": as_of_utc},
            ["provider"],
        ),
        tool(
            "crust_farm_evidence",
            "Review scope, freshness, and provenance of research receipts or pinned local fixtures. Not a deployed farm proof.",
            {"provider": provider, "cluster": cluster, "as_of_utc": as_of_utc, "fixture_id": fixture_id},
            ["provider"],
        ),
        tool(
            "crust_farm_simulate",
            "Hypothetical educational ledger deposit or withdrawal; no blockchain simulation, signing or execution.",
            {
                "position": value,
                "amount": value,
                "operation": {"type": "string", "enum": ["deposit", "withdraw"]},
                "cluster": cluster,
                "as_of_utc": as_of_utc,
            },
            ["position", "amount", "operation"],
        ),
    ]


def _uint(value):
    if (
        not isinstance(value, str)
        or not value.isascii()
        or not value.isdecimal()
        or len(value) > 20
        or (len(value) > 1 and value[0] == "0")
    ):
        raise FarmPreviewError("INVALID_SYNTHETIC_AMOUNT", "Use a canonical decimal string for synthetic units.")
    n = int(value)
    if n > MAX:
        raise FarmPreviewError("INVALID_SYNTHETIC_AMOUNT", "Synthetic amount exceeds u64.")
    return n


def _check_forbidden_and_cluster(name: str, args: dict) -> tuple[str, str]:
    if not isinstance(args, dict):
        raise FarmPreviewError("UNEXPECTED_ARGUMENTS", "Tool arguments must be a JSON object.")
    for key in args:
        low = str(key).casefold()
        if any(tok in low for tok in FORBIDDEN_TOKENS):
            raise FarmPreviewError("FORBIDDEN_OPERATION", f"Forbidden argument '{key}' in read-only mode.")
    cluster = args.get("cluster", "documentation_only")
    if not isinstance(cluster, str) or cluster not in ALLOWED_CLUSTERS:
        raise FarmPreviewError(
            "UNKNOWN_CLUSTER",
            f"Unsupported cluster '{cluster}'. Allowed read-only scopes: {', '.join(ALLOWED_CLUSTERS)}.",
        )
    as_of_utc = args.get("as_of_utc", DEFAULT_AS_OF_UTC)
    _parse_utc(as_of_utc)
    return cluster, as_of_utc


def _handle_fixture_evidence(provider: str, cluster: str, as_of_utc: str, fixture_id: str) -> dict:
    bundle, _ = _load_fixture_bundle()
    fixtures = bundle["fixtures"]
    if not isinstance(fixture_id, str) or fixture_id not in fixtures:
        raise FarmPreviewError("UNKNOWN_FIXTURE", f"Unknown local fixture '{fixture_id}'.")
    fx = fixtures[fixture_id]
    if fx.get("provider") != provider:
        raise FarmPreviewError(
            "UNKNOWN_PROVIDER",
            f"Fixture '{fixture_id}' belongs to provider '{fx.get('provider')}', not '{provider}'.",
        )
    fx_cluster = fx.get("cluster")
    if fx_cluster not in ALLOWED_CLUSTERS:
        raise FarmPreviewError("UNKNOWN_CLUSTER", f"Fixture cluster '{fx_cluster}' is unsupported.")

    max_age = int(fx.get("max_age_seconds", bundle.get("default_max_age_seconds", DEFAULT_MAX_AGE_SECONDS)))
    captured = fx.get("captured_at_utc")
    source = fx.get("source")

    # 1. Offline failure check (fail-closed, zero network calls)
    if fx.get("offline") is True:
        prov = _provenance_card(
            source=source,
            provider=provider,
            cluster=fx_cluster,
            captured_at_utc=captured,
            as_of_utc=as_of_utc,
            max_age_seconds=max_age,
            freshness="unknown",
            evidence_sha256="unknown",
            proof_status="unknown",
            scope_limitations="Offline fixture failure; evidence_sha256 is unknown and no live RPC or network fallback was attempted.",
        )
        return {
            "contract": CONTRACT_VERSION,
            "mode": "research_index",
            "status": "offline_unavailable",
            "error_code": "OFFLINE_FAILURE",
            "provider": PROVIDERS[provider],
            "fixture_id": fixture_id,
            "farm_proof": "not_established",
            "evidence": [],
            "provenance": prov,
            "note": "Offline failure on local fixture; no stale or fabricated data presented as current.",
        }

    # 2. Missing evidence check
    payload = fx.get("evidence_payload")
    expected_hash = fx.get("evidence_sha256")
    if not fx.get("evidence_present") or not isinstance(payload, str) or not isinstance(expected_hash, str):
        prov = _provenance_card(
            source=source,
            provider=provider,
            cluster=fx_cluster,
            captured_at_utc=captured,
            as_of_utc=as_of_utc,
            max_age_seconds=max_age,
            freshness="unknown",
            evidence_sha256="unknown",
            proof_status="unknown",
            scope_limitations="Required local fixture evidence payload or digest is missing; reported explicitly as unknown.",
        )
        return {
            "contract": CONTRACT_VERSION,
            "mode": "research_index",
            "status": "missing_evidence",
            "error_code": "MISSING_EVIDENCE",
            "provider": PROVIDERS[provider],
            "fixture_id": fixture_id,
            "farm_proof": "not_established",
            "evidence": [],
            "provenance": prov,
            "note": "Missing evidence is reported as unknown and never inferred or fabricated.",
        }

    # 3. Altered/tampered evidence integrity check
    actual_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    if actual_hash != expected_hash:
        prov = _provenance_card(
            source=source,
            provider=provider,
            cluster=fx_cluster,
            captured_at_utc=captured,
            as_of_utc=as_of_utc,
            max_age_seconds=max_age,
            freshness="unknown",
            evidence_sha256="unknown",
            proof_status="unknown",
            scope_limitations="Local fixture payload SHA-256 mismatch; tampered fixture evidence refused.",
        )
        return {
            "contract": CONTRACT_VERSION,
            "mode": "research_index",
            "status": "refused_altered_evidence",
            "error_code": "ALTERED_EVIDENCE",
            "provider": PROVIDERS[provider],
            "fixture_id": fixture_id,
            "farm_proof": "not_established",
            "evidence": [],
            "provenance": prov,
            "note": "Evidence digest mismatch detected; altered evidence is never accepted as valid.",
        }

    # 4. Freshness & clock skew check
    freshness = _evaluate_freshness(captured, as_of_utc, max_age)
    if freshness == "stale":
        prov = _provenance_card(
            source=source,
            provider=provider,
            cluster=fx_cluster,
            captured_at_utc=captured,
            as_of_utc=as_of_utc,
            max_age_seconds=max_age,
            freshness="stale",
            evidence_sha256=actual_hash,
            proof_status=fx.get("proof_status", "not_established"),
            scope_limitations="Local fixture exceeded max_age_seconds; fail-closed refusal as stale (evidence_sha256 hashes local fixture payload only, not upstream docs bytes).",
        )
        return {
            "contract": CONTRACT_VERSION,
            "mode": "research_index",
            "status": "refused_stale",
            "error_code": "STALE_EVIDENCE",
            "provider": PROVIDERS[provider],
            "fixture_id": fixture_id,
            "farm_proof": "not_established",
            "evidence": [],
            "provenance": prov,
            "note": "Stale fixture data is explicitly refused and never shown as current.",
        }

    if freshness == "clock_skew":
        prov = _provenance_card(
            source=source,
            provider=provider,
            cluster=fx_cluster,
            captured_at_utc=captured,
            as_of_utc=as_of_utc,
            max_age_seconds=max_age,
            freshness="clock_skew",
            evidence_sha256=actual_hash,
            proof_status=fx.get("proof_status", "not_established"),
            scope_limitations="Reference clock precedes local fixture capture timestamp; fail-closed refusal as clock_skew (evidence_sha256 hashes local fixture payload only).",
        )
        return {
            "contract": CONTRACT_VERSION,
            "mode": "research_index",
            "status": "refused_clock_skew",
            "error_code": "CLOCK_SKEW",
            "provider": PROVIDERS[provider],
            "fixture_id": fixture_id,
            "farm_proof": "not_established",
            "evidence": [],
            "provenance": prov,
            "note": "Clock behind capture timestamp; refused rather than presenting future-dated data as current.",
        }

    # 5. Fresh, verified local fixture
    prov = _provenance_card(
        source=source,
        provider=provider,
        cluster=fx_cluster,
        captured_at_utc=captured,
        as_of_utc=as_of_utc,
        max_age_seconds=max_age,
        freshness="fresh",
        evidence_sha256=actual_hash,
        proof_status=fx.get("proof_status", "not_established"),
        scope_limitations="Synthetic local fixture only; evidence_sha256 hashes the local fixture payload string, not fetched upstream documentation or on-chain bytes.",
    )
    return {
        "contract": CONTRACT_VERSION,
        "mode": "research_index",
        "status": "ok",
        "error_code": None,
        "provider": PROVIDERS[provider],
        "fixture_id": fixture_id,
        "farm_proof": "not_established",
        "evidence": [
            {
                "kind": "local_synthetic_fixture",
                "scope": "Deterministic offline conformance fixture only; not a live farm proof.",
                "sha256": actual_hash,
                "reference": source,
            }
        ],
        "provenance": prov,
        "note": "A benchmark or local fixture digest is not a proof of farm safety.",
    }


def call(name, args):
    low_name = str(name).casefold() if isinstance(name, str) else ""
    if any(tok in low_name for tok in FORBIDDEN_TOKENS):
        raise FarmPreviewError("FORBIDDEN_OPERATION", f"Tool '{name}' is forbidden in read-only DeFAI preview.")

    cluster, as_of_utc = _check_forbidden_and_cluster(name, args)
    docs_digest = hashlib.sha256(json.dumps(PROVIDERS, sort_keys=True).encode("utf-8")).hexdigest()
    docs_freshness = _evaluate_freshness(PINNED_DOCS_CAPTURED_UTC, as_of_utc, DEFAULT_MAX_AGE_SECONDS)

    if name == "crust_farm_discover":
        prov = _provenance_card(
            source="https://github.com/Solizardking/Crust/blob/main/docs/farm-agent.md",
            provider="all",
            cluster=cluster,
            captured_at_utc=PINNED_DOCS_CAPTURED_UTC,
            as_of_utc=as_of_utc,
            max_age_seconds=DEFAULT_MAX_AGE_SECONDS,
            freshness=docs_freshness,
            evidence_sha256=docs_digest,
            proof_status="documentation_only",
            scope_limitations="Curated local provider metadata only; evidence_sha256 hashes the local curated metadata dictionary, not fetched upstream documentation bytes. Freshness is advisory in docs mode.",
        )
        return {
            "contract": CONTRACT_VERSION,
            "mode": "documentation_only",
            "providers": list(PROVIDERS.values()),
            "live_farms": None,
            "provenance": prov,
            "note": "No APR, TVL or live farm addresses were fetched.",
        }

    if name in ("crust_farm_permissions", "crust_farm_evidence"):
        provider = args.get("provider")
        if not isinstance(provider, str) or provider not in PROVIDERS:
            raise FarmPreviewError("UNKNOWN_PROVIDER", f"Unsupported provider '{provider}'.")

        if name == "crust_farm_permissions":
            prov = _provenance_card(
                source=PROVIDERS[provider]["docs"],
                provider=provider,
                cluster=cluster,
                captured_at_utc=PINNED_DOCS_CAPTURED_UTC,
                as_of_utc=as_of_utc,
                max_age_seconds=DEFAULT_MAX_AGE_SECONDS,
                freshness=docs_freshness,
                evidence_sha256=docs_digest,
                proof_status="documentation_only",
                scope_limitations="Manual review checklist only; evidence_sha256 hashes local curated metadata, not fetched upstream documentation bytes. Freshness is advisory in docs mode.",
            )
            return {
                "contract": CONTRACT_VERSION,
                "mode": "manual_review_checklist",
                "provider": PROVIDERS[provider],
                "onchain_status": "not_checked",
                "review": [
                    "Verify the intended protocol and official documentation.",
                    "Review wallet-displayed accounts, requested permissions and token authorities.",
                    "Confirm withdrawal conditions, fee terms and changed balances.",
                    "If any permission or account identity is unclear, do not sign.",
                ],
                "provenance": prov,
                "note": "No account-level assurances or permission grant.",
            }

        if "fixture_id" in args and args["fixture_id"] is not None:
            return _handle_fixture_evidence(provider, cluster, as_of_utc, args["fixture_id"])

        evidence = []
        if provider == "raydium":
            evidence.append(
                {
                    "kind": "bounded_executable_comparison",
                    "scope": "Exact-in quote arithmetic only, not farm deposits or withdrawals.",
                    "reference": "https://github.com/Solizardking/Crust/blob/0e9222a42f26ae54500a3a73c8edc658a73d5bab/docs/raydium-same-vm-benchmark.md",
                }
            )
        ev_digest = (
            hashlib.sha256(json.dumps(evidence, sort_keys=True).encode("utf-8")).hexdigest()
            if evidence
            else "unknown"
        )
        prov = _provenance_card(
            source=PROVIDERS[provider]["docs"],
            provider=provider,
            cluster=cluster,
            captured_at_utc=PINNED_DOCS_CAPTURED_UTC if evidence else "unknown",
            as_of_utc=as_of_utc,
            max_age_seconds=DEFAULT_MAX_AGE_SECONDS,
            freshness=docs_freshness if evidence else "unknown",
            evidence_sha256=ev_digest,
            proof_status="not_established" if evidence else "unknown",
            scope_limitations="Curated research index only; evidence_sha256 hashes the local curated evidence index payload, not fetched upstream documentation bytes. Freshness is advisory in docs mode.",
        )
        return {
            "contract": CONTRACT_VERSION,
            "mode": "research_index",
            "provider": PROVIDERS[provider],
            "farm_proof": "not_established",
            "evidence": evidence,
            "provenance": prov,
            "note": "A benchmark or artifact digest is not a proof of farm safety.",
        }

    if name == "crust_farm_simulate":
        before, amount = _uint(args["position"]), _uint(args["amount"])
        op = args["operation"]
        if op not in ("deposit", "withdraw"):
            raise FarmPreviewError("FORBIDDEN_OPERATION", "Unsupported synthetic operation.")
        valid = amount > 0 and (before + amount <= MAX if op == "deposit" else amount <= before)
        after = (before + amount if op == "deposit" else before - amount) if valid else before
        ledger_digest = hashlib.sha256(f"{before}:{amount}:{op}:{after}".encode("utf-8")).hexdigest()
        prov = _provenance_card(
            source="local://fictional-integer-ledger",
            provider="unknown",
            cluster=cluster,
            captured_at_utc=as_of_utc,
            as_of_utc=as_of_utc,
            max_age_seconds=DEFAULT_MAX_AGE_SECONDS,
            freshness="fresh",
            evidence_sha256=ledger_digest,
            proof_status="not_established",
            scope_limitations="Fictional u64 integer arithmetic only; no VM execution, fees, slippage, or signing.",
        )
        return {
            "contract": CONTRACT_VERSION,
            "mode": "fictional_integer_ledger",
            "status": "accepted" if valid else "refused",
            "position_before": str(before),
            "position_after": str(after),
            "amount": str(amount),
            "operation": op,
            "fees_rewards_slippage": "not_modeled",
            "network": None,
            "signed": False,
            "broadcast": False,
            "provenance": prov,
            "note": "Educational arithmetic only, not a quote, VM result or authorization.",
        }

    raise FarmPreviewError("UNKNOWN_TOOL", "Unknown farming preview tool.")
