# Proof Foundry

**Don't trust the developer. Verify the software.**

One small Solana program goes all the way, from its `.crust` source to a passport that another person can check. It is a
local demo with made-up people and amounts. Nothing is signed, sent or deployed, and nobody has reviewed its security.

The program is [`pay_once.crust`](../../examples/programs/pay_once.crust): a fund that pays each invoice once.

## What was done, and what was not

| Step | Result | Status |
|---|---|---|
| Source to bytes | 8,584 bytes, twice the same | checked by the author |
| Rules on the compiled bytes | 7 of 7 hold for every input, says Z3 5.5.0 | checked by the author |
| Theorems about a model | 8, accepted by Lean 4.36.0, no new axioms | checked by the author |
| The model beside the Crust bank | 1,200 calls, 0 different | checked by the author |
| The Crust bank beside Agave 4.5.2 | 1,200 calls, 4,204 accounts, 0 different | checked by the author |
| The same by a second person | | **not run** |
| ARM64, hosted CI | | **not run** |
| Security review | | **not done** |

**The gap.** No theorem says that the compiled bytes do what the Lean model does. The model was written by hand, and the
two were only compared on these calls. The rules on the bytes are a separate proof, by Z3, which Lean does not check. In the
1,200 calls one reason to refuse never came up: a sum that does not fit in 64 bits.

## The eight theorems

All are in [`PayOnce.lean`](PayOnce.lean), about any number of calls in any order.

| Name | In words |
|---|---|
| `no_invoice_twice` | No invoice is paid twice |
| `paid_is_the_sum` | The fund's total is the sum of its payments |
| `nothing_is_lost` | Money only moves |
| `only_the_owner_pays` | A payment needs the owner's signature |
| `refusal_changes_nothing` | A refused call changes nothing |
| `owner_stays` | The owner never changes |
| `a_paid_invoice_is_refused` | A paid invoice is refused for ever |
| `the_story` | One small example runs as written |

They use `propext` and `Quot.sound` at most. They assume that a signature means what it says, and that whoever holds the
owner's key is the owner.

## Repeat it

Linux x86-64 or a Mac. You need Git, Python 3.12 or newer, and [Lean 4.36.0](https://github.com/leanprover/lean4/releases/tag/v4.36.0)
as `lean` on your PATH. No wallet, no key, and no network after the install.

```bash
git clone --branch claude/foundry https://github.com/Solizardking/Crust.git crust-foundry
```

```bash
cd crust-foundry && python3 -m venv .venv && .venv/bin/pip install z3-solver==5.5.0 solders==0.29.0
```

```bash
.venv/bin/python research/foundry/golden.py check evidence/foundry/pay_once
```

```bash
.venv/bin/python research/foundry/workbench.py check evidence/foundry/crust402
```

The first check takes about 20 seconds and 500 MiB with Lean. It names each step that it could not compare, for example
`agave: checked there, not_run here`. Everything else must be the same, also on a Mac. The second needs Node 22 or newer,
because it asks the TypeScript SDK too.

For the Agave step you build the runner once. That takes Rust, some minutes and some gigabytes:

```bash
cargo build --release --locked --manifest-path research/cv14/m4/agave/Cargo.toml --target-dir /tmp/crust-agave
```

```bash
.venv/bin/python research/foundry/golden.py check evidence/foundry/pay_once --agave /tmp/crust-agave/release/crust-cv14-m4-agave
```

Please write down your system, the commit, and what the commands printed, also if something is different. Only a run by
somebody who did not write this, on their own machine, counts as independent. We can't do that ourselves.

## Look at it

```bash
.venv/bin/python -m studio
```

Then open `/foundry` on the address that it prints. The page shows the recorded files and hashes them again in your
browser. It compiles nothing. On a hosted Studio it asks for the GitHub sign-in that Studio already has.

## Crust402, simulated

[`workbench.py`](workbench.py) puts the parts of Crust402 on one table: an invoice, a payment by the real program in a local
bank, what the seller could see, and the delivery. The delivery follows the rules in
[`research/crust402/settlement`](../crust402/settlement), where Lean proves them for a model.

```bash
.venv/bin/python research/foundry/workbench.py demo
```

Every event is one line in a journal, written before anything else happens. After a restart the journal gives the same
books. A line that was written twice counts once. A last line that was cut off is named and not counted, and nothing more is
written until the owner repairs it. A changed or missing line stops the reading. This was tested with files that were cut
and changed, and not with a real power cut.

The receipt names five files. The compiler, the SDKs and the bank below them are not among those, so there is a second
passport beside the first: [`workbench-passport-2.json`](../../evidence/foundry/crust402/workbench-passport-2.json). It adds
the exact source commit, the hash of the journal, and one line that says what was not verified. Its check unpacks that commit
into an empty folder, runs the workbench that is in there, and compares every byte:

```bash
.venv/bin/python research/foundry/source_commit.py check evidence/foundry/crust402
```

It shows that this commit makes these files, and not that no other commit does. The first passport has not changed, and its
ID is still found. A clone without that commit gets `NOT CHECKED` and the command that fetches it.

This is not a payment service. It knows no network, no wallet and no person.

## Files

| File | What it is |
|---|---|
| [`golden.py`](golden.py) | All steps, and the check |
| [`bank.py`](bank.py) | One more System instruction for the Crust bank, for one case only |
| [`PayOnce.lean`](PayOnce.lean), [`Replay.lean`](Replay.lean) | The model with its theorems, and the walk through the calls |
| [`workbench.py`](workbench.py), [`pay.ts`](pay.ts) | Crust402 on one table, and the TypeScript side |
| [`source_commit.py`](source_commit.py) | The second passport of the payment, with its source commit, and the check |
| [`../../evidence/foundry`](../../evidence/foundry) | The recorded files, and the attempts that failed |
| [`PLAN.md`](PLAN.md) | What is done, what blocks, and what the owner decides |
| [`STORY.md`](STORY.md) | Drafts: demo scripts, a short post, and the Proof Challenge. Nothing is published |
