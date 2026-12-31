# Proof of Memecoiners

A free lesson that runs on your own computer: take a small Solana program, write what must stay true, prove it, break it, and prove it again. It needs no wallet and no funds. The examples are unaudited.

```bash
python3 app.py --port 8765
```

Open http://127.0.0.1:8765. It needs only Python, and was tested with 3.12 and 3.13. The page and the MCP endpoint at `/mcp` show recorded results. They run no proofs, take no uploads, and sign and send nothing.

## What is recorded

| Program | Rules | ELF | ELF SHA-256 |
|---|---:|---:|---|
| `agent_budget` | 9 of 9 | 1,744 bytes | `2afa17716abdbae65e11837737a7a600998a3e5eb9177a9b37d283e5fcdcb02a` |
| `token_escrow` | 8 of 8 | 9,880 bytes | `85e650ff7d3f48bbc17cfc4568504a1fa2d4f8185cb2367765f28dcccca55ea6` |
| `launch_curve` | 35 of 35 | 17,048 bytes | `1ed8c0f72946df2f5ccd2a260b47e4f81ead73adb482b070ac0dca237398ab05` |

`evidence/m0` is the first run, unchanged. `evidence/replay` is a second run. Apart from the time taken, the two sets of receipts are the same.

**Broken versions.** Four versions have one check removed or changed. Each fails on one rule, with an input that breaks it. Their ELFs are not here.

**What the rules miss.** Take out the checks on which key signs and `agent_budget` still proves 9 of 9. Take out the buyer check on `release` and `token_escrow` still proves 8 of 8. The real programs have these checks, but no rule asks for them. A full score only covers the rules somebody wrote. Those two versions are in `evidence/gaps`. Do not deploy them.

**Lean.** Lean 4.36.0 accepts two theorems about a hand-written model of `agent_budget`. They use only `propext` and `Quot.sound`. Lean refuses a false version of the claim, and proves that it is false. Nobody has proved that the model matches the source or the compiled bytes.

## Status

| Question | Answer |
|---|---|
| Rules hold for the compiled bytes | Yes, under Crust's model of sBPF, for the rules above |
| Lean model | `agent_budget` only |
| Run in LiteSVM or an Agave VM | Not run |
| Run on macOS or ARM64 | Not run |
| Repeated by another person | No. Both runs were made by AI agents working for the project's owner |
| Compared with deployed bytes | Not run |
| Security review of this service | None. Keep it on your own computer |
| Independent builders | 0 of 10 |

## Replay it on Mac or Linux

The proofs run with no network once the solver is installed. This takes a few minutes.

```bash
git clone https://github.com/Solizardking/Crust crust-m0
git -C crust-m0 checkout 69e50b904809702a056ae5f2b307ee19c3cb7bc8
python3 -m venv venv && . venv/bin/activate
python -m pip install z3-solver==4.15.4.0
sh replay.sh crust-m0 out
```

It proves the three programs, the four broken versions and the two gap versions, checks each ELF against its receipt, and compares every receipt with the recorded one. It also runs the Lean files if Lean 4.36.0 is installed. To compare a single receipt:

```bash
python3 app.py --compare agent_budget out/agent_budget/agent_budget.proof.json
```

A match shows that two files agree. It does not show that anyone ran the proof, so the result stays `UNKNOWN` until a second person rebuilds it. A newer compiler or solver needs its own receipts. Do not replace these.

## Tests

```bash
python3 -B -m unittest -v test_service
python3 -B -m unittest -v test_mcp_client   # skipped unless the official `mcp` package is installed
python3 -B build_manifest.py                # the manifest and checksums match the files
sha256sum -c SHA256SUMS                     # on a Mac: shasum -a 256 -c SHA256SUMS
```

## How evidence is checked

The service reads the files again for every request. It refuses a program if any of its files is missing, changed or a link, if a receipt has an unknown field, a repeated key or a wrong type, or if the two receipts disagree. A refused program shows no numbers, and `/ready` answers 503.

`evidence.py` holds the SHA-256 of `MANIFEST.json`. That catches a changed file. It is not a signature: anyone who can edit this folder can also change the pin. The manifest is unsigned until the owner sets up a release process.

The service listens on 127.0.0.1 only and refuses other hosts and origins. A request body is limited to 32 KiB, a connection to 10 seconds, and the server to 32 connections at once. There is no sign-in, because it is not meant for a network.

The MCP endpoint offers `pom_catalog`, `pom_receipt` and `pom_negative_control`, all read-only, for protocol versions 2025-11-25 and 2025-06-18.

License: Apache-2.0. The code, tests and evidence here were made with AI agents.
