"""Crust P0 typed, fixture-only interoperability boundary.

Selections describe local capability availability, never trusted payment facts,
verified signatures, encrypted messages, or authorization to move funds.
"""
from dataclasses import dataclass
from enum import Enum


class Chain(str, Enum):
    BITCOIN = "bitcoin"
    SOLANA = "solana"
    ETHEREUM = "ethereum"
    ZCASH = "zcash"


class Target(str, Enum):
    BITCOIN_UTXO = "bitcoin.utxo"
    SOLANA_EDGENET = "solana.edgenet"
    ETHEREUM_EVM = "ethereum.evm"
    ZCASH_SAPLING = "zcash.sapling"

    @property
    def chain(self):
        return Chain(self.value.split(".", 1)[0])


class Mode(str, Enum):
    FIXTURE = "fixture"
    LIVE = "live"


class Finality(str, Enum):
    BITCOIN_DEPTH = "bitcoin_depth"
    SOLANA_FINALIZED = "solana_finalized"
    ETHEREUM_FINALIZED = "ethereum_finalized"
    ZCASH_DEPTH = "zcash_depth"


class PqSignature(str, Enum):
    NONE = "none"
    REQUIRED = "pq_required"


class Encryption(str, Enum):
    NONE = "none"
    AUTHENTICATED = "aead_required"
    PQ_AUTHENTICATED = "pq_aead_required"


class Boundary(str, Enum):
    PUBLIC_FIXTURE = "public_fixture"
    ISOLATED = "isolated"


FINALITY_FOR_TARGET = {
    Target.BITCOIN_UTXO: Finality.BITCOIN_DEPTH,
    Target.SOLANA_EDGENET: Finality.SOLANA_FINALIZED,
    Target.ETHEREUM_EVM: Finality.ETHEREUM_FINALIZED,
    Target.ZCASH_SAPLING: Finality.ZCASH_DEPTH,
}


@dataclass(frozen=True)
class FinalityRequirement:
    kind: Finality
    min_confirmations: int | None = None

    def __post_init__(self):
        if type(self.kind) is not Finality:
            raise ValueError("Unknown finality kind")
        depth = self.kind in (Finality.BITCOIN_DEPTH, Finality.ZCASH_DEPTH)
        if depth:
            if type(self.min_confirmations) is not int or self.min_confirmations <= 0:
                raise ValueError("Depth finality requires a positive confirmation count")
        elif self.min_confirmations is not None:
            raise ValueError("Confirmation depth cannot substitute for protocol finality")


@dataclass(frozen=True)
class AdapterRequest:
    target: Target
    mode: Mode
    finality: FinalityRequirement
    pq_signature: PqSignature
    encryption: Encryption
    boundary: Boundary

    def __post_init__(self):
        for value, expected in (
            (self.target, Target), (self.mode, Mode),
            (self.finality, FinalityRequirement),
            (self.pq_signature, PqSignature), (self.encryption, Encryption),
            (self.boundary, Boundary),
        ):
            if type(value) is not expected:
                raise ValueError("Unknown or untyped requirement")
        if self.finality.kind is not FINALITY_FOR_TARGET[self.target]:
            raise ValueError("Finality is not valid for requested target")


@dataclass(frozen=True)
class AdapterSelection:
    profile: str
    request: AdapterRequest


class UnsupportedProtection(NotImplementedError):
    """No exact adapter capability exists; callers must not downgrade."""


def negotiate(request: AdapterRequest) -> AdapterSelection:
    """Select exactly the one enabled capability combination or reject."""
    if type(request) is not AdapterRequest:
        raise ValueError("Expected a typed adapter request")
    if request.mode is not Mode.FIXTURE:
        raise UnsupportedProtection("Live adapters disabled")
    if request.pq_signature is not PqSignature.NONE:
        raise UnsupportedProtection("PQ signatures unavailable")
    if request.encryption is not Encryption.NONE:
        raise UnsupportedProtection("Encryption unavailable")
    if request.boundary is not Boundary.PUBLIC_FIXTURE:
        raise UnsupportedProtection("Isolated boundary unavailable")
    if request.target is not Target.SOLANA_EDGENET:
        raise UnsupportedProtection("Target has fixture vocabulary only")
    # Construction validates the finality kind; no implicit conversion.
    return AdapterSelection("solana.edgenet.fixture", request)
