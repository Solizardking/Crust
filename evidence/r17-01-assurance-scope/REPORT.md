# R17-01 — Documentation of assurance scope: a reader note

Slot: R17-01 (issue #712), activated for @Yulius03 by the maintainer on
2026-12-26. Deadline 2027-01-06. Offline, documentation only.

This note quotes what the pinned published documents themselves say about
their own assurance scope, and lists the conditional assumptions those
documents state. It adds no protocol behaviour instructions, evaluates no
deployed program, and is not an audit and not an official affiliation with
Percolator or its authors. Where a document's live-round material exists, it
is deliberately not reproduced here: this slot is separate from any upstream
live-mainnet challenge, and nothing here is an entry to it.

## Sources (repository, revision, file)

Every statement below is tied to one of these pinned documents, read strictly
as documents. No cluster was queried.

| # | Repository | Revision | File | SHA-256 of the file as read |
|---|---|---|---|---|
| S1 | `aeyakovenko/percolator-lean` | `54c7ebe641d4ea6b3f3f0e343fb0c023d74c83cd` | `README.md` | `85e555fc4b1445e10b94eb72e153d9fe1b36431f141215cabcee253c751c994e` |
| S2 | `aeyakovenko/percolator-lean` | `54c7ebe641d4ea6b3f3f0e343fb0c023d74c83cd` | `AUDIT.md` | `219d006902c7300af805201b85f5e90a9cee6c5eac4a1ce418ce1a71de53e18c` |
| S3 | `aeyakovenko/percolator-lean` | `8504f03c9fceba94c1f2bf6dcb0d2b74b3236329` | `README.md` | `0292aa02d955d63abd2d0523cbf84b8154dff504b506f505e60d682f341ad39d` |
| S4 | `aeyakovenko/percolator-lean` | `8504f03c9fceba94c1f2bf6dcb0d2b74b3236329` | `AUDIT.md` | `f2457df614f703e557f2671ad9a9c57bd986d9825e6bc3cd9171799a8ce2dfe7` |
| S5 | `aeyakovenko/percolator-cli` | `9aa6ff63b80e403426ba4390a1e23ddefb0c7159` | `README.md` | `faf0ede1386621ae47c994a64f3cf47460c079ef9b319a0f0a14070739e81d56` |

Retrieval: GitHub contents API at the pinned revisions, 2026-12-26.
Verification of the quotes in this note: `python3 check_r17_01.py`
(Python 3.12.3; see "Checks run" below).

## 1. The published "not audited" wording, quoted

From S1 (`aeyakovenko/percolator-lean` @ `54c7ebe641…`, `README.md`), and
identically from S3 (`8504f03c9f…`, `README.md`):

> **Research software. No independent production audit is claimed.** Provided under the
> [Apache License 2.0](LICENSE), “AS IS”, without warranty.

From S5 (`aeyakovenko/percolator-cli` @ `9aa6ff63b8…`, `README.md`):

> **For education only. Not audited:** proofs in Lean are not an audit. Use it at your own risk, and read code from others, such as
> pull requests, before you run it.

Also from S5, same file:

> The programs are proven, not audited. **Do not put in money that you cannot lose.**

And S5 points the reader at the assumptions rather than restating them:

> What is proven, and what it assumes, is in `AUDIT.md` there.

Plain reading for a newcomer: both repositories say, in their own words,
that Lean proofs exist and that this is **not** an independent production
audit. "Proven" and "audited" are used as different words on purpose.

## 2. What the documents say a human still has to judge

From S3 (`8504f03c9f…`, `README.md`):

> Lean checks the proofs, about 190,000 lines in the folders `Proofs`. Nobody has to read them. Lean cannot check that a
> promise says what you want it to say, or that no promise is missing. That is the part for a human, and it is small.

> Then read [what is assumed about Solana](AUDIT.md#4-what-is-assumed-about-solana) and
> [what is not covered](AUDIT.md#5-what-is-not-covered). A promise is worth no more than its assumptions.

> **Still to be trusted, not proved:** that the compiled bytes do what the Lean programs do

From S3, same file:

> **There is at the moment no theorem in this repository that ties a promise to the bytes.**

> **Outside the model:** Agave's loader, interpreter and JIT, that the deployed bytes are these programs, that upgrade
> authorities are removed, and what the issuer of a collateral mint may do.

At the earlier pin the same boundary is stated conditionally. From S1
(`54c7ebe641…`, `README.md`):

> - **What stays conditional:** no `CheckedArtifact` of a Percolator program is constructed in Lean. The artifact, the
>   replay certificate and the obligations are premises of every such theorem.
> - **Outside the model:** Agave's loader, interpreter and JIT, that the deployed bytes are these ELFs, that upgrade
>   authorities are removed, and what the issuer of a collateral mint may do.

So the two pins agree on the boundary and differ in how the byte-level link
is described: conditional on premises at `54c7ebe641…` (S1), and stated as
having no theorem tying a promise to the bytes at `8504f03c9f…` (S3).
Neither pin claims the deployed bytes are covered by the proofs.

## 3. Conditional assumptions the documents state

All items in this section are from `AUDIT.md` section 4, "What is assumed
about Solana", and section 5, "What is not covered", in S2
(`54c7ebe641…`) and S4 (`8504f03c9f…`). Each assumption is quoted or
closely transcribed from those sections; the source column says which pin
states it. "Both" means the wording is materially the same at both pins.

| Assumption as stated in the document | Source |
|---|---|
| "Lean's kernel, with the axioms `propext`, `Classical.choice`, `Quot.sound` and no others." | S2, S4 |
| lean-svm at the commit in `lakefile.toml` as a model of the runtime: "account serialization, what a transaction may commit, calls between programs, program addresses, the Clock sysvar, SPL Token and the System program" — with a linked note on "what it does not reach". | S2, S4 |
| "A transaction and its accounts are within Agave's limits. No account is larger than Solana allows. A vault holds fewer than 2^64 - 1 tokens. No program here is itself SPL Token or Token-2022, and nobody can upgrade a deployed program." | S2, S4 |
| "Only the program can sign for an address that it derives: nobody has a private key for it, and no other program passes it on as a signer" (`OnlyItSigns`). | S2, S4 |
| "No two rewards on the chain have the same authority address (that would be a SHA-256 collision)." The one-reward money promises assume it. | S2, S4 |
| "The address of a reward authority is not the System program's or the incinerator's, and no multisig stands at it" (`AuthorityAlone`). | S4 only |
| "No two oracle adapters sign with the same address (that would be a SHA-256 collision)." The price-comes-from-its-adapter promises assume it. | S2, S4 |
| "A call into Percolator Core that would succeed does succeed (`CoreAnswers`)." | S2, S4 |
| "Only the owner of an account changes its data or takes lamports from it." Cross-program non-interference is "Solana's rule, not proved from their code". | S2, S4 |
| Wrapped-SOL rent premise: at S2, "The balance of a wrapped SOL account changes only by transfers, wrapping, unwrapping and closing: the rent minimum does not rise." At S4 the premise is restated as the escrow having held the rent minimum at setup and that minimum not rising above it later (`SolRent`). | S2, S4 (wording changed) |
| "Nobody holds the key of the incinerator: it is no bidder of a reward and no receipt". | S2, S4 |
| "The token program does what p-token@v1.0.0 does: it has `UnwrapLamports`, and it ignores bytes after a `Burn`'s amount." | S2, S4 |
| "The deployed bytes are the compiled Lean program." At S2 the carrying theorem takes the checked program file as a premise: "Lean does not construct it". At S4: "There is at the moment no theorem here that ties a promise to the bytes". | S2, S4 (wording changed) |
| "A failed transaction changes no account, except the fee that Solana takes." Modelled by definition (`committed`), so "no program has a theorem for it. No code controls which transactions reach a block." | S2, S4 |

### What the documents say is not covered (section 5)

| Not covered, as stated | Source |
|---|---|
| Reading past the end of data: proved for instruction checks (`ChecksInside`); "Not: address checks, loops after the checks, matcher quotes, calls, compiled code". | S2, S4 |
| Frozen token accounts: "The promises that money arrives assume that nobody freezes a token account" (S2); S4 adds that the vault-covering-what-is-owed part "needs no such premise", and that Governance realm vaults and reward bid escrows refuse freeze-authority mints at setup. | S2, S4 (S4 expanded) |
| Other tokens: "Core, Insurance, Reward and Governance refuse Token-2022. Core also refuses wrapped SOL." | S2, S4 |
| Honest outsiders: "Nothing promises that a price feed or a matcher's quote is good, that somebody will trade with you, or what a token is worth." | S2, S4 |
| Which Core: a pool or reward accepts any program as its Core; share value over time "is proved for pools whose Core is the real one". | S2, S4 |
| Only tested: "That Core's call of the limit order book goes through" and compute units: "the model does not count them". | S2, S4 |

## 4. How to read this, in one paragraph

The published documents claim machine-checked Lean proofs about Lean
programs, under the assumptions in section 3, and they explicitly do **not**
claim an independent production audit (S1/S3, S5), do not claim a theorem
tying promises to compiled/deployed bytes (S3/S4; conditional premises at
S1/S2), and leave the loader/interpreter/JIT, deployed-byte identity,
upgrade-authority removal and collateral-mint issuer behaviour outside the
model (S1, S3). A reader who wants the promises themselves is pointed by
S3 at the human-readable promise pages and then at the assumptions: "A
promise is worth no more than its assumptions."

## 5. Checks run / not run

This submission is documentation only; no upstream code was built or run.

| Check | Result |
|---|---|
| Build | not run |
| Runtime replay (LiteSVM/Agave) | not run |
| Scoped proof | not run |
| Lean exact-ELF proof | not run |
| Deployment | not run |
| Quote verification (`python3 check_r17_01.py`, Python 3.12.3): every quoted string in sections 1–2 appears verbatim in this note, and every source SHA-256 in the table above is present | passed (see `results.json`) |

Commands used for this note: GitHub contents API reads at the three pinned
revisions (documents only), `sha256sum` on the retrieved files, and
`python3 check_r17_01.py`. Toolchain: Python 3.12.3. No Lean toolchain was
used, because no proof was run.

## 6. Limits of this note

- It covers only the five pinned documents in the source table. It does not
  summarise the promise pages, the proofs, or any other file.
- Quotes were verified against the retrieved files by SHA-256 (table above)
  and by the checker for presence in this note; the checker does not
  re-fetch upstream.
- Differences between the two percolator-lean pins are reported only where
  the assurance wording itself changed (sections 2–3); this is not a diff
  of the repositories.
- Nothing here says which bytes are deployed anywhere, and no cluster, RPC
  endpoint, deployed program or hosted service was probed.

## AI-assistance disclosure

Drafted with AI assistance (Muse, signed Ben). The contributor checked:
the activation on issue #712, the three pinned revisions, that each quote
matches the retrieved document text, the SHA-256 values in the source
table, and that no live-round material, addresses or protocol behaviour
instructions are included. Star and fork of `Solizardking/Crust` were
confirmed before this submission.
