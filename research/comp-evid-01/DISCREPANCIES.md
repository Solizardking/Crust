# COMP-EVID-01 — discrepancies, ambiguities and limitations

Reviewed head: `27bd773fd7e5c0a59acfe9a7e8160765686114cd` (PR #1100 draft head).
All statements below are limited to the pinned blobs in `MANIFEST.json`.

## Discrepancies

None found among the checked provenance claims:

- 99/99 manifest blobs match the reviewed commit tree (`bdf6169e0b9e…`), byte length and SHA-256.
- 31/31 distinct 40-hex references in the pinned files are commit objects and ancestors of `27bd773`.
- 15/15 `source_sha256` values in `research/cv14/m4/receipt.json` match the pinned files.
- The CV-16 verifier input set reproduces: 163,718 programs and `cases_sha256 a70748fcd923…`.
- `research/cv15/frozen-baseline.json` is the same blob (`a489f86e622a…`) at all three PR heads.
- Cargo pins, lock resolutions and receipt strings agree with each other (see README table).

## Ambiguities / documentation observations (not defects, no claim of error)

| # | Observation | Why it matters | Classification |
| --- | --- | --- | --- |
| D1 | `reference_executables_sha256` keys (`research/cv14/m4/agave`, `research/cv16/verifier`) are crate **directory** paths, not file paths. The hashed artifact is the release executable built from that crate (e.g. `research/cv16/verifier/target/release/crust-cv16-verifier` per the `verifier_reference.py` docstring), which is not committed. | The keys cannot be resolved to a repository file; only the build command in the README identifies the binary. | author-reported artifact |
| D2 | `cv16/README.md` calls `f5a06ba` the "Frozen starting point: CV-15", while `frozen-baseline.json.stack_base` is `8bc5564` (the base commit of PR #1095, branch `claude/validator-integration`). | Both are genuine ancestors of the reviewed head; "frozen starting point" means the #1095 head, "stack_base" the PR base. Wording is easy to conflate. | terminology only |
| D3 | Rust `1.99.1` is stated in receipt fields and in `cargo +1.99.1 …` commands, but no `rust-toolchain.toml` (root or crate) and no `rust-version` key exists at the reviewed head. | Rebuild reproducibility depends on that host toolchain being installed; it is not enforced by the tree. `Cargo.lock` format `version = 4` needs Cargo ≥ 1.83, compatible with 1.99.1, but that is not proof of the toolchain used. | author-reported toolchain |
| D4 | `Cargo.lock` checksum fields were not cross-checked against the crates.io index (offline scope). | The lockfiles are internally consistent (crates.io-only sources, a checksum for every registry package); their authenticity is the lockfile's own record. | scope limitation |
| D5 | `research/cv16/EVIDENCE.md` states that the CV-15 reference program is the CV-14 M4 crate with `src/main.rs` replaced by `research/cv15/agave_bank_inputs.rs`. No `source_sha256` receipt binds that replaced source to the CV-15 executable digests (`171e29b4…`, `a41fd06d…`). | `research/cv14/m4/receipt.json` hashes the M4 sources (15/15 verified); the CV-15 variant's build inputs are only documented in prose, while its executable digests are recorded in `frozen-baseline.json` and `STATE-SCOPE.md`. | author-reported build input |
| D6 | The CV-16 executable digests (`25ef3e36…`, `94695099…`) occur only in `cv16/receipt.json`; the CV-15 digests occur twice (`171e29b4…`: frozen-baseline + STATE-SCOPE; `a41fd06d…`: frozen-baseline + EVIDENCE). | The two CV-15 digests are cross-referenced in two documents each; the two CV-16 digests rely on a single document. No `source_sha256`-style binding exists for either executable. | author-reported artifact |
| D7 | `frozen-baseline.json` records `fixtures.atomic_publication.macos: "pending"`. | It is the baseline's own scope statement; platform reproducibility is CV-EVID-04's lane and is not assessed here. | out of scope |

## Limitations

- **Offline and documentary only.** No Cargo build, no solana-sbpf verifier run, no Agave run, no
  fixture execution, no mutation, no network request. Claims that require any of these are marked
  author-reported or not assessed.
- **PR heads are draft and unmerged.** The review pins blob content by Git blob SHA-1 and SHA-256,
  so a later force-push does not change what was reviewed; the PR numbers alone would not be a pin.
- **Checked claims only.** The review checks provenance consistency of pins, commits, hashes and
  lockfiles; it does not validate the correctness of the CV-15/CV-16 results, instruction coverage,
  recovery behaviour, cross-platform equality, consensus, voting or deployment readiness.
- **Hash equality is not authenticity of ORIGIN.** A matching SHA-256 shows the pinned bytes are
  what the receipt names; it does not show who built an uncommitted binary.
