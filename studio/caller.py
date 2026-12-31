"""Who is calling, as this server knows it. Nothing here is read from tool arguments or free headers."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json


@dataclass(frozen=True)
class Caller:
    """``local`` is true only for the person at a Studio that listens on loopback."""
    principal: str
    local: bool = False


LOCAL = Caller("local", True)


def signed_in(claims: dict) -> Caller:
    """The caller of a verified access token: issuer and subject together, as a hash that does not show the account."""
    pair = [claims["iss"], claims["sub"]]
    if not all(type(v) is str and v for v in pair):
        raise ValueError("The access token names no caller.")
    return Caller("oauth:" + hashlib.sha256(json.dumps(pair).encode()).hexdigest())


class NotAllowed(ValueError):
    """The caller may not use this. The message is safe to return."""


def require_local(caller: Caller | None, what: str) -> Caller:
    if type(caller) is not Caller or not caller.local:
        raise NotAllowed(what + " runs only on a local Studio. It is off on the hosted server.")
    return caller


def strict_object(pairs):
    """For ``json.loads(object_pairs_hook=...)``: a repeated key is refused, not overwritten."""
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"Duplicate JSON key refused: {key[:64]!r}")
        out[key] = value
    return out
