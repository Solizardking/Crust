# Solana library coverage (M0)

Tracking: #1003, #1004, #1026. A roadmap, not a claim that 50 deployed programs have been ported. The four core libraries below are priority regardless of leaderboard rank. Do not publish an external dataset without appropriate rights; the usage-ranked remainder awaits the cleaned LIB-01 inventory. No program execution, trading, signing, or deployment is part of this matrix.

| Interface family | Public reference | Current Crust coverage | Next deliverable |
|---|---|---|---|
| System Program | [Solana SDK](https://github.com/anza-xyz/solana-sdk/tree/938fca9e49cd56f0ae3db2344f6d6ec2cf180953) | M0 fixed-width word codec only; no full adapter | Original inert typed record serialization |
| SPL Token | [Token interface](https://github.com/solana-program/token/tree/a33cf713bb4372a7fdfd530deb43d72db6c5b939) | LIB-02 native scalar helpers, host-only Mint/Account codecs | Typed byte arrays and local layout fixtures |
| Token-2022 | [Token-2022 interface](https://github.com/solana-program/token-2022/tree/23050008d15d60009e59f751df398b20ee801fa8) | Existing scoped payout research (see [protocols](solana-protocols.md)); no extension codec | Document extension coverage and inert typed fixtures |
| Associated Token Account | [ATA interface](https://github.com/solana-program/associated-token-account/tree/8f8dbd738cf4913864ad0186e3fbcd3d86cae2e5) | No complete adapter established here | Original local representation of documented interface metadata |
| Raydium / Orca / Meteora | Official docs and pinned public interface references in LIB-03 (#1006) | Research in progress, not full protocol ports | Source-pinned display/metadata coverage |
| Routing and quotes | LIB-04 (#1007) | Submitted; native scalar/host scope under review | Independently reproduced receipt |
| Token and launchpad metadata | LIB-05 (#1008), PR #1014 | Merged: native scalar projection + host JSON | Move remaining supported pure operations to Crust |
| Remaining ranked programs | LIB-01 (#1004) | Await clean rights-cleared usage inventory | Mark identities, sources, licenses and coverage individually |

For every adapter record exact source pin, license permission, supported operations, compiler target, artifact hash, ordinary independent parity checks, written proof scope (if any), and unsupported operations. A host oracle is evidence, not the native implementation. Require a separately reviewed target-specific build and runtime receipt before claiming sBPF compatibility.

## M0 fixed word

`stdlib/fixed_bytes.crust` represents exactly eight octets using an existing `u64`. `byte_at` selects an indexed octet and `word_from_bytes` constructs a word. This is a bounded scalar building block; it does **not** introduce an array type, records, strings, ownership inference, or any native machine target beyond the existing function-module backends. Python is used only for independent tests and the existing generated backend. No real protocol inputs.

Reproduce from the repository root:

    python3 -B -m compiler check stdlib/fixed_bytes.crust
    python3 -B -m compiler compile stdlib/fixed_bytes.crust --target python --out /tmp/fixed_bytes.py
    python3 -B -m unittest discover -s research/native-library-m0 -v

1,007 deterministic ordinary words; 9,063 comparisons per backend (pack plus eight byte selections), zero disagreements. Native host/sBPF build, full test suite, and formal proof not run. Next compiler work: a genuine immutable fixed-size array and record type with checked indexing; integrate through AST, grammar, typing, lowering, backends and independent checks before claiming broader coverage.
