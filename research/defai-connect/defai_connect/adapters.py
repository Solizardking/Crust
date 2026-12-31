"""Adapters connecting crustDAS (#1370), native SOL/Stake reference (DEFAI-01/02),
Percolator M30 price evidence (#1351), and crust-privacy rings (#1371).

All adapters are strictly offline, deterministic, and fail-closed.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile
from typing import Any

# Wire existing repo packages cleanly without duplicating their logic.
_RESEARCH_ROOT = Path(__file__).resolve().parents[2]
_CRUST_DAS_ROOT = _RESEARCH_ROOT / "crust-das"
_CRUST_PRIVACY_ROOT = _RESEARCH_ROOT / "crust-privacy"
for _p in (str(_CRUST_DAS_ROOT), str(_CRUST_PRIVACY_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from crust_das.index_store import DasIndexStore
from crust_das.rpc_server import DasRpcHandler
from crust_das.schema import AccountChangeEvent
from crust_das.sdk_client import CrustDasClient
from crust_das.verifier import TrustedCheckpointPolicy, verify_receipt as verify_das_receipt
from crust_privacy.statements import TrustedPolicySpec
from crust_privacy.verifier import verify_privacy_receipt

from .schema import (
    DEFAULT_MAX_PRICE_AGE_SECS,
    DEFAULT_MAX_SLOT_DRIFT,
    MAX_PROOF_BYTES,
    RefusalCode,
    RefusalError,
    U64_MAX,
    VALID_ACTIONS,
    VALID_CLUSTERS,
    VALID_STAKE_STATES,
    assert_no_secret_fields,
    check_size_bounds,
    is_u64,
    sha256_json,
    validate_b58,
    validate_sha256,
)

# Pinned upstream reference commits (verified Dec 31, 2026; read-only references).
UPSTREAM_PINS: dict[str, dict[str, str]] = {
    "crust_main": {"ref": "main", "sha": "a29d065e5a0bc01d59aac9da5b3140abcb6e2c10"},
    "crust_das": {"pr": "#1370", "branch": "research/crust-das-m0", "sha": "b1cfba5b2a2977e31908e99c020035eca6b97666"},
    "crust_privacy": {"pr": "#1371", "branch": "research/crust-privacy-r0-r3", "sha": "5c551abc539297548418d2888c0538a62ef1b44c"},
    "percolator_m30": {"pr": "#1351", "branch": "research/m30-source-identity-freshness-policy", "sha": "17ee57231a455346efb5660eee365844c4a7b72d"},
    "defai_01": {"pr": "#817", "branch": "defai-01-native-stake-lifecycle", "sha": "5c317bd73a"},
    "defai_02": {"pr": "#865", "branch": "research/defai-02-stake-accounting", "sha": "a3f49902ec"},
    "defai_04": {"pr": "#971", "status": "merged", "merge_sha": "47bde00455"},
    "defai_05": {"pr": "#1000", "status": "merged", "merge_sha": "76ff76c2a2"},
    "defai_06": {"pr": "#925", "branch": "defai-06-readonly-mcp-conformance", "sha": "9ec8cfd1f3"},
    "defai_07": {"pr": "#990", "branch": "defai-07-rebase-evidence", "sha": "fbf8b1668c"},
}

NATIVE_STAKE_PROGRAM_ID = "Stake11111111111111111111111111111111111111"
SYSTEM_PROGRAM_ID = "11111111111111111111111111111111"


@dataclass(frozen=True)
class TrustedConnectManifest:
    """Independently supplied trust manifest consumed by pipeline and verifier."""

    manifest_id: str
    expected_cluster: str
    genesis_hash: str
    checkpoint_slot: int
    das_index_root: str
    das_min_trust_level: str
    policy_id: str
    policy_version: str
    policy_digest: str
    allowed_programs: frozenset[str]
    allowed_mints: frozenset[str]
    allowed_owners: frozenset[str]
    trusted_artifact_sha256: dict[str, str]
    allowed_oracle_sources: frozenset[str]
    runtime_slot: int
    runtime_ts: int
    max_slot_drift: int = DEFAULT_MAX_SLOT_DRIFT
    max_price_age_secs: int = DEFAULT_MAX_PRICE_AGE_SECS
    max_price_confidence_bps: int = 100
    max_price_spread_bps: int = 150
    max_proof_bytes: int = MAX_PROOF_BYTES
    require_complete_coverage: bool = True

    def to_das_policy(self) -> TrustedCheckpointPolicy:
        """Whoever issues the manifest answers for `das_index_root`: that it is of the trust level named here
        and, if complete coverage is required, that it is complete. The root itself commits to neither."""
        return TrustedCheckpointPolicy(
            genesis_hash=self.genesis_hash,
            expected_cluster=self.expected_cluster,
            checkpoint_slot=self.checkpoint_slot,
            index_root=self.das_index_root,
            min_trust_level=self.das_min_trust_level,
            max_slot_lag=self.max_slot_drift,
            current_reference_slot=self.runtime_slot,
            require_complete_coverage=self.require_complete_coverage,
            checkpoint_trust_level=self.das_min_trust_level,
            checkpoint_complete=self.require_complete_coverage,
        )


def replay_and_query_das_fixture(
    das_fixture: dict[str, Any],
    asset_id: str,
    manifest: TrustedConnectManifest,
) -> dict[str, Any]:
    """Replay a crustDAS fixture into DasIndexStore and fetch + verify getCrustAssetEvidence."""
    assert_no_secret_fields(das_fixture)
    if not isinstance(das_fixture, dict) or "events" not in das_fixture or "source" not in das_fixture:
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "malformed crustDAS fixture")

    src = das_fixture["source"]
    fx_genesis = src.get("genesis_hash")
    fx_cluster = src.get("cluster", "localnet")
    if fx_genesis != manifest.genesis_hash or fx_cluster != manifest.expected_cluster:
        raise RefusalError(
            RefusalCode.MIXED_GENESIS_OR_CLUSTER,
            f"crustDAS fixture ({fx_cluster}, {fx_genesis}) != manifest ({manifest.expected_cluster}, {manifest.genesis_hash})",
        )

    # Check event stream for fork / slot-gap anomalies before trusting index.
    events = das_fixture["events"]
    if not isinstance(events, list) or not events:
        raise RefusalError(RefusalCode.INCOMPLETE_COVERAGE, "crustDAS fixture contains no events")
    prev_slot = -1
    for ev in events:
        slot = ev.get("slot")
        if not is_u64(slot):
            raise RefusalError(RefusalCode.SCHEMA_MISMATCH, f"invalid event slot: {slot!r}")
        if slot < prev_slot:
            raise RefusalError(
                RefusalCode.FORK_OR_SLOT_GAP,
                f"non-monotonic slot order (fork/reorder): {slot} < {prev_slot}",
            )
        if ev.get("fork_detected") is True or ev.get("slot_gap", 0) > 0:
            raise RefusalError(
                RefusalCode.FORK_OR_SLOT_GAP,
                f"fork or slot gap flagged at slot {slot}",
            )
        prev_slot = slot

    complete_domain = bool(src.get("complete_domain", True))
    gap_count = int(src.get("gap_count", 0))
    if manifest.require_complete_coverage and (not complete_domain or gap_count > 0):
        raise RefusalError(
            RefusalCode.INCOMPLETE_COVERAGE,
            f"crustDAS domain coverage incomplete: complete_domain={complete_domain}, gap_count={gap_count}",
        )

    trust = das_fixture.get("trust_level", "fixture_replay")
    with tempfile.TemporaryDirectory(prefix="defai-connect-das-") as tmp:
        store = DasIndexStore(
            Path(tmp) / "index.sqlite",
            Path(tmp) / "events.jsonl",
            genesis_hash=fx_genesis,
            cluster=fx_cluster,
            trust_level=trust,
            complete_domain=complete_domain,
        )
        try:
            for ev_dict in events:
                store.ingest_event(AccountChangeEvent.from_dict(ev_dict))
            cp = store.seal_checkpoint()
            handler = DasRpcHandler(store)
            client = CrustDasClient(handler=handler)
            das_policy = manifest.to_das_policy()
            resp = client.query_verified("getAsset", {"id": asset_id}, das_policy)
            if not resp.verified:
                raise RefusalError(
                    RefusalCode.PROOF_OR_HASH_MISMATCH,
                    f"crustDAS receipt verification failed: {resp.verification_reason}",
                )
            asset_obj = resp.data
            receipt_obj = resp.receipt
        finally:
            store.close()

    # Reject unsupported Token-2022 confidential balances explicitly.
    if isinstance(asset_obj, dict):
        token_info = asset_obj.get("token_info") or {}
        if token_info.get("confidential_transfer_mint") or token_info.get("confidential_balance_unsupported"):
            raise RefusalError(
                RefusalCode.UNSUPPORTED_INPUT,
                "Token-2022 confidential balance is unsupported for C1 accounting",
            )

    check_size_bounds(receipt_obj, manifest.max_proof_bytes, "crustDAS receipt")

    return {
        "adapter": "crust-das/getCrustAssetEvidence",
        "pinned_pr": UPSTREAM_PINS["crust_das"]["pr"],
        "pinned_sha": UPSTREAM_PINS["crust_das"]["sha"],
        "asset_id": asset_id,
        "checkpoint_slot": cp.slot,
        "index_root": cp.index_root,
        "index_root_is_consensus_root": False,
        "complete_domain": complete_domain,
        "gap_count": gap_count,
        "asset": asset_obj,
        "receipt": receipt_obj,
        "receipt_digest": sha256_json(receipt_obj),
    }


def verify_native_stake_snapshot(
    native_fixture: dict[str, Any],
    manifest: TrustedConnectManifest,
) -> dict[str, Any]:
    """Verify native SOL and Stake account snapshot via explicit native account reference adapter.

    Explicitly does NOT claim crustDAS native SOL support.
    Implements DEFAI-01 lifecycle classification and authority/lockup checks.
    """
    assert_no_secret_fields(native_fixture)
    if not isinstance(native_fixture, dict):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "native stake fixture must be an object")
    if native_fixture.get("schema_version") != "crust/native-stake-snapshot/v1":
        raise RefusalError(
            RefusalCode.SCHEMA_MISMATCH,
            f"unexpected native stake schema_version: {native_fixture.get('schema_version')!r}",
        )
    if native_fixture.get("genesis_hash") != manifest.genesis_hash or native_fixture.get("cluster") != manifest.expected_cluster:
        raise RefusalError(
            RefusalCode.MIXED_GENESIS_OR_CLUSTER,
            "native stake snapshot genesis/cluster does not match trusted manifest",
        )
    slot = native_fixture.get("slot")
    if not is_u64(slot):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "invalid native snapshot slot")
    if manifest.runtime_slot < slot:
        raise RefusalError(
            RefusalCode.CLOCK_OR_IDENTITY_SPOOF,
            f"native snapshot slot {slot} is ahead of runtime slot {manifest.runtime_slot}",
        )
    if manifest.runtime_slot - slot > manifest.max_slot_drift:
        raise RefusalError(
            RefusalCode.STALE_CHECKPOINT,
            f"native snapshot slot lag {manifest.runtime_slot - slot} exceeds max_slot_drift {manifest.max_slot_drift}",
        )
    if native_fixture.get("complete_holdings") is not True:
        raise RefusalError(
            RefusalCode.INCOMPLETE_COVERAGE,
            "native holdings snapshot marked incomplete",
        )

    owner_wallet = validate_b58(native_fixture.get("owner_wallet"), "owner_wallet")
    if owner_wallet not in manifest.allowed_owners:
        raise RefusalError(
            RefusalCode.WRONG_AUTHORITY,
            f"owner_wallet {owner_wallet} not in trusted allowed_owners",
        )
    sol_lamports = native_fixture.get("native_sol_lamports")
    if not is_u64(sol_lamports):
        raise RefusalError(RefusalCode.INVALID_AMOUNT, "invalid native_sol_lamports")

    stake_acct = native_fixture.get("stake_account")
    if not isinstance(stake_acct, dict):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "missing stake_account object")
    program_id = validate_b58(stake_acct.get("program_id"), "stake_account.program_id")
    if program_id != NATIVE_STAKE_PROGRAM_ID or program_id not in manifest.allowed_programs:
        raise RefusalError(
            RefusalCode.WRONG_ASSET_OR_PROGRAM,
            f"untrusted stake program_id: {program_id}",
        )
    stake_pubkey = validate_b58(stake_acct.get("pubkey"), "stake_account.pubkey")
    staker = validate_b58(stake_acct.get("staker_authority"), "staker_authority")
    withdrawer = validate_b58(stake_acct.get("withdrawer_authority"), "withdrawer_authority")

    state_tag = stake_acct.get("state_tag")
    current_epoch = native_fixture.get("current_epoch")
    if not is_u64(current_epoch):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "invalid current_epoch")

    if state_tag == "rewards_pool":
        raise RefusalError(
            RefusalCode.UNSUPPORTED_STAKE_STATE,
            "StakeStateV2::RewardsPool is unsupported in DEFAI-01/C1",
        )
    if state_tag == "uninitialized":
        lifecycle = "uninitialized"
    elif state_tag == "initialized":
        lifecycle = "initialized"
    elif state_tag == "stake":
        act_ep = stake_acct.get("activation_epoch")
        deact_ep = stake_acct.get("deactivation_epoch")
        if not is_u64(act_ep) or not is_u64(deact_ep):
            raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "missing activation/deactivation epoch")
        if deact_ep == U64_MAX:
            lifecycle = "activating" if current_epoch <= act_ep else "active"
        else:
            lifecycle = "deactivating" if current_epoch <= deact_ep else "deactivated"
    else:
        raise RefusalError(
            RefusalCode.UNSUPPORTED_STAKE_STATE,
            f"unsupported stake state_tag: {state_tag!r}",
        )
    if lifecycle not in VALID_STAKE_STATES:
        raise RefusalError(RefusalCode.UNSUPPORTED_STAKE_STATE, f"invalid lifecycle: {lifecycle}")

    # Verify position-sum conservation across all listed positions.
    positions = native_fixture.get("positions")
    ledger = native_fixture.get("accounting_ledger")
    if not isinstance(positions, list) or not isinstance(ledger, dict):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "missing positions list or accounting_ledger")

    req_fields = (
        "principal_deposited",
        "total_rewards_credited",
        "inactive_units",
        "warmup_units",
        "active_units",
        "cooling_units",
        "withdrawn_units",
        "slashed_units",
        "next_epoch",
    )
    for rf in req_fields:
        if not is_u64(ledger.get(rf)):
            raise RefusalError(RefusalCode.SCHEMA_MISMATCH, f"invalid ledger field {rf}")

    total_buckets = (
        ledger["inactive_units"]
        + ledger["warmup_units"]
        + ledger["active_units"]
        + ledger["cooling_units"]
        + ledger["withdrawn_units"]
        + ledger["slashed_units"]
    )
    expected_total = ledger["principal_deposited"] + ledger["total_rewards_credited"]
    if total_buckets != expected_total:
        raise RefusalError(
            RefusalCode.POSITION_SUM_MISMATCH,
            f"ledger conservation violated: buckets={total_buckets} != principal+rewards={expected_total}",
        )

    pos_sum = 0
    for pos in positions:
        if not isinstance(pos, dict) or not is_u64(pos.get("amount")):
            raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "invalid position entry")
        pos_sum += pos["amount"]
    active_and_held = ledger["inactive_units"] + ledger["warmup_units"] + ledger["active_units"] + ledger["cooling_units"]
    if pos_sum != active_and_held:
        raise RefusalError(
            RefusalCode.POSITION_SUM_MISMATCH,
            f"position sum {pos_sum} != ledger held balance {active_and_held}",
        )

    lockup = stake_acct.get("lockup") or {"unix_timestamp": 0, "epoch": 0, "custodian": SYSTEM_PROGRAM_ID}
    if not is_u64(lockup.get("unix_timestamp", 0)) or not is_u64(lockup.get("epoch", 0)):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "invalid lockup fields")

    return {
        "adapter": "native-account-reference/v1 (explicitly NOT crustDAS)",
        "pinned_defai01_sha": UPSTREAM_PINS["defai_01"]["sha"],
        "pinned_defai02_sha": UPSTREAM_PINS["defai_02"]["sha"],
        "owner_wallet": owner_wallet,
        "native_sol_lamports": sol_lamports,
        "slot": slot,
        "current_epoch": current_epoch,
        "stake_pubkey": stake_pubkey,
        "program_id": program_id,
        "staker_authority": staker,
        "withdrawer_authority": withdrawer,
        "lockup": lockup,
        "lifecycle_state": lifecycle,
        "ledger": dict(ledger),
        "positions": list(positions),
        "snapshot_digest": sha256_json(native_fixture),
    }


def evaluate_stake_action_accounting(
    native_state: dict[str, Any],
    action: str,
    amount_lamports: int,
    actor_authority: str,
    runtime_ts: int,
    fee_lamports: int = 5_000,
    reward_pool: int = 0,
    total_pool_weight: int = 1,
) -> dict[str, Any]:
    """Checked integer DEFAI-01/DEFAI-02 action eligibility and post-state accounting."""
    if action not in VALID_ACTIONS:
        raise RefusalError(RefusalCode.UNSUPPORTED_INPUT, f"unsupported action: {action!r}")
    if not is_u64(amount_lamports) or amount_lamports == 0:
        raise RefusalError(RefusalCode.INVALID_AMOUNT, f"amount must be positive u64: {amount_lamports!r}")
    if not is_u64(fee_lamports):
        raise RefusalError(RefusalCode.INVALID_AMOUNT, f"invalid fee_lamports: {fee_lamports!r}")

    lifecycle = native_state["lifecycle_state"]
    epoch = native_state["current_epoch"]
    ledger = dict(native_state["ledger"])
    if epoch < ledger["next_epoch"]:
        raise RefusalError(
            RefusalCode.REPLAYED_INVOCATION,
            f"epoch {epoch} < ledger.next_epoch {ledger['next_epoch']} (monotonic epoch replay rejected)",
        )

    # Authority and lifecycle checks (DEFAI-01 rules)
    if action in ("stake", "delegate", "deactivate"):
        if actor_authority != native_state["staker_authority"]:
            raise RefusalError(
                RefusalCode.WRONG_AUTHORITY,
                f"action {action} requires staker_authority {native_state['staker_authority']}, got {actor_authority}",
            )
    elif action == "withdraw":
        if actor_authority != native_state["withdrawer_authority"]:
            raise RefusalError(
                RefusalCode.WRONG_AUTHORITY,
                f"withdraw requires withdrawer_authority {native_state['withdrawer_authority']}, got {actor_authority}",
            )
        lockup = native_state["lockup"]
        if (lockup["unix_timestamp"] > 0 and runtime_ts < lockup["unix_timestamp"]) or (
            lockup["epoch"] > 0 and epoch < lockup["epoch"]
        ):
            raise RefusalError(
                RefusalCode.LOCKUP_ACTIVE,
                f"stake lockup active until ts={lockup['unix_timestamp']}, epoch={lockup['epoch']}",
            )

    if lifecycle == "uninitialized" and action != "stake":
        raise RefusalError(
            RefusalCode.UNSUPPORTED_STAKE_STATE,
            f"cannot {action} an uninitialized stake account",
        )
    if action == "delegate" and lifecycle not in ("initialized", "deactivated"):
        raise RefusalError(
            RefusalCode.UNSUPPORTED_STAKE_STATE,
            f"cannot delegate stake in lifecycle state {lifecycle!r}",
        )
    if action == "deactivate" and lifecycle not in ("activating", "active"):
        raise RefusalError(
            RefusalCode.UNSUPPORTED_STAKE_STATE,
            f"cannot deactivate stake in lifecycle state {lifecycle!r}",
        )
    if action == "withdraw" and lifecycle not in ("initialized", "deactivated"):
        raise RefusalError(
            RefusalCode.UNSUPPORTED_STAKE_STATE,
            f"cannot withdraw stake in lifecycle state {lifecycle!r}",
        )

    # Fee source check: owner native SOL balance must cover fee (and principal for stake).
    needed_sol = fee_lamports + (amount_lamports if action == "stake" else 0)
    if native_state["native_sol_lamports"] < needed_sol:
        raise RefusalError(
            RefusalCode.INSUFFICIENT_BALANCE,
            f"native SOL {native_state['native_sol_lamports']} < required {needed_sol} (amount + fee)",
        )

    # Checked integer bucket transitions (DEFAI-02 conservation)
    post = dict(ledger)
    if action == "stake":
        if post["principal_deposited"] + amount_lamports > U64_MAX:
            raise RefusalError(RefusalCode.INVALID_AMOUNT, "u64 overflow on principal_deposited")
        post["principal_deposited"] += amount_lamports
        post["inactive_units"] += amount_lamports
    elif action == "delegate":
        if amount_lamports > post["inactive_units"]:
            raise RefusalError(RefusalCode.INSUFFICIENT_BALANCE, "amount exceeds inactive_units")
        post["inactive_units"] -= amount_lamports
        post["warmup_units"] += amount_lamports
    elif action == "deactivate":
        if amount_lamports > post["active_units"]:
            raise RefusalError(RefusalCode.INSUFFICIENT_BALANCE, "amount exceeds active_units")
        post["active_units"] -= amount_lamports
        post["cooling_units"] += amount_lamports
    elif action == "withdraw":
        if amount_lamports > post["inactive_units"]:
            raise RefusalError(RefusalCode.INSUFFICIENT_BALANCE, "amount exceeds withdrawable inactive_units")
        post["inactive_units"] -= amount_lamports
        post["withdrawn_units"] += amount_lamports

    post["next_epoch"] = epoch + 1

    # Optional fictional reward share preview (floor rounding + exact dust)
    if total_pool_weight <= 0 or not is_u64(reward_pool) or post["active_units"] > total_pool_weight:
        reward_share = 0
        reward_dust = 0
    else:
        num = reward_pool * post["active_units"]
        reward_share = num // total_pool_weight
        reward_dust = num % total_pool_weight

    post_total = (
        post["inactive_units"]
        + post["warmup_units"]
        + post["active_units"]
        + post["cooling_units"]
        + post["withdrawn_units"]
        + post["slashed_units"]
    )
    if post_total != post["principal_deposited"] + post["total_rewards_credited"]:
        raise RefusalError(RefusalCode.POSITION_SUM_MISMATCH, "post-action conservation check failed")

    return {
        "action": action,
        "amount_base_units": amount_lamports,
        "fee_base_units": fee_lamports,
        "fee_source": native_state["owner_wallet"],
        "pre_ledger": ledger,
        "post_ledger": post,
        "conservation_verified": True,
        "fictional_reward_preview": {
            "reward_share_base_units": reward_share,
            "dust_remainder_num": reward_dust,
            "denominator_total_weight": total_pool_weight,
            "fictional_model_only": True,
        },
    }


def evaluate_percolator_price_evidence(
    price_fixture: dict[str, Any] | None,
    manifest: TrustedConnectManifest,
    *,
    require_price: bool = False,
) -> dict[str, Any]:
    """Evaluate optional Percolator M30 two-source price evidence (REFERENCE_ONLY).

    Uses manifest.runtime_ts (runtime-derived clock), NEVER caller-supplied timestamps.
    Fails closed on stale, spoofed, single-source, or wide-spread inputs.
    """
    if price_fixture is None:
        if require_price:
            raise RefusalError(
                RefusalCode.BACKEND_UNAVAILABLE,
                "Percolator price evidence required but unavailable",
            )
        return {
            "available": False,
            "status": "UNAVAILABLE",
            "quality_label": "REFERENCE_ONLY",
            "reason": "no price fixture supplied; proceeding with integer base-unit amounts only",
        }

    assert_no_secret_fields(price_fixture)
    if price_fixture.get("caller_clock_ts") is not None:
        raise RefusalError(
            RefusalCode.CLOCK_OR_IDENTITY_SPOOF,
            "caller-supplied clock timestamp is forbidden as security input",
        )
    if price_fixture.get("schema_version") != "crust/percolator-m30-price/v1":
        raise RefusalError(
            RefusalCode.SCHEMA_MISMATCH,
            f"unexpected price schema_version: {price_fixture.get('schema_version')!r}",
        )
    if price_fixture.get("genesis_hash") != manifest.genesis_hash or price_fixture.get("cluster") != manifest.expected_cluster:
        raise RefusalError(
            RefusalCode.MIXED_GENESIS_OR_CLUSTER,
            "price evidence cluster/genesis mismatch",
        )

    sources = price_fixture.get("sources")
    if not isinstance(sources, list) or len(sources) < 2:
        raise RefusalError(
            RefusalCode.STALE_OR_UNAVAILABLE_PRICE,
            "Percolator M30 quorum requires at least 2 distinct price sources",
        )

    seen_ids: set[str] = set()
    prices: list[int] = []
    max_age_seen = 0
    for src in sources:
        sid = src.get("source_id")
        if not isinstance(sid, str) or sid not in manifest.allowed_oracle_sources:
            raise RefusalError(
                RefusalCode.CLOCK_OR_IDENTITY_SPOOF,
                f"untrusted oracle source_id: {sid!r}",
            )
        if sid in seen_ids:
            raise RefusalError(
                RefusalCode.CLOCK_OR_IDENTITY_SPOOF,
                f"duplicate oracle source_id in quorum: {sid!r}",
            )
        seen_ids.add(sid)

        pub_ts = src.get("published_ts")
        price_micro_usd = src.get("price_micro_usd")
        conf_bps = src.get("confidence_bps")
        if not is_u64(pub_ts) or not is_u64(price_micro_usd) or price_micro_usd == 0 or not is_u64(conf_bps):
            raise RefusalError(RefusalCode.SCHEMA_MISMATCH, f"malformed oracle source record: {sid}")
        if pub_ts > manifest.runtime_ts:
            raise RefusalError(
                RefusalCode.CLOCK_OR_IDENTITY_SPOOF,
                f"oracle source {sid} published_ts {pub_ts} > runtime_ts {manifest.runtime_ts}",
            )
        age = manifest.runtime_ts - pub_ts
        if age > manifest.max_price_age_secs:
            raise RefusalError(
                RefusalCode.STALE_OR_UNAVAILABLE_PRICE,
                f"oracle source {sid} stale: age {age}s > max {manifest.max_price_age_secs}s",
            )
        if conf_bps > manifest.max_price_confidence_bps:
            raise RefusalError(
                RefusalCode.STALE_OR_UNAVAILABLE_PRICE,
                f"oracle source {sid} confidence {conf_bps}bps > max {manifest.max_price_confidence_bps}bps",
            )
        max_age_seen = max(max_age_seen, age)
        prices.append(price_micro_usd)

    p_min, p_max = min(prices), max(prices)
    spread_bps = ((p_max - p_min) * 10_000) // p_min
    if spread_bps > manifest.max_price_spread_bps:
        raise RefusalError(
            RefusalCode.STALE_OR_UNAVAILABLE_PRICE,
            f"oracle quorum spread {spread_bps}bps > max {manifest.max_price_spread_bps}bps",
        )

    median_price = sorted(prices)[len(prices) // 2]
    return {
        "available": True,
        "status": "QUALIFIED_REFERENCE_ONLY",
        "quality_label": "REFERENCE_ONLY",
        "pinned_pr": UPSTREAM_PINS["percolator_m30"]["pr"],
        "pinned_sha": UPSTREAM_PINS["percolator_m30"]["sha"],
        "source_ids": sorted(seen_ids),
        "quorum_count": len(seen_ids),
        "max_age_secs": max_age_seen,
        "spread_bps": spread_bps,
        "reference_price_micro_usd": median_price,
        "runtime_ts_used": manifest.runtime_ts,
        "disclaimer": "Qualified reference price only; kept strictly separate from integer base-unit amounts; not a production price or yield recommendation.",
    }


def evaluate_privacy_disclosure(
    privacy_bundle: dict[str, Any] | None,
    manifest: TrustedConnectManifest,
    das_evidence: dict[str, Any],
) -> dict[str, Any] | None:
    """Optionally verify a selective-disclosure receipt from PR #1371 (crust-privacy)."""
    if privacy_bundle is None:
        return None
    assert_no_secret_fields(privacy_bundle)
    receipt = privacy_bundle.get("receipt")
    pol_d = privacy_bundle.get("trusted_policy")
    if not isinstance(receipt, dict) or not isinstance(pol_d, dict):
        raise RefusalError(RefusalCode.SCHEMA_MISMATCH, "malformed privacy disclosure bundle")

    # Enforce proof-scope honesty: non-ZK reference model cannot claim ZK soundness.
    if receipt.get("claims_zero_knowledge") is True or receipt.get("zk_soundness") is True:
        raise RefusalError(
            RefusalCode.SCOPE_OR_RUNTIME_MISMATCH,
            "PR #1371 reference model receipt cannot claim zero-knowledge soundness",
        )

    pol = TrustedPolicySpec(
        policy_id=pol_d["policy_id"],
        policy_version=pol_d["policy_version"],
        allowed_subjects=frozenset(pol_d["allowed_subjects"]),
        allowed_actions=frozenset(pol_d["allowed_actions"]),
        allowed_assets=frozenset(pol_d["allowed_assets"]),
        budget_limit=pol_d["budget_limit"],
        max_ttl_seconds=pol_d.get("max_ttl_seconds", 3600),
        require_owner_approval=pol_d.get("require_owner_approval", True),
    )
    vr = verify_privacy_receipt(
        receipt,
        trusted_checkpoint=manifest.to_das_policy(),
        trusted_policy=pol,
        now_ts=manifest.runtime_ts,
        das_evidence_bundle=(das_evidence["receipt"], das_evidence["asset"])
        if receipt.get("statement_type") == "scoped_asset_membership"
        else None,
    )
    if not vr.ok:
        raise RefusalError(
            RefusalCode.PROOF_OR_HASH_MISMATCH,
            f"crust-privacy receipt verification failed: {vr.code} {vr.reason}",
        )
    return {
        "adapter": "crust-privacy/verify_privacy_receipt",
        "pinned_pr": UPSTREAM_PINS["crust_privacy"]["pr"],
        "pinned_sha": UPSTREAM_PINS["crust_privacy"]["sha"],
        "proof_system": receipt.get("proof_system"),
        "is_zero_knowledge": False,
        "statement_type": receipt.get("statement_type"),
        "proof_id": receipt.get("proof_id"),
        "receipt_digest": receipt.get("receipt_digest"),
        "verified": True,
        "admitted": vr.admitted,
        "private_witness_retained_locally": True,
    }
