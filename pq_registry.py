"""Crust PQ registry verifier: intents bound to the CLAWD PQ Key Registry.

Executes canonical 120-byte account decoding, scheme/length checks, Merkle
proof-shape validation, 208-byte intent body serialization, 32-byte field
binding, and verdict/nonce state transitions directly through the typed Crust
module `stdlib/pq_registry.crust`.

Cryptographic primitives (SHA-256 hashing and PQ signature verification) live
at an explicit bounded host provider boundary: ML-DSA-44 through the pinned
`cryptography` provider (pure mode, empty context). FN-DSA-512 and SLH-DSA
have no Python provider here; a policy that needs one fails closed with
"Unsupported", never "ok".

Host-only research code. No RPC, no PDA derivation, no account
authentication, no signing, no transactions. The caller supplies an
authenticated registry record, the trusted context and clock, and a durable
nonce. Unaudited; do not use it to authorize anything real.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from compiler import interp

LEAF_TAG = b"clawd-pqkr-v1:leaf"
NODE_TAG = b"clawd-pqkr-v1:node"
ROOT_TAG = b"clawd-pqkr-v1:root"
MAX_KEYS = 8
U64_MAX = (1 << 64) - 1

# Registrable in the mainnet-deployed program (source 9eeb6f0).
SCHEMES = {
    0x0001: ("fn-dsa-512", 897, 666),
    0x0010: ("slh-dsa-sha2-128s", 32, 7856),
    0x0011: ("slh-dsa-shake-128s", 32, 7856),
    0x0020: ("ml-dsa-44", 1312, 2420),
}
ML_DSA_44 = 0x0020
# The signature profile behind each id (evidence/evidence-v1.schema.json). Not hashed or
# signed. 0x0001 is fn-dsa 0.4.0's pre-standard format: not Falcon round-3, whose keys
# have the same length and are refused by it, and not FIPS 206, which is not final.
SCHEME_VERSIONS = {
    0x0001: "fn-dsa-draft-0.4.0",
    0x0010: "slh-dsa-fips205",
    0x0011: "slh-dsa-fips205",
    0x0020: "ml-dsa-fips204",
}
RECORD_LEN = 120
DISCRIMINATOR = b"CLWDPQKR"

RECORD_ERROR_NAMES = {
    0: "ok",
    1: "BadLength",
    2: "BadDiscriminator",
    3: "BadVersion",
    4: "BadKeyCount",
    5: "NonZeroReserved",
    6: "NonZeroPadding",
    7: "BadSchemes",
    8: "SlotOrder",
}

_POLICY = interp.load_module((Path(__file__).parent / "stdlib" / "pq_registry.crust").read_text())


def domain(scheme_id):
    return b"clawd:registry-intent:" + SCHEMES[scheme_id][0].encode() + b":v1\x00"


def _b32(value):
    if not isinstance(value, bytes) or len(value) != 32:
        raise ValueError("expected 32 bytes")
    return value


def _u64(value):
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= U64_MAX:
        raise ValueError("expected u64")
    return value


@dataclass(frozen=True)
class Intent:
    genesis: bytes
    registry: bytes
    verifier: bytes
    authority: bytes
    commitment: bytes
    action_digest: bytes
    nonce: int
    expires_slot: int

    def __post_init__(self):
        for f in ("genesis", "registry", "verifier", "authority", "commitment", "action_digest"):
            _b32(getattr(self, f))
        _u64(self.nonce)
        _u64(self.expires_slot)

    def body_bytes(self):
        """Canonical 208-byte intent payload serialized by stdlib/pq_registry.crust."""
        return bytes(interp.call(
            _POLICY, "intent_body_bytes",
            self.genesis, self.registry, self.verifier, self.authority,
            self.commitment, self.action_digest, self.nonce, self.expires_slot,
        ))

    def signing_bytes(self, scheme_id):
        return domain(scheme_id) + self.body_bytes()


@dataclass(frozen=True)
class Expected:
    genesis: bytes
    registry: bytes
    verifier: bytes
    authority: bytes
    action_digest: bytes
    current_slot: int

    def __post_init__(self):
        for f in ("genesis", "registry", "verifier", "authority", "action_digest"):
            _b32(getattr(self, f))
        _u64(self.current_slot)


@dataclass(frozen=True)
class Record:
    authority: bytes
    commitment: bytes
    scheme_ids: tuple

    @classmethod
    def from_account_data(cls, b):
        """Strict decode of the deployed 120-byte account via stdlib/pq_registry.crust."""
        if not interp.call(_POLICY, "validate_record_len", len(b)):
            raise ValueError("not a v1 CLAWD registry record (BadLength)")
        raw = bytes(b)
        err_code = interp.call(_POLICY, "validate_record_120", raw)
        if err_code != 0:
            raise ValueError(f"invalid CLAWD registry record ({RECORD_ERROR_NAMES.get(err_code, err_code)})")
        n = interp.call(_POLICY, "record_key_count", raw)
        ids = tuple(interp.call(_POLICY, "record_scheme_at", raw, i) for i in range(n))
        return cls(bytes(raw[16:48]), bytes(raw[48:80]), ids)


def leaf_hash(scheme_id, key):
    return sha256(LEAF_TAG + scheme_id.to_bytes(2, "little") + len(key).to_bytes(4, "little") + key).digest()


def node_hash(left, right):
    return sha256(NODE_TAG + left + right).digest()


def commitment_from_root(authority, key_count, root):
    return sha256(ROOT_TAG + authority + bytes([key_count]) + root).digest()


def parse_proof(b):
    """index:u8 || key_count:u8 || n:u8 || n * (side:u8 || sibling:32)."""
    if len(b) < 3:
        raise ValueError("short proof")
    index, key_count, n = b[0], b[1], b[2]
    if len(b) != 3 + 33 * n:
        raise ValueError("bad proof length")
    steps = []
    for i in range(n):
        side, sib = b[3 + 33 * i], b[4 + 33 * i:36 + 33 * i]
        if side > 1:
            raise ValueError("bad proof side")
        steps.append((side == 1, bytes(sib)))
    return index, key_count, steps


def _shape(count, index):
    if count == 0 or index >= count:
        return None
    shape, n, i = [], count, index
    while n > 1:
        if i ^ 1 < n:
            shape.append((i ^ 1) < i)
        i //= 2
        n = (n + 1) // 2
    return shape


def verify_inclusion(authority, commitment, scheme_id, key, proof):
    index, key_count, steps = proof
    if not interp.call(_POLICY, "is_registrable_scheme", scheme_id):
        return False
    if len(key) != interp.call(_POLICY, "scheme_pk_len", scheme_id) or key_count > MAX_KEYS:
        return False
    if len(steps) > 3:
        return False
    s0 = int(steps[0][0]) if len(steps) > 0 else 0
    s1 = int(steps[1][0]) if len(steps) > 1 else 0
    s2 = int(steps[2][0]) if len(steps) > 2 else 0
    if not interp.call(_POLICY, "proof_shape_valid", key_count, index, len(steps), s0, s1, s2):
        return False
    acc = leaf_hash(scheme_id, key)
    for left, sib in steps:
        acc = node_hash(sib, acc) if left else node_hash(acc, sib)
    return commitment_from_root(authority, key_count, acc) == commitment


def _verify_ml_dsa_44(key, message, signature):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA44PublicKey
    try:
        MLDSA44PublicKey.from_public_bytes(key).verify(signature, message)
        return True
    except (InvalidSignature, ValueError):
        return False


def _signature_status(intent, signed, provider=None):
    """First failure in order: (supported, valid). Mirrors the Rust loop."""
    prov = provider if provider is not None else PythonMlDsaProvider()
    for scheme_id, key, _proof, sig in signed:
        if len(sig) != interp.call(_POLICY, "scheme_sig_len", scheme_id):
            return True, False
        status = prov.verify(scheme_id, key, intent.signing_bytes(scheme_id), sig)
        if status == "unsupported":
            return False, False
        if status != "valid":
            return True, False
    return True, True


def verify_all_and_advance(intent, expected, record, signed, required, next_nonce, provider=None):
    """Returns (verdict, new_next_nonce). `signed` holds (scheme_id, key,
    proof_bytes, signature) tuples; `required` the scheme ids that must all sign."""
    _u64(next_nonce)
    binding_ok = interp.call(
        _POLICY, "intent_binding_ok",
        intent.genesis, expected.genesis,
        intent.registry, expected.registry,
        intent.verifier, expected.verifier,
        intent.authority, expected.authority, record.authority,
        intent.commitment, record.commitment,
        intent.action_digest, expected.action_digest,
    )
    required = list(required)
    policy_ok = (
        bool(required)
        and len(signed) == len(required)
        and all(interp.call(_POLICY, "is_registrable_scheme", s) for s in required)
        and len(set(required)) == len(required)
        and all(sum(1 for x in signed if x[0] == s) == 1 for s in required)
    )
    keys_registered = False
    parsed = []
    if policy_ok:
        try:
            parsed = [(s, k, parse_proof(p), sig) for s, k, p, sig in signed]
        except ValueError:
            parsed = None
        keys_registered = parsed is not None and all(
            proof[1] == len(record.scheme_ids) and proof[0] < len(record.scheme_ids)
            and record.scheme_ids[proof[0]] == s
            and verify_inclusion(record.authority, record.commitment, s, k, proof)
            for s, k, proof, _sig in parsed)
    supported, valid = (_signature_status(intent, parsed, provider=provider)
                        if policy_ok and keys_registered else (True, False))
    verdict = interp.call(_POLICY, "registry_intent_verdict", binding_ok, expected.current_slot,
                          intent.expires_slot, intent.nonce, next_nonce, policy_ok,
                          keys_registered, supported, valid)
    return verdict, interp.call(_POLICY, "nonce_after", verdict, next_nonce)


# ---------------------------------------------------------------------------
# Explicit versioned cryptographic provider interface (Stage C hybrid boundary)
# ---------------------------------------------------------------------------
# Native .crust (stdlib/pq_registry.crust) handles canonical decoding, scheme
# lengths, proof shape, 208-byte intent serialization, binding, policy, and
# checked nonce transitions. Cryptographic signature verification is delegated
# through an explicit versioned provider returning ("valid" | "invalid" | "unsupported").
# Unknown status NEVER translates to "valid".

@dataclass(frozen=True)
class ProviderInfo:
    backend: str
    profiles: dict


class PythonMlDsaProvider:
    """Default Python provider: ML-DSA-44 via pinned cryptography; all others fail closed."""
    info = ProviderInfo(
        backend="python-cryptography-mldsa44",
        profiles={ML_DSA_44: SCHEME_VERSIONS[ML_DSA_44]},
    )

    def verify(self, scheme_id: int, public_key: bytes, message: bytes, signature: bytes) -> str:
        if scheme_id != ML_DSA_44:
            return "unsupported"
        if len(public_key) != interp.call(_POLICY, "scheme_pk_len", scheme_id):
            return "invalid"
        if len(signature) != interp.call(_POLICY, "scheme_sig_len", scheme_id):
            return "invalid"
        return "valid" if _verify_ml_dsa_44(public_key, message, signature) else "invalid"


class RustHostProvider:
    """Bounded verifier-only Rust host ABI covering all four registrable schemes.

    Clearly labeled hybrid host/provider path: delegates ONLY raw signature
    verification to the pinned verifier-only binary (fn-dsa 0.4.0, slh-dsa 0.2.0,
    ml-dsa 0.1.3). Missing binary, malformed response, or unknown scheme ALWAYS
    fails closed as "unsupported".
    """
    info = ProviderInfo(
        backend="rust-reference-host-v1",
        profiles=dict(SCHEME_VERSIONS),
    )

    def __init__(self, binary_path):
        self.binary_path = Path(binary_path)
        self._proc = None

    def _ensure_proc(self):
        import subprocess
        if not self.binary_path.is_file():
            return None
        if self._proc is None or self._proc.poll() is not None:
            self._proc = subprocess.Popen(
                [str(self.binary_path)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        return self._proc

    def close(self):
        if self._proc is not None:
            for stream in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except Exception:
                        pass
            try:
                self._proc.wait(timeout=2)
            except Exception:
                self._proc.kill()
            self._proc = None

    def verify(self, scheme_id: int, public_key: bytes, message: bytes, signature: bytes) -> str:
        import json
        if scheme_id not in SCHEMES:
            return "unsupported"
        proc = self._ensure_proc()
        if proc is None:
            return "unsupported"
        req = json.dumps({
            "scheme_id": scheme_id,
            "profile": SCHEME_VERSIONS[scheme_id],
            "public_key_hex": public_key.hex(),
            "message_hex": message.hex(),
            "signature_hex": signature.hex(),
        })
        try:
            proc.stdin.write(req + "\n")
            proc.stdin.flush()
            line = proc.stdout.readline()
            if not line:
                return "unsupported"
            resp = json.loads(line)
            status = resp.get("status")
            if status in ("valid", "invalid", "unsupported"):
                return status
            return "unsupported"
        except Exception:
            return "unsupported"
