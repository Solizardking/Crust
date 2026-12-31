"""M33 Proof Passport builder and independent validator for percolator.crust.trade.

A Proof Passport is a deterministic, verifiable evidence record tying an oracle observation
or market transition to its exact program hash/ABI, source identities, policy hash/version,
slot/commitment, checked claims, and explicit evidence limits. It is NOT a blanket
certification or economic guarantee.
"""
import hashlib
import json

SCHEMA = "crust/percolator-proof-passport/v1"
SUPPORTED_SCHEMAS = {SCHEMA}
VALID_KINDS = {"oracle_observation", "market_transition"}
VALID_STATUSES = {
    "verified_scoped",
    "reference_only",
    "stale",
    "unavailable",
    "unqualified",
    "unsupported",
}
VALID_CLUSTERS = {"localnet", "devnet", "mainnet-readonly"}
VALID_COMMITMENTS = {"finalized", "confirmed", "local-litesvm"}


def canonical_bytes(record: dict) -> bytes:
    """Deterministic UTF-8 JSON serialization excluding digest_sha256."""
    body = {k: v for k, v in record.items() if k != "digest_sha256"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def compute_digest(record: dict) -> str:
    return hashlib.sha256(canonical_bytes(record)).hexdigest()


def build_passport(
    *,
    kind: str,
    status: str,
    cluster: str,
    program_id: str,
    program_elf_sha256: str,
    abi_version: str,
    market_id: str,
    source_identities: list,
    policy_id: str,
    policy_sha256: str,
    require_confidence: bool,
    slot: int,
    commitment: str,
    timestamp_utc: str,
    payload: dict,
    checked_claims: list,
    evidence_limits: list,
    evidence_links: list,
) -> dict:
    rec = {
        "schema": SCHEMA,
        "kind": kind,
        "status": status,
        "is_blanket_certification": False,
        "cluster": cluster,
        "program_id": program_id,
        "program_elf_sha256": program_elf_sha256,
        "abi_version": abi_version,
        "market_id": market_id,
        "source_identities": source_identities,
        "policy_id": policy_id,
        "policy_sha256": policy_sha256,
        "require_confidence": require_confidence,
        "slot": slot,
        "commitment": commitment,
        "timestamp_utc": timestamp_utc,
        "payload": payload,
        "checked_claims": checked_claims,
        "evidence_limits": evidence_limits,
        "evidence_links": evidence_links,
    }
    rec["digest_sha256"] = compute_digest(rec)
    validate_passport(rec)
    return rec


def _is_hex64(val) -> bool:
    return isinstance(val, str) and len(val) == 64 and all(c in "0123456789abcdef" for c in val)


def validate_passport(record: dict) -> bool:
    """Independent validator: enforces schema negotiation, digest integrity, and honest semantics."""
    if not isinstance(record, dict):
        raise ValueError("passport must be a JSON object")
    if record.get("schema") not in SUPPORTED_SCHEMAS:
        raise ValueError(f"unsupported schema: {record.get('schema')}")
    if record.get("kind") not in VALID_KINDS:
        raise ValueError(f"invalid kind: {record.get('kind')}")
    if record.get("status") not in VALID_STATUSES:
        raise ValueError(f"invalid status: {record.get('status')}")
    if record.get("is_blanket_certification") is not False:
        raise ValueError("passport cannot claim blanket certification")
    if record.get("cluster") not in VALID_CLUSTERS:
        raise ValueError(f"invalid or unauthorized cluster: {record.get('cluster')}")
    if record.get("commitment") not in VALID_COMMITMENTS:
        raise ValueError(f"invalid commitment: {record.get('commitment')}")
    if not _is_hex64(record.get("program_elf_sha256")):
        raise ValueError("invalid program_elf_sha256")
    if not _is_hex64(record.get("policy_sha256")):
        raise ValueError("invalid policy_sha256")
    if type(record.get("slot")) is not int or record["slot"] < 0:
        raise ValueError("invalid slot")
    if not isinstance(record.get("source_identities"), list) or not record["source_identities"]:
        raise ValueError("source_identities must be a non-empty list")
    if not isinstance(record.get("evidence_limits"), list) or not record["evidence_limits"]:
        raise ValueError("evidence_limits must explicitly state scope boundaries")

    # Semantic guard: cannot claim verified_scoped when confidence is required but any source lacks confidence
    if record["status"] == "verified_scoped" and record.get("require_confidence") is True:
        if any(not src.get("confidence_available") for src in record["source_identities"]):
            raise ValueError("verified_scoped refused: confidence_available is False under require_confidence=True")

    expected = compute_digest(record)
    if record.get("digest_sha256") != expected:
        raise ValueError("canonical digest mismatch (record mutated)")
    return True
