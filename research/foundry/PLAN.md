# Where the Foundry stands

Written on 2027-01-01, by the author of the code. Base: main `1b43b79427ae`.

## What it uses

Nothing here is a second compiler, prover, registry or passport.

| Part | Reused from | State |
|---|---|---|
| Program and its rules | `examples/programs/pay_once.crust` | on main |
| Compiler, prover | `compiler/`, `verify/program.py` | on main |
| Passport | `verify/proof_passport.py`, format `draft-1`, unchanged. The Foundry adds its own part beside it | on main |
| Crust bank and the Agave runner | `research/cv14/m4`, `cv16`, `cv17` | on main |
| Rules for the delivery | `research/crust402/settlement` | draft, [#1443](https://github.com/Solizardking/Crust/pull/1443) |
| Evidence list of Crust402 | `research/crust402` | draft, [#1442](https://github.com/Solizardking/Crust/pull/1442), [#1452](https://github.com/Solizardking/Crust/pull/1452) |
| Example catalog | `site/crust-example-catalog.json` | draft, [#1454](https://github.com/Solizardking/Crust/pull/1454) on [#1453](https://github.com/Solizardking/Crust/pull/1453) and [#1449](https://github.com/Solizardking/Crust/pull/1449) |

## Milestones

| | What | State | Next evidence |
|---|---|---|---|
| F0 | Base, map, blockers | done | |
| F1 | The demo, twice from a clean checkout | done by the author | |
| F2 | The page and passport lookup, local, desktop and mobile | done by the author | a look by the owner |
| F3 | Somebody else repeats it, on Linux x86-64 and a Mac with ARM64 | **not run** | their system, commit and output |
| F4 | Release | **blocked** by F3 and everything below | |

**One known failure.** `tests/test_studio_prove.py` wants a link on a page for each program in Studio. Draft #1454 adds twelve
programs to Studio without such links, so this test fails there and on everything above it. It passes on #1453. We did not
change that draft, because somebody else works on it.

## Other tracks

| Track | Here | Not here |
|---|---|---|
| Percolator, oracle, AMM | Linked through the evidence pages | No new claim, and no market |
| Observer, DAS | Linked. What an RPC server says is observed, not proved | |
| MCP | Two recorded files in the read-only catalog that exists | No new tool |
| Benchmarks | Cost and time of this one run | No comparison with others |
| Software Factory | Not connected. Its hosted jobs are off | |
| EdgeNet and z402 | Not connected. Needs its own review of license and origin | |

## Before a release, each on its own

1. Another person repeats it on Linux x86-64, and one on a Mac with ARM64.
2. The drafts above are reviewed and merged in order. Their authors sign off their own commits.
3. Hosted CI runs again. It is stopped by an account billing lock, and a local pass does not replace it.
4. Somebody who did not write it reviews the page, the sign-in and the server part.
5. For Crust402: proof of who paid on a real network, and people who run and watch the service. None of it exists.
6. The owner says yes to the merge. Merging to main publishes it.

To take it back: revert the merge. The page has its own folder, the server one branch in `do_GET`, and no stored data.

## For Galleyla, only after the scope is agreed

The scope is proposed in [#1199](https://github.com/Solizardking/Crust/issues/1199#issuecomment-8288811653) and not answered yet.
A good first piece would be the repeat of `workbench.py check`, and then an invoice of their own with made-up numbers. It is
voluntary and has no reward attached.
