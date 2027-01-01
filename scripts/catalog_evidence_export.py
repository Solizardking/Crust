#!/usr/bin/env python3
"""Build and verify deterministic, offline catalog-evidence exports.

This format is intentionally separate from Crust's execution evidence records.
It describes fictional catalog labels and their public source citations only.
The implementation uses the Python standard library and never accesses a network.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


FORMAT = "crust.catalog-evidence/v1"
MANIFEST_FORMAT = "crust.catalog-evidence-manifest/v1"
PAYLOAD_FILENAME = "catalog-evidence.json"
MANIFEST_FILENAME = "manifest.json"
HEX_40 = re.compile(r"^[0-9a-f]{40}$")
HEX_64 = re.compile(r"^[0-9a-f]{64}$")
IDENTIFIER = re.compile(r"^[A-Z][A-Z0-9-]{2,63}$")
LOCATOR_MAX_LENGTH = 140
LOCATOR = re.compile(r"^(?:lines? [1-9][0-9]*(?:-[1-9][0-9]*)?|section \S.{0,131})$")
CATEGORIES = {"documentation", "specification", "tooling", "research"}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-finite JSON number is not allowed: {value}")


def load_json_bytes(raw: bytes, label: str) -> Any:
    try:
        decoded = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label}: input is not valid UTF-8") from exc
    if decoded.startswith("\ufeff"):
        raise ValueError(f"{label}: UTF-8 BOM is not allowed")
    try:
        return json.loads(
            decoded,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label}: invalid JSON at line {exc.lineno}, column {exc.colno}") from exc


def canonical_json_bytes(value: Any) -> bytes:
    """Encode the normalized data using stable keys, indentation and UTF-8."""
    try:
        text = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            indent=2,
            separators=(",", ": "),
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"cannot encode canonical JSON: {exc}") from exc
    return text.encode("utf-8") + b"\n"


def _exact_keys(value: dict[str, Any], required: set[str], path: str) -> None:
    actual = set(value)
    missing = sorted(required - actual)
    extra = sorted(actual - required)
    if missing or extra:
        details = []
        if missing:
            details.append("missing " + ", ".join(missing))
        if extra:
            details.append("unexpected " + ", ".join(extra))
        raise ValueError(f"{path}: " + "; ".join(details))


def _text(value: Any, path: str, maximum: int) -> None:
    if not isinstance(value, str):
        raise ValueError(f"{path}: expected a string")
    if not value or value != value.strip() or len(value) > maximum:
        raise ValueError(f"{path}: must be non-empty, trimmed and at most {maximum} characters")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError(f"{path}: control characters are not allowed")


def _validate_citation(citation: Any, path: str) -> dict[str, str]:
    keys = {"source_id", "title", "url", "revision", "sha256", "locator"}
    if not isinstance(citation, dict):
        raise ValueError(f"{path}: expected an object")
    _exact_keys(citation, keys, path)
    _text(citation["source_id"], f"{path}.source_id", 64)
    if not IDENTIFIER.fullmatch(citation["source_id"]):
        raise ValueError(f"{path}.source_id: expected an uppercase stable identifier")
    _text(citation["title"], f"{path}.title", 200)
    _text(citation["url"], f"{path}.url", 2048)
    if any(char.isspace() for char in citation["url"]):
        raise ValueError(f"{path}.url: whitespace must be percent-encoded")
    _text(citation["revision"], f"{path}.revision", 40)
    if not HEX_40.fullmatch(citation["revision"]):
        raise ValueError(f"{path}.revision: expected a full lowercase 40-character Git commit")
    parts = urlsplit(citation["url"])
    if (
        parts.scheme != "https"
        or parts.netloc != "github.com"
        or parts.username is not None
        or parts.password is not None
        or "?" in citation["url"]
        or "#" in citation["url"]
        or parts.query
        or parts.fragment
    ):
        raise ValueError(f"{path}.url: expected an HTTPS GitHub source URL without credentials, query or fragment")
    raw_path_segments = parts.path.split("/")
    if (
        len(raw_path_segments) < 6
        or raw_path_segments[0] != ""
        or any(not segment for segment in raw_path_segments[1:])
    ):
        raise ValueError(f"{path}.url: empty GitHub path segments are not allowed")
    path_segments = raw_path_segments[1:]
    if path_segments[2] not in {"blob", "tree"} or path_segments[3] != citation["revision"]:
        raise ValueError(f"{path}.url: URL must pin the exact revision in its /blob/<revision>/ or /tree/<revision>/ path")
    _text(citation["sha256"], f"{path}.sha256", 64)
    if not HEX_64.fullmatch(citation["sha256"]):
        raise ValueError(f"{path}.sha256: expected a full lowercase SHA-256 digest")
    locator = citation["locator"]
    _text(locator, f"{path}.locator", LOCATOR_MAX_LENGTH)
    if not LOCATOR.fullmatch(locator):
        raise ValueError(f"{path}.locator: use a precise 'line(s) N[-M]' or 'section ...' locator")
    line_range = re.fullmatch(r"lines? ([1-9][0-9]*)(?:-([1-9][0-9]*))?", locator)
    if line_range and line_range.group(2) and int(line_range.group(2)) < int(line_range.group(1)):
        raise ValueError(f"{path}.locator: line-range end must not precede its start")
    return citation


def validate_document(document: Any) -> None:
    """Validate structure plus cross-field and array-wide semantic invariants.

    JSON Schema describes the individual fields, but cannot portably assert that
    a citation URL embeds the same revision as its sibling ``revision`` field,
    or that label/source identifiers are unique across their containing arrays.
    Those invariants are enforced here for every export.
    """
    if not isinstance(document, dict):
        raise ValueError("document: expected an object")
    _exact_keys(document, {"format", "records"}, "document")
    if document["format"] != FORMAT:
        raise ValueError(f"document.format: expected {FORMAT}")
    records = document["records"]
    if not isinstance(records, list) or not 1 <= len(records) <= 50:
        raise ValueError("document.records: expected an array containing 1 to 50 records")

    seen_labels: set[str] = set()
    seen_sources: set[str] = set()
    for record_index, record in enumerate(records):
        path = f"document.records[{record_index}]"
        if not isinstance(record, dict):
            raise ValueError(f"{path}: expected an object")
        _exact_keys(record, {"label_id", "label", "category", "summary", "citations", "notes"}, path)
        _text(record["label_id"], f"{path}.label_id", 64)
        if not IDENTIFIER.fullmatch(record["label_id"]):
            raise ValueError(f"{path}.label_id: expected an uppercase stable identifier")
        if record["label_id"] in seen_labels:
            raise ValueError(f"{path}.label_id: duplicate label identifier")
        seen_labels.add(record["label_id"])
        _text(record["label"], f"{path}.label", 120)
        if not isinstance(record["category"], str) or record["category"] not in CATEGORIES:
            raise ValueError(f"{path}.category: expected one of {', '.join(sorted(CATEGORIES))}")
        _text(record["summary"], f"{path}.summary", 512)

        citations = record["citations"]
        if not isinstance(citations, list) or not 1 <= len(citations) <= 8:
            raise ValueError(f"{path}.citations: expected an array containing 1 to 8 citations")
        for citation_index, citation in enumerate(citations):
            citation_path = f"{path}.citations[{citation_index}]"
            checked = _validate_citation(citation, citation_path)
            source_id = checked["source_id"]
            if source_id in seen_sources:
                raise ValueError(f"{citation_path}.source_id: source identifiers must be unique in an export")
            seen_sources.add(source_id)

        notes = record["notes"]
        if not isinstance(notes, list) or len(notes) > 8:
            raise ValueError(f"{path}.notes: expected an array containing at most 8 notes")
        for note_index, note in enumerate(notes):
            _text(note, f"{path}.notes[{note_index}]", 240)


def normalize_document(document: dict[str, Any]) -> dict[str, Any]:
    """Return a detached copy with stable record and citation ordering."""
    validate_document(document)
    records = []
    for record in document["records"]:
        normalized = dict(record)
        normalized["citations"] = sorted(record["citations"], key=lambda item: item["source_id"])
        normalized["notes"] = list(record["notes"])
        records.append(normalized)
    return {"format": FORMAT, "records": sorted(records, key=lambda item: item["label_id"])}


def build_manifest(document: dict[str, Any], payload_bytes: bytes) -> dict[str, Any]:
    citations = [citation for record in document["records"] for citation in record["citations"]]
    sources = [
        {
            "source_id": citation["source_id"],
            "title": citation["title"],
            "url": citation["url"],
            "revision": citation["revision"],
            "sha256": citation["sha256"],
            "locator": citation["locator"],
        }
        for citation in sorted(citations, key=lambda item: item["source_id"])
    ]
    return {
        "format": MANIFEST_FORMAT,
        "payload": {
            "file": PAYLOAD_FILENAME,
            "sha256": hashlib.sha256(payload_bytes).hexdigest(),
            "bytes": len(payload_bytes),
        },
        "record_count": len(document["records"]),
        "source_count": len(sources),
        "sources": sources,
    }


def export_document(document: dict[str, Any], output_dir: Path) -> tuple[bytes, bytes]:
    normalized = normalize_document(document)
    payload_bytes = canonical_json_bytes(normalized)
    manifest_bytes = canonical_json_bytes(build_manifest(normalized, payload_bytes))
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / PAYLOAD_FILENAME).write_bytes(payload_bytes)
    (output_dir / MANIFEST_FILENAME).write_bytes(manifest_bytes)
    return payload_bytes, manifest_bytes


def verify_export(payload_path: Path, manifest_path: Path) -> dict[str, Any]:
    if payload_path.name != PAYLOAD_FILENAME or manifest_path.name != MANIFEST_FILENAME:
        raise ValueError(f"expected files named {PAYLOAD_FILENAME} and {MANIFEST_FILENAME}")
    payload_bytes = payload_path.read_bytes()
    manifest_bytes = manifest_path.read_bytes()
    document = load_json_bytes(payload_bytes, str(payload_path))
    manifest = load_json_bytes(manifest_bytes, str(manifest_path))
    normalized = normalize_document(document)
    expected_payload = canonical_json_bytes(normalized)
    if payload_bytes != expected_payload:
        raise ValueError("payload is valid JSON but is not in canonical export form")
    expected_manifest = build_manifest(normalized, payload_bytes)
    if manifest != expected_manifest:
        raise ValueError("manifest does not match the payload contents, source pins or checksums")
    if manifest_bytes != canonical_json_bytes(expected_manifest):
        raise ValueError("manifest is valid JSON but is not in canonical form")
    return {
        "record_count": manifest["record_count"],
        "source_count": manifest["source_count"],
        "payload_sha256": manifest["payload"]["sha256"],
        "payload_bytes": manifest["payload"]["bytes"],
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build or verify deterministic offline catalog-evidence exports.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    export_parser = subparsers.add_parser("export", help="validate, normalize and export an input JSON document")
    export_parser.add_argument("--input", required=True, type=Path, help="path to the input JSON document")
    export_parser.add_argument("--out-dir", required=True, type=Path, help="directory for the payload and manifest")
    verify_parser = subparsers.add_parser("verify", help="verify canonical payload bytes and manifest checksums")
    verify_parser.add_argument("--payload", required=True, type=Path, help="path to catalog-evidence.json")
    verify_parser.add_argument("--manifest", required=True, type=Path, help="path to manifest.json")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "export":
            document = load_json_bytes(args.input.read_bytes(), str(args.input))
            payload, manifest = export_document(document, args.out_dir)
            result = verify_export(args.out_dir / PAYLOAD_FILENAME, args.out_dir / MANIFEST_FILENAME)
            print(
                f"exported {result['record_count']} records and {result['source_count']} sources; "
                f"payload sha256={result['payload_sha256']} ({len(payload)} bytes); "
                f"manifest={args.out_dir / MANIFEST_FILENAME} ({len(manifest)} bytes)"
            )
            return 0
        result = verify_export(args.payload, args.manifest)
        print(
            f"verified {result['record_count']} records and {result['source_count']} sources; "
            f"payload sha256={result['payload_sha256']} ({result['payload_bytes']} bytes)"
        )
        return 0
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
