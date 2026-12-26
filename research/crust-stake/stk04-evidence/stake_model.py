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
