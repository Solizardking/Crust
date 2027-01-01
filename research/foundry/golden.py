"""One program all the way: from its .crust source to a passport that another person can check.

    python golden.py run [--agave RUNNER] OUT      every step, into the new folder OUT
    python golden.py check FOLDER [--agave RUNNER] every step again, and compares with that folder
    python golden.py show FOLDER                   what the folder says, in words

The program is examples/programs/pay_once.crust, a fund that pays each invoice once. All people, invoices and amounts are
made up. Nothing is signed or sent, and there is no network. Needs z3, Lean 4.36.0 on PATH, and Rust's Agave runner of
research/cv14/m4/agave only for the step "agave". A step that could not run says so, and nothing else takes its place.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import random
import resource
import struct
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "sdk/python")]
from compiler.program import idl  # noqa: E402
from compiler.program_sbpf import compile_program  # noqa: E402
from crust_sdk.app import App, AccountMeta, Instruction, address_bytes  # noqa: E402
from research.cv14.m1.bank import Account, Transaction  # noqa: E402
from research.cv14.m1.replay import SOL, name  # noqa: E402
from research.cv14.m4 import ledger, replay as m4  # noqa: E402
from research.cv14.m4.bank import Chain  # noqa: E402
from research.foundry.bank import AssignBank as Bank  # noqa: E402
from verify.program import ONCE_SHA256  # noqa: E402
from verify.proof_passport import make_passport  # noqa: E402

PROGRAM = "examples/programs/pay_once.crust"
LIVES, CALLS, EACH, PEOPLE = 30, 40, 10 * SOL, ("ada", "ben", "cem", "dana")
U64 = 2**64 - 1
PROGRAM_ID, FEES = name("foundry pay_once"), name("foundry pays the fees")
#: What the numbers of `step` in PayOnce.lean mean.
REASONS = ("done", "the accounts or a signature are wrong, or the fund is open or closed when it should not be", "the payer and the receiver are the same", "not the owner", "an amount of nothing",
           "this invoice was paid before", "more than the fund can spend", "the sum does not fit in 64 bits", "the wallet does not have enough")
#: The codes that the program may return for each reason. 1, 3 and 4 are the same for every Crust program, and 4 does not say whose lamports are missing.
CODES = ((), (1, 3), (3,), (6000,), (6001,), (5,), (4,), (2,), (4,))
AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
STEPS = ("source", "build", "rules", "lean", "model", "crust_bank", "agave", "second_person")


def sha(data):
    return sha256(data).hexdigest()


def dump(value):
    return json.dumps(value, indent=1) + "\n"


# The calls

def life(n):
    """Calls as numbers, the way PayOnce.lean reads them. Most of them nearly fit, so that every reason comes up."""
    rng, rough, opened = random.Random(f"foundry life {n}"), 0, False
    for at in range(CALLS):
        signed = int(rng.random() > .04)
        who = 0 if rng.random() < .9 else rng.randrange(1, 4)
        dice = rng.random()
        if not opened and (dice < .7 or at > 3) or dice < .03:
            yield 0, who if opened else 0, signed           # the first owner is always ada
            opened |= bool(signed)
        elif dice < .25:
            amount = rng.choice((0, 1, U64, 11 * SOL, *[rng.randrange(SOL)] * 8))
            rough += amount if amount < SOL else 0
            yield 1, rng.randrange(4), amount, signed
        else:
            to = rng.randrange(1, 4) if rng.random() < .95 else who
            amount = rng.choice((0, U64, rough, rough + 1, *[rng.randrange(1, rough // rng.choice((2, 8, 20)) + 2)] * 8))
            yield 2, who, to, rng.randrange(25), amount, signed


def person(n, p):
    return name(f"foundry {n} {PEOPLE[p]}")


def transaction(app, n, call, is_open):
    """The same call as instructions, written by the SDK."""
    kind, *numbers, signed = call
    fund, who = name(f"foundry {n} fund"), person(n, numbers[0])
    if kind == 0:
        made = app.instruction("open", {"fund": fund, "owner": who})
        first = () if is_open else (app.create("Fund", fund, FEES),)
    elif kind == 1:
        made, first = app.instruction("deposit", {"fund": fund, "from": who}, {"amount": numbers[1]}), ()
    else:
        _, to, invoice, amount = numbers
        made, first = app.instruction("pay", {"fund": fund, "owner": who, "to": person(n, to)}, {"invoice": name(f"invoice {invoice}"), "amount": amount}), ()
    if not signed:
        made = Instruction(made.program_id, tuple(AccountMeta(a.address, a.signer and a.address != who, a.writable) for a in made.accounts), made.data)
    return Transaction(FEES, (*first, made))


def corpus(app, elf):
    """Accounts, program, blocks and the calls behind them. Each life has one call in each block."""
    genesis = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS), FEES: Account(1000 * SOL)} | {person(n, p): Account(EACH) for n in range(LIVES) for p in range(4)}
    lives, is_open, blocks = [list(life(n)) for n in range(LIVES)], [False] * LIVES, [[]]
    for at in range(CALLS):
        block = []
        for n in range(LIVES):
            call = lives[n][at]
            block.append((f"life {n}, call {at}: {call}", transaction(app, n, call, is_open[n]), ledger.blockhash(at)))
            is_open[n] |= call[0] == 0 and call[-1] == 1
        blocks.append(block)
    return genesis, {PROGRAM_ID: elf}, blocks, lives


# The steps

def lean(lives):
    """Checks both files and lets Lean walk through the calls. Returns what Lean printed for each life, and the theorems."""
    version = subprocess.run(["lean", "--version"], capture_output=True, text=True, check=True).stdout.strip()
    if not version.startswith("Lean (version 4.36.0,"):
        raise OSError("this is not Lean 4.36.0")
    once = (ROOT / "lean/Once.lean").read_bytes()
    if sha(once) != ONCE_SHA256:
        raise SystemExit("lean/Once.lean is not the file that the prover names")
    with tempfile.TemporaryDirectory() as folder:
        def call(*args, **more):
            done = subprocess.run(["lean", "-DwarningAsError=true", *args], env={**os.environ, "LEAN_PATH": folder}, cwd=HERE, capture_output=True, text=True, timeout=300, **more)
            if done.returncode:
                raise SystemExit(f"Lean refuses {args[-1]}: {(done.stdout + done.stderr)[-900:]}")
            return done.stdout
        call(str(ROOT / "lean/Once.lean"))
        said = call("-o", f"{folder}/PayOnce.olean", "PayOnce.lean")
        asked = "".join(f"9 {len(PEOPLE)} {EACH}\n" + "".join(" ".join(map(str, c)) + "\n" for c in calls) for calls in lives)
        rows = [tuple(map(int, line.split())) for line in call("--run", "Replay.lean", input=asked).splitlines()]
    axioms = {line.split("'")[1].rsplit(".", 1)[1]: sorted(line.split("[")[1].rstrip("]").split(", ")) if "[" in line else [] for line in said.splitlines() if " axiom" in line}
    if not axioms or any(set(a) - AXIOMS for a in axioms.values()):
        raise SystemExit(f"unexpected axioms: {axioms}")
    return version, axioms, [rows[n * CALLS:(n + 1) * CALLS] for n in range(len(lives))]


def same_as_model(app, blocks, results, model):
    """Every call of the bank beside the model: the reason, the fund, all four wallets and the mark. Returns the error of each reason."""
    errors, units, tag = {}, {}, app._tags["Fund"]
    paid = [set() for _ in range(LIVES)]
    for at, (block, (outcomes, _, held, _)) in enumerate(zip(blocks[1:], results, strict=True)):
        for n, ((title, tx, _), got) in enumerate(zip(block, outcomes, strict=True)):
            reason, total, free, count, *wallets = model[n][at]
            numbers = tuple(map(int, title.split("(")[1].rstrip(")").split(", ")))
            fund = held[name(f"foundry {n} fund")]
            if (got.error is None) != (reason == 0):
                raise SystemExit(f"{title}: the model says {REASONS[reason]}, the bank says {got}")
            code = got.error and int(got.error.split("Custom(")[1].rstrip(")")) if got.error is None or "Custom(" in got.error else got.error
            if reason and code not in CODES[reason]:
                raise SystemExit(f"{title}: the model says {REASONS[reason]}, the bank says {got.error}")
            errors.setdefault(reason, set()).add(code)
            if fund.data:
                owner = fund.data[8:40]
                if fund.data[:8] != tag or struct.unpack("<Q", fund.data[40:])[0] != total or fund.lamports != app.reserve("Fund") + free or owner != address_bytes(person(n, 0)):
                    raise SystemExit(f"{title}: the fund is not what the model says")
            elif (total, free, count) != (0, 0, 0):
                raise SystemExit(f"{title}: there is no fund")
            for p, have in enumerate(wallets):
                if person(n, p) in held and held[person(n, p)].lamports != have:
                    raise SystemExit(f"{title}: {PEOPLE[p]} has {held[person(n, p)].lamports}, the model says {have}")
            if numbers[0] == 2:
                mark = held[tx.instructions[-1].accounts[3].address]
                paid[n] |= {numbers[3]} if reason == 0 else set()
                if len(paid[n]) != count or (numbers[3] in paid[n]) != (mark.owner == PROGRAM_ID):
                    raise SystemExit(f"{title}: the mark is not what the model says")
            if reason == 0:
                units.setdefault(("open", "deposit", "pay")[numbers[0]], []).append(got.units)
    return errors, units


def steps(runner=None):
    """Returns (the receipt without any time in it, the files, the measurements)."""
    source = (ROOT / PROGRAM).read_bytes()
    watch, clock = {}, time.perf_counter()

    def lap(what):
        nonlocal clock
        now = time.perf_counter()
        watch[what], clock = round(now - clock, 2), now
    done = {"source": {"status": "checked", "file": PROGRAM, "sha256": sha(source), "bytes": len(source), "license": "Apache-2.0", "origin": "written for Crust"}}
    made = compile_program(source.decode())
    again = compile_program(source.decode()).elf
    if again != made.elf:
        raise SystemExit("two builds gave different bytes")
    lap("build twice")
    done["build"] = {"status": "checked", "elf_sha256": sha(made.elf), "elf_bytes": len(made.elf), "same_bytes_twice": True,
                     "compiler_sha256": {f: sha((ROOT / f).read_bytes()) for f in ("compiler/program.py", "compiler/program_sbpf.py")}}
    try:
        from verify.program import prove_program
        proof = prove_program(source.decode(), made)
    except ImportError:
        proof = None
    lap("rules")
    if proof:
        if proof["status"] != "proved":
            raise SystemExit("a rule is not proved")
        done["rules"] = {"status": "checked", "checker": f"Z3 {proof['toolchain']['z3']}, on the compiled bytes", "proved": len(proof["rules"]), "stated": len(proof["rules"]), "paths": proof["bytes"].get("paths"),
                         "rules": [{"instruction": r["instruction"], "rule": r["rule"]} for r in proof["rules"]], "limits": proof["limits"]}
    else:
        done["rules"] = {"status": "not_run", "why": "z3-solver is not installed"}
    app = App(idl(made.program), PROGRAM_ID)
    genesis, programs, blocks, lives = corpus(app, made.elf)
    calls = [c for calls in lives for c in calls]
    corpus_sha = sha(json.dumps(lives, separators=(",", ":")).encode())
    try:
        version, axioms, model = lean(lives)
        done["lean"] = {"status": "checked", "checker": version, "files": {f: sha((ROOT / f).read_bytes()) for f in ("lean/Once.lean", "research/foundry/PayOnce.lean")}, "theorems": axioms,
                        "about": "a model that was written by hand from the source, and the general fact that a mark is used once. No theorem here is about the compiled bytes"}
    except OSError as error:
        model = None
        done["lean"] = {"status": "not_run", "why": str(error)}
    lap("lean")
    chain = Chain(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0))
    chain.bank = Bank(genesis, m4.CONFIG, programs)
    results = m4.run(chain, blocks, only_included=True)
    lap("crust bank")
    facts, answers = m4.facts_sha256(results), [o for outcomes, *_ in results for o in outcomes]
    done["crust_bank"] = {"status": "checked", "engine": "the Crust bank (research/cv16 and cv17, with Assign from research/foundry/bank.py)", "calls": len(answers), "taken": sum(o.error is None for o in answers), "refused": sum(o.error is not None for o in answers),
                          "blocks": len(results), "corpus_sha256": corpus_sha, "facts_sha256": facts}
    units = {}
    if model:
        errors, units = same_as_model(app, blocks, results, model)
        seen = {REASONS[r]: {"calls": sum(row[0] == r for rows in model for row in rows), "codes_of_the_program": sorted(filter(None, errors[r]))} for r in sorted(errors)}
        done["model"] = {"status": "checked", "compared": "after each call the reason, the fund, the wallets of those who take part, and the invoice's mark", "calls": len(calls), "different": 0, "reasons": seen,
                         "reasons_never_seen": [r for n, r in enumerate(REASONS) if n not in errors]}
    else:
        done["model"] = {"status": "not_run", "why": "Lean did not run"}
    lap("compare with the model")
    if runner:
        asked = m4.request(genesis, programs, blocks, chain)
        asked["watch"] = [k for k in asked["watch"] if k not in chain.bank.programs]
        rows = m4.agave(runner, asked)
        count, end, theirs = m4.check(blocks, genesis, results, rows)
        if theirs != facts or end != chain.bank.accounts:
            raise SystemExit("Agave ends in another state")
        done["agave"] = {"status": "checked", "engine": "the bank of Agave 4.5.2, in research/cv14/m4/agave", "calls": len(answers), "accounts_compared": count, "different": 0, "facts_sha256": theirs,
                         "compared": "error, fee, compute units, every account after each block, and the sum of all lamports. Signatures are not checked"}
    else:
        done["agave"] = {"status": "not_run", "why": "no runner was given"}
    lap("agave")
    done["second_person"] = {"status": "not_run", "why": "nobody else has repeated this yet"}
    receipt = {"schema": "crust/foundry-receipt/draft-1", "program": "pay_once", "label": "LOCAL, TEST ONLY", "steps": {k: done[k] for k in STEPS},
               "files": {f"research/foundry/{f}": sha((HERE / f).read_bytes()) for f in ("golden.py", "bank.py", "PayOnce.lean", "Replay.lean")},
               "not_proved": ["that the compiled bytes do what the Lean model says. They were only compared, on these calls", "that Z3 is right. Its answers are not checked by Lean",
                              "anything about a network, a signature, or the person who holds the owner's key"],
               "not_run": ["ARM64", "hosted CI", "a deployment", "a security review"]}
    files = {"pay_once.crust": source, "pay_once.so": made.elf, "receipt.json": dump(receipt).encode()}
    if proof:
        files["proof.json"] = dump(proof).encode()
        files["passport.json"] = dump(passport(source, made.elf, files["proof.json"], receipt, files["receipt.json"])).encode()
    measured = {"schema": "crust/foundry-measurements/draft-1", "about": "one run on one machine. It may differ everywhere else, so it is not part of the passport", "machine": f"{platform.system()} {platform.machine()}, {os.cpu_count()} cores",
                "python": platform.python_version(), "seconds": watch, "peak_memory_mib": {"this process": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // (1024 if sys.platform == "linux" else 1024**2),
                                                                                        "Lean or Agave": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // (1024 if sys.platform == "linux" else 1024**2)},
                "compute_units": {k: {"calls": len(v), "lowest": min(v), "middle": sorted(v)[len(v) // 2], "highest": max(v)} for k, v in sorted(units.items())}}
    return receipt, files, measured


def passport(source, elf, proof, receipt, raw):
    """The passport of `verify/proof_passport.py`, unchanged, and under `foundry` what this path adds."""
    made = make_passport(source, elf, proof)
    return {**made, "foundry": {"schema": "crust/foundry-evidence/draft-1", "receipt_sha256": sha(raw), "steps": {k: v["status"] for k, v in receipt["steps"].items()},
                                "theorems": sorted(receipt["steps"]["lean"].get("theorems", {})), "corpus_sha256": receipt["steps"]["crust_bank"]["corpus_sha256"],
                                "facts_sha256": receipt["steps"]["crust_bank"]["facts_sha256"], "not_proved": receipt["not_proved"], "security_review": "NOT AUDITED"}}


def check(folder, runner=None):
    """Runs every step again. A step that is missing on one side is named and is not a difference."""
    folder = Path(folder)
    old, (new, files, _) = json.loads((folder / "receipt.json").read_bytes()), steps(runner)
    wrong, skipped = [], []
    for what in ("pay_once.crust", "pay_once.so"):
        if (folder / what).read_bytes() != files[what]:
            wrong.append(f"{what} has other bytes")
    if old.get("files") != new["files"] or set(old) != set(new):
        wrong.append("the receipt is from other scripts")
    for step in STEPS:
        mine, theirs = new["steps"][step], old["steps"].get(step, {})
        if "checked" in (mine["status"], theirs.get("status")) and mine["status"] != theirs.get("status"):
            skipped.append(f"{step}: {theirs.get('status')} there, {mine['status']} here")
        elif {**mine, "checker": None} != {**theirs, "checker": None}:
            wrong.append(f"{step} says something else")
    saved = json.loads((folder / "passport.json").read_bytes())
    if saved != passport((folder / "pay_once.crust").read_bytes(), (folder / "pay_once.so").read_bytes(), (folder / "proof.json").read_bytes(), old, (folder / "receipt.json").read_bytes()):
        wrong.append("the passport does not belong to these files")
    return wrong, skipped


def words(receipt):
    for step, row in receipt["steps"].items():
        say = {"source": lambda: f"{row['file']}, {row['bytes']:,} bytes", "build": lambda: f"{row['elf_bytes']:,} bytes, twice the same", "rules": lambda: f"{row['proved']} of {row['stated']} rules hold for every input, says {row['checker']}",
               "lean": lambda: f"{len(row['theorems'])} theorems about a model", "model": lambda: f"{row['calls']:,} calls, {row['different']} different from the model",
               "crust_bank": lambda: f"{row['calls']:,} calls, {row['taken']} taken and {row['refused']} refused", "agave": lambda: f"{row['calls']:,} calls and {row['accounts_compared']:,} accounts, {row['different']} different"}
        yield f"{step:<14}{row['status']:<9}{say[step]() if row['status'] == 'checked' else row['why']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("run", "check", "show"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--agave", type=Path)
    asked = parser.parse_args()
    if asked.what == "show":
        print("\n".join(words(json.loads((asked.folder / "receipt.json").read_bytes()))))
    elif asked.what == "run":
        receipt, files, measured = steps(asked.agave)
        asked.folder.mkdir(parents=True)
        for file, raw in {**files, "measured.json": dump(measured).encode()}.items():
            (asked.folder / file).write_bytes(raw)
        print("\n".join(words(receipt)))
    else:
        wrong, skipped = check(asked.folder, asked.agave)
        print("\n".join([*(f"not compared, {s}" for s in skipped), *(f"DIFFERENT: {w}" for w in wrong), *([] if wrong else ["Everything else is the same. This was a repeat on this machine, by whoever ran it."])]))
        raise SystemExit(bool(wrong))


if __name__ == "__main__":
    main()
