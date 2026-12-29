#!/usr/bin/env python3
"""Crust P0 compiler: native syntax -> typed policy -> Lean declarations."""
import argparse
from dataclasses import dataclass
import re
from pathlib import Path

from adapters import (
    AdapterRequest, Boundary, Encryption, Finality, FinalityRequirement,
    Mode, PqSignature, Target, UnsupportedProtection, negotiate,
)

KEYWORDS = {"policy", "chain", "asset", "amount", "recipient", "finality", "bind",
            "solana", "edgenet", "sol", "lamports", "quote", "finalized", "request",
            "pq_signature", "encryption", "boundary", "none", "pq_required",
            "aead_required", "pq_aead_required", "public_fixture", "isolated"}
GRAMMAR = re.compile(r"""
  policy\s+([a-z][a-z0-9_]{0,63})\s*\{
  \s*chain\s+solana\.edgenet\s*;
  \s*asset\s+sol\s*;
  \s*amount\s+([1-9][0-9]{0,19})\s+lamports\s*;
  \s*recipient\s+quote\s*;
  \s*finality\s+finalized\s*;
  \s*pq_signature\s+(none|pq_required)\s*;
  \s*encryption\s+(none|aead_required|pq_aead_required)\s*;
  \s*boundary\s+(public_fixture|isolated)\s*;
  \s*bind\s+request\s*;\s*\}
""", re.VERBOSE | re.ASCII)


@dataclass(frozen=True)
class Policy:
    name: str
    lamports: int
    protections: AdapterRequest


def parse_policy(source):
    match = GRAMMAR.fullmatch(source.strip()) if len(source) <= 4096 else None
    if not match:
        raise ValueError("Expected an explicit P0 EdgeNet policy including all protection fields.")
    name, amount, pq, encryption, boundary = match.groups()
    amount = int(amount)
    if name in KEYWORDS or amount > (2**64 - 1):
        raise ValueError("Reserved name or lamports out of range.")
    return Policy(name, amount, AdapterRequest(
        Target.SOLANA_EDGENET, Mode.FIXTURE,
        FinalityRequirement(Finality.SOLANA_FINALIZED),
        PqSignature(pq), Encryption(encryption), Boundary(boundary),
    ))


def parse(source):
    """P0 tuple API for the portable IR; reject unrepresentable protections."""
    policy = parse_policy(source)
    negotiate(policy.protections)
    return policy.name, policy.lamports


def emit(source):
    policy = parse_policy(source)
    # Unsupported requirements are never removed to obtain an executable policy.
    negotiate(policy.protections)
    name, amount = policy.name, policy.lamports
    return (f"import Receipt\nimport Protection\n\n"
            f"def protection_{name} : Crust.Interop.Request := "
            f"⟨.solanaEdgeNet, .fixture, .solanaFinalized, .none, .none, .publicFixture⟩\n"
            f"example : Crust.Interop.selectable protection_{name} := by decide\n"
            f"def policy_{name} : Crust.Policy := ⟨{amount}⟩\n"
            f"example : Crust.permits policy_{name} 41 5 "
            f"⟨.edgeNet, 41, 5, {amount}, true⟩ := by decide\n"
            f"example : ¬ Crust.permits policy_{name} 42 5 "
            f"⟨.edgeNet, 41, 5, {amount}, true⟩ := by decide\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    args = p.parse_args()
    try:
        print(emit(args.source.read_text()), end="")
    except (ValueError, OSError, UnsupportedProtection) as e:
        p.exit(1, f"crust: {e}\n")


if __name__ == "__main__":
    main()
