# PO-CONF-01 · Independent review of fictional observations

[Scope #1107](https://github.com/Solizardking/Crust/issues/1107) · [Assignment #1110](https://github.com/Solizardking/Crust/pull/1110) · [Reviewed #1101 snapshot](https://github.com/Solizardking/Crust/tree/2acc24336b513ec2db0075030740ed82ff66ad36/research/percolator-oracle)

**Result.** The three M0 functions agree with a separate integer reference on 6,240 distinct fictional inputs through both host paths. All 12,480 comparisons matched in each run. The result applies to these inputs and these artifacts only. No protocol compatibility or market use is established.

## What the check distinguishes

| Function | Reference and witnesses | Original | Additional |
| --- | --- | ---: | ---: |
| `observation_fresh` | Membership in the closed interval from max(0, now − age) to now. At now 100 and age 5, 95 passes, 94 and 101 fail. Zero age admits equality. | 1,024 | 28 |
| `median_three` | Sum minus one minimum and one maximum in Python integers. Every ordering of (9, 2, 9) gives 9, including the case with 2 in the middle. | 4,096 | 56 |
| `display_spread` | Maximum minus minimum. Both (2, 9) and (9, 2) yield 7. Equal inputs yield 0. | 1,024 | 12 |

The original replay hashes its expected rows after equality checks. Here each backend's actual values and the reference values feed three separate SHA-256 streams in the original order, using compact JSON arrays followed by LF. The checker compares types too, since Python considers 1 equal to True. All three original digests match the published `result_sha256`. The additional stream includes zero samples, clock 100, age 101 and the exact expiry boundary. Counts and hashes are in [receipt.json](receipt.json).

Three review tests check distinct inputs, concrete witnesses and rejection of five wrong outputs injected on each path (10 negative controls). Four existing function and type-checker regression tests passed. Two runs with different hash seeds produced byte-identical review receipts. Both original M0 replays separately matched the pinned upstream receipt byte for byte.

## Offline reproduction

Tested with CPython 3.12.16 on Linux, Crust 0.1.0. Review base `dd836d11ec08e890c7a5a2086ec53c4a7a357d60` and the M0 compiler base `51cc5d198bd567d684ab4f23488f94421ef79a0d` share compiler tree `4467c37ea2eedf34245cd89f1fc4f0cf65f2201b`. The checker verifies the compiler source digest and the M0 inputs, IR and emitted Python against fixed pins before executing the generated module. It never imports the upstream replay.

Run from the review checkout with the pinned #1101 commit already available locally. If the two checkouts are separate, use `git -C /path/to/Crust show` for the extraction step. No network or external packages are needed.

```sh
set -eu
rev=2acc24336b513ec2db0075030740ed82ff66ad36
src=research/percolator-oracle
d=evidence/po-conf-01
tmp=$(mktemp -d)
export PYTHONPATH=.
test "$(git rev-parse HEAD:compiler)" = 4467c37ea2eedf34245cd89f1fc4f0cf65f2201b
for file in observation.crust replay.py receipt.json; do
    git show "$rev:$src/$file" > "$tmp/$file"
done
python3 -BS -m compiler check "$tmp/observation.crust"
for target in python ir-json; do
    python3 -BS -m compiler compile "$tmp/observation.crust" --target "$target" --out "$tmp/$target"
done
sha256sum "$tmp/python" "$tmp/ir-json"
python3 -BS -m unittest discover -s "$d" -p 'test_review.py' -v
python3 -BS -m unittest -v tests.test_compiler.FnDifferentialTests tests.test_compiler.TypeErrorTests
for seed in 1 2; do
    PYTHONHASHSEED=$seed python3 -BS "$d/review.py" "$tmp" > "$tmp/check-$seed.json"
    cmp "$tmp/check-$seed.json" "$d/receipt.json"
    PYTHONHASHSEED=$seed python3 -BS "$tmp/replay.py" > "$tmp/original-$seed.json"
    cmp "$tmp/original-$seed.json" "$tmp/receipt.json"
done
```

A different source, compiler or emitted artifact must be reviewed before changing any pin. The review receipt SHA-256 is `67009bcbce8a67a44b5990f43b3965d99f966510f1c67e4e1c856687e526dbda`.

## Evidence boundaries at the same revision

- **M0, reproduced here.** Source type-check, IR JSON and Python emission, interpreter and generated Python execution. The IR was hashed only. Both host paths share a frontend. Finite agreement cannot establish all u64 behavior.
- **M1, source and receipt inspection.** The helper block from line 29 of `m1/observation_report.crust` matches M0 from line 2 byte for byte. The wrapper uses the first and third values for spread. With (2, 100, 9), the specified pair gives 7 while the full range would give 98. Freshness becomes a 0/1 field. The receipt reports 10 rule entries including a repeated Boolean-range invariant.
- **M2, model inspection.** The Lean `Allowed` relation assumes preserved configuration and a bounded step. The history theorem carries those premises forward. It supplies no authenticity check or executable refinement. Lean and leanchecker were not run here.
- **M3, source and receipt inspection.** The reading record checks a bounded change and retains a numeric label and limit. Its seven reported rule entries concern this separate program. Both M1 and M3 receipts cite Z3 5.5.0 and verifier tree `31115ff4e04bb1af6029fb68536be0600a21b3b6`. No ELF rebuild, byte proof or solver run here.
- **M4, receipt inspection only.** The recorded ELF digest equals M3's, distinct from M1's. Solders LiteSVM 0.29.0 reports one initialization and 80 matching updates for the record. That count provides no runtime coverage for M0 or M1. No signatures or runtime replay here.

| File under the pinned source directory | SHA-256 checked from file bytes |
| --- | --- |
| `m1/observation_report.crust` | `07acee483abe705651c43b736dd822243201f38dff6bfb174ec3a2bc8d1ed19a` |
| `m1/receipt.json` | `ba4efef04e19b4ec15f23c5a7c6d91647f14d44377703fa0839537facfcf148f` |
| `m2/ObservationPolicy.lean` | `d8022962097b425d8eb580a9f2348d6c14322b83dddecb430af2afdf7b4e49b8` |
| `m3/bounded_sample_record.crust` | `365ef9825f6a65e6cb150650d09d44edccad4bb0687119e26ec0e64bda8ed219` |
| `m3/receipt.json` | `aa5ec5a450f7d133d71601b530428c46be7ab0de7ec83600e7ce625341ed82b5` |
| `m4/receipt.json` | `ac41f3af7fc8c8eaf9426c99cfd09441bccfde11d431f45d3f803b903a8aa8ef` |

Reported ELF SHA-256 values, read from receipts only, are `227baaa4b6fbf4ff5df95a00f3f00a01fd1451dc3435f87a2dc2186077cb2b7b` (M1, 1,336 bytes) and `ea91abf68bb5b452eeae2598d8caf8be75c5940f06091905a37216836b23fa89` (M3/M4, 952 bytes per M3). Neither ELF is part of the M0 test.

**Unsupported.** No real feeds, publisher identity, units, confidence policy, price decisions, Percolator ABI or parity, Agave, consensus, voting, transactions, trading, settlement, funds or deployment. The review does not clear the M5 market-use gates.

Original Apache-2.0 review under `evidence/`. AI assisted with code, test execution and documentation. No upstream source, third-party implementation or binary is redistributed.
