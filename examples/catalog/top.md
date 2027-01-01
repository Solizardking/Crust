# Program catalog

Everything in Crust that you can build on, and what is known about each. **None of it had a security review. Do not use it with real money.** One program was repeated by somebody else: TANGJIE-0212 proved the 9 rules of `agent_budget` again on a Mac, and got the same bytes and compute units.

| Word | It means | It does not mean |
|---|---|---|
| Proved rules | Z3 found that every rule written in the program holds in its compiled bytes, for every input | that the rules say all that matters, or that the program is safe |
| Broken copies refused | copies with one mistake each were given to the prover, and it refused all of them | that it finds every mistake |
| Calls in whole lives | the compiled program ran in a Solana test VM beside a separate book, and every byte of its account was the same after every call | a run on a public network |
| Repeated by somebody else | a recorded repeat of the proof on these exact bytes, by a person outside | that they ran our calls in whole lives, or reviewed the code |
| `none`, `not run`, `no record` | we have nothing | that something is wrong |

## Two programs, looked at longer

[agent_budget](../programs/agent_budget.crust) and [ticket_reservation](../programs/ticket_reservation.crust) each lived 300 lives of 40 random calls, also wrong ones: zero, far too much, the wrong person. 24,000 calls, **0 different**, and every refusal came for the right reason. The book for the tickets was written by Jarvis-184 for #730, apart from the program.

| | Rules proved, both builds | Calls taken | Calls refused | Bytes, plain and optimized | Compute units, middle call |
|---|---:|---:|---:|---:|---|
| agent_budget | 9 | 9,794 | 2,206 | 1,744 and 1,712 | spend 73 and 70, set_limit 80 and 79 |
| ticket_reservation | 24 | 8,612 | 3,388 | 2,688 and 2,552 | hold 48 and 45, confirm 69 and 64 |

The compute units are for the instruction alone, in one test VM. They are not a comparison with other languages.

## Check it

```bash
python3 -m pip install --only-binary=:all: --require-hashes -r native/requirements-install.lock
python3 examples/catalog/catalog.py check     # compiles everything again. A second
python3 examples/catalog/lives.py check       # the 24,000 calls again. Ten seconds
python3 examples/catalog/catalog.py prove     # every proof again. Minutes. CRUST_LEAN has to name Lean 4.36.0
```

Start your own: copy a file from [`examples/programs`](../programs/README.md), change it, then `./crust program FILE.crust --out-dir build`.

## Not in here

- The six small programs on Devnet are in [program-proofs.md](../../docs/program-proofs.md). Those are old bytes. That page does not show what is there today.
- **Not run:** ARM64, hosted checks, a public network, a security review.
- For agents: `catalog.json` could be one read-only answer of the MCP server, next to the starter programs of #1105. That is a proposal. Nothing is hosted.

