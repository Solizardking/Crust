# Crust Solana program library: scoped port register

Audit base commit: `5388c5a97fe915d1293424c1e5c1911499200539`.
This is a navigation and planning register for the [23 published program identities](../solana-usage/programs.json), not a list of 23 fully ported programs.

| Evidence lane | Count | Meaning |
| --- | ---: | --- |
| Identity only | 14 | Cataloged identity; no linked implementation claimed here. |
| Interface / display only | 6 | Documented metadata, display helpers, or scoped scalar adapters; not complete protocol behavior. |
| Native execution slice | 3 | Raydium CPMM quote, Meteora DLMM bin quote, Token-2022 payout check. Scope and limitations are linked in the matrix. |
| Independently established complete upstream port | 0 | No such completed evidence found in this reviewed register. |

The classifications are intentionally conservative, not an exhaustive inventory of every Crust project or every unpublished branch. Compiler build targets are not program ports. CTC1 uses a different ABI from SPL Token; Raydium pricing math does not execute the full deployed program; Token-2022 payout uses a Crust check plus Rust integration; the Memo draft [#1058](https://github.com/Solizardking/Crust/pull/1058) is not merged and does not implement full native Memo semantics.

The [LIB-01 snapshot](../solana-usage/README.md) ranks 50 Solscan labels by reported seven-day transactions (not economic value or invocations); only 17/50 identities are officially confirmed in its source snapshot, and 33 remain unconfirmed. Core System, SPL Token, Token-2022 and ATA are missing in that leaderboard. Private ranking inputs are not redistributed. A complete-port percentage for all Solana programs or even the ranked fifty cannot be established from this public snapshot. [LIB-06](../lib06/README.md) identifies the distinction and historical replay gaps; in particular, its temporary LIB-02 correction is not evidence of a completed upstream integration.

## Shipping order

1. Finish existing owner-driven [PORT-01](https://github.com/Solizardking/Crust/issues/1057) / [#1058](https://github.com/Solizardking/Crust/pull/1058) in its own PR: dynamic input length and iteration, all signer checks, UTF-8 validation, actual logging, and exact ordinary reference replay. Do not duplicate a contributor's task.
2. Core lane: SPL Token legacy ABI, ATA, Token-2022 extensions/CPI. Start from precise pinned interface and error/state contracts, not CTC1 or host-side serialization masquerading as a complete program. Coordinate with existing Token-2022 work.
3. DEX lane: extend CPMM exact-in/state and fee handling, then exact-out and all entrypoints; CLMM; Orca and Meteora after license and reference availability review.
4. Remaining licensed programs: Lighthouse as an MIT-licensed candidate; Manifest, Kamino, Orca, Meteora custom-license rows, and unpublished-source rows require legal/rights review before any upstream code reuse. A public IDL alone never licenses code or implies observable full reference parity.

A future complete-port schema must require a pinned revision and rights record, enumerated instructions/accounts/error/feature denominator, executable original .crust implementation, complete state and failure parity against a pinned reference (not just a quote), independent reproducible native ELF/toolchain/fixture receipts, same-runtime benchmark with semantics matched first, proof scope, and maintainer review. Record excluded and unsupported operations explicitly. This v1 checker rejects complete-port promotions until that separate schema/gate is reviewed. No deployment, network, wallets, signing or funds.

## Verify register consistency offline

```sh
python3 research/solana-library/check_coverage.py
python3 -m unittest discover -s research/solana-library -v
```

The validator checks all 23 unique IDs against the identity catalog, requires evidence pointers for non-identity states, rejects missing/duplicate/unknown identities and unavailable/unsafe evidence paths, and fails closed on a complete-port status. It does not re-run or validate the contents of cited historical receipts or assert runtime parity. The next-step columns are proposals, not assignments, grants or commitments.
