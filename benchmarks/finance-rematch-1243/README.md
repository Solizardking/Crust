# Independent Finance rematch for #1243

Three independently rebuilt Finance ELFs ran on each input. The published corpus and the held-out corpus each contain 10,000 accepted and 2,000 rejected cases per operation, across 14 operations. Each seed therefore accounts for 504,000 measured VM executions. The controls run separately.

| Corpus | Cases | Candidate mean CU | Baseline mean CU | Rootbit mean CU | Candidate vs Rootbit lower / equal / higher |
| --- | ---: | ---: | ---: | ---: | ---: |
| published accepted | 140,000 | 110.1233 | 110.4091 | 139.8631 | 83,581 / 27,647 / 28,772 |
| published rejected | 28,000 | 45.4996 | 45.7853 | 54.8914 | 24,198 / 820 / 2,982 |
| held out accepted | 140,000 | 109.9568 | 110.2425 | 139.7381 | 83,663 / 27,716 / 28,621 |
| held out rejected | 28,000 | 45.5959 | 45.8816 | 54.9397 | 24,219 / 782 / 2,999 |

On the published accepted inputs, the candidate used fewer CU than baseline on 40,000 cases, tied on 100,000 and used more on zero. It saved one CU on each Vesting, Rent Transition, Compute Budget and Block Fit input. Its ELF was 9,944 bytes, versus 9,952 for baseline and 8,392 for Rootbit. All measured outputs and application accounts matched. Every refusal was instruction zero, Custom(1), in each lane. Both corpora completed with zero exclusions.

The receipts give the per-operation and overall mean, p50, p95 and maximum CU. Percentiles use nearest rank. Each paired triple counts lower, equal and higher CU for the first named program. Every operation has equal weight within its accepted or rejected group.

## Pins and provenance

The contribution is original benchmark code and measurements submitted under Apache-2.0. The fork base was Crust main `75b48f1bdc0178e2cd26f78b79027fdba2247ceb`. The exact commits, generator hashes, platform-specific Solders extension, artifact and corpus digests are in [freeze.json](freeze.json).

| Input | Source and use |
| --- | --- |
| Crust baseline | #1241 base revision. Compile `native/examples/finance_amm.crust` with the pinned Finance compiler. The compiler and native files are covered by the Apache-2.0 entries in Crust's REUSE.toml. |
| Dispatch candidate | Compile the baseline and apply the upstream research dispatch transformation separately in the original and reviewed #1241 trees. These builds produced identical bytes. The later changes between the two pins are in proof, test and documentation files. The Crust Evaluation License permits local evaluation and publication of benchmark results. |
| Rootbit 3.5 | SrMessiSOL/rootbit, MIT. Compile `compare/full.root` with `--range-opt --compact-errors`. Use the pinned Rootbit generator for the joint accepted corpus. |
| Accepted oracle | Rootbit's generator imports the pinned Lean-Client/lean-rattle vector generator and oracle for their documented local replay. That checkout includes component notices for Lean AMM, Rattle and the validator. We found no repository-wide license grant for the two vector scripts. They remain external dependencies. This submission includes only their identifiers, hashes and aggregate measurements. |
| Refusal oracle | The Crust rematch's seeded mixture of realistic and boundary values, filtered through `native.finance_reference` in opcode order. The published receipt pins the sampling algorithm and seed. The accepted CSV has an upstream digest. The two rejection-stream digests are new measurements. |

No executable, oracle source, external corpus or vendor code is included. The original and reviewed candidate sources, the Crust baseline, Rootbit and the vector checkout must be available locally for preparation.

## Replay

Use clean checkouts at the five commits in the manifest. In the commands below, run from the common directory containing the fork checkout `Crust`, Crust checkouts `baseline`, `dispatch-original` and `dispatch-reviewed`, and the external checkouts `rootbit-source` and `lean-rattle`. Choose a new output directory for each preparation. The runner checks every input digest before loading the VM.

The measured environment used Linux x86-64, CPython 3.12.13, Solders 0.29.0, jsonalias 0.1.1 and typing-extensions 4.16.0. The dispatch and Rootbit tests used z3-solver 5.5.0.0. The isolated environment already contained the dependencies. The corresponding wheels match Crust's `native/requirements-install.lock`. A fresh environment can be installed with `python -m pip install --require-hashes -r Crust/native/requirements-install.lock`.

```sh
bench=Crust/benchmarks/finance-rematch-1243
python "$bench/prepare.py" baseline dispatch-original dispatch-reviewed rootbit-source lean-rattle data
cmp data/freeze.json "$bench/freeze.json"
python "$bench/replay.py" data published > published.json
python "$bench/replay.py" data held_out > held_out.json
cmp published.json "$bench/published.json"
cmp held_out.json "$bench/held_out.json"
(cd "$bench" && sha256sum -c SHA256SUMS)
```

Preparation uses each pinned source tree in a separate Python process for the binary build. `prepare.py` contains the exact compiler invocations. It draws the published cases with `compare/full.py lean-rattle --joint 10443294274603112228`. A fresh seed, 8855736812920184602, was drawn before candidate measurements and recorded separately. The published digest protects the CSV bytes, including oracle outputs and row order. For refusals the hashed stream consists of successive 80-byte little-endian inputs. Each trace digest binds those input bytes, the verified 48-byte state, the three CU counts (little-endian u64) and the JSON error triple followed by LF, in candidate, baseline, Rootbit order.

The harness creates one identically configured `LiteSVM()` per lane in the same process. Each uses the default features of the exact pinned Solders extension. Program and state identifiers, opcode, input bytes, writable permissions and initial account are identical. Every call starts with a 48-byte all-ones account. The runner checks the complete application account, including owner, balance, executable flag and rent epoch. It verifies all six words against both the accepted CSV and the Crust integer reference. On refusal it checks instruction zero's typed custom error and the complete unchanged application account. The ephemeral VM fee payer is separately checked for exactly the synthetic 5,000-lamport fee, with all other fields preserved. Both accepted and rejected paths check for empty return data and no inner instructions.

The controls change one expected output byte and present a different payload for one lane. The first must fail the state check. The second must fail equal-work admission before scoring. Both run outside the denominator.

## Independent checks

The same preparation and both replays were run from a separate clean checkout of the signed implementation. Both freezes and receipts were compared byte for byte. GNU sha256sum 8.30 independently verified all eight regenerated input files. Git 2.25.1 was used for the checkouts.

The original upstream two-lane runner was also invoked from the clean checkout. To repeat it with the directories above, use the following commands.

```sh
(cd Crust && python -m native.finance_rematch ../data/baseline.so ../data/rootbit.so ../data/published.csv --seed 10443294274603112228) > upstream-control.json
python - <<'PY'
import json
from pathlib import Path
old = json.loads(Path("Crust/native/receipts/finance-full-14-op-rematch.json").read_text())
new = json.loads(Path("upstream-control.json").read_text())
assert new == {k: v for k, v in old.items() if k != "protocol"}
PY
(cd Crust && python -m unittest discover -s tests -p 'test_native_finance*.py' -v)
(cd dispatch-reviewed && python -m unittest discover -s research/finance-dispatch -v)
(cd rootbit-source && python -m unittest discover -s tests -p 'test_range35.py' -v)
(cd lean-rattle && python -B vectors/test_oracle.py)
```

All 45 scoped tests passed (23 Crust Finance, 5 dispatch, 8 Rootbit range-profile and 9 vector oracle). Both negative controls failed for their intended reason on each seed. The upstream control reproduced all fields emitted by its runner. Its JSON SHA-256 was `c57b0c95ad4f4fb1b17422a7a0838c1ab9c9faa25caf00519cb27fc7558ab57b`.

## Scope and limitations

This measures 14 arithmetic operations using one synthetic writable account in a local VM. The historical accepted benchmark also used Rootbit's Rust decisions runner. This reproduction used its published Solders cross-check configuration. The upstream freeze records Python 3.12.3. This replay used 3.12.13 and verified the published corpus at the byte level. No optional Rattle or Anchor execution lane was included. Signatures for real transactions, token transfers, CPI workloads, other workloads, network deployment, whole-compiler proofs and reward adjudication are outside this measurement. The scoped suites above were run. Repository-wide release CI was outside the replay.

OpenAI Codex assisted with implementation, local execution, evidence checks and writing under the contributor's direction.
