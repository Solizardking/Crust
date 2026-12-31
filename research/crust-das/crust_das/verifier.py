"""Standalone offline verifier for crust/das-query/v2 receipts.

CRITICAL TRUST RULE:
The verifier MUST receive its trusted checkpoint (genesis_hash, slot, index_root), and what is known
about it (trust level, complete or not), from an INDEPENDENTLY SUPPLIED source, NEVER from the receipt.

It believes no field of the answer. It proves the committed rows, decodes the accounts' bytes, computes
the whole answer again, and compares.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
import json
from typing import Any

from .decoders import classify_account
from .merkle import (
    compute_checkpoint_root,
    verify_membership,
    verify_nonmembership,
    verify_prefix_range,
)
from .projection import PRIMARY_FIELDS, asset_status, das_asset, index_entry, is_token_account, token_account_view
from .query import Query, RpcError, page_result, parse_query, query_of_receipt
from .schema import (
    RECEIPT_SCHEMA_VERSION,
    SCHEMA_VERSION,
    TRUST_RANK,
    VALID_TRUST_LEVELS,
    Checkpoint,
    canonical_json_bytes,
    commitment_label,
    receipt_claims,
    sha256_hex,
    validate_hash_b58,
    validate_sha256_hex,
)


@dataclass(frozen=True)
class TrustedCheckpointPolicy:
    """Independently supplied checkpoint and trust policy for offline receipt verification.

    `checkpoint_trust_level` and `checkpoint_complete` say what the supplier of the checkpoint knows about
    it. The index root does not commit to them, so a receipt cannot be asked: without them a receipt that
    needs them is refused.

    `checkpoint_indexes_checked` says that somebody made the owner and mint index again from all the accounts
    of the checkpoint (`audit.audit_checkpoint`). A receipt cannot show that an account is missing from an
    index, so a list is only called complete, and with `require_complete_coverage` only accepted, if this is True.
    """

    genesis_hash: str
    expected_cluster: str
    checkpoint_slot: int
    index_root: str
    min_trust_level: str = "fixture_replay"
    max_slot_lag: int = 1000
    current_reference_slot: int | None = None
    require_complete_coverage: bool = True
    checkpoint_trust_level: str | None = None
    checkpoint_complete: bool | None = None
    checkpoint_indexes_checked: bool | None = None

    def __post_init__(self) -> None:
        validate_hash_b58(self.genesis_hash, "genesis_hash")
        validate_sha256_hex(self.index_root, "index_root")
        if self.min_trust_level not in VALID_TRUST_LEVELS:
            raise ValueError(f"invalid min_trust_level: {self.min_trust_level!r}")
        if self.checkpoint_trust_level is not None and self.checkpoint_trust_level not in VALID_TRUST_LEVELS:
            raise ValueError(f"invalid checkpoint_trust_level: {self.checkpoint_trust_level!r}")
        for name in ("checkpoint_slot", "max_slot_lag"):
            if type(getattr(self, name)) is not int or getattr(self, name) < 0:
                raise ValueError(f"{name} must be a non-negative integer")

    @classmethod
    def for_checkpoint(cls, checkpoint: Checkpoint, cluster: str, **options: Any) -> "TrustedCheckpointPolicy":
        """A policy from a checkpoint that the caller sealed or got from somebody they trust."""
        return cls(
            genesis_hash=checkpoint.genesis_hash,
            expected_cluster=cluster,
            checkpoint_slot=checkpoint.slot,
            index_root=checkpoint.index_root,
            checkpoint_trust_level=checkpoint.trust_level,
            checkpoint_complete=checkpoint.complete_domain and checkpoint.gap_count == 0,
            **{"checkpoint_indexes_checked": True, **options},      # `seal_checkpoint` compares them each time
        )


@dataclass(frozen=True)
class VerificationResult:
    ok: bool
    reason: str
    verified_claims: dict[str, bool]
    asset_status: dict[str, str] = field(default_factory=dict)  # for getAsset(s): why each one is there or null


class _Refused(Exception):
    """A receipt does not hold."""


class _Rows:
    """The committed rows that a receipt proves. Each one must be used by the answer."""

    def __init__(self, evidence: Any, primary_root: str) -> None:
        if not isinstance(evidence, dict):
            raise _Refused("missing rows object")
        self.evidence, self.root, self.proved = evidence, primary_root, {}

    def get(self, pubkey: str) -> dict[str, Any] | None:
        if pubkey not in self.proved:
            self.proved[pubkey] = self._prove(pubkey)
        return self.proved[pubkey]

    def _prove(self, pubkey: str) -> dict[str, Any] | None:
        given = self.evidence.get(pubkey)
        if not isinstance(given, dict) or set(given) != {"proof", "data_b64"} or not isinstance(given["proof"], dict):
            raise _Refused(f"no evidence for the row of {pubkey}")
        proof, data_b64, key = given["proof"], given["data_b64"], pubkey.encode("utf-8")
        if proof.get("kind") == "nonmembership":
            ok, msg = verify_nonmembership(proof, self.root, key)
            if not ok:
                raise _Refused(f"nonmembership proof of {pubkey} failed: {msg}")
            if data_b64 is not None:
                raise _Refused(f"{pubkey} is absent but has bytes")
            return None
        ok, msg = verify_membership(proof, self.root, key)
        if not ok:
            raise _Refused(f"membership proof of {pubkey} failed: {msg}")
        leaf = bytes.fromhex(proof["inclusion"]["value_hex"])
        row = json.loads(leaf)
        if not isinstance(row, dict) or set(row) != set(PRIMARY_FIELDS) or canonical_json_bytes(row) != leaf:
            raise _Refused(f"the row of {pubkey} is not a canonical primary record")
        if row["pubkey"] != pubkey or not isinstance(data_b64, str):
            raise _Refused(f"the row or the bytes of {pubkey} are not its own")
        data = base64.b64decode(data_b64.encode("ascii"), validate=True)
        if sha256_hex(data) != row["data_sha256"]:
            raise _Refused(f"the bytes of {pubkey} do not have the committed hash")
        kind, decoded, _ = classify_account(pubkey, row["owner"], data, row["is_tombstone"])
        if row["is_tombstone"] is not (row["lamports"] == 0 and not data):
            raise _Refused(f"{pubkey} is wrongly marked as closed or open")
        if kind != row["asset_kind"] or canonical_json_bytes(decoded) != canonical_json_bytes(row["decoded"]):
            raise _Refused(f"the committed fields of {pubkey} are not what its bytes say")
        return row


def _answer(query: Query, receipt: dict[str, Any], policy: TrustedCheckpointPolicy) -> tuple[Any, dict[str, str]]:
    """Compute the answer from what the receipt proves. Raises _Refused."""
    rows = _Rows(receipt.get("rows"), receipt["primary_root"])
    proof, proof_type = receipt.get("proof"), receipt.get("proof_type")
    if not isinstance(proof, dict):
        raise _Refused("missing proof object")

    def asset(pubkey: str) -> dict[str, Any] | None:
        row = rows.get(pubkey)
        return das_asset(row, rows.get(row["decoded"]["mint"]) if is_token_account(row) else None)

    statuses: dict[str, str] = {}
    if query.index is None:
        ids = query.params.get("ids") or [query.params["id"]]
        assets = [asset(one) for one in ids]
        statuses = {one: asset_status(rows.get(one)) for one in ids}
        if query.method == "getAsset":
            expected = "primary_nonmembership" if rows.get(ids[0]) is None else "primary_membership"
            answer: Any = assets[0]
        else:
            expected, answer = "primary_batch", assets
        if proof != {"kind": "rows"}:
            raise _Refused("unexpected proof object")
    else:
        expected = f"{query.index}_prefix_range"
        root = receipt["owner_index_root" if query.index == "owner" else "mint_index_root"]
        ok, msg = verify_prefix_range(proof, root, query.prefix, query.params["offset"], query.params["limit"])
        if not ok:
            raise _Refused(f"{expected} proof failed: {msg}")
        items = []
        for one in proof["inclusions"]:
            leaf = bytes.fromhex(one["value_hex"])
            address = json.loads(leaf)["address"]
            row = rows.get(address)
            if not is_token_account(row) or canonical_json_bytes(index_entry(row)) != leaf:
                raise _Refused(f"the index entry of {address} is not what its committed row says")
            if bytes.fromhex(one["key_hex"]) != query.prefix + address.encode("utf-8") or row["decoded"][query.index] != query.key:
                raise _Refused(f"{address} is indexed under a key that is not its {query.index}")
            items.append(asset(address) if query.method == "getAssetsByOwner" else token_account_view(row))
        answer = page_result(query, proof["total_matching"], items, slot=policy.checkpoint_slot, index_root=policy.index_root)
    if proof_type != expected:
        raise _Refused(f"unexpected proof_type for {query.method}: {proof_type!r}")
    unused = sorted(set(rows.evidence) - set(rows.proved))
    if unused:
        raise _Refused(f"evidence for rows that the answer does not use: {unused[:3]}")
    return answer, statuses


def verify_receipt(
    receipt: dict[str, Any],
    result_payload: Any,
    policy: TrustedCheckpointPolicy,
    *,
    request: tuple[str, dict[str, Any]] | None = None,
) -> VerificationResult:
    """Verify a crust/das-query/v2 receipt offline against an independently supplied policy.

    `request` is the (method, params) that the caller asked. Without it nobody checks that the receipt
    answers that question, and `request_match_verified` is false.
    """
    def fail(msg: str) -> VerificationResult:
        return VerificationResult(ok=False, reason=msg, verified_claims={"verified": False})

    if not isinstance(receipt, dict):
        return fail("receipt must be a JSON object")
    if receipt.get("schema_version") != RECEIPT_SCHEMA_VERSION:
        return fail(f"unsupported receipt schema_version: {receipt.get('schema_version')!r}")

    # 1. Cluster and genesis check
    if receipt.get("genesis_hash") != policy.genesis_hash:
        return fail(
            f"cross-cluster genesis_hash mismatch: receipt {receipt.get('genesis_hash')} != policy {policy.genesis_hash}"
        )
    if receipt.get("cluster") != policy.expected_cluster:
        return fail(f"cluster mismatch: receipt {receipt.get('cluster')} != policy {policy.expected_cluster}")

    # 2. Trust level policy check
    src_trust = receipt.get("source_trust_level")
    if not isinstance(src_trust, str) or src_trust not in TRUST_RANK:
        return fail(f"unknown source_trust_level: {src_trust!r}")
    if policy.checkpoint_trust_level is None:
        return fail("the policy does not say what the checkpoint's trust level is")
    if src_trust != policy.checkpoint_trust_level:
        return fail(f"receipt claims source_trust_level {src_trust}, the checkpoint has {policy.checkpoint_trust_level}")
    if receipt.get("commitment") != commitment_label(src_trust):
        return fail("receipt claims another commitment than its trust level allows")
    if TRUST_RANK[src_trust] < TRUST_RANK[policy.min_trust_level]:
        return fail(f"source_trust_level {src_trust} below required {policy.min_trust_level}")

    # 3. Checkpoint slot & freshness check
    cp_slot = receipt.get("checkpoint_slot")
    if type(cp_slot) is not int or cp_slot != policy.checkpoint_slot:
        return fail(f"checkpoint_slot mismatch: receipt {cp_slot} != policy {policy.checkpoint_slot}")
    if policy.current_reference_slot is not None:
        if policy.current_reference_slot < cp_slot:
            return fail("receipt checkpoint_slot is ahead of reference slot")
        if (policy.current_reference_slot - cp_slot) > policy.max_slot_lag:
            return fail(
                f"stale checkpoint: lag {policy.current_reference_slot - cp_slot} > max {policy.max_slot_lag}"
            )

    # 4. Coverage / gap fail-closed check
    cov = receipt.get("coverage")
    if not isinstance(cov, dict):
        return fail("missing coverage object")
    gap_count = cov.get("gap_count")
    complete_domain = cov.get("complete_domain")
    if type(gap_count) is not int or gap_count < 0 or not isinstance(complete_domain, bool) or not isinstance(cov.get("gaps"), list):
        return fail("malformed coverage fields")
    if len(cov["gaps"]) != gap_count:
        return fail("coverage lists another number of gaps than gap_count")
    complete = complete_domain and gap_count == 0
    if complete and policy.checkpoint_complete is not True:
        return fail("receipt claims complete coverage, which the policy does not say of the checkpoint")
    if receipt.get("claims") != receipt_claims(complete):
        return fail("receipt claims more or less than this kind of receipt can")
    if policy.require_complete_coverage and (gap_count > 0 or not complete_domain):
        return fail(f"incomplete coverage refused: complete_domain={complete_domain}, gap_count={gap_count}")

    # 5. Independently recompute checkpoint index_root and match against policy.index_root
    try:
        recomputed_index_root = compute_checkpoint_root(
            genesis_hash=receipt["genesis_hash"],
            schema_version=SCHEMA_VERSION,
            slot=cp_slot,
            primary_root=receipt["primary_root"],
            owner_index_root=receipt["owner_index_root"],
            mint_index_root=receipt["mint_index_root"],
            prev_checkpoint_root=receipt["prev_checkpoint_root"],
        )
    except Exception as exc:
        return fail(f"malformed checkpoint root fields: {exc}")

    if receipt.get("index_root") != recomputed_index_root:
        return fail("receipt index_root does not match recomputed checkpoint commitment")
    if recomputed_index_root != policy.index_root:
        return fail(
            f"receipt index_root {recomputed_index_root} does not match independently trusted root {policy.index_root}"
        )

    # 6. The request: canonical, bound by request_hash, and the one that was asked
    try:
        query = query_of_receipt(receipt, slot=cp_slot, index_root=recomputed_index_root)
        if receipt.get("request_hash") != query.request_hash:
            return fail("request_hash mismatch (tampered method, filter, params, or cursor)")
        if request is not None:
            asked = parse_query(request[0], dict(request[1]), slot=cp_slot, index_root=recomputed_index_root)
            if asked != query:
                return fail("the receipt answers another request than the one that was asked")
    except RpcError as exc:
        return fail(f"invalid request in the receipt: {exc.message}")

    # A page over an index speaks of all accounts only if the index does
    indexes_checked = policy.checkpoint_indexes_checked is True
    if query.index is not None and policy.require_complete_coverage and not indexes_checked:
        return fail("INDEX_NOT_CHECKED: the policy does not say that the indexes hold every account of the checkpoint")

    # 7. The answer, computed again from the proved rows
    try:
        answer, statuses = _answer(query, receipt, policy)
        if canonical_json_bytes(answer) != canonical_json_bytes(result_payload):
            return fail("the returned result is not what the proved rows say")
        if receipt.get("result_digest") != sha256_hex(canonical_json_bytes(answer)):
            return fail("result_digest mismatch (returned result does not match receipt)")
    except _Refused as exc:
        return fail(str(exc))
    except Exception as exc:  # malformed evidence of any kind is refused
        return fail(f"malformed receipt: {type(exc).__name__}: {exc}")

    return VerificationResult(
        ok=True,
        reason="ok",
        verified_claims={
            "verified": True,
            "index_inclusion_verified": True,
            "answer_recomputed_from_account_bytes": True,
            "request_match_verified": request is not None,
            "query_completeness_verified": complete and (query.index is None or indexes_checked),
            "consensus_finality_verified": False,
        },
        asset_status=statuses,
    )
