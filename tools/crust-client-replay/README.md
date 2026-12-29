# CL-03 · Offline comparison of the six piggy-bank records

For [#559](https://github.com/Solizardking/Crust/issues/559). All six ordered
steps of the pinned candidate, integer reference and receipt agree with
[transition.crust](transition.crust). The final saved amount is 100 out of 100.
These are fixed synthetic state records. No client, VM, wallet or network
access is needed to compare them.

At the cap, adding zero succeeds and adding one fails. Neither operation
changes the balance. A comparison of balances alone would miss that difference.

## Reproduce the report

The [original report](https://github.com/Solizardking/Crust/issues/559#issuecomment-8074989672)
and this PR use the same checker, Crust model, tests and expected output.
There are two separate inputs to a reproduction.

- **Synthetic records** come from [#556](https://github.com/Solizardking/Crust/pull/556)
  at `0da10870f7006baf75f5c2c35e82e911b9ebaa64`. The PR base has a newer
  `client.py`. Passing that checkout as the record directory correctly fails
  the input check. Extract the six original files as shown below.
- **Compiler** comes from this checkout. The PR was tested on base
  `017fd0d2fcf77ad5d7bbff4c9098782df2e0d649` with compiler tree
  `4467c37ea2eedf34245cd89f1fc4f0cf65f2201b`. The first issue report used
  `4acf041b5dc307d0296566840db75c94a52825d6` with compiler tree
  `c8152a5c2c660a5be1d07236c2960c6a608246ef`. Both produced the same report.

Use the repository compiler and Python's standard library. The runs used
CPython 3.11.15, 3.12.13 and 3.13.14 on Windows x86-64 and Git 2.56.0.windows.4.
No package installation is needed. Substitute `python3` for `python` if needed.

Run from the root of a disposable checkout of this PR. Use fresh paths for
`../cl03-data.zip`, `../cl03-tree` and `../transition.ir.json`. If the
pinned input commit is missing in a shallow clone, fetch it once before
going offline.

```sh
git fetch --no-tags --no-recurse-submodules --depth=1 https://github.com/Solizardking/Crust.git 0da10870f7006baf75f5c2c35e82e911b9ebaa64
```

The following commands use only local files.

```sh
git rev-parse HEAD:compiler
git archive --format=zip --output=../cl03-data.zip 0da10870f7006baf75f5c2c35e82e911b9ebaa64 examples/programs/piggy_bank.crust research/crust-client/client.py research/crust-client/transcripts.py research/crust-client/candidate-transcript.json research/crust-client/reference-transcript.json research/crust-client/receipt.json
python -B -S -m zipfile -e ../cl03-data.zip ../cl03-tree
python -B -S -m compiler check tools/crust-client-replay/transition.crust
python -B -S -m compiler compile tools/crust-client-replay/transition.crust --target ir-json --out ../transition.ir.json
python -B -S tools/crust-client-replay/test_compare.py -v
python -B -S tools/crust-client-replay/compare.py ../cl03-tree
python -B -S tools/crust-client-replay/compare.py ../cl03-tree --check
```

[observed.json](observed.json) is the raw report. It records the six input
SHA-256 values, the checker and Crust source digests, the compiler IR digest,
the normalized digest and all six rows. [run.txt](run.txt) records the tests,
compiler output, three reproductions and two expected rejections. The final
command re-derives the report and compares its bytes with the checked-in
copy. Expected output follows.

```text
PASS 6 ordered steps, report SHA-256 3191b4431b7a9dbae699db10d588d45d99c737a85445f92b6615700ba8c99cea
```

## What is compared

1. Check the raw bytes of the six inputs against fixed pins. Read the two
   producer sources and `piggy_bank.crust` as data only. No producer module
   or SDK is imported.
2. Decode JSON with duplicate-key rejection. Check schema, fixture and
   producer roles. Keep amounts as exact decimal strings including the
   maximum u64. Require genuine JSON booleans for acceptance and integers
   for saved values. Check the receipt's program pin, count, before/after
   chain and final account.
3. Start at 0, with cap 100. The independent Crust predicate compares each
   amount to the **remaining capacity** before adding. In execution order,
   60 succeeds, 50 fails, 40 succeeds, 0 succeeds, 1 fails and the maximum
   u64 fails. Zero at capacity is accepted even though the balance stays
   the same. Compare each field of each stream against the interpreted
   Crust result. Stop on the first discrepancy with a source, step and field.
4. Emit the shared projection with one-based indices. Sort JSON object keys,
   preserve every array position, use compact UTF-8 JSON and append one LF.
   Hash those bytes for `normalized_sha256`. Formatting changes can preserve
   the projection but still invalidate a raw input pin.

## Checks and limits

The 16 tests include a duplicate key, an omitted or duplicated step, a
swap of two steps with equal balances, a reference-only change and three
sources that agree on a wrong outcome. Adding one LF to a disposable
candidate copy produced exit 1. The checker never updates its own pins.

An initial byte comparison against the Windows compiler CLI's IR file
failed because that file used CRLF. Its 159 line endings account for the
entire difference. The report hashes the compiler's UTF-8 LF serialization.
Both digests are logged. The six raw input files receive no conversion.
The original WSL launch failed with `HCS/ERROR_NOT_FOUND`. These runs
cover Windows only.

Agreement concerns declared state fields only. The run did not regenerate
VM outputs, authenticate producers, interpret account-byte hashes, rerun
proofs, or verify the ELF, ledger, consensus or live balances. The checker
uses the repository's function interpreter. This is a separate transition
calculation, with no claim of independent verification of that interpreter.

## Provenance

OpenAI Codex implemented the checker, model and tests, ran the commands
and prepared the report and PR with the account holder's permission.
The tool is offered under Apache-2.0 in the open `tools/` directory.
No third-party implementation, fixture files or dependencies were added.
The input records remain in #556. The report shows derived scalar results
and SHA-256 values for reproducibility.
