"""Strict independent read-only epoch-stakes adapter (S1).

Separates:
  1. Structural decode (decode_snapshot)
  2. Canonical semantic validation (verify_snapshot)
  3. Authenticated runtime qualification (explicit provenance & flags; never inferred from RPC/bytes)

Returns no signing commands and sets authorization=False on every envelope.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import struct
from typing import Any


from .schema import (
    ENTRY_LEN,
    HEADER_LEN,
    MAX_ENTRIES,
    PROGRAM_ID,
    PROVENANCE_CLASSES,
    PUBKEY_LEN,
    SCHEMA_VERSION,
    SUPPORTED_VERSIONS,
    U64_MAX,
    UNAUTHENTICATED_PROVENANCE,
    VALID_SLOT_KINDS,
    VOTE_MESSAGE_DOMAIN,
    ComparisonResult,
    DecodeResult,
    EpochSnapshot,
    QuorumPreview,
    SnapshotContext,
    ThresholdSummary,
    VerificationEnvelope,
    canonical_json,
    check_pubkey_b58,
    check_u128,
    check_u64,
    compute_snapshot_digest,
    expected_pda_for_slot,
    pubkey_from_base58,
    pubkey_to_base58,
    sha256_hex,
)


def ceil_div(num: int, den: int) -> int:
    if den <= 0:
        raise ValueError("denominator must be positive")
    if num < 0:
        raise ValueError("numerator must be non-negative")
    return (num + den - 1) // den


def calculate_thresholds(stakes: Sequence[int], total_stake: int | None = None) -> ThresholdSummary:
    """Exact u128-checked threshold calculation matching the documented ABI.

    Rules:
      - ag_slow_index:       first i with 5 * cum(0..=i) >= 3 * total_stake
      - supermajority_index: first i with 3 * cum(0..=i) >  2 * total_stake
      - ag_fast_index:       first i with 5 * cum(0..=i) >= 4 * total_stake
    """
    n = len(stakes)
    if n == 0 or n > MAX_ENTRIES:
        raise ValueError(f"stakes count must be in 1..={MAX_ENTRIES}, got {n}")

    running = 0
    for idx, s in enumerate(stakes):
        check_u64(s, f"stakes[{idx}]")
        if s == 0:
            raise ValueError(f"stakes[{idx}] must be positive (> 0)")
        running += s
        if running > U64_MAX:
            raise ValueError("stake sum overflows u64")

    if total_stake is None:
        total = running
    else:
        total = check_u64(total_stake, "total_stake")
        if total == 0:
            raise ValueError("total_stake must be positive (> 0)")
        if running != total:
            raise ValueError(f"stake sum {running} does not equal total_stake {total}")

    # Checked u128 intermediate products.
    ag_slow_target = ceil_div(check_u128(total * 3, "total*3"), 5)
    supermajority_target = (check_u128(total * 2, "total*2") // 3) + 1
    ag_fast_target = ceil_div(check_u128(total * 4, "total*4"), 5)

    ag_slow_idx: int | None = None
    supermajority_idx: int | None = None
    ag_fast_idx: int | None = None
    ag_slow_cum = 0
    supermajority_cum = 0
    ag_fast_cum = 0

    cum = 0
    for i, s in enumerate(stakes):
        cum += s
        if ag_slow_idx is None and check_u128(cum * 5, "cum*5") >= check_u128(total * 3, "total*3"):
            ag_slow_idx = i
            ag_slow_cum = cum
        if supermajority_idx is None and check_u128(cum * 3, "cum*3") > check_u128(total * 2, "total*2"):
            supermajority_idx = i
            supermajority_cum = cum
        if ag_fast_idx is None and check_u128(cum * 5, "cum*5") >= check_u128(total * 4, "total*4"):
            ag_fast_idx = i
            ag_fast_cum = cum

    assert ag_slow_idx is not None and supermajority_idx is not None and ag_fast_idx is not None
    return ThresholdSummary(
        total_stake=total,
        ag_slow_target=ag_slow_target,
        supermajority_target=supermajority_target,
        ag_fast_target=ag_fast_target,
        ag_slow_index=ag_slow_idx,
        supermajority_index=supermajority_idx,
        ag_fast_index=ag_fast_idx,
        ag_slow_cumulative=ag_slow_cum,
        supermajority_cumulative=supermajority_cum,
        ag_fast_cumulative=ag_fast_cum,
    )


def encode_snapshot(
    *,
    epoch: int,
    entries: Sequence[tuple[bytes | str, int]],
    padding_len: int = 0,
) -> bytes:
    """Deterministic canonical encoder for test fixtures and round-trip checks."""
    check_u64(epoch, "epoch")
    if padding_len < 0:
        raise ValueError("padding_len must be non-negative")
    if len(entries) == 0:
        if epoch != 0:
            raise ValueError("empty snapshot must have epoch == 0")
        return b"\x00" * (HEADER_LEN + padding_len)

    norm: list[tuple[bytes, int]] = []
    for raw_addr, stake in entries:
        addr = pubkey_from_base58(raw_addr) if isinstance(raw_addr, str) else bytes(raw_addr)
        if len(addr) != PUBKEY_LEN:
            raise ValueError("address must be 32 bytes")
        check_u64(stake, "stake")
        if stake == 0:
            raise ValueError("stake must be > 0")
        norm.append((addr, stake))

    norm.sort(key=lambda item: (-item[1], item[0]))
    for i in range(1, len(norm)):
        if norm[i][0] == norm[i - 1][0]:
            raise ValueError("duplicate address in entries")

    stakes = [s for _, s in norm]
    addresses = [a for a, _ in norm]
    summary = calculate_thresholds(stakes)

    header = struct.pack(
        "<QQHHHH",
        epoch,
        summary.total_stake,
        len(norm),
        summary.supermajority_index,
        summary.ag_slow_index,
        summary.ag_fast_index,
    )
    stakes_bytes = b"".join(struct.pack("<Q", s) for s in stakes)
    addr_bytes = b"".join(addresses)
    return header + stakes_bytes + addr_bytes + (b"\x00" * padding_len)


def decode_snapshot(
    data: bytes | bytearray | memoryview,
    *,
    slot_kind: str = "current",
    schema_version: str = SCHEMA_VERSION,
) -> DecodeResult:
    """Layer 1: Pure structural decode. Does NOT authenticate semantics or runtime."""
    errors: list[str] = []
    if schema_version not in SUPPORTED_VERSIONS:
        return DecodeResult(
            ok=False,
            schema_version=schema_version,
            slot_kind=slot_kind,
            snapshot=None,
            errors=(f"unsupported schema_version: {schema_version!r}",),
        )
    if slot_kind not in VALID_SLOT_KINDS:
        return DecodeResult(
            ok=False,
            schema_version=schema_version,
            slot_kind=slot_kind,
            snapshot=None,
            errors=(f"unsupported slot_kind: {slot_kind!r}",),
        )
    if not isinstance(data, (bytes, bytearray, memoryview)):
        return DecodeResult(
            ok=False,
            schema_version=schema_version,
            slot_kind=slot_kind,
            snapshot=None,
            errors=("data must be bytes-like",),
        )

    buf = bytes(data)
    raw_len = len(buf)
    if raw_len < HEADER_LEN:
        return DecodeResult(
            ok=False,
            schema_version=schema_version,
            slot_kind=slot_kind,
            snapshot=None,
            errors=(f"buffer too short for header: {raw_len} < {HEADER_LEN}",),
        )

    epoch, total_stake, count, super_idx, slow_idx, fast_idx = struct.unpack_from("<QQHHHH", buf, 0)
    used_len = HEADER_LEN + count * ENTRY_LEN
    if raw_len < used_len:
        return DecodeResult(
            ok=False,
            schema_version=schema_version,
            slot_kind=slot_kind,
            snapshot=None,
            errors=(f"buffer truncated for count={count}: {raw_len} < {used_len}",),
        )

    stakes_end = HEADER_LEN + 8 * count
    stakes = tuple(struct.unpack_from(f"<{count}Q", buf, HEADER_LEN)) if count > 0 else ()
    addresses = tuple(
        buf[stakes_end + 32 * i : stakes_end + 32 * (i + 1)] for i in range(count)
    )
    padding = buf[used_len:]
    padding_all_zero = all(b == 0 for b in padding)
    is_empty_previous = (
        slot_kind == "previous"
        and count == 0
        and epoch == 0
        and total_stake == 0
        and super_idx == 0
        and slow_idx == 0
        and fast_idx == 0
        and padding_all_zero
    )

    snap = EpochSnapshot(
        slot_kind=slot_kind,
        epoch=epoch,
        total_stake=total_stake,
        count=count,
        supermajority_index=super_idx,
        ag_slow_index=slow_idx,
        ag_fast_index=fast_idx,
        stakes=stakes,
        addresses=addresses,
        used_len=used_len,
        raw_len=raw_len,
        padding_all_zero=padding_all_zero,
        is_empty_previous=is_empty_previous,
        payload_sha256=sha256_hex(buf),
    )
    return DecodeResult(
        ok=True,
        schema_version=schema_version,
        slot_kind=slot_kind,
        snapshot=snap,
        errors=tuple(errors),
        unsafe_or_unverified=True,
        authorization=False,
    )


def verify_snapshot(
    data: bytes | bytearray | memoryview,
    *,
    context: SnapshotContext,
) -> VerificationEnvelope:
    """Layer 2: Strict canonical semantic validation with explicit provenance separation."""
    errors: list[str] = []
    warnings: list[str] = []

    if context.schema_version not in SUPPORTED_VERSIONS:
        errors.append(f"unsupported schema_version: {context.schema_version!r}")
    if context.slot_kind not in VALID_SLOT_KINDS:
        errors.append(f"unsupported slot_kind: {context.slot_kind!r}")
    if context.provenance_class not in PROVENANCE_CLASSES:
        errors.append(f"unsupported provenance_class: {context.provenance_class!r}")
    if not isinstance(context.cluster_genesis, str) or not context.cluster_genesis.strip():
        errors.append("missing cluster_genesis")

    # Validate owner and expected PDA address for slot_kind.
    try:
        check_pubkey_b58(context.owner_program, "owner_program")
        if context.owner_program != PROGRAM_ID:
            errors.append(f"unexpected owner_program: {context.owner_program} != {PROGRAM_ID}")
    except Exception as exc:
        errors.append(f"invalid owner_program: {exc}")

    if context.slot_kind in VALID_SLOT_KINDS:
        expected_pda = expected_pda_for_slot(context.slot_kind)
        try:
            check_pubkey_b58(context.account_address, "account_address")
            if context.account_address != expected_pda:
                errors.append(
                    f"unexpected {context.slot_kind} PDA: {context.account_address} != {expected_pda}"
                )
        except Exception as exc:
            errors.append(f"invalid account_address: {exc}")

    if context.upgrade_authority is not None:
        warnings.append(
            f"upgradeable program authority recorded ({context.upgrade_authority}); transitive trust applies"
        )

    decoded = decode_snapshot(data, slot_kind=context.slot_kind, schema_version=context.schema_version)
    if not decoded.ok or decoded.snapshot is None:
        errors.extend(decoded.errors)
        return VerificationEnvelope(
            valid=False,
            schema_version=context.schema_version,
            validation_status="refused_decode_error",
            provenance_class=context.provenance_class,
            runtime_authenticated=False,
            unsafe_or_unverified=True,
            snapshot=None,
            thresholds=None,
            digest=None,
            errors=tuple(errors),
            warnings=tuple(warnings),
            authorization=False,
        )

    snap = decoded.snapshot

    # Canonical zero padding is mandatory.
    if not snap.padding_all_zero:
        errors.append("non-zero padding bytes past used_len")

    # Handle empty state (count == 0).
    if snap.count == 0:
        if context.slot_kind == "previous" and snap.is_empty_previous:
            if errors:
                status = "refused_context_error"
                valid = False
            else:
                status = "valid_empty_previous_skipped"
                valid = True
                warnings.append("previous epoch PDA is zeroed (skipped epoch or uninitialized); unavailable for prior-epoch quorum")
            digest = compute_snapshot_digest(
                cluster_genesis=context.cluster_genesis,
                epoch=snap.epoch,
                observed_slot=context.observed_slot,
                slot_kind=context.slot_kind,
                account_address=context.account_address,
                owner_program=context.owner_program,
                program_data_address=context.program_data_address,
                payload_sha256=snap.payload_sha256,
                reference_pin=context.reference_pin,
                validation_status=status,
                provenance_class=context.provenance_class,
                timestamp_utc=context.timestamp_utc,
            )
            return VerificationEnvelope(
                valid=valid,
                schema_version=context.schema_version,
                validation_status=status,
                provenance_class=context.provenance_class,
                runtime_authenticated=False,
                unsafe_or_unverified=True,
                snapshot=snap,
                thresholds=None,
                digest=digest,
                errors=tuple(errors),
                warnings=tuple(warnings),
                authorization=False,
            )
        errors.append(
            "zero count is only valid for canonical all-zero previous-skipped PDA"
        )

    # Non-empty canonical checks.
    if snap.count > MAX_ENTRIES:
        errors.append(f"count exceeds MAX_ENTRIES ({MAX_ENTRIES}): {snap.count}")

    if context.expected_epoch is not None:
        check_u64(context.expected_epoch, "expected_epoch")
        if snap.epoch != context.expected_epoch:
            errors.append(
                f"epoch mismatch: snapshot epoch {snap.epoch} != expected {context.expected_epoch}"
            )

    if snap.count > 0:
        if snap.total_stake == 0:
            errors.append("total_stake must be positive for non-empty snapshot")

        # Strict canonical ordering: (stake desc, raw pubkey bytes asc), positive stakes, no duplicates.
        running_sum = 0
        overflow = False
        seen_keys: set[bytes] = set()
        for i in range(snap.count):
            stake_i = snap.stakes[i]
            addr_i = snap.addresses[i]
            if stake_i == 0:
                errors.append(f"zero stake at index {i}")
            if addr_i in seen_keys:
                errors.append(f"duplicate vote account key at index {i}")
            seen_keys.add(addr_i)
            if i > 0:
                prev_stake = snap.stakes[i - 1]
                prev_addr = snap.addresses[i - 1]
                if not (stake_i < prev_stake or (stake_i == prev_stake and addr_i > prev_addr)):
                    errors.append(
                        f"canonical order violation at index {i} (requires stake desc, raw pubkey bytes asc)"
                    )
            running_sum += stake_i
            if running_sum > U64_MAX:
                overflow = True

        if overflow:
            errors.append("cumulative stake sum overflows u64")
        elif running_sum != snap.total_stake:
            errors.append(
                f"stake sum mismatch: sum(stakes)={running_sum} != total_stake={snap.total_stake}"
            )

    thresholds: ThresholdSummary | None = None
    if snap.count > 0 and not any(
        e.startswith(("zero stake", "cumulative stake sum overflows", "stake sum mismatch", "total_stake must be positive"))
        for e in errors
    ):
        thresholds = calculate_thresholds(snap.stakes, snap.total_stake)
        if snap.ag_slow_index >= snap.count or snap.ag_slow_index != thresholds.ag_slow_index:
            errors.append(
                f"ag_slow_index mismatch: header={snap.ag_slow_index}, expected={thresholds.ag_slow_index}"
            )
        if (
            snap.supermajority_index >= snap.count
            or snap.supermajority_index != thresholds.supermajority_index
        ):
            errors.append(
                f"supermajority_index mismatch: header={snap.supermajority_index}, expected={thresholds.supermajority_index}"
            )
        if snap.ag_fast_index >= snap.count or snap.ag_fast_index != thresholds.ag_fast_index:
            errors.append(
                f"ag_fast_index mismatch: header={snap.ag_fast_index}, expected={thresholds.ag_fast_index}"
            )

    runtime_auth = (
        len(errors) == 0
        and context.runtime_clock_authenticated
        and context.runtime_stake_map_authenticated
        and context.provenance_class not in UNAUTHENTICATED_PROVENANCE
    )
    if not runtime_auth:
        warnings.append(
            "canonical bytes checked, but runtime Clock/epoch and sol_get_epoch_stake authenticity are NOT established"
        )

    valid = len(errors) == 0
    status = "valid_canonical" if valid else "refused_semantic_error"
    digest = compute_snapshot_digest(
        cluster_genesis=context.cluster_genesis,
        epoch=snap.epoch,
        observed_slot=context.observed_slot,
        slot_kind=context.slot_kind,
        account_address=context.account_address,
        owner_program=context.owner_program,
        program_data_address=context.program_data_address,
        payload_sha256=snap.payload_sha256,
        reference_pin=context.reference_pin,
        validation_status=status,
        provenance_class=context.provenance_class,
        timestamp_utc=context.timestamp_utc,
    )

    return VerificationEnvelope(
        valid=valid,
        schema_version=context.schema_version,
        validation_status=status,
        provenance_class=context.provenance_class,
        runtime_authenticated=runtime_auth,
        unsafe_or_unverified=not runtime_auth,
        snapshot=snap,
        thresholds=thresholds,
        digest=digest,
        errors=tuple(errors),
        warnings=tuple(warnings),
        authorization=False,
    )


def compare_epoch_sets(
    left: EpochSnapshot,
    right: EpochSnapshot,
    *,
    schema_version: str = SCHEMA_VERSION,
) -> ComparisonResult:
    """Compare two decoded epoch snapshots and report exact structural/stake disagreements."""
    header_mismatches: list[str] = []
    for fld in ("epoch", "total_stake", "count", "supermajority_index", "ag_slow_index", "ag_fast_index"):
        lv = getattr(left, fld)
        rv = getattr(right, fld)
        if lv != rv:
            header_mismatches.append(f"{fld}: left={lv} != right={rv}")

    left_map = {pubkey_to_base58(a): s for a, s in zip(left.addresses, left.stakes)}
    right_map = {pubkey_to_base58(a): s for a, s in zip(right.addresses, right.stakes)}

    only_left = tuple(sorted(set(left_map) - set(right_map)))
    only_right = tuple(sorted(set(right_map) - set(left_map)))
    stake_mismatches: list[dict[str, Any]] = []
    for key in sorted(set(left_map) & set(right_map)):
        if left_map[key] != right_map[key]:
            stake_mismatches.append(
                {"vote_account": key, "left_stake": left_map[key], "right_stake": right_map[key]}
            )

    match = (
        not header_mismatches
        and not only_left
        and not only_right
        and not stake_mismatches
        and left.addresses == right.addresses
        and left.stakes == right.stakes
    )
    if not match and not header_mismatches and not only_left and not only_right and not stake_mismatches:
        header_mismatches.append("entry ordering differs despite identical key-stake multisets")

    return ComparisonResult(
        match=match,
        schema_version=schema_version,
        left_epoch=left.epoch,
        right_epoch=right.epoch,
        left_count=left.count,
        right_count=right.count,
        left_total_stake=left.total_stake,
        right_total_stake=right.total_stake,
        only_in_left=only_left,
        only_in_right=only_right,
        stake_mismatches=tuple(stake_mismatches),
        header_mismatches=tuple(header_mismatches),
        unsafe_or_unverified=True,
        authorization=False,
    )


def build_vote_signing_preimage(
    *,
    domain: bytes,
    cluster_genesis: str,
    epoch: int,
    snapshot_digest: str,
    message: bytes,
) -> bytes:
    """Domain-separated signing preimage binding votes to genesis, epoch, and snapshot digest."""
    meta = canonical_json(
        {
            "cluster_genesis": cluster_genesis,
            "epoch": epoch,
            "snapshot_digest": snapshot_digest,
        }
    ).encode("utf-8")
    return domain + b"\x00" + meta + b"\x00" + message


def preview_quorum(
    envelope: VerificationEnvelope,
    bitmap: bytes | bytearray,
    *,
    cluster_genesis: str,
    message: bytes,
    authorized_voters: Mapping[str, bytes | str] | None,
    signatures: Mapping[str, bytes] | None = None,
    domain: bytes = VOTE_MESSAGE_DOMAIN,
    require_signatures: bool = True,
) -> QuorumPreview:
    """Strictly read-only quorum preview over a verified snapshot and signer bitmap.

    Refuses:
      - Unverified / invalid / empty-previous snapshots
      - Wrong bitmap length or non-zero unused high bits
      - Missing authorized_voters mapping (never infers quorum from vote-account address alone)
      - Missing or invalid Ed25519 signatures over domain-separated message when require_signatures=True
      - Wrong cluster_genesis binding

    Always sets consensus_finalized=False and authorization=False.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if (
        not envelope.valid
        or envelope.snapshot is None
        or envelope.digest is None
        or envelope.snapshot.count == 0
    ):
        return QuorumPreview(
            ok=False,
            schema_version=envelope.schema_version,
            epoch=envelope.snapshot.epoch if envelope.snapshot else 0,
            snapshot_digest=envelope.digest.digest_sha256 if envelope.digest else "",
            signer_count=0,
            weighted_stake=0,
            total_stake=envelope.snapshot.total_stake if envelope.snapshot else 0,
            ag_slow_met=False,
            supermajority_met=False,
            ag_fast_met=False,
            signatures_verified=False,
            consensus_finalized=False,
            unsafe_or_unverified=True,
            errors=("snapshot envelope is invalid, empty, or missing digest",),
            authorization=False,
        )

    snap = envelope.snapshot
    digest_hex = envelope.digest.digest_sha256

    if cluster_genesis != envelope.digest.cluster_genesis:
        errors.append(
            f"cluster_genesis mismatch: {cluster_genesis!r} != {envelope.digest.cluster_genesis!r}"
        )

    if not isinstance(domain, (bytes, bytearray)) or len(domain) == 0:
        errors.append("domain must be non-empty bytes")
    if not isinstance(message, (bytes, bytearray)) or len(message) == 0:
        errors.append("message must be non-empty bytes")

    expected_bitmap_len = ceil_div(snap.count, 8)
    bm = bytes(bitmap)
    if len(bm) != expected_bitmap_len:
        errors.append(f"bitmap length mismatch: got {len(bm)}, expected {expected_bitmap_len}")
    else:
        # Check unused high bits in the final byte are zero.
        rem = snap.count % 8
        if rem != 0:
            unused_mask = (~((1 << rem) - 1)) & 0xFF
            if bm[-1] & unused_mask:
                errors.append("bitmap has non-zero unused high bits")

    if authorized_voters is None:
        errors.append(
            "authorized_voters mapping is required; never infer quorum from vote-account address alone"
        )

    if errors:
        return QuorumPreview(
            ok=False,
            schema_version=envelope.schema_version,
            epoch=snap.epoch,
            snapshot_digest=digest_hex,
            signer_count=0,
            weighted_stake=0,
            total_stake=snap.total_stake,
            ag_slow_met=False,
            supermajority_met=False,
            ag_fast_met=False,
            signatures_verified=False,
            consensus_finalized=False,
            unsafe_or_unverified=True,
            errors=tuple(errors),
            authorization=False,
        )

    preimage = build_vote_signing_preimage(
        domain=bytes(domain),
        cluster_genesis=cluster_genesis,
        epoch=snap.epoch,
        snapshot_digest=digest_hex,
        message=bytes(message),
    )

    selected_indices: list[int] = []
    for i in range(snap.count):
        if bm[i // 8] & (1 << (i % 8)):
            selected_indices.append(i)

    weighted_stake = 0
    sigs_verified = True
    assert authorized_voters is not None
    for idx in selected_indices:
        vote_acct_b58 = pubkey_to_base58(snap.addresses[idx])
        if vote_acct_b58 not in authorized_voters:
            errors.append(f"missing authorized_voter for vote account {vote_acct_b58} (index {idx})")
            sigs_verified = False
            continue
        raw_voter = authorized_voters[vote_acct_b58]
        voter_bytes = pubkey_from_base58(raw_voter) if isinstance(raw_voter, str) else bytes(raw_voter)
        if len(voter_bytes) != PUBKEY_LEN:
            errors.append(f"invalid authorized_voter key length for {vote_acct_b58}")
            sigs_verified = False
            continue

        if require_signatures:
            if signatures is None or vote_acct_b58 not in signatures:
                errors.append(f"missing Ed25519 signature for {vote_acct_b58} (index {idx})")
                sigs_verified = False
                continue
            sig = signatures[vote_acct_b58]
            if not isinstance(sig, (bytes, bytearray)) or len(sig) != 64:
                errors.append(f"invalid signature length for {vote_acct_b58}")
                sigs_verified = False
                continue
            from cryptography.exceptions import InvalidSignature
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

            try:
                Ed25519PublicKey.from_public_bytes(voter_bytes).verify(bytes(sig), preimage)
            except (InvalidSignature, ValueError):
                errors.append(f"Ed25519 signature verification failed for {vote_acct_b58} (index {idx})")
                sigs_verified = False
                continue
        else:
            sigs_verified = False

        weighted_stake += snap.stakes[idx]

    if errors:
        return QuorumPreview(
            ok=False,
            schema_version=envelope.schema_version,
            epoch=snap.epoch,
            snapshot_digest=digest_hex,
            signer_count=len(selected_indices),
            weighted_stake=0,
            total_stake=snap.total_stake,
            ag_slow_met=False,
            supermajority_met=False,
            ag_fast_met=False,
            signatures_verified=False,
            consensus_finalized=False,
            unsafe_or_unverified=True,
            errors=tuple(errors),
            authorization=False,
        )

    if not require_signatures:
        warnings.append("signatures were not checked (require_signatures=False); quorum is unauthenticated")
    warnings.append("threshold quorum is distinct from consensus finality (lockouts/fork-choice/root not established)")

    total = snap.total_stake
    ag_slow_met = (weighted_stake * 5) >= (total * 3)
    supermajority_met = (weighted_stake * 3) > (total * 2)
    ag_fast_met = (weighted_stake * 5) >= (total * 4)

    return QuorumPreview(
        ok=True,
        schema_version=envelope.schema_version,
        epoch=snap.epoch,
        snapshot_digest=digest_hex,
        signer_count=len(selected_indices),
        weighted_stake=weighted_stake,
        total_stake=total,
        ag_slow_met=ag_slow_met,
        supermajority_met=supermajority_met,
        ag_fast_met=ag_fast_met,
        signatures_verified=sigs_verified,
        consensus_finalized=False,
        unsafe_or_unverified=envelope.unsafe_or_unverified or (not sigs_verified),
        errors=(),
        warnings=tuple(warnings),
        authorization=False,
    )


class SnapshotCache:
    """Read-only cache keyed by (cluster_genesis, epoch, snapshot_digest).

    Atomically invalidates active entries on epoch transition.
    Previous-epoch snapshots are isolated behind allow_previous=True.
    """

    def __init__(self) -> None:
        self._active_epoch: dict[str, int] = {}
        self._current: dict[tuple[str, int, str], VerificationEnvelope] = {}
        self._previous: dict[tuple[str, int, str], VerificationEnvelope] = {}

    def put(self, envelope: VerificationEnvelope) -> None:
        if not envelope.valid or envelope.snapshot is None or envelope.digest is None:
            raise ValueError("refusing to cache invalid or digest-less snapshot envelope")
        genesis = envelope.digest.cluster_genesis
        epoch = envelope.snapshot.epoch
        digest = envelope.digest.digest_sha256
        slot_kind = envelope.snapshot.slot_kind

        if slot_kind == "current":
            prev_epoch = self._active_epoch.get(genesis)
            if prev_epoch is not None and epoch < prev_epoch:
                raise ValueError(f"refusing stale current epoch {epoch} < active {prev_epoch}")
            if prev_epoch is not None and epoch > prev_epoch:
                # Atomic invalidation of old epoch entries on epoch transition.
                self._current = {k: v for k, v in self._current.items() if k[0] != genesis}
                self._previous = {k: v for k, v in self._previous.items() if k[0] != genesis}
            self._active_epoch[genesis] = epoch
            self._current[(genesis, epoch, digest)] = envelope
        elif slot_kind == "previous":
            if envelope.snapshot.is_empty_previous:
                # Skipped/empty previous is never cached as a queryable prior epoch set.
                return
            active = self._active_epoch.get(genesis)
            if active is not None and epoch + 1 != active:
                raise ValueError(
                    f"previous snapshot epoch {epoch} must equal active epoch - 1 ({active - 1})"
                )
            self._previous[(genesis, epoch, digest)] = envelope
        else:
            raise ValueError(f"unsupported slot_kind: {slot_kind!r}")

    def get(
        self,
        *,
        cluster_genesis: str,
        epoch: int,
        snapshot_digest: str,
        allow_previous: bool = False,
    ) -> VerificationEnvelope | None:
        key = (cluster_genesis, epoch, snapshot_digest)
        if key in self._current:
            return self._current[key]
        if allow_previous and key in self._previous:
            return self._previous[key]
        return None

    def active_epoch(self, cluster_genesis: str) -> int | None:
        return self._active_epoch.get(cluster_genesis)
