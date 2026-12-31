# CV18 direct footer clock acquisition — research-only

Stacked on CV17 #1394. Independently reproduced its committed whole-bank
receipt at 4f4a752c320320d59c59832875982cf6f9929121, Linux x86_64 Python 3.12.16:
68 matching bank hashes, 385 final accounts, 34 tests passed, identical
receipt SHA-256 304eabd2afdb7f2bc942fcb13c3bfad11651710e5f8f20d73c264f02dc7e199c.
This was a fresh replay of **reference-derived times**, not independent
time provenance, consensus verification, or voting.

The next evidence is an isolated Agave 4.5.2 run with the actual nanosecond
footer timestamp logged at its source, `runtime/src/bank.rs` function
`update_clock_from_footer`. Source verified at Agave commit
cc3309b573fc46ea7e5beece3bcfb2b455cf3599, git blob
5c30cc980bb0713842214a5eb3cf29e98339092c. The helper produces an instrumented
copy with a single info log after the nanosecond account write; no change
to arithmetic or state. It rejects any other source blob. The parser
requires every requested slot, refuses conflicting/missing/malformed
timestamps, and does not invoke the hash search. A trusted lab can fabricate
logs, so this is **capture provenance, not a consensus-authenticated input**.

## Mac independent historical replay (no validator needed)

Use a new worktree or checkout. From an existing Crust clone:
```sh
git fetch origin refs/pull/1394/head
git worktree add --detach "$HOME/Crust-replays/cv17-whole-bank" FETCH_HEAD
cd "$HOME/Crust-replays/cv17-whole-bank"
git rev-parse HEAD
# expected 4f4a752c320320d59c59832875982cf6f9929121; stop if changed
/opt/homebrew/bin/python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r research/cv_state_01/requirements.txt
PYTHONPATH=.:sdk/python python -B -m research.cv17.whole_bank > /tmp/cv17-whole-bank-mac.json
cmp /tmp/cv17-whole-bank-mac.json research/cv17/whole-bank-receipt.json
shasum -a 256 /tmp/cv17-whole-bank-mac.json
PYTHONPATH=.:sdk/python python -B -m unittest research.cv17.test_whole_bank research.cv17.test_block_replay research.cv17.test_clock research.cv17.test_cv17 research.cv17.test_v0_alt
```
Expected: 34 tests, receipt SHA above, no live network. Do not use
`--find-times` on the Mac historical check. Report actual head, platform,
test counts, and mismatch if any.

## Direct capture lab: Linux first, owner or lab agent

1. Use a separate checkout of official Agave at the exact commit above.
   Check its recorded build prerequisites and available storage. The local
   agent must build the instrumented validator AND ledger tool from the pin;
   record Rust version, build flags, binary hashes and source diff.
2. Generate the instrumented bank.rs in a new output path:
   `python3 research/cv18-direct-clock/direct_clock.py instrument /path/to/agave/runtime/src/bank.rs /tmp/bank.instrumented.rs`.
   Review the one-line diff and copy the instrumented result into the
   separate lab checkout. Build release binaries with pinned dependencies
   (`--locked`); preserve both original and instrumented source hashes.
3. Put both binaries in a release-shaped directory `bin/`, with version.yml
   containing the exact upstream commit. No production or existing node
   modification. Run only on loopback using synthetic accounts and no real
   funds; the existing capture uses ports 18999, 19901 and 20200–20300.
   Ensure ports are free and never kill an unrelated process.
4. Run from the Crust checkout root:
```sh
PYTHONPATH=.:sdk/python python -B research/cv18-direct-clock/capture_instrumented.py \
    --release /path/to/lab-release --output /path/to/new-evidence \
    --validator-sha256 EXACT_VALIDATOR_SHA256 \
    --ledger-tool-sha256 EXACT_LEDGER_TOOL_SHA256 \
    --instrumented-bank /tmp/bank.instrumented.rs
PYTHONPATH=.:sdk/python python -B research/cv18-direct-clock/direct_clock.py replay /path/to/new-evidence
```
The wrapper retains existing isolated capture behavior and manifests the actual
modified binaries as an instrumented lab build, not an official release.
It will fail if timestamps are missing, rather than reconstructing them.
The existing capture itself needs the pinned runtime/tooling and the one-node
first-epoch corpus may produce a different number of blocks on every run.
Do not force counts or hash equality. Compare every produced block and all
final accounts with that run's independent reference.

## Current evidence / limits

Seven unit tests of parsing and instrumentation pass, and the old capture
is correctly refused because it has no direct markers. One-line patch
mechanically verified on the exact upstream bank.rs blob; instrumented
Agave not built/run yet. No new direct-input bank-hash parity is claimed.
The wrapper still uses the reference node's captured input; future work
must authenticate actual ledger/block footer bytes and leader identities,
then multiple validators/forks/epoch transitions, stake quorum, switch
proofs and durable tower. No voting, no public deployment, no real funds.
