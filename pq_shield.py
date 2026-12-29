"""PQ Crust preview: domain-bound detached fixture verification only.

No wallet, network, encryption, transaction construction, or settlement API.
The caller supplies the trusted enrollment and expected intent from its own
fixture configuration. Signatures are never proof of finality or authority
outside this synthetic application scope.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import re

from compiler import interp

DOMAIN = b"crust/pq-shield/detached-fixture/v1\x00"
TARGETS = frozenset(("bitcoin.utxo", "solana.edgenet", "ethereum.evm", "zcash.sapling"))
ROLES = frozenset(("spending", "administration", "consensus", "privacy"))
PQ = "ml-dsa-44"
HYBRID = "ed25519+ml-dsa-44"
SUITES = frozenset((PQ, HYBRID))
MAX_PAYLOAD = 4096
MAX_EPOCH = (1 << 64) - 1
_IDENTIFIER = re.compile(r"[a-zA-Z0-9_.:-]{1,96}", re.ASCII)


def _valid_id(value):
    return type(value) is str and _IDENTIFIER.fullmatch(value) is not None


def _valid_scope(target, network, role, subject, epoch, suite):
    return (type(target) is str and target in TARGETS
            and type(network) is str and network == "fixture:" + target
            and type(role) is str and role in ROLES
            and _valid_id(subject) and type(epoch) is int and 1 <= epoch <= MAX_EPOCH
            and type(suite) is str and suite in SUITES)


@dataclass(frozen=True)
class Intent:
    target: str
    network: str
    role: str
    subject: str
    epoch: int
    suite: str
    request_id: str
    payload_sha256: bytes

    def __post_init__(self):
        if not _valid_scope(self.target, self.network, self.role, self.subject,
                            self.epoch, self.suite):
            raise ValueError("invalid synthetic scope")
        if not _valid_id(self.request_id):
            raise ValueError("invalid request ID")
        if type(self.payload_sha256) is not bytes or len(self.payload_sha256) != 32:
            raise ValueError("expected SHA-256 digest bytes")

    @classmethod
    def from_payload(cls, *, target, role, subject, epoch, suite, request_id, payload):
        if type(payload) is not bytes or not 1 <= len(payload) <= MAX_PAYLOAD:
            raise ValueError("fixture payload must be 1..4096 bytes")
        return cls(target, "fixture:" + target, role, subject, epoch, suite,
                   request_id, sha256(payload).digest())


@dataclass(frozen=True)
class Enrollment:
    """Pinned trusted fixture keys, not a registry or on-chain membership proof."""
    target: str
    network: str
    role: str
    subject: str
    epoch: int
    suite: str
    pq_public_key: bytes
    classical_public_key: bytes | None = None

    def __post_init__(self):
        if not _valid_scope(self.target, self.network, self.role, self.subject,
                            self.epoch, self.suite):
            raise ValueError("invalid enrollment scope")
        if type(self.pq_public_key) is not bytes or len(self.pq_public_key) != 1312:
            raise ValueError("expected ML-DSA-44 public key")
        if self.suite == HYBRID:
            if type(self.classical_public_key) is not bytes or len(self.classical_public_key) != 32:
                raise ValueError("hybrid requires pinned Ed25519 key")
        elif self.classical_public_key is not None:
            raise ValueError("unexpected classical key")


def signing_bytes(intent):
    """Versioned deterministic fixture format; NOT a chain transaction format."""
    if type(intent) is not Intent:
        raise ValueError("typed fixture intent required")
    body = dict(target=intent.target, network=intent.network, role=intent.role,
                subject=intent.subject, epoch=intent.epoch, suite=intent.suite,
                request_id=intent.request_id, payload_sha256=intent.payload_sha256.hex())
    return DOMAIN + json.dumps(body, sort_keys=True, ensure_ascii=True,
                               separators=(",", ":")).encode("ascii")


def _scope_matches(enrollment, intent):
    return all(getattr(enrollment, field) == getattr(intent, field)
               for field in ("target", "network", "role", "subject", "epoch", "suite"))


def _policy(mode, suite, matched, pq_valid, classical_present, classical_valid):
    source = (Path(__file__).resolve().parent / "stdlib" / "pq.crust").read_text(encoding="utf-8")
    module = interp.load_module(source)
    return interp.call(module, "accepts_detached", mode, suite, matched, pq_valid,
                       classical_present, classical_valid) is True


def verify_fixture(enrollment, expected_intent, pq_signature, classical_signature=None):
    """Check detached signatures over the exact expected synthetic intent.

    Returns a bool only for this detached verifier. Repeat verification is
    allowed; this is not a replay-consuming transaction or authorization gate.
    No fallback if the crypto backend is absent, errors, or rejects.
    """
    if type(enrollment) is not Enrollment or type(expected_intent) is not Intent:
        return False
    if not _scope_matches(enrollment, expected_intent):
        return False
    if type(pq_signature) is not bytes or len(pq_signature) != 2420:
        return False
    present = classical_signature is not None
    if enrollment.suite == HYBRID:
        if type(classical_signature) is not bytes or len(classical_signature) != 64:
            return False
    elif present:
        return False
    try:
        from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA44PublicKey
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        message = signing_bytes(expected_intent)
        MLDSA44PublicKey.from_public_bytes(enrollment.pq_public_key).verify(pq_signature, message)
        if enrollment.suite == HYBRID:
            Ed25519PublicKey.from_public_bytes(enrollment.classical_public_key).verify(
                classical_signature, message)
        return _policy("fixture", enrollment.suite, True, True, present,
                       enrollment.suite == HYBRID)
    except Exception:
        # Fail closed even on dependency/provider/policy errors. Callers may
        # not treat a False result as permission to try a weaker suite.
        return False


def demo():
    """Disposable synthetic keys; no real account or transaction."""
    from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA44PrivateKey
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from dataclasses import replace
    pq = MLDSA44PrivateKey.generate()
    classical = Ed25519PrivateKey.generate()
    intent = Intent.from_payload(target="solana.edgenet", role="administration",
                                 subject="synthetic:admin", epoch=1, suite=HYBRID,
                                 request_id="synthetic:request-1", payload=b"fixture action")
    enrollment = Enrollment(intent.target, intent.network, intent.role, intent.subject,
                            intent.epoch, intent.suite, pq.public_key().public_bytes_raw(),
                            classical.public_key().public_bytes_raw())
    msg = signing_bytes(intent)
    p, c = pq.sign(msg), classical.sign(msg)
    return {"schema": "crust/pq-shield/demo/v1", "suite": HYBRID,
            "detached_verified": verify_fixture(enrollment, intent, p, c),
            "missing_pq_rejected": not verify_fixture(enrollment, intent, None, c),
            "missing_classical_rejected": not verify_fixture(enrollment, intent, p),
            "changed_request_rejected": not verify_fixture(enrollment, replace(intent, request_id="different"), p, c),
            "signature_bytes": len(p) + len(c),
            "public_key_bytes": len(enrollment.pq_public_key) + len(enrollment.classical_public_key),
            "native_transaction_verified": False, "settlement_authorized": False,
            "encryption_implemented": False, "broadcast": False}


if __name__ == "__main__":
    result = demo()
    print(json.dumps(result, sort_keys=True, indent=2))
    raise SystemExit(0 if all(result[k] for k in ("detached_verified", "missing_pq_rejected",
                                                 "missing_classical_rejected", "changed_request_rejected")) else 1)
