# Proof passports

The page `/proofs` answers three questions about a program or a hash: what was proved, who checked it, and what it does **not** prove. It reads `site/proofs.json`, which `scripts/proof_explorer.py` builds from evidence that is already in this repository.

```bash
python3 scripts/proof_explorer.py
```

```bash
python3 -m studio --site landing --port 8040
```

Then open `http://127.0.0.1:8040/proofs`. Commit a receipt before you build: a passport names the commit that holds it.

## Where a passport comes from

| Adapter | Reads |
|---|---|
| `evidence-set` | `crust/evidence-set/draft-1`, through `verify.evidence_set`, which refuses any other spelling |
| `program-proof` | `verify/receipts/program-proofs.json` |
| `finance-proof` | `verify/receipts/finance-proofs.json` |
| `file` | The other files in the allowlist of `studio/verification_mcp.py` |
| `catalog` | `site/evidence-catalog.json`, with every receipt hashed again at its pinned commit |

Reruns and network readings are in `evidence/passports/runs.json`. A rerun names the hash of the evidence it was about, so it disappears when that file changes.

## Status

There is no score and no `verified: true`. Each passport has eight checks, and every one has a state and a reason.

| State | Meaning |
|---|---|
| `checked` | This build worked it out from the bytes |
| `repeated` | Someone other than the author did it again, and their own words name the commit, the receipt and the program by hash |
| `recorded` | The author's own run says so. Never green, also when someone says they repeated it |
| `observed` | Read once, on a date |
| `refuted` | Checked, and false |
| `unknown`, `not_run`, `not_applicable` | Not stated, not done, or makes no sense here |

Nobody can write a state into a source file. A changed receipt, an unknown format, a repeated key or a check that has no reason stops the build.

## What makes a rerun green

A name and `same_result` in the evidence catalog are a claim, so they change no status. `evidence/passports/replays.json` holds the replays that count, under policy 1. An entry must have all of this, or the build stops:

- The same commit and the same receipt hashes as its record.
- A review by another account, which the record links to. A copy of the comment is in the archive under its SHA-256, and it was never edited.
- The review itself names the full commit, every receipt hash, the program's hash, the tools with their versions, the platform, and each matched result.

Policy 1 has no place for a theorem and its axioms, so it accepts no Lean or byte proof. A withdrawn entry keeps its review and stops being green.

One replay passes today: EV-0017, by TANGJIE-0212 on macOS. The linked comments for the other records stay on the page as reports. To compare the copy with GitHub:

```bash
python3 scripts/proof_explorer.py --live
```

The policy trusts GitHub for who wrote a comment and when. It doesn't show that the person told the truth, so only rerunning it yourself does that.

## IDs

The ID is a SHA-256 over the adapter, the name, the commit, the evidence hashes and the program's hash. A new rerun doesn't change it, and new evidence does. An unknown ID gets an explanation, never another passport. To withdraw one, add its ID and the reason to `REVOKED`.

## Receipts

`GET /api/proofs/receipt/<sha256>` sends the original bytes of a file that the page lists. It takes no path or URL. If a file has changed since its commit, the exact old bytes come from `evidence/passports/archive`, where each file is named by its SHA-256. The script fills that folder from the git history and `--check` refuses anything extra in it, so the server needs no history. A file in another repository has a link and no download. The page can hash the download in your browser. That identifies the file; it doesn't rerun a proof.

## Not here yet

- Drafts have no passport until they are merged. They are listed as waiting, without a status.
- A command that makes and rechecks a passport offline, submissions, and the pages for other products.
- A policy for repeated proofs, with the theorem, its axioms and the checker's version. Until then no proof is shown as repeated.
