# The factory

One command takes an example program from its source to a package that somebody else can check. It is a front door to tools that Crust already has, and adds no compiler, prover or
registry. The page is `/factory`, and it is a preview.

```bash
pip install z3-solver==5.5.0 solders==0.29.0
python3 tools/factory.py make counter my-counter     # build, prove, replay, measure, package
python3 tools/factory.py check my-counter            # do it all again and compare every byte
python3 tools/factory.py verify                      # compare the recorded 25 with their sources. Seconds, nothing runs
```

`make` also says whether your files are the same as the recorded ones. It needs no network, no wallet and no key. Most programs take under half a minute, and `launch_curve` takes over one.

## The stations

| Station | What does the work | What a good result means |
|---|---|---|
| Build | `compiler/` | The same source gave the same bytes twice |
| Prove | `verify/program.py` with Z3 | Each rule in the source holds for every input, on the compiled bytes |
| Replay | `examples/catalog/` in LiteSVM | After each of 6,000 calls the whole account is what a separate Python model says |
| Measure | The same replay | Compute units of the accepted calls. No comparison with another program |
| Passport | `verify/proof_passport.py` | One list of which files belong together. Not a proof by itself |
| Second person | Nobody yet, for these exact files | Somebody else repeated these exact bytes, and a third person accepted the receipt |

Six programs have no separate model yet: `escrow`, `token_escrow`, `launch_curve`, `rescue_refund`, `shrincs_signer` and `set_scoreboard`. Their replay says `not_run`.

## The record

`site/factory-runs/ID.json` has the schema `crust/factory-manifest/draft-1`. It holds the inputs with their hashes, every rule, the six stations, what is not covered, and the hash of every
file. Each station has two separate words, because a job that ended says nothing about what it found:

- `process`: `queued`, `running`, `completed`, `failed`, `blocked` or `not_started`.
- `fact`: `checked_by_author`, `repeated_by_someone_else`, `failed`, `not_run`, `blocked`, `unsupported`, `observed` or `simulated`.

`tools/factory.py` refuses a record whose words say more than its evidence. For example: a proof with one open rule, a replay with a difference, a passport without a proof, or a review of
other bytes, by the author, or accepted by the reviewer. The page shows green for `repeated_by_someone_else` only, and no program has that today.

`site/factory.json` is the list for the page. `docs/factory-lines.json` holds the words about the seven lines. After you change it, run `python3 tools/factory.py list`.

[Who checked which program](factory-coverage.md) is one table of all 25.

## For a reviewer

1. Use your own machine. Run `make` for one program or all of them.
2. Compare the hash of `program.so`, the number of rules, and the number of calls and differences. Times are in `measured.json`, and those may differ.
3. Send the result with the [replay form](https://crust.trade/program-library.html#replay-challenge). Say what was different or did not run.

A maintainer then adds a receipt with your name, your system, the hash of the program, a link, and who accepted it. Nothing adds itself.

## What it does not do

It runs no code of visitors, and the page runs nothing. It signs, pays and deploys nothing. A passport is not an audit, and a hash does not say who made a file.

To take it back, remove the page, `site/factory*`, `tools/factory.py` and the route, then run `python3 tools/site_routes.py --write`. Nothing else depends on them.
