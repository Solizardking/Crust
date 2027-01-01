#!/usr/bin/env python3
"""
Independent Python model of the Crust stake_model instructions.
Used as an oracle for boundary fixture testing.

Implements the same semantics as research/crust-stake/stake_model.crust:
  - open(record, owner, total): initialize with delegated=0
  - delegate_units(record, owner, units): add units to delegated
  - release_units(record, owner, units): subtract units from delegated

Error codes match stake_model.idl.json:
  6000: owner != record.owner (open's implicit check — n/a for open)
  6001: units <= 0 (delegate)
  6002: units > total - delegated (delegate)
  6003: owner != record.owner (release)
  6004: units <= 0 (release)
  6005: units > delegated (release)
"""

from dataclasses import dataclass
from typing import Optional, Tuple

# Shared fixture owner: the 32-byte account key the ELF sees (verify/abi.py
# ACCOUNT_KEY0=43, account index 1).  Both harnesses import this so the
# fixtures are byte-for-byte identical on the Python and ELF sides.
ACCOUNT_KEY0 = 43
OWNER_KEY_BYTES = bytes([ACCOUNT_KEY0 + 1]) * 32  # account 1 key
OWNER_INT = int.from_bytes(OWNER_KEY_BYTES, "little")


@dataclass
class StakeRecord:
    owner: int  # pubkey as integer for simplicity
    total: int
    delegated: int


class ErrorCodes:
    OWNER_MISMATCH = 6000
    UNITS_NOT_POSITIVE_DELEGATE = 6001
    EXCEEDS_REMAINING = 6002
    OWNER_MISMATCH_RELEASE = 6003
    UNITS_NOT_POSITIVE_RELEASE = 6004
    EXCEEDS_DELEGATED = 6005


def open_record(owner: int, total: int) -> Tuple[Optional[StakeRecord], Optional[int]]:
    """Initialize a new StakeRecord. Returns (record, error_code)."""
    # open always succeeds in the model (no require checks on inputs)
    # ensure record.delegated == 0 is an invariant, not a check
    record = StakeRecord(owner=owner, total=total, delegated=0)
    return record, None


def delegate_units(
    record: StakeRecord, owner: int, units: int
) -> Tuple[Optional[StakeRecord], Optional[int]]:
    """
    Delegate units to the record.
    Returns (new_record, error_code). On error, state is unchanged.
    """
    # require owner == record.owner
    if owner != record.owner:
        return None, ErrorCodes.OWNER_MISMATCH

    # require units > 0
    if units <= 0:
        return None, ErrorCodes.UNITS_NOT_POSITIVE_DELEGATE

    # require units <= record.total - record.delegated
    remaining = record.total - record.delegated
    if units > remaining:
        return None, ErrorCodes.EXCEEDS_REMAINING

    # Apply the mutation
    new_record = StakeRecord(
        owner=record.owner,
        total=record.total,
        delegated=record.delegated + units,
    )
    return new_record, None


def release_units(
    record: StakeRecord, owner: int, units: int
) -> Tuple[Optional[StakeRecord], Optional[int]]:
    """
    Release units from the record.
    Returns (new_record, error_code). On error, state is unchanged.
    """
    # require owner == record.owner
    if owner != record.owner:
        return None, ErrorCodes.OWNER_MISMATCH_RELEASE

    # require units > 0
    if units <= 0:
        return None, ErrorCodes.UNITS_NOT_POSITIVE_RELEASE

    # require units <= record.delegated
    if units > record.delegated:
        return None, ErrorCodes.EXCEEDS_DELEGATED

    # Apply the mutation
    new_record = StakeRecord(
        owner=record.owner,
        total=record.total,
        delegated=record.delegated - units,
    )
    return new_record, None


# ---------------------------------------------------------------------------
# Shared fixture set (single source of truth for both harnesses)
# ---------------------------------------------------------------------------

def generate_fixtures() -> list:
    """The same 19 fixtures for the Python reference and the compiled ELF.

    Covers every ``require`` in stake_model.crust:
      6000 delegate owner mismatch, 6001 delegate units<=0,
      6002 delegate exceeds remaining,
      6003 release owner mismatch,  6004 release units<=0,
      6005 release exceeds delegated.
    """
    fixtures = []
    owner = OWNER_INT  # signer, identical on both sides
    other = int.from_bytes(bytes([ACCOUNT_KEY0 + 2]) * 32, "little")  # a different key

    # Boundary cases for open (open has no require; delegated stays 0)
    for total in [0, 1, 100, 1000, 2**64 - 1]:
        fixtures.append(dict(name=f"open_total_{total}", action="open",
                             owner=owner, record_owner=owner, total=total,
                             delegated=0, units=0, expected_error=None))

    # Delegate / release from various delegated states
    for delegated in [0, 1, 50, 99, 100]:
        if delegated < 100:
            fixtures.append(dict(name=f"delegate_from_{delegated}", action="delegate",
                                 owner=owner, record_owner=owner, total=100,
                                 delegated=delegated, units=1, expected_error=None))
        else:
            fixtures.append(dict(name=f"delegate_from_{delegated}_exceeds", action="delegate",
                                 owner=owner, record_owner=owner, total=100,
                                 delegated=delegated, units=1, expected_error=6002))
        if delegated > 0:
            fixtures.append(dict(name=f"release_from_{delegated}", action="release",
                                 owner=owner, record_owner=owner, total=100,
                                 delegated=delegated, units=1, expected_error=None))
        else:
            fixtures.append(dict(name=f"release_from_{delegated}_exceeds", action="release",
                                 owner=owner, record_owner=owner, total=100,
                                 delegated=delegated, units=1, expected_error=6005))

    # Owner-mismatch require paths (record owned by a different key)
    fixtures.append(dict(name="delegate_owner_mismatch", action="delegate",
                         owner=owner, record_owner=other, total=100,
                         delegated=50, units=1, expected_error=6000))
    fixtures.append(dict(name="release_owner_mismatch", action="release",
                         owner=owner, record_owner=other, total=100,
                         delegated=50, units=1, expected_error=6003))

    # units <= 0 require paths
    fixtures.append(dict(name="delegate_units_zero", action="delegate",
                         owner=owner, record_owner=owner, total=100,
                         delegated=50, units=0, expected_error=6001))
    fixtures.append(dict(name="release_units_zero", action="release",
                         owner=owner, record_owner=owner, total=100,
                         delegated=50, units=0, expected_error=6004))

    return fixtures
