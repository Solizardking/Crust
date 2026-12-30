"""Offline ML-DSA-44 publisher attestation for a Crust artifact."""
import hashlib
import json

from crustcli.choices import PQ_NETWORKS
from shield_edgenet import GENESIS


class BackendUnavailable(ValueError):
    """The optional PQ dependency or backend is unavailable."""

DOMAIN = b"crust/pq/artifact-attestation/v1\x00"
NETWORKS = dict(zip(PQ_NETWORKS, (GENESIS, None), strict=True))
MAX_ARTIFACT = 64 * 1024 * 1024


def payload_for(artifact, network):
    """Canonical bytes; the envelope never chooses the trust root or network."""
    if network not in NETWORKS:
        raise ValueError("unsupported network")
    sha = hashlib.sha256()
    total = 0
    with artifact.open("rb") as f:
        while block := f.read(65536):
            total += len(block)
            if total > MAX_ARTIFACT:
                raise ValueError("artifact exceeds 64 MiB")
            sha.update(block)
    if total == 0:
        raise ValueError("artifact is empty")
    statement = {"schema": "crust/pq-artifact/v1", "network": network,
                 "genesis": NETWORKS[network], "algorithm": "ML-DSA-44",
                 "artifact_sha256": sha.hexdigest(), "artifact_bytes": total}
    payload = DOMAIN + json.dumps(statement, ensure_ascii=True, sort_keys=True,
                                  separators=(",", ":")).encode("ascii")
    return statement, payload


def _fixed(path, length):
    with path.open("rb") as f:
        raw = f.read(length + 1)
    if len(raw) != length:
        raise ValueError("incorrect raw public key or signature length")
    return raw


def verify(statement, payload, trusted_key, signature):
    from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
    from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA44PublicKey

    pub = _fixed(trusted_key, 1312)
    sig = _fixed(signature, 2420)
    try:
        MLDSA44PublicKey.from_public_bytes(pub).verify(sig, payload)
        verified = True
    except UnsupportedAlgorithm as exc:
        raise BackendUnavailable("cryptography backend does not support ML-DSA-44") from exc
    except (InvalidSignature, ValueError):
        verified = False
    return {**statement, "signature_verified": verified,
            "trusted_public_key_sha256": hashlib.sha256(pub).hexdigest(),
            "bytecode_proof_checked": False, "registry_checked": False,
            "transaction_authorized": False, "chain_verified": False}
