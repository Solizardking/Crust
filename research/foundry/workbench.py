"""Crust402 on one table: an invoice, a payment that the real program makes in a local test bank, what the service saw, and the delivery.

    python workbench.py demo                 the whole story, in words
    python workbench.py run OUT              the same with its journal, receipt and passport in the new folder OUT
    python workbench.py check FOLDER         makes it again and compares
    python workbench.py journal FILE         what a journal says, also when its last line was cut off

Everything is made up, and nobody signs. "Final" means: in a block of this local bank, with another block after it. No
network has seen anything. The rules for handing over are those of research/crust402/settlement, where Lean proves them for a model.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "research/crust402/settlement")]
import golden as G  # noqa: E402
import settlement as S  # noqa: E402

LABEL = "SIMULATED"
LOCAL, SOL_ITSELF = 0, 0                    # the number of this bank as a "network", and the asset
RESOURCE = b'{"weather": "sunny", "made_up": true}'
SERVICE, PERMISSION, MOST = 2, 3 * G.SOL, G.SOL       # cem sells. Ben pays from his fund
NEXT = {S.WAITING: "waiting for its payment", S.SETTLED: "paid, not handed over yet", S.DELIVERED: "paid and handed over", S.RELEASED: "never paid, and its money is free again"}


def number(data):
    """A hash as a number, as the model wants it."""
    return int.from_bytes(sha256(data).digest()[:8], "big")


class Journal:
    """One line for each event, written and synced before anything else happens. The state is what the lines say, and nothing else is kept.

    Each line holds its number and the hash of the line before. So a line that is written twice counts once, and a line that was changed or
    is missing stops the reading. A last line without its end is an event that nobody acted on: it is named, and not counted."""

    def __init__(self, path, rules, permission):
        self.path, self.rules, self.permission = Path(path), rules, permission
        self.read()

    def read(self):
        raw = self.path.read_bytes() if self.path.exists() else b""
        *lines, rest = raw.split(b"\n")
        self.service, self.events, self.last, self.twice, self.incomplete = S.Service(self.rules, self.permission), [], "", 0, rest
        before = None
        for line in lines:
            if line == before:
                self.twice += 1
                continue
            row = json.loads(line)
            if (row["n"], row["after"]) != (len(self.events), self.last):
                raise ValueError(f"the journal breaks at event {len(self.events)}")
            self.apply(row["event"], row["answer"])
            before, self.last = line, G.sha(line)
        return self

    def apply(self, event, wanted=None):
        kind, *what = event
        make = {"reserve": lambda i: [S.Invoice(**i)], "look": lambda e: [S.Evidence(**e)], "absent": lambda *x: x, "deliver": lambda id: [id]}[kind]
        answer = getattr(self.service, kind)(*make(*what))
        if wanted not in (None, answer):
            raise ValueError(f"event {len(self.events)} was answered with {wanted}, and the rules say {answer}")
        self.events.append((event, answer))
        return answer

    def write(self, *event):
        """The answer of the rules, after the line is on disk."""
        if self.incomplete:
            raise ValueError("the last line is incomplete. Repair the journal first")
        event, n = json.loads(json.dumps(event)), len(self.events)
        answer = self.apply(event)
        line = json.dumps({"n": n, "after": self.last, "event": event, "answer": answer}, separators=(",", ":"), sort_keys=True).encode()
        with open(self.path, "ab") as file:
            file.write(line + b"\n")
            file.flush()
            os.fsync(file.fileno())
        self.last = G.sha(line)
        return answer

    def repair(self):
        """Cuts off the unfinished last line, on the owner's word only."""
        if self.incomplete:
            with open(self.path, "r+b") as file:
                file.truncate(self.path.stat().st_size - len(self.incomplete))
        return self.read()


class Local:
    """A bank with the invoice fund of ben in it."""

    def __init__(self):
        source = (G.ROOT / G.PROGRAM).read_text()
        self.made = G.compile_program(source)
        self.idl = G.idl(self.made.program)
        self.app, self.height = G.App(self.idl, G.PROGRAM_ID), 0
        self.people = {p: G.name(f"workbench {p}") for p in G.PEOPLE}
        self.fund = G.name("workbench fund")
        genesis = {G.ledger.LEADER: G.Account(G.ledger.LEADER_LAMPORTS), G.FEES: G.Account(1000 * G.SOL)} | {k: G.Account(G.EACH) for k in self.people.values()}
        self.chain = G.Chain(genesis, G.m4.CONFIG, {}, G.ledger.LEADER, G.ledger.blockhash(0))
        self.chain.bank = G.Bank(genesis, G.m4.CONFIG, {G.PROGRAM_ID: self.made.elf})
        ben = self.people["ben"]
        opened = self.block(G.Transaction(G.FEES, (self.app.create("Fund", self.fund, G.FEES), self.app.instruction("open", {"fund": self.fund, "owner": ben}),
                                                   self.app.instruction("deposit", {"fund": self.fund, "from": ben}, {"amount": PERMISSION}))))
        assert opened.error is None, opened

    def block(self, *txs):
        """The next block. Returns the outcome of its last transaction."""
        hash_, outcome = G.ledger.blockhash(self.height), None
        for tx in txs:
            outcome = self.chain.execute(tx, hash_)
        self.height += 1
        self.chain.end_block(G.ledger.blockhash(self.height))
        return outcome

    def payment(self, invoice, amount, to="cem"):
        """What ben would sign, and the number of that one transaction in the next block."""
        made = G.Transaction(G.FEES, (self.app.instruction("pay", {"fund": self.fund, "owner": self.people["ben"], "to": self.people[to]}, {"invoice": G.name(f"workbench invoice {invoice}"), "amount": amount}),))
        return made, number(G.m4.message(self.chain.bank, made, G.ledger.blockhash(self.height)))

    def pay(self, tx, transfer, to="cem"):
        """Runs it, and says what anybody could see from outside: who has how much more. Nothing is copied from the invoice."""
        before = self.chain.bank.get(self.people[to]).lamports
        outcome = self.block(tx)
        self.block()                        # one more block on top, so it counts as final here
        return {"network": LOCAL, "transfer": transfer, "payer": 1, "service": G.PEOPLE.index(to), "asset": SOL_ITSELF, "amount": self.chain.bank.get(self.people[to]).lamports - before,
                "final": True, "failed": outcome.error is not None}, outcome


def same_in_typescript(bank, calls):
    """The same instructions from both SDKs, byte by byte. None if there is no Node that reads TypeScript."""
    asked = [({"fund": bank.fund, "owner": bank.people["ben"], "to": bank.people["cem"]}, {"invoice": G.name(f"workbench invoice {n}"), "amount": a}) for n, a in calls]
    mine = [[i.program_id, [[a.address, a.signer, a.writable] for a in i.accounts], i.data.hex()] for i in (bank.app.instruction("pay", *x) for x in asked)]
    try:
        done = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", str(HERE / "pay.ts")], capture_output=True, text=True, timeout=60,
                              input=json.dumps({"idl": bank.idl, "program": G.PROGRAM_ID, "calls": [{"accounts": x, "args": {**y, "amount": str(y["amount"])}} for x, y in asked]}))
    except OSError:
        return None
    if done.returncode:
        raise SystemExit(f"the TypeScript SDK stopped: {done.stderr[-400:]}")
    if json.loads(done.stdout) != mine:
        raise SystemExit("the two SDKs make different instructions")
    return len(mine)


def story(journal):
    """Three invoices: one goes well, one is never paid, one payment is too small. Returns the rows to show, and the bank."""
    bank, rows = Local(), []
    book = Journal(journal, S.Rules(LOCAL, SERVICE, SOL_ITSELF, MOST), PERMISSION)

    def say(step, words, answer, **more):
        rows.append({"step": step, "says": words, "answer": S.REASONS[answer], "ok": answer == 0, **more})

    def bill(n, amount, until):
        tx, transfer = bank.payment(n, amount)
        made = {"id": n, "network": LOCAL, "payer": 1, "service": SERVICE, "asset": SOL_ITSELF, "amount": amount, "resource": number(RESOURCE), "transfer": transfer, "last_height": bank.height + until}
        return tx, made, book.write("reserve", made)
    quarter = G.SOL // 4
    tx, first, answer = bill(1, quarter, 10)
    say("invoice", "Cem asks Ben for 0.25 test SOL", answer)
    say("delivery", "Ben wants the goods before he paid", book.write("deliver", 1))
    seen, outcome = bank.pay(tx, first["transfer"])
    say("payment", f"The program pays it in the local bank, for {outcome.units:,} compute units", 0, error=outcome.error)
    say("evidence", "Cem looks at his own balance and at the transaction", book.write("look", seen))
    say("delivery", "The goods are handed over", book.write("deliver", 1))
    say("delivery", "Ben asks for them again", book.write("deliver", 1))
    again, _ = bank.payment(1, quarter)
    _, outcome = bank.pay(again, 0)
    say("payment", "The same invoice is paid again by mistake. The program refuses", 0, error=outcome.error)
    _, second, answer = bill(2, quarter, 3)
    say("invoice", "A second invoice", answer)
    say("evidence", "Cem shows the first payment for it", book.write("look", {**seen}))
    say("evidence", "Nothing has come yet, but it still can", book.write("absent", LOCAL, 2, bank.height))
    while bank.height <= second["last_height"]:
        bank.block()
    say("evidence", "Nothing came, and now it cannot any more", book.write("absent", LOCAL, 2, bank.height))
    tx, _, answer = bill(3, 2 * quarter, 10)
    say("invoice", "A third invoice, for 0.5", answer)
    short, transfer = bank.payment(3, quarter)
    seen, _ = bank.pay(short, transfer)
    say("evidence", "Ben's transaction pays 0.25 only, so it is another transaction", book.write("look", seen))
    say("delivery", "Cem keeps the goods", book.write("deliver", 3))
    return rows, bank, book


def run(folder):
    """Writes the journal, then reads it again as after a restart."""
    journal = folder / "journal.jsonl"
    rows, bank, book = story(journal)
    fresh = Journal(journal, book.rules, book.permission)
    if fresh.service.numbers() != book.service.numbers() or fresh.events != book.events:
        raise SystemExit("the journal says something else after a restart")
    checked = same_in_typescript(bank, [(n, a) for n in range(1, 6) for a in (1, G.SOL // 4, G.U64)])
    fund = bank.app.decode("Fund", bank.chain.bank.get(bank.fund).data)
    settled = sum(i.amount for i, stage in book.service.rows if stage in (S.SETTLED, S.DELIVERED))
    folder_of = {"program": G.PROGRAM, "rules for the delivery": "research/crust402/settlement/Settlement.lean", "rules in Python": "research/crust402/settlement/settlement.py", "workbench": "research/foundry/workbench.py", "bank": "research/foundry/bank.py"}
    receipt = {
        "schema": "crust/crust402-workbench/draft-1", "label": LABEL, "network": "NOT RUN. A local test bank in memory", "signatures": "NOT RUN. Nobody signed", "security_review": "NOT AUDITED",
        "story": rows, "invoices": [{"id": i.id, "amount": i.amount, "stage": stage, "says": NEXT[stage]} for i, stage in book.service.rows],
        "books": {"permission": PERMISSION, "left": book.service.left, "paid_says_the_program": fund["paid"], "handed_over_or_settled": settled, "paid_but_for_no_invoice": fund["paid"] - settled},
        "journal": {"sha256": G.sha(journal.read_bytes()), "events": len(book.events), "same_after_a_restart": True, "after_a_power_cut": "NOT RUN"},
        "sdk": {"instructions_compared": checked, "different": 0, "languages": ["Python", "TypeScript"]} if checked else {"instructions_compared": "NOT RUN", "why": "no Node that reads TypeScript"},
        "elf_sha256": G.sha(bank.made.elf), "files": {k: {"file": f, "sha256": G.sha((G.ROOT / f).read_bytes())} for k, f in folder_of.items()}}
    raw = G.dump(receipt).encode()
    card = {"schema": "crust/proof-passport/draft-1", "kind": "crust402-workbench", "status": LABEL, "receipt_sha256": G.sha(raw), "elf_sha256": receipt["elf_sha256"], "invoice_sha256": G.sha(json.dumps(book.events[0][0][1], sort_keys=True).encode()),
            "model_sha256": receipt["files"]["rules for the delivery"]["sha256"], "recorded_theorems": ["always", "delivered_was_seen", "never_over_the_permission", "not_released_early", "one_transfer_one_invoice", "refusal_changes_nothing"],
            "recorded_network": "NOT RUN", "independent_replay": "not_run", "proof_verified_by_passport": False, "security_review": "NOT AUDITED",
            "scope": "Which files and which made-up invoice belong together. It is no proof of a payment, and no promise that somebody was paid."}
    (folder / "workbench.json").write_bytes(raw)
    (folder / "workbench-passport.json").write_text(G.dump(card))
    return receipt


def words(receipt):
    yield f"{receipt['label']}. Made-up people and amounts, no network, nobody signed.\n"
    for row in receipt["story"]:
        yield f"{row['step']:<10}{row['says']}. {row.get('error') or row['answer']}"
    yield "\n" + "\n".join(f"invoice {i['id']}: {i['says']}" for i in receipt["invoices"])
    books = receipt["books"]
    yield f"\nThe program paid {books['paid_says_the_program']:,} lamports. {books['handed_over_or_settled']:,} fit an invoice, and {books['paid_but_for_no_invoice']:,} fit none: somebody has to talk about that."


def main():
    import tempfile
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("demo", "run", "check", "journal"))
    parser.add_argument("path", type=Path, nargs="?")
    asked = parser.parse_args()
    if asked.what == "demo":
        with tempfile.TemporaryDirectory() as folder:
            print("\n".join(words(run(Path(folder)))))
    elif not asked.path:
        parser.error("a path is missing")
    elif asked.what == "run":
        asked.path.mkdir(parents=True)
        print("\n".join(words(run(asked.path))))
    elif asked.what == "check":
        with tempfile.TemporaryDirectory() as folder:
            run(Path(folder))
            other = [f for f in ("journal.jsonl", "workbench.json", "workbench-passport.json") if (Path(folder) / f).read_bytes() != (asked.path / f).read_bytes()]
        print(f"DIFFERENT: {', '.join(other)}" if other else "The same journal, receipt and passport.")
        raise SystemExit(bool(other))
    else:
        book = Journal(asked.path, S.Rules(LOCAL, SERVICE, SOL_ITSELF, MOST), PERMISSION)
        print(f"{len(book.events)} events, {book.twice} written twice and counted once" + (", and an unfinished last line that does not count" if book.incomplete else ""))
        print("\n".join(f"invoice {i.id}: {NEXT[stage]}" for i, stage in book.service.rows))


if __name__ == "__main__":
    main()
