# Program catalog

Everything in Crust that you can build on, and what is known about each. **None of it had a security review. Do not use it with real money.** One program was repeated by somebody else: TANGJIE-0212 proved the 9 rules of `agent_budget` again on a Mac, and got the same bytes and compute units.

| Word | It means | It does not mean |
|---|---|---|
| Proved rules | Z3 found that every rule written in the program holds in its compiled bytes, for every input | that the rules say all that matters, or that the program is safe |
| Broken copies refused | copies with one mistake each were given to the prover, and it refused all of them | that it finds every mistake |
| Checks a rule notices | we took out each `require` of the program, one at a time. This many times the proof no longer went through | that the other checks are wrong. But the proof would not notice if one of them was lost |
| Calls in whole lives | the compiled program ran in a Solana test VM beside a separate book, and every byte of its account was the same after every call | a run on a public network |
| Repeated by somebody else | a recorded repeat of the proof on these exact bytes, by a person outside | that they ran our calls in whole lives, or reviewed the code |
| `none`, `not run`, `no record` | we have nothing | that something is wrong |

## 19 programs, called 228,000 times

Each of 19 programs lived 150 lives of 40 random calls, plain and optimized, also wrong ones: zero, far too much, the wrong person. Beside it a book in Python, written apart from the program, said what should happen. **0 different.** The program took 111,626 calls and refused 116,374, each for the reason that the book gave. The numbers of each program are in [`lives.json`](lives.json). The book for the tickets was written by Jarvis-184 for #730. The other 18 are [ours](books.py), by the same author as most of the programs, so they are not an outside check.

One check never refused a call: `card.sum >= card.marks * card.worst` in `score_card`. It is always true there, and is in the source because the prover needs it as a hint.

## A proof only sees what its rules say

We took each `require` out of each program, one at a time, and asked the prover again. In the 12 new programs the proof broke every time. In most older ones it did not. For example, `agent_budget` without `require owner == budget.owner;` still proves all its rules, because no rule says who may change the limit. **The check is there and it works: the calls in whole lives saw it refuse.** But if somebody deleted it, the proof would not tell.

Sometimes that is harmless. `ticket_reservation` may lose `require count <= event.held;`, because the subtraction after it refuses the same calls. Which checks each program would lose silently is in [`guards.json`](guards.json). Rules for the missing ones are the next step for those programs.

## 12 programs are new

`counter`, `attendance`, `document_versions`, `evidence_status`, `library_loan`, `two_person_rule`, `tournament`, `classroom_poll`, `lab_quota`, `unit_converter`, `price_quote` and `score_card`. We wrote them for this folder as examples to learn from. None is a port of somebody's program, and none copies code. What each one leaves out is in the comment at its top.

Two ideas from the plan are not here. Crust programs cannot hold text yet, so there is no example for the details of an NFT. And a bounded inventory is a funded task of somebody else (#725).

## Check it

```bash
python3 -m pip install --only-binary=:all: --require-hashes -r native/requirements-install.lock
python3 examples/catalog/catalog.py check     # compiles everything again. A second
python3 examples/catalog/lives.py check    # the 228,000 calls again. A minute
python3 examples/catalog/catalog.py prove     # every proof again. Minutes. CRUST_LEAN has to name Lean 4.36.0
python3 examples/catalog/guards.py counter    # one program: which checks does a rule notice
python3 examples/catalog/catalog.py find quota # look for a program by a word
```

Start your own: copy a file from [`examples/programs`](../programs/README.md), change it, then `./crust program FILE.crust --out-dir build`.

## Not in here

- The six small programs on Devnet are in [program-proofs.md](../../docs/program-proofs.md). Those are old bytes. That page does not show what is there today.
- **Not run:** ARM64, hosted checks, a public network, a security review.
- For agents: `catalog.json` could be one read-only answer of the MCP server, next to the starter programs of #1105. That is a proposal. Nothing is hosted.

