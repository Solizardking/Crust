# MPL-01: inert registration-field schema (Crust native)

<!-- SPDX-License-Identifier: Apache-2.0 -->

**Question.** Can a small slice of an ERC-8004-style agent registration file be
represented as one inert Crust integer, decoded back without loss, and
cross-referenced to the upstream field names deterministically?

**Answer (offline, synthetic only).** Yes, for a closed, self-chosen subset:
one display label, one service entry and one trust entry, encoded into an id in
`0..45`. `schema.crust` encodes a label, a service entry and a trust entry into
an id, decodes the id back, and reports how many upstream top-level registration
fields the id implies. 46 hand-written rows, all results identical on the
interpreter and the generated Python backend, 9 out-of-range inputs refused, 6/6
source mutations detected (`receipt.json`).

## Domain statement (normative, stated once)

This is the single place where the domain is stated. The table in `replay.py`
(46 rows) and the numbers in `receipt.json` are checked against it; any
mismatch fails the replay.

- **Axes and closed value sets**
  - `label` `0..3`: 0 `-` (nothing published), 1 `Atlas`, 2 `Boreal`, 3 `Cinder`
    — documentary crosswalk to `name`. The three strings are synthetic fixtures.
  - `service` `0..4`: 0 `-` (absent), 1 `web`, 2 `A2A`, 3 `MCP`, 4 `OASF`
    — a closed, self-chosen subset, documentary crosswalk to `services[].name`.
  - `trust` `0..2`: 0 `-` (absent/empty), 1 `reputation`, 2 `crypto-economic`
    — a closed subset of upstream `supportedTrust[]`.
- **Id range** `0..45`.
- **Id-0 semantics**: `id = 0` means nothing is published; `record_id` refuses
  (`assert`) any non-zero service or trust when `label == 0`.
- **First-listed-entry-only**: only the first entry of upstream `services[]` and
  of `supportedTrust[]` is representable; extra entries and their order are out
  of domain.
- **Packing**: for `label` `1..3`,
  `id = 1 + ((label - 1) * 5 + service) * 3 + trust`; `label_of`, `service_of`
  and `trust_of` are exact inverses on ids `1..45`.
- **`xref_fields(id)`**: 0 for id 0, else 1 (label only), 2 (label + service) or
  3 (label + service + trust) — the number of upstream top-level registration
  fields the id implies.
- **Refusals**: out-of-range ids (`> 45`) and out-of-range axes are refused
  (`assert`) by every decoder.

### What is explicitly out of domain, and why

- **Trust value `tee-attestation`.** The upstream EIP-8004 example lists three
  `supportedTrust` values: `reputation`, `crypto-economic` and
  `tee-attestation`. This schema encodes only the first two (trust indices
  1..2). `tee-attestation` is out of domain because it is not an inert label:
  it asserts hardware-backed attestation evidence (a TEE attestation report or
  quote) that this model neither carries nor checks. Encoding it as a bare enum
  value would imply a verification that never happens. Upstream
  `supportedTrust[]` is open-ended; this document does not claim to enumerate
  it.
- **Service names.** Upstream `services[].name` is open-ended (the EIP-8004
  example also shows ENS, DID and email). The four names encoded here (`web`,
  `A2A`, `MCP`, `OASF`) are a closed, self-chosen subset, not an enumeration of
  upstream.

## Run

From the repository root:

```
python3 -B research/crust-metaplex-agents/registration-schema/replay.py
python3 -B research/crust-metaplex-agents/registration-schema/replay.py --record
```

`--record` writes `receipt.json` (LF line endings, sorted keys, trailing
newline). Without `--record` the run must reproduce the same receipt by
**parsed-JSON equality** (`json.loads(receipt) == result`), not byte-for-byte;
any difference raises `ValueError("receipt mismatch")`. The committed
`receipt.json` was regenerated with `--record` using the committed tooling. No
network, no keys, no files outside this directory are read or written.

## What is validated and what is descriptive only

- **Validated by the replay (both backends).** Integer packing and decoding:
  `record_id`, `label_of`, `service_of`, `trust_of` and `xref_fields` against
  the hand-written 46-row table; the 9 refused inputs; the 6 source mutations.
- **Descriptive only.** The string crosswalk — label ↔ `name`, service ↔
  `services[].name`, trust ↔ `supportedTrust[]` — is documentary: no string is
  parsed or checked by the schema, no upstream file is read or written, and the
  label strings `Atlas`/`Boreal`/`Cinder` are synthetic fixtures.

## Encoding crosswalk (documentary)

| axis | domain (see the domain statement above) | upstream EIP-8004 registration field |
| --- | --- | --- |
| label | 0 `-`, 1 `Atlas`, 2 `Boreal`, 3 `Cinder` | `name` (a short display label) |
| service | 0 `-`, 1 `web`, 2 `A2A`, 3 `MCP`, 4 `OASF` | `services[].name` (first entry only) |
| trust | 0 `-`, 1 `reputation`, 2 `crypto-economic` | `supportedTrust[]` (first entry only) |

## Independence boundary

The interpreter track and the generated-Python track are two backends of the
same Crust compiler running the same `schema.crust`; they are not independent
implementations of the schema. The independence in this replay is between the
model and the hand-written table in `replay.py`, which is the reference; there
is no third, independently written implementation. "6/6 mutations detected per
backend" therefore means each backend distinguishes the model from each mutated
model against that one table — not agreement between two independent oracles.

## Cross-reference to upstream metadata

The mapping is one-way documentary, not a serialiser. Upstream structure
(EIP-8004 registration file, fetched 2026-12-25 from
<https://eips.ethereum.org/EIPS/eip-8004>, ~73.9 kB):
`{"type": "https://eips.ethereum.org/EIPS/eip-8004#registration-v1", "name",
"description", "image", "services": [{"name", "endpoint", "version"}],
"x402Support", "active", "registrations": [{"agentId", "agentRegistry"}],
"supportedTrust": [...]}`. This slice only covers `name`-label, one
`services[].name` and one `supportedTrust[]` value; `supportedTrust` is
optional upstream, and its absence or empty list maps to trust index 0.

## Limitations (explicit)

- Not a validator, not a signer, not a serialiser: no file is produced or
  parsed. Only the three axes above are represented.
- `description`, `image`, service `endpoint` and `version`, `agentId`,
  `agentRegistry`, `type` string, `x402Support`, `active` (bool) are **not**
  represented, nor are multiple services/trust entries or their order.
- Ids `0..45` are an enumeration of the fixture, not an on-chain registry.
- Arithmetic is u64 only; no bitwise operators are used (Crust has none).
- No real funds, deployment, signing, wallets or live targets are touched.

## References (pinned)

- Crust compiler + research directory: commit
  `a5d4f6063067b07ee9060ba95e6235270cd78f71` (shallow sparse clone).
- `research/crust-metaplex-agents/README.md` at that commit: keep the public
  EIP-8004 document compatible; explore compact local representations and
  content-addressed evidence manifests.
- EIP-8004 (ERC-8004) registration file, retrieved 2026-12-25 from
  <https://eips.ethereum.org/EIPS/eip-8004>.

## AI assistance

This work (schema, replay script, receipt, README) was produced with AI
assistance and reviewed locally by the contributor; it was run offline on
synthetic data only. Signed-off commits carry the developer sign-off.
