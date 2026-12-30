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

### Semantic validation beyond JSON Schema

JSON Schema validates the shape and individual constraints of each field. It cannot, by itself, portably enforce all cross-field and array-wide rules used by this format. The offline CLI therefore additionally enforces these semantic invariants:

- The 40-character commit in each citation's `revision` field must exactly equal the commit segment in that citation's GitHub `/blob/<revision>/...` or `/tree/<revision>/...` URL.
- `label_id` values must be unique across all records, and `source_id` values must be unique across all citations in one export.
- A line-range locator such as `lines 12-18` must be ordered; its ending line cannot be less than its starting line.
- GitHub source paths cannot contain empty path segments, including doubled or trailing slashes; raw query/fragment delimiters and whitespace in path segments are rejected.
- The manifest's payload digest and byte count, record/source counts, and repeated source-pin entries must exactly match values recomputed from the canonical payload during `verify`. JSON Schema cannot compare those values across two separate files.

The locator maximum is **140 characters total** in both the CLI and payload/manifest schemas. The CLI applies the same limit to both `lines ...` and `section ...` locators. These semantic checks run locally and do not alter the source-authentication boundary: no URL is fetched, and no source-file digest is treated as authenticated merely because it is present in the export.

## Deliberate limits

- Input is synthetic catalog metadata; fixtures must not contain customer, account, wallet, transaction, or other live records.
- Only HTTPS GitHub source links with a full commit pin are accepted by v1.
- No network, API, database, signing, wallet, deployment, trading, market-data, or financial-calculation code exists in this utility.
- Unknown fields, duplicate JSON keys, duplicate label/source IDs, malformed pins, invalid digests, and non-canonical output are rejected.
- A checksum proves byte identity, not that a cited source is accurate, trustworthy, complete, or independently reviewed.
- This format is not a replacement for the repository's existing execution evidence formats.

## Versioning

The `format` constant is `crust.catalog-evidence/v1`. Incompatible changes require a new versioned schema and explicit migration notes; v1 must not silently reinterpret existing fields.
