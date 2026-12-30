# Deterministic catalog evidence export v1

This contribution defines a small, versioned **offline export format for fictional catalog evidence labels and public source citations only**. It is deliberately separate from `solana-evidence/v1` and from the existing public evidence catalog. It does not represent a product rating, market signal, financial calculation, execution receipt, verification result, or authorization.

## Files

- `catalog-evidence-v1.schema.json` defines the label and citation envelope.
- `catalog-evidence-manifest-v1.schema.json` defines the checksum and source-pin manifest.
- `fixtures/input.json` contains two synthetic labels and three public source citations pinned to one full Git commit.
- `../../scripts/catalog_evidence_export.py` validates, normalizes, exports, and verifies the files using only the Python standard library.
- `../../tests/test_catalog_evidence_export.py` exercises ordering, validation, checksums, tamper detection, and offline behavior.

## Reproduce an export

Run from the repository root with Python 3.10 or newer:

```sh
python scripts/catalog_evidence_export.py export \
  --input evidence/catalog-export/fixtures/input.json \
  --out-dir /tmp/crust-catalog-export

python scripts/catalog_evidence_export.py verify \
  --payload /tmp/crust-catalog-export/catalog-evidence.json \
  --manifest /tmp/crust-catalog-export/manifest.json
```

The exporter sorts records by `label_id`, citations by `source_id`, and JSON object keys lexicographically. It emits UTF-8, two-space-indented JSON with one trailing newline. The payload SHA-256 covers the exact payload file bytes, including that newline. Re-exporting the same logical input produces byte-identical payload and manifest files regardless of record or citation input order; note order within a record is preserved.

## Source pin semantics

Every citation includes a full 40-character lowercase Git commit, a GitHub `/blob/<commit>/...` or `/tree/<commit>/...` URL containing that same revision, a SHA-256 digest for the referenced source file bytes, and a narrow line or section locator. The manifest repeats those pins in stable order. The exporter does **not** fetch URLs or independently retrieve source files: source-file digests are supplied citation metadata and must be checked against the cited revision by a reviewer. The payload checksum, by contrast, is computed and verified locally by the tool.

## Deliberate limits

- Input is synthetic catalog metadata; fixtures must not contain customer, account, wallet, transaction, or other live records.
- Only HTTPS GitHub source links with a full commit pin are accepted by v1.
- No network, API, database, signing, wallet, deployment, trading, market-data, or financial-calculation code exists in this utility.
- Unknown fields, duplicate JSON keys, duplicate label/source IDs, malformed pins, invalid digests, and non-canonical output are rejected.
- A checksum proves byte identity, not that a cited source is accurate, trustworthy, complete, or independently reviewed.
- This format is not a replacement for the repository's existing execution evidence formats.

## Versioning

The `format` constant is `crust.catalog-evidence/v1`. Incompatible changes require a new versioned schema and explicit migration notes; v1 must not silently reinterpret existing fields.
