# Blood 0.0.22, 0.0.26 and 0.0.28: a small compatibility recipe

This builds two small programs with three pinned Blood releases and compares what they do. The programs were
written for this recipe. This is an independent project, not part of Blood or endorsed by it.

```
python3 recipe.py                    # downloads all three official archives
python3 recipe.py --archives DIR     # uses archives that you already have
python3 recipe.py --archives DIR --output /tmp/blood-replay.json
```

It needs Linux x86-64, Python 3.12 or later and Clang 16+ (with a native linker). It checks the SHA-256 of each archive and does not use an
installed Blood or its caches. It fails if the results differ from this table:

| | 0.0.22 | 0.0.26 | 0.0.28 |
|---|---|---|---|
| `calc`: check, lint, native tests, VM tests, build | Pass | Pass | Pass |
| `calc`: 2,214 answers compared with Python integers | 0 wrong | 0 wrong | 0 wrong |
| `pattern`: `Order { LIMIT }`, where `LIMIT` is also a constant | Builds, prints `false` | Refused: `unreachable_match_arm` | Refused: `unreachable_match_arm` |
| `pattern`: `Order { LIMIT: LIMIT }` | Prints `false` | Prints `false` | Prints `false` |

## The difference

In 0.0.22, `{ LIMIT }` in a pattern compares the field with the constant `LIMIT`. In 0.0.26 it binds a new local
name, so it matches everything. The [0.0.26 release notes](https://github.com/anomalyco/blood/releases/tag/v0.0.26)
call this a silent change. Here it is not silent: the arm after it can no longer be reached, so the compiler refuses
the program. `{ LIMIT: LIMIT }` compares in all three releases. Version 0.0.28 preserves the 0.0.26 behavior in this example.

## Limits

[result.json](result.json) preserves the author-reported Linux x86-64 / Clang 18.1.3 run.
[independent-result.json](independent-result.json) records a separate Linux x86-64 / Python 3.12.16 / Clang 19.1.7 replay. Both release archives matched the SHA-256 digests published by GitHub Releases; all 4,428 arithmetic outputs (2,214 per release) and both pattern outcomes matched.
[three-release-result.json](three-release-result.json) records a new Linux x86-64 / Python 3.12.16 / Clang 19.1.7 replay of all three releases: 6,642 arithmetic outputs matched, all 15 check/lint/test/build stages passed, and two clean runs produced byte-identical JSON. Blood 0.0.28 was pinned to the official immutable [release](https://github.com/anomalyco/blood/releases/tag/v0.0.28), target `c3b7430d145ebedb7248e0b92a86780d14c8c211`. The previous two-release receipts above remain unchanged.
The default replay prints JSON; use --output to save a new receipt without overwriting the published evidence.
AI assistance was used to prepare the examples and recipe; this is independent downstream compatibility research, not a formal proof or upstream endorsement. These are samples, not every feature or input. ARM64,
macOS and Windows were not run. Releases 0.0.23 to 0.0.25 and 0.0.27 were not run.
