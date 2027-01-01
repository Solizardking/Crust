# Pinned Public Sources (`PO-GP-04`)

All citations below point exclusively to public commits, files, issues, and pull requests in `Solizardking/Crust`. No private source, live market endpoint, proprietary asset, or external third-party dataset is used.

## 1. Merged `main` Baseline & File Digests

- **Repository**: `https://github.com/Solizardking/Crust`
- **Pinned `main` commit**: `4d7713d24fc8025aa9a1aee52d541d0a759e905e`
- **Activation PR**: [#1157 (`Activate Sir1usZ for PO-GP-04`)](https://github.com/Solizardking/Crust/pull/1157), merged at `1384c6f3a7b629a55e0e8e78e01ad6c91c559609` (`2026-12-29T18:18:26Z`)
- **Bounty Issue / Master**: [#1129 (`PO-GP-04`)](https://github.com/Solizardking/Crust/issues/1129) / [#1120 (Wave A)](https://github.com/Solizardking/Crust/issues/1120)

| File on `main` (`4d7713d24fc8`) | SHA-256 | Role in `PO-GP-04` |
| --- | --- | --- |
| `docs/evidence-set.md` | `941bfa7cede811fd8605e3a554285824191125c1d0d402929113a1384ef89f2d` | Establishes the **"no overall verdict"** rule and explicit `not_run` / `unresolved` separation between model and executable rows. |
| `research/round-17/r17-03-evidence-glossary.md` | `932994c33cbc8d7b18fbc1c63ac18e1d2f88693097c9294feee4a39a8b12aca6` | Defines the five evidence labels (`Documented`, `Model-level proof`, `Compiled-code certificate`, `Reproduced`, `Independent audit`) and explicitly separates artifact hashes from independent audits. |
| `BOUNTIES.md` | `dcf22034a80e628faacc88845d3031a3c40a107e8f191f2074fdda2f31212fd3` | Canonical bounty ledger confirming `BUILD-10` accepted and `PO-GP-04` activated for `@Sir1usZ`. |
| `REUSE.toml` | `e1c06f160db984a6feacc7ad82368f134bdcfc88a0cea0ada52badd312f88538` | Confirms `evidence/**` is covered under `Apache-2.0` without touching proprietary files. |

## 2. Public Open Draft PRs Cited for Terminology Alignment Only

The following public open PRs on `Solizardking/Crust` are **unmerged draft references** inspected for Percolator × Crust terminology and boundary alignment only. No code, HTML, CSS, receipts, or assets were copied from them, and none of their milestones were rerun in `PO-GP-04`:

| Public PR | Pinned Head Commit | Status at Pin Time | Cited Boundary / Terminology |
| --- | --- | --- | --- |
| [PR #1101](https://github.com/Solizardking/Crust/pull/1101) | `2a54468b4af2f936ee95aa3dd47a8b416efb57e4` | Open (unmerged) | M0–M10 fictional integer observation summary concepts (freshness slot window, 3-sample median, display spread) and host-side demonstration framing. |
| [PR #1137](https://github.com/Solizardking/Crust/pull/1137) | `0df2e45e6a240a2781a5a1098e4440009c731646` | Open (unmerged) | M11 fail-closed candidate gate concepts (future skew, zero publisher quorum, unpinned feed mapping, explicit no signature verification / no execution eligibility). |
| [PR #1138](https://github.com/Solizardking/Crust/pull/1138) | `fee745ccd0fa5445e55638ac3c075b0df03eaa32` | Open (unmerged) | M12 preview scope reference (unverified display entitlements, zero external scripts/network requests). |
| [PR #1159](https://github.com/Solizardking/Crust/pull/1159) | `3f38ea69c18f4d79881314f531d9c4e9ec3edcbf` | Open (unmerged) | M15 evidence inventory practice of surfacing missing artifacts and not-rerun claims explicitly. |

## 3. Third-Party Code, Fonts, and Data

- **None.** All fixtures, HTML, CSS, JavaScript, generator, verifier, tests, and documentation in `evidence/po-gp-04-observation-cards/` are 100% original and use only the Python 3 standard library and system-installed fonts (`ui-sans-serif`, `ui-monospace`).
