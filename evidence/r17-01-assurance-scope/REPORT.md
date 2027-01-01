# R17-01 — Documentation of assurance scope: a reader note

Slot: R17-01 (issue #712), activated for @Yulius03 by the maintainer on
2026-12-26. Deadline 2027-01-06. Offline, documentation only.

This note covers only two things: the public assurance terminology the
pinned published documents themselves use, quoted rather than paraphrased,
and the provenance of those pinned documents. It does not list protocol
assumptions or gaps, adds no protocol behaviour instructions, evaluates no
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

And S5 points the reader at the upstream document for the detail, rather
than restating it:

> What is proven, and what it assumes, is in `AUDIT.md` there.

## 2. The terminology, as the documents use it

Plain reading for a newcomer, using only the wording quoted above:

- **"Proven" / "proofs in Lean"** — the documents say Lean proofs exist
  (S5: "proofs in Lean are not an audit"; "The programs are proven, not
  audited").
- **"Audited" / "independent production audit"** — a separate thing, and
  the documents say it is **not** claimed (S1/S3: "No independent
  production audit is claimed"; S5: "Not audited").
- **"Research software" / "For education only"** — the documents' own
  framing of what the software is (S1/S3, S5), provided "AS IS", without
  warranty (S1/S3).
- **Where the detail lives** — S5 directs readers to the upstream
  `AUDIT.md` for what is proven and what it assumes; this note does not
  reproduce that material.

"Proven" and "audited" are used as different words on purpose. A reader
should not read a claim of Lean proofs as a claim of an independent
production audit, because the documents explicitly say the opposite.

## 3. Checks run / not run

This submission is documentation only; no upstream code was built or run.

| Check | Result |
|---|---|
| Build | not run |
| Runtime replay (LiteSVM/Agave) | not run |
| Scoped proof | not run |
| Lean exact-ELF proof | not run |
| Deployment | not run |
| Quote verification (`python3 check_r17_01.py`, Python 3.12.3): every quoted string in section 1 appears verbatim in this note, and every source SHA-256 in the table above is present | passed (see `results.json`) |

Commands used for this note: GitHub contents API reads at the three pinned
revisions (documents only), `sha256sum` on the retrieved files, and
`python3 check_r17_01.py`. Toolchain: Python 3.12.3. No Lean toolchain was
used, because no proof was run.

## 4. Limits of this note

- It covers only the five pinned documents in the source table, and only
  their public assurance terminology and provenance. It does not summarise
  the promise pages, the proofs, or any other file, and it does not list
  protocol assumptions or gaps.
- Quotes were verified against the retrieved files by SHA-256 (table above)
  and by the checker for presence in this note; the checker does not
  re-fetch upstream.
- Nothing here says which bytes are deployed anywhere, and no cluster, RPC
  endpoint, deployed program or hosted service was probed.

## AI-assistance disclosure

Drafted with AI assistance (Muse, signed Ben). The contributor checked:
the activation on issue #712, the three pinned revisions, that each quote
matches the retrieved document text, the SHA-256 values in the source
table, and that no live-round material, addresses or protocol behaviour
instructions are included. Star and fork of `Solizardking/Crust` were
confirmed before this submission.
