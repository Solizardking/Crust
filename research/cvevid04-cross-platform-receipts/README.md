# CV-EVID-04 — cross-platform receipt reproducibility review

Contributor-produced, offline, documentation-only review for issue #1114. The two receipts
published for the same replay artifact folder — one produced on macOS ARM64, one on Linux x86-64 —
are compared field by field at the pinned commit. Every claim that carries evidence is backed by a
captured output in the same folder and a command a reader can run offline; the rows marked
`tidak dijalankan` carry no evidence file, because nothing was run to capture.

The review itself executes no target, builds nothing, and opens no network connection; the two
`git clone` commands under *Reproduce* do fetch from GitHub, and they are the only network use.

- Source repository: `Solizardking/Crust`
- Pinned commit: `cea06291b1292dc425ec67b81ff2b9a55a9c7b7c` (checked by `run.sh`, not assumed)
- Path: `research/crust-client/journal-runner/independent-replays/2026-12-28-m4max/`
- Files reviewed, with SHA-256 of the exact bytes used: `evidence/FILES.sha256`

## Claim table

The rows below are a fixed list: the checks this package makes, followed by the acceptance
criteria the issue states for the slot (focused DCO-signed pull request, exact pins, reproducible
documentary checks, scope limitations, AI disclosure, independent review, and no network, live
targets, credentials, signing, deployment, funds or vulnerability reproduction). Criteria that
cannot be evidenced by a file in this folder are listed with the verdict they actually have, so a
requirement cannot disappear from the table by being untested.

Verdicts are limited to **terbukti** (proven), **tidak terbukti** (not proven) and
**tidak dijalankan** (not run). Every number and hash below is copied from the command output
stored in the evidence file named in the same row. `<checkout>` is a checkout of
`Solizardking/Crust` at the pinned commit, as described under *Reproduce*.

| Claim | Verification command | Evidence file | Verdict |
| --- | --- | --- | --- |
| Fifteen canonical fields match across both receipts: four that describe replay behaviour (`main_stream_10000`, `multi_stream_suite`, `negative_controls`, `seq_restore_boundary_probe`) and eleven metadata or digest fields (`schema`, `issue`, `slot`, `predecessors`, `limitations`, `ai_disclosure`, the four source artifact digests, the compiler hash) | `python3 tools/compare_receipts.py --left evidence/receipt-mac.json --right evidence/receipt-linux.json` | `evidence/compare.txt` | terbukti |
| The three input files are byte-identical to the blobs at the pinned commit: `receipt-mac.json`, `receipt-linux.json`, and the replay `README.md` | `sh tools/capture_evidence.sh <checkout> <dir>` | `evidence/receipt-binding.txt` | terbukti |
| Both receipts declare the same schema value, `crust-client/journal-runner-verification/v1` | `python3 tools/compare_receipts.py --left evidence/receipt-mac.json --right evidence/receipt-linux.json --show schema,main_stream_10000,multi_stream_suite,negative_controls,seq_restore_boundary_probe --show-only` | `evidence/replay-numbers.txt` `evidence/receipt-values.txt` | terbukti |
| Replay numbers are identical on both receipts: 10,000 records, 0 mismatches, 11 two-phase restart points, 14 negative-control cases, 5,000 multi-stream records over 100 streams | `python3 tools/compare_receipts.py --left evidence/receipt-mac.json --right evidence/receipt-linux.json --show schema,main_stream_10000,multi_stream_suite,negative_controls,seq_restore_boundary_probe --show-only` | `evidence/replay-numbers.txt` `evidence/receipt-values.txt` | terbukti |
| Six predecessor file digests recompute against the repository at the pinned commit, on both receipts | `python3 tools/audit_evidence.py evidence/receipt-mac.json --root <checkout> --map artifacts.cv04_state_journal_crust.sha256=research/crust-client/state-journal-integration/state_journal.crust --map artifacts.runner_cli_rs.sha256=research/crust-client/journal-runner/runner_cli.rs --min-checked 8` | `evidence/audit-receipt-mac.txt` `evidence/audit-receipt-linux.txt` | terbukti |
| Eight of the 27 digest entries per receipt re-check byte-for-byte against the pinned repository, and they cover seven distinct files: six predecessor files, plus `runner_cli.rs`, plus `state_journal.crust` counted a second time as the `cv04_state_journal_crust` artifact | `python3 tools/audit_evidence.py evidence/receipt-mac.json --root <checkout> --map artifacts.cv04_state_journal_crust.sha256=research/crust-client/state-journal-integration/state_journal.crust --map artifacts.runner_cli_rs.sha256=research/crust-client/journal-runner/runner_cli.rs --min-checked 8` | `evidence/audit-receipt-mac.txt` `evidence/audit-receipt-linux.txt` | terbukti |
| Five fields differ and are recorded as platform-specific rather than failed: host target, python, rustc, native runner O0, native runner O3 | `python3 tools/compare_receipts.py --left evidence/receipt-mac.json --right evidence/receipt-linux.json --show toolchain.host_target,toolchain.python,toolchain.rustc,artifacts.native_runner_O0,artifacts.native_runner_O3 --show-only` | `evidence/platform-values.txt` | terbukti |
| The native O0 and O3 builds differ per host in SHA-256 and size, and are recorded rather than dropped: O0 709,920 B on macOS vs 4,742,088 B on Linux, O3 527,168 B vs 4,556,336 B | `python3 tools/compare_receipts.py --left evidence/receipt-mac.json --right evidence/receipt-linux.json --show toolchain.host_target,toolchain.python,toolchain.rustc,artifacts.native_runner_O0,artifacts.native_runner_O3 --show-only` | `evidence/platform-values.txt` | terbukti |
| The two receipts are not byte-identical, matching the replay README's note that the full-receipt equality gate differs across platforms | `cmp evidence/receipt-mac.json evidence/receipt-linux.json` | `evidence/cmp-receipts.txt` | terbukti |
| Ten controls all fail as required: a tampered canonical field, a directory that is not a checkout, a checkout at another commit, a checkout that supports none of the digests, a claim row with a missing evidence file, an edited number in a captured evidence file, a forged receipt with every derived file regenerated, a deleted claim row, a doctored comparison tool, and a doctored tool that changes only the two numbers the readers name differently | `sh tools/negative_controls.sh <checkout>` | `evidence/negative-controls.txt` | terbukti |
| The compiler digest in both receipts equals the value recorded in `research/crust-client/journal-runner/receipt.json` at `b6eef0ba8b5986554607b7ad6329877c53449d0d`, the earlier documentary pin the replay README names: a documentary match of the same value in both places, not a rebuild | `python3 tools/compiler_pin.py <checkout>` | `evidence/compiler-pin.txt` | terbukti |
| All 27 digest entries per receipt can be re-checked from the repository | `python3 tools/audit_evidence.py evidence/receipt-mac.json --root <checkout> --map artifacts.cv04_state_journal_crust.sha256=research/crust-client/state-journal-integration/state_journal.crust --map artifacts.runner_cli_rs.sha256=research/crust-client/journal-runner/runner_cli.rs --min-checked 8` | `evidence/audit-receipt-mac.txt` `evidence/audit-receipt-linux.txt` | tidak terbukti |
| The M4 Max throughput claim (4.880 ms median, 2,049,092.6 records/s, as the replay README states it) can be reproduced offline | no command can be run without the hardware and the build | — | tidak dijalankan |
| AI disclosure is present in the package and says the work was produced with AI assistance | `cat AI-DISCLOSURE.md` | `AI-DISCLOSURE.md` | terbukti |
| The package states its scope limitations and what was not run, rather than leaving them implicit | `cat README.md` | `README.md` | terbukti |
| The package contains no network client and no live target: the checkers, `run.sh`, `verify_package.sh` and the controls contain no curl, wget, socket or urllib call, and the only subprocess call is `tools/compiler_pin.py` running a local `git show` on the reviewer's own clone to read one file at an earlier commit, which opens no connection and writes nothing | `grep -nE -e curl -e wget -e socket -e urllib -e subprocess tools/*.py run.sh tools/verify_package.sh tools/negative_controls.sh` | `evidence/no-network-grep.txt` | terbukti |
| The commit carries nothing but this folder, and its message is DCO-signed: `git show --name-only` lists the same files as `evidence/commit-check.txt` (the files in `evidence/FILES.sha256`, plus the manifest itself), and the commit body carries one `Signed-off-by` trailer | `git show --name-only --format='' HEAD` | `evidence/commit-check.txt` | terbukti |
| Independent review by someone other than the author of this folder | no command: it requires a reviewer who is not the author | — | tidak dijalankan |

## Reproduce

Two separate steps. Step 1 gets the reviewed artifact; step 2 runs this folder's tools against it.

```sh
# step 1 - the reviewed artifact, at the pinned commit
git clone https://github.com/Solizardking/Crust
cd Crust
git checkout cea06291b1292dc425ec67b81ff2b9a55a9c7b7c
cd ..
export CRUST_PIN="$PWD/Crust"

# step 2 - this folder, from the pull request branch
git clone https://github.com/Renggo897/Crust Crust-pr
cd Crust-pr
git checkout cvevid04-receipt-review
cd research/cvevid04-cross-platform-receipts
sh run.sh "$CRUST_PIN"
```

`run.sh` takes one argument: the path to that checkout. It runs `tools/verify_package.sh`, which
checks the checkout's HEAD against `evidence/PIN.txt` and that no tracked file in it is modified, the SHA-256 of every file in the package
against `evidence/FILES.sha256` (naming any file that is present but not listed, including a
`.DS_Store`), the three input
files against the blobs at the pinned commit, the canonical-versus-platform comparison,
both digest audits with `--min-checked 8`, the regeneration-and-diff of every captured file, and
the claim table's row count and verdict counts. Then it runs the ten negative controls.

Exit codes: `0` everything passed, `1` something failed, `2` the argument is not a directory. There
is no switch that skips the controls; `run.sh` refuses `SKIP_CONTROLS` with exit 1.

The negative controls can also be run alone:

```sh
sh tools/negative_controls.sh "$CRUST_PIN"
```

## What the run shows

- `evidence/receipt-binding.txt`: the three input files match the published copies, by SHA-256.
- `evidence/compare.txt`: 15 canonical fields MATCH, 5 platform-specific fields recorded as
  differing, exit 0.
- `evidence/audit-receipt-mac.txt` and `evidence/audit-receipt-linux.txt`: 8 checked and passing,
  0 checked and failing, 19 with no evidence to check, out of 27 digest entries per receipt.
- `evidence/receipt-values.txt`: the six headline numbers read straight from the receipts by
  `tools/read_receipt_values.py`, without the comparison tool.
- `evidence/compiler-pin.txt`: the compiler digest compared with the same field at the earlier pin.
`evidence/crosscheck.txt`: those two readers compared on all six numbers the claim table states, with an explicit alias for the two the readers name differently. This catches a doctored
  comparison tool, because the direct reader still reports the receipt's own numbers. The limit is
  stated plainly: if both readers are doctored together, nothing in this folder can tell. The root
  of truth is the receipt JSON, bound to the pinned commit by sha256, and a reviewer who wants
  certainty reads one number in `evidence/receipt-mac.json` directly.
- `evidence/no-network-grep.txt`: the network-client grep. It finds no curl, wget, socket or urllib
  call anywhere in the package, and three matches, all in `tools/compiler_pin.py`: the import, the
  `subprocess.run` that calls `git show` on the reviewer's clone, and the exception tuple. That is
  the only subprocess the package runs, it reads a file from the checkout the reader already has,
  and it opens no connection.
- `evidence/negative-controls.txt`: 10 controls, all failing as required.
- `evidence/FILES.sha256`: the SHA-256 of every file in this package, so an edited number or hash
  anywhere in `evidence/` fails the run before any verdict is printed.

`tools/capture_evidence.sh` regenerates all of it except `evidence/commit-check.txt`, which
describes the commit that contains it and is therefore written once per commit rather than
regenerated; `sha256sum` is used where present and
`shasum -a 256` otherwise, so the check works on macOS as well as Linux. Files whose name starts
with a dot, such as a `.DS_Store`, are not hashed, and the hash gate lists every such file by name
as unexpected and fails the run. The scripts avoid `sed -i`, which is GNU-only, so the checks run
unchanged on macOS as well as Linux.

## Not run

- Executing the replay, the validator, or any runtime. Out of scope; not run.
- Rebuilding the native binaries to compare O0/O3. No toolchain and no build sources are in the
  review environment, and no binaries are published to compare against.
- Verifying the throughput claim (4.880 ms median, 2,049,092.6 records/s, as the replay README states it). It needs the same M4 Max
  hardware and the same build; it cannot be checked offline from the two receipts.
- Checking that both receipts came from the same source commit. The receipts carry `predecessors`
  and artifact hashes, not a commit sha. What is shown is that the receipts are the published ones
  for this folder and that the source artifacts and compiler hash are identical, not that the
  commit is.
- Reproducing the 10,000-record count and the 11 restart points from raw logs: the numbers are
  identical in both receipts, but no raw log is published to recount them.

## Limits that cannot be verified from Linux x86-64

- The macOS native binaries (O0/O3) cannot be run, rebuilt, or compared here. What can be said is
  that their hashes and sizes differ from the Linux build, and that each receipt records
  `fresh_dir_repeat_equal: true` for its own build.
- The toolchain metadata differs (python 3.15.3 vs 3.12.16, rustc 1.97.1 vs 1.100.0), so the two
  receipts were produced by different toolchains. This review does not conclude that the
  difference is harmless; it concludes only that the reported canonical fields are identical.
- 19 digest entries per receipt were not checked by this path-based audit: they name the two native
  runners, the stream and snapshot hashes, the suite receipts, the generated Python and Rust
  sources, the final receipts, and the compiler, and this audit maps digests to repository paths,
  so it reports them as not checked rather than as categorically unavailable. Two of those values
  are matched elsewhere: the embedded final logical receipt digest, and the compiler digest, which
  is the same value recorded in the repository at the earlier pin below. The other 8 entries cover
  the seven files described in the claim table.

## Authorship

This review was produced by the contributor, with AI assistance as disclosed in
`AI-DISCLOSURE.md`. Nothing here is an independent verification: the digests that recompute are
recomputed by the same person who wrote the package, and the values the receipts record are their
authors' own reported figures. Where a value is only reported by its author and was not re-derived
from published bytes, it is counted under "no evidence to check" rather than as verified.

## Scope and boundaries

An offline documentation review: no target execution, no network access for testing, no
credentials, no build. It is not a security audit, not a consensus claim, not a throughput claim,
and not a statement that the two platforms behave the same beyond the fields reported.
