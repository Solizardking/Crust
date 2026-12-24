"""Adapt Rootbit ``rootbit-abi-1`` JSON into the Crust ABI manifest.

Rootbit emits a packed layout: instruction bytes are the declared inputs
at their offsets, and account data is the declared fields with no Anchor
discriminator. This module validates that layout and converts it into
``crust/anchor-abi/v1`` so ``crust idl-export`` and ``crust client-gen``
can consume the file directly. Native Rootbit packing is preserved on
the converted manifest (``wire.instructionDiscriminator`` is false).
"""
from __future__ import annotations

import re
from typing import Any

from .anchor_idl import (
    DISCRIMINATOR_LEN,
    AnchorIdlError,
    account_discriminator,
    instruction_discriminator,
)

ROOTBIT_ABI_FORMAT = "rootbit-abi-1"
ROOTBIT_PROFILE_ADAPTER = "adapter"
ROOTBIT_PROFILE_ABI10 = "abi-1.0"

_ABI10_TOP_KEYS = {"format", "program", "instructionBytes", "inputs", "accounts", "pdas", "errors"}
_ABI10_FIELD_KEYS = {"name", "offset", "type"}
_ABI10_ACCOUNT_KEYS = {"name", "signer", "writable", "address", "fields", "size", "flags"}
_ABI10_TYPES = {"u8": 1, "u64": 8, "pubkey": 32}
_ABI10_FLAGS = {"signer", "mut", "owned"}
_ABI10_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ABI10_REQUIRED = {"format", "program", "instructionBytes", "inputs", "accounts"}

_TYPE_SIZES = {
    "bool": 1,
    "u8": 1, "i8": 1,
    "u16": 2, "i16": 2,
    "u32": 4, "i32": 4,
    "u64": 8, "i64": 8,
    "u128": 16, "i128": 16,
    "pubkey": 32, "publicKey": 32,
}


def looks_like_rootbit_abi(data: dict) -> bool:
    return isinstance(data, dict) and data.get("format") == ROOTBIT_ABI_FORMAT


def _require_ident(name: Any, what: str) -> str:
    if not isinstance(name, str) or not name:
        raise AnchorIdlError(f"{what} must be a non-empty string")
    if not name.replace("_", "").isalnum() or name[0].isdigit():
        raise AnchorIdlError(f"{what} {name!r} is not an identifier")
    return name


def _type_size(type_name: Any, what: str) -> int:
    if not isinstance(type_name, str) or type_name not in _TYPE_SIZES:
        raise AnchorIdlError(f"{what} has unsupported type {type_name!r}")
    return _TYPE_SIZES[type_name]


def _disc_entry(raw: bytes) -> dict:
    return {
        "bytes": list(raw),
        "hex": raw.hex(),
        "u64": int.from_bytes(raw, "little"),
    }


def _layout_fields(fields: Any, size: int | None, what: str) -> list[dict]:
    if fields is None:
        fields = []
    if not isinstance(fields, list):
        raise AnchorIdlError(f"{what} fields must be a list")
    out = []
    seen = set()
    for index, field in enumerate(fields):
        if not isinstance(field, dict):
            raise AnchorIdlError(f"{what} field {index} must be an object")
        name = _require_ident(field.get("name"), f"{what} field")
        if name in seen:
            raise AnchorIdlError(f"{what} repeats field {name!r}")
        seen.add(name)
        type_name = field.get("type")
        width = _type_size(type_name, f"{what}.{name}")
        offset = field.get("offset")
        if not isinstance(offset, int) or offset < 0:
            raise AnchorIdlError(f"{what}.{name} needs a non-negative offset")
        if size is not None and offset + width > size:
            raise AnchorIdlError(
                f"{what}.{name} at offset {offset} exceeds size {size}")
        out.append({
            "name": name,
            "type": "pubkey" if type_name == "publicKey" else type_name,
            "offset": offset,
            "bytes": width,
            "variable": False,
        })
    out.sort(key=lambda item: (item["offset"], item["name"]))
    return out


def normalize_rootbit_profile(profile: str | None) -> str:
    value = (profile or ROOTBIT_PROFILE_ADAPTER).strip().lower()
    if value in (ROOTBIT_PROFILE_ADAPTER, "auto", "default"):
        return ROOTBIT_PROFILE_ADAPTER
    if value in (ROOTBIT_PROFILE_ABI10, "abi-1", "abi10"):
        return ROOTBIT_PROFILE_ABI10
    raise AnchorIdlError(
        f"unknown rootbit-abi-1 profile {profile!r}; use adapter or abi-1.0")


def _abi10_ident(value: Any, what: str) -> str:
    if not isinstance(value, str) or not _ABI10_IDENT.fullmatch(value):
        raise AnchorIdlError(f"{what} {value!r} is not an ASCII identifier")
    return value


def _abi10_field(item: Any, what: str) -> dict:
    if not isinstance(item, dict):
        raise AnchorIdlError(f"{what} must be an object")
    extra = set(item) - _ABI10_FIELD_KEYS
    if extra:
        raise AnchorIdlError(f"{what} has unknown key {sorted(extra)[0]!r}")
    for key in ("name", "offset", "type"):
        if key not in item:
            raise AnchorIdlError(f"{what} is missing {key!r}")
    name = _abi10_ident(item["name"], f"{what} name")
    offset = item["offset"]
    if type(offset) is not int or offset < 0:
        raise AnchorIdlError(f"{what} offset must be a non-negative integer")
    type_name = item["type"]
    if not isinstance(type_name, str) or type_name not in _ABI10_TYPES:
        raise AnchorIdlError(f"{what} has unsupported ABI 1.0 type {type_name!r}")
    width = _ABI10_TYPES[type_name]
    return {"name": name, "type": type_name, "offset": offset,
            "bytes": width, "variable": False}


def _validate_rootbit_abi_1_0(data: dict) -> dict:
    if not isinstance(data, dict):
        raise AnchorIdlError("rootbit-abi-1 manifest must be a JSON object")
    extra = set(data) - _ABI10_TOP_KEYS
    if extra:
        raise AnchorIdlError(f"unknown top-level key {sorted(extra)[0]!r}")
    missing = _ABI10_REQUIRED - set(data)
    if missing:
        raise AnchorIdlError(f"missing required top-level key {sorted(missing)[0]!r}")
    if data.get("format") != ROOTBIT_ABI_FORMAT:
        raise AnchorIdlError(f"ABI format must be {ROOTBIT_ABI_FORMAT}")
    program = _abi10_ident(data["program"], "program")
    instruction_bytes = data["instructionBytes"]
    if type(instruction_bytes) is not int or not (0 <= instruction_bytes <= 32767):
        raise AnchorIdlError("instructionBytes must be an integer in 0..32767")
    pdas = data.get("pdas", [])
    if not isinstance(pdas, list) or pdas:
        raise AnchorIdlError("ABI 1.0 requires pdas to be empty")
    raw_errors = data.get("errors", {})
    if not isinstance(raw_errors, dict):
        raise AnchorIdlError("ABI 1.0 errors must be an object")
    errors: dict[str, int] = {}
    seen_codes: set[int] = set()
    for name, code in raw_errors.items():
        _abi10_ident(name, "error name")
        if type(code) is not int or not (16 <= code <= 2147483647):
            raise AnchorIdlError(f"error {name} code must be an integer in 16..2147483647")
        if code in seen_codes:
            raise AnchorIdlError(f"duplicate error code {code}")
        seen_codes.add(code)
        errors[name] = code
    raw_inputs = data["inputs"]
    if not isinstance(raw_inputs, list):
        raise AnchorIdlError("ABI 1.0 inputs must be an array")
    inputs: list[dict] = []
    input_names: set[str] = set()
    for index, item in enumerate(raw_inputs):
        parsed = _abi10_field(item, f"input {index}")
        if parsed["name"] in input_names:
            raise AnchorIdlError(f"duplicate input name {parsed['name']!r}")
        input_names.add(parsed["name"])
        inputs.append(parsed)
    end = 0
    for item in sorted(inputs, key=lambda field: field["offset"]):
        if item["offset"] < end:
            raise AnchorIdlError(f"input {item['name']!r} overlaps the previous input")
        end = item["offset"] + item["bytes"]
        if end > instruction_bytes:
            raise AnchorIdlError(
                f"input {item['name']!r} exceeds instructionBytes {instruction_bytes}")
    inputs.sort(key=lambda field: (field["offset"], field["name"]))
    raw_accounts = data["accounts"]
    if not isinstance(raw_accounts, list):
        raise AnchorIdlError("ABI 1.0 accounts must be an array")
    if len(raw_accounts) > 32:
        raise AnchorIdlError("ABI 1.0 allows at most 32 accounts")
    accounts: list[dict] = []
    account_names: set[str] = set()
    for index, account in enumerate(raw_accounts):
        what = f"account {index}"
        if not isinstance(account, dict):
            raise AnchorIdlError(f"{what} must be an object")
        extra = set(account) - _ABI10_ACCOUNT_KEYS
        if extra:
            raise AnchorIdlError(f"{what} has unknown key {sorted(extra)[0]!r}")
        for key in ("name", "signer", "writable"):
            if key not in account:
                raise AnchorIdlError(f"{what} is missing {key!r}")
        name = _abi10_ident(account["name"], "account name")
        if name in account_names:
            raise AnchorIdlError(f"duplicate account name {name!r}")
        if name in input_names:
            raise AnchorIdlError(f"account {name!r} shares a name with an input")
        account_names.add(name)
        signer = account["signer"]
        writable = account["writable"]
        if type(signer) is not bool or type(writable) is not bool:
            raise AnchorIdlError(f"account {name} signer/writable must be booleans")
        if "address" in account and account["address"] is not None:
            raise AnchorIdlError(f"account {name} address must be null")
        if "flags" in account:
            flags = account["flags"]
            if not isinstance(flags, list) or any(
                    not isinstance(flag, str) or flag not in _ABI10_FLAGS for flag in flags):
                raise AnchorIdlError(f"account {name} flags must use signer, mut or owned")
            if len(set(flags)) != len(flags):
                raise AnchorIdlError(f"account {name} repeats a flag")
            if ("mut" in flags) != writable or ("signer" in flags) != signer:
                raise AnchorIdlError(f"account {name} flags disagree with signer/writable")
        else:
            flags = []
        size_present = "size" in account
        size = account.get("size")
        if size_present and size is not None and (
                type(size) is not int or not (0 <= size <= 32767)):
            raise AnchorIdlError(f"account {name} size must be null or an integer in 0..32767")
        raw_fields = account.get("fields", [])
        if not isinstance(raw_fields, list):
            raise AnchorIdlError(f"account {name} fields must be an array")
        fields: list[dict] = []
        field_names: set[str] = set()
        for field_index, raw_field in enumerate(raw_fields):
            parsed = _abi10_field(raw_field, f"account {name} field {field_index}")
            if parsed["name"] in field_names:
                raise AnchorIdlError(f"account {name} repeats field {parsed['name']!r}")
            if parsed["name"] in ("owner", "key"):
                raise AnchorIdlError(
                    f"account {name} field {parsed['name']!r} is reserved in ABI 1.0")
            field_names.add(parsed["name"])
            fields.append(parsed)
        field_end = 0
        for field_item in sorted(fields, key=lambda field: field["offset"]):
            if field_item["offset"] < field_end:
                raise AnchorIdlError(f"account {name} fields overlap")
            field_end = field_item["offset"] + field_item["bytes"]
        if fields:
            if type(size) is not int or field_end > size:
                raise AnchorIdlError(
                    f"account {name} fields exceed its declared size")
        elif size_present and size not in (None, 0):
            raise AnchorIdlError(
                f"account {name} has no fields and must use size null or 0")
        fields.sort(key=lambda field: (field["offset"], field["name"]))
        accounts.append({
            "name": name,
            "signer": signer,
            "writable": writable,
            "flags": list(flags),
            "address": None,
            "size": size,
            "fields": fields,
        })
    return {
        "format": ROOTBIT_ABI_FORMAT,
        "program": program,
        "accounts": accounts,
        "inputs": inputs,
        "instructionBytes": instruction_bytes,
        "pdas": [],
        "errors": errors,
    }


def validate_rootbit_abi(data: dict, profile: str = ROOTBIT_PROFILE_ADAPTER) -> dict:
    if normalize_rootbit_profile(profile) == ROOTBIT_PROFILE_ABI10:
        return _validate_rootbit_abi_1_0(data)
    if not looks_like_rootbit_abi(data):
        raise AnchorIdlError(f"ABI format must be {ROOTBIT_ABI_FORMAT}")
    program = _require_ident(data.get("program"), "program")
    accounts = data.get("accounts")
    inputs = data.get("inputs")
    if not isinstance(accounts, list) or not accounts:
        raise AnchorIdlError("rootbit-abi-1 must declare a non-empty accounts array")
    if not isinstance(inputs, list):
        raise AnchorIdlError("rootbit-abi-1 must declare an inputs array")
    parsed_accounts = []
    seen_accounts = set()
    for index, account in enumerate(accounts):
        if not isinstance(account, dict):
            raise AnchorIdlError(f"account {index} must be an object")
        name = _require_ident(account.get("name"), "account")
        if name in seen_accounts:
            raise AnchorIdlError(f"duplicate account {name!r}")
        seen_accounts.add(name)
        size = account.get("size")
        if size is not None and (not isinstance(size, int) or size < 0):
            raise AnchorIdlError(f"account {name} size must be a non-negative integer")
        flags = account.get("flags") or []
        if not isinstance(flags, list) or not all(isinstance(flag, str) for flag in flags):
            raise AnchorIdlError(f"account {name} flags must be a list of strings")
        signer = bool(account.get("signer", "signer" in flags))
        writable = bool(account.get("writable", "mut" in flags or "writable" in flags))
        parsed_accounts.append({
            "name": name,
            "signer": signer,
            "writable": writable,
            "flags": list(flags),
            "address": account.get("address"),
            "size": size,
            "fields": _layout_fields(account.get("fields"), size, f"account {name}"),
        })
    parsed_inputs = _layout_fields(inputs, data.get("instructionBytes"), "inputs")
    instruction_bytes = data.get("instructionBytes")
    if instruction_bytes is None:
        if parsed_inputs:
            last = parsed_inputs[-1]
            instruction_bytes = last["offset"] + last["bytes"]
        else:
            instruction_bytes = 0
    if not isinstance(instruction_bytes, int) or instruction_bytes < 0:
        raise AnchorIdlError("instructionBytes must be a non-negative integer")
    for item in parsed_inputs:
        if item["offset"] + item["bytes"] > instruction_bytes:
            raise AnchorIdlError(
                f"input {item['name']} exceeds instructionBytes {instruction_bytes}")
    return {
        "format": ROOTBIT_ABI_FORMAT,
        "program": program,
        "accounts": parsed_accounts,
        "inputs": parsed_inputs,
        "instructionBytes": instruction_bytes,
        "pdas": data.get("pdas") or [],
        "errors": data.get("errors") or {},
    }


def rootbit_abi_to_manifest(data: dict, profile: str = ROOTBIT_PROFILE_ADAPTER) -> dict:
    """Convert a validated ``rootbit-abi-1`` object into ``crust/anchor-abi/v1``."""
    abi = validate_rootbit_abi(data, profile=profile)
    program = abi["program"]
    ix_name = program
    ix_disc = instruction_discriminator(ix_name)
    accounts = []
    ix_accounts = []
    for account in abi["accounts"]:
        acc_disc = account_discriminator(account["name"])
        accounts.append({
            "name": account["name"],
            "kind": "struct",
            "bytes": account["size"],
            "variable": False,
            "discriminator": _disc_entry(acc_disc),
            "fields": account["fields"],
            "signer": account["signer"],
            "writable": account["writable"],
            "flags": account["flags"],
            "rootbitSize": account["size"],
        })
        ix_accounts.append({
            "name": account["name"],
            "isSigner": account["signer"],
            "isWritable": account["writable"],
            **({"address": account["address"]} if account.get("address") else {}),
        })
    args = []
    for item in abi["inputs"]:
        args.append({
            "name": item["name"],
            "type": item["type"],
            "offset": item["offset"],
            "bytes": item["bytes"],
            "variable": False,
        })
    errors = []
    raw_errors = abi.get("errors") or {}
    if isinstance(raw_errors, dict):
        for name, code in raw_errors.items():
            if isinstance(code, int):
                errors.append({"name": str(name), "code": code, "msg": str(name)})
    elif isinstance(raw_errors, list):
        for index, item in enumerate(raw_errors):
            if isinstance(item, dict) and "name" in item:
                errors.append({
                    "name": item["name"],
                    "code": item.get("code", index),
                    "msg": item.get("msg") or item["name"],
                })
    return {
        "schema": "crust/anchor-abi/v1",
        "origin": ROOTBIT_ABI_FORMAT,
        "program": program,
        "version": "0.1.0",
        "address": None,
        "idlSpec": "rootbit-abi-1",
        "byteOrder": "little",
        "wire": {
            "instructionDiscriminator": False,
            "accountDiscriminator": False,
            "instructionBytes": abi["instructionBytes"],
        },
        "discriminator": {
            "bytes": DISCRIMINATOR_LEN,
            "instructionPrefix": "global:",
            "accountPrefix": "account:",
            "eventPrefix": "event:",
            "note": (
                "Anchor/Codama mapping only. Native Rootbit instruction data "
                "is packed inputs with no leading discriminator."
            ),
        },
        "customErrorOffset": 0,
        "instructions": [
            {
                "name": ix_name,
                "rustName": ix_name,
                "preimage": f"global:{ix_name}",
                "discriminator": _disc_entry(ix_disc),
                "bytes": abi["instructionBytes"],
                "accounts": ix_accounts,
                "args": args,
                "docs": [
                    "Mapped from rootbit-abi-1. Native Rootbit instruction "
                    "bytes are the packed inputs; there is no leading "
                    "Anchor discriminator.",
                ],
            }
        ],
        "accounts": accounts,
        "types": [],
        "events": [],
        "errors": errors,
        "pdas": abi.get("pdas") or [],
        "rootbit": abi,
    }


def is_rootbit_manifest(manifest: dict) -> bool:
    return (
        isinstance(manifest, dict)
        and (
            manifest.get("origin") == ROOTBIT_ABI_FORMAT
            or manifest.get("idlSpec") == ROOTBIT_ABI_FORMAT
            or (isinstance(manifest.get("wire"), dict)
                and manifest["wire"].get("instructionDiscriminator") is False)
        )
    )
