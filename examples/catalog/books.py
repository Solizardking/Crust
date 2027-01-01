"""What small example programs should do, in plain Python, written from the words on top of each source.

A book keeps the accounts as lists, the lamports that people paid, and the IDs that are used. `do` changes the book and
returns None, or changes nothing and returns why not. The compiled program has to agree after every call.
"""
MARK, U64 = 890_880, 2**64 - 1     # lamports that a used ID costs
ACCOUNT, LARGE, USED, FUNDS, TWICE = "the account or a signature is wrong", "the number is too large", "this ID was used", "not enough SOL", "one account given twice"
PEOPLE = ("ada", "ben", "cem", "dana")


class Book:
    cells = {}                         # the program's accounts: {name of the account: type}
    opens = {"open": {"it"}}           # which instruction makes which account

    def __init__(self, r):
        self.at, self.paid, self.used = {}, dict.fromkeys(PEOPLE, 0), set()

    def call(self, name, a, signed=True):
        new = {a[c] for c in self.opens.get(name, ()) if c in a} | ({"it"} if self.opens.get(name) == {"it"} else set())
        old = ({a[c] for c in self.types(name) if c in a} or ({"it"} if name != "open" else set())) - new
        if len({a[k] for k in self.same(name) if k in a}) < len([k for k in self.same(name) if k in a]):
            return TWICE
        if not signed or any(c in self.at for c in new) or any(c not in self.at for c in old):
            return ACCOUNT
        return self.do(name, a)

    def types(self, name):
        return ()

    def same(self, name):
        return ()

    def who(self, r, usual):
        return usual if r.random() < 0.88 else r.choice(PEOPLE)

    def mark(self, who, *used):
        if used in self.used:
            return False
        self.used.add(used)
        self.paid[who] += MARK
        return True


def near(r, n, far=0.06):
    """A number that is often just right, often just wrong, and sometimes absurd."""
    return min(max(r.choice((0, 1, U64, U64 - 1, r.randrange(2**64))) if r.random() < far else n + r.choice((-1, 0, 0, 1)) if r.random() < 0.5 else r.randrange(max(1, n) + 2), 0), U64)


class Counter(Book):
    cells = {"counter": "Counter"}

    def start(self, r):
        return "open", {"owner": "ada"}, {}

    def pick(self, r):
        name = r.choice(("add", "add", "add", "reset"))
        return name, {"owner": self.who(r, "ada")}, {"amount": near(r, 10**r.randrange(12), 0.2)} if name == "add" else {}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["owner"], 0, 0]
            return
        c = self.at["it"]
        if a["owner"] != c[0]:
            return f"{name}: not the owner"
        if name == "reset":
            c[1], c[2] = 0, c[2] + 1
        elif a["amount"] == 0:
            return "add: nothing"
        elif c[1] + a["amount"] > U64:
            return LARGE
        else:
            c[1] += a["amount"]


class Attendance(Book):
    cells = {"session": "Session"}

    def start(self, r):
        return "open", {"host": "ada"}, {"seats": r.choice((0, 1, 2, 3, 4, 100, U64))}

    def pick(self, r):
        if r.random() < 0.06:
            return "finish", {"host": self.who(r, "ada")}, {}
        person = r.choice(PEOPLE)
        return "check_in", {"person": person}, {"badge": self.who(r, person)}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["host"], a["seats"], 0, 0]
            return
        s = self.at["it"]
        if name == "finish":
            if a["host"] != s[0]:
                return "finish: not the host"
            if s[3]:
                return "finish: already closed"
            s[3] = 1
        elif a["badge"] != a["person"]:
            return "check_in: the badge of another person"
        elif s[3]:
            return "check_in: closed"
        elif s[2] >= s[1]:
            return "check_in: full"
        elif not self.mark(a["person"], a["badge"]):
            return USED
        else:
            s[2] += 1


class DocumentVersions(Book):
    cells = {"document": "Document"}

    def start(self, r):
        return "open", {"author": "ada"}, {"digest": "text 0"}

    def pick(self, r):
        if r.random() < 0.05:
            return "finalize", {"author": self.who(r, "ada")}, {}
        return "publish", {"author": self.who(r, "ada")}, {"version": near(r, self.at["it"][1] if self.at else 0), "digest": f"text {r.randrange(9)}"}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["author"], 0, a["digest"], None, 0]
            return
        d = self.at["it"]
        if a["author"] != d[0]:
            return f"{name}: not the author"
        if d[4]:
            return f"{name}: final"
        if name == "finalize":
            d[4] = 1
        elif a["version"] != d[1]:
            return "publish: not from the newest version"
        else:
            d[1:4] = d[1] + 1, a["digest"], d[2]


class EvidenceStatus(Book):
    cells = {"evidence": "Evidence"}
    opens = {"record": {"it"}}

    def start(self, r):
        return "record", {"author": "ada"}, {"reviewer": "ben" if r.random() < 0.9 else "ada", "artifact": "file", "receipt": "receipt"}

    def pick(self, r):
        if r.random() < 0.12:
            return "withdraw", {"author": self.who(r, "ada")}, {}
        return "repeat", {"reviewer": self.who(r, "ben")}, {"artifact": "file" if r.random() < 0.7 else "other file", "receipt": "receipt" if r.random() < 0.7 else "other receipt"}

    def do(self, name, a):
        if name == "record":
            if a["reviewer"] == a["author"]:
                return "record: the author cannot be the reviewer"
            self.at["it"] = [a["author"], a["reviewer"], a["artifact"], a["receipt"], 1]
            return
        e = self.at["it"]
        if name == "withdraw":
            if a["author"] != e[0]:
                return "withdraw: not the author"
            if e[4] == 3:
                return "withdraw: already withdrawn"
            e[4] = 3
        elif a["reviewer"] != e[1]:
            return "repeat: not the reviewer"
        elif e[4] != 1:
            return "repeat: not waiting for it"
        elif a["artifact"] != e[2]:
            return "repeat: another file"
        elif a["receipt"] != e[3]:
            return "repeat: another receipt"
        else:
            e[4] = 2


class LibraryLoan(Book):
    cells = {"item": "Item"}

    def start(self, r):
        return "open", {"librarian": "ada"}, {}

    def pick(self, r):
        lent = self.at and self.at["it"][2]
        name = ("take_back" if lent else "lend") if r.random() < 0.8 else r.choice(("lend", "take_back"))
        return name, {"librarian": self.who(r, "ada")}, {"reader": self.at["it"][1] if lent and r.random() < 0.8 else r.choice(PEOPLE)}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["librarian"], None, 0, 0, 0]
            return
        i = self.at["it"]
        if a["librarian"] != i[0]:
            return f"{name}: not the librarian"
        if name == "lend":
            if i[2]:
                return "lend: somebody has it"
            i[1:4] = a["reader"], 1, i[3] + 1
        elif not i[2]:
            return "take_back: nobody has it"
        elif a["reader"] != i[1]:
            return "take_back: from the wrong person"
        else:
            i[2], i[4] = 0, i[4] + 1


class TwoPersonRule(Book):
    cells = {"desk": "Desk"}

    def same(self, name):
        return ("first", "second") if name == "open" else ()

    def start(self, r):
        return "open", {"first": "ada", "second": "ben" if r.random() < 0.9 else "ada"}, {}

    def pick(self, r):
        d = self.at.get("it", [0] * 5)
        name = r.choice(("agree", "agree", "agree", "take_away", "propose") if d[3] else ("propose", "propose", "propose", "agree", "take_away"))
        text = f"text {r.randrange(3)}"
        return name, {"who": r.choice(("ada", "ben")) if r.random() < 0.9 else "cem"}, {} if name == "take_away" else {"text": d[2] if name == "agree" and d[2] and r.random() < 0.7 else text}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["first"], a["second"], None, 0, 0]
            return
        d = self.at["it"]
        # Whose turn it is: the one who proposed can take it away, the other one can agree.
        proposer, other = {0: (None, None), 1: (d[0], d[1]), 2: (d[1], d[0])}[d[3]]
        if name == "propose":
            if d[3]:
                return "propose: something is waiting"
            if a["who"] not in d[:2]:
                return "propose: a stranger"
            d[2], d[3] = a["text"], 1 + d[:2].index(a["who"])
        elif a["who"] != (other if name == "agree" else proposer):
            return f"{name}: not their turn"
        elif name == "agree" and a["text"] != d[2]:
            return "agree: another text"
        else:
            d[3], d[4] = 0, d[4] + (name == "agree")


class Tournament(Book):
    cells = {"bracket": "Bracket"}

    def start(self, r):
        return "open", {"referee": "ada"}, {}

    def pick(self, r):
        return r.choice(("left_match", "right_match", "last_match", "last_match")), {"referee": self.who(r, "ada")}, {"winner": near(r, r.randrange(1, 5))}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["referee"], 0, 0, 0]
            return
        b, slot = self.at["it"], ("left_match", "right_match", "last_match").index(name) + 1
        if a["referee"] != b[0]:
            return f"{name}: not the referee"
        if b[slot]:
            return f"{name}: already played"
        if slot == 3 and not (b[1] and b[2]):
            return "last_match: too early"
        if a["winner"] not in {1: (1, 2), 2: (3, 4), 3: (b[1], b[2])}[slot]:
            return f"{name}: did not play in it"
        b[slot] = a["winner"]


class ClassroomPoll(Book):
    cells = {"poll": "Poll"}

    def start(self, r):
        return "open", {"host": "ada"}, {}

    def pick(self, r):
        if r.random() < 0.06:
            return "finish", {"host": self.who(r, "ada")}, {}
        voter = r.choice(PEOPLE)
        return "choose", {"voter": voter}, {"ballot": self.who(r, voter), "choice": near(r, r.randrange(1, 4))}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["host"], 0, 0, 0, 0, 0]
            return
        p = self.at["it"]
        if name == "finish":
            if a["host"] != p[0]:
                return "finish: not the host"
            if p[5]:
                return "finish: already closed"
            p[5] = 1
        elif a["ballot"] != a["voter"]:
            return "choose: the ballot of another person"
        elif p[5]:
            return "choose: closed"
        elif a["choice"] not in (1, 2, 3):
            return "choose: no such choice"
        elif not self.mark(a["voter"], a["ballot"]):
            return USED
        else:
            p[a["choice"]] += 1
            p[4] += 1


class LabQuota(Book):
    cells = {"quota": "Quota"}

    def start(self, r):
        return "open", {"keeper": "ada"}, {"user": "ben", "cap": r.choice((0, 1, 60, 480, U64))}

    def pick(self, r):
        q = self.at.get("it", [0, 0, 0, 0, 0])
        if r.random() < 0.15:
            return "next_window", {"keeper": self.who(r, "ada")}, {}
        return "book", {"user": self.who(r, "ben")}, {"window": near(r, q[3]) if r.random() < 0.3 else q[3], "minutes": near(r, (q[2] - q[4]) // r.choice((1, 3, 9)))}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["keeper"], a["user"], a["cap"], 0, 0]
            return
        q = self.at["it"]
        if name == "next_window":
            if a["keeper"] != q[0]:
                return "next_window: not the keeper"
            q[3:] = q[3] + 1, 0
        elif a["user"] != q[1]:
            return "book: not the user"
        elif a["window"] != q[3]:
            return "book: another window"
        elif a["minutes"] == 0:
            return "book: nothing"
        elif q[4] + a["minutes"] > q[2]:
            return "book: over the cap"
        else:
            q[4] += a["minutes"]


class UnitConverter(Book):
    cells = {"answer": "Answer"}

    def start(self, r):
        return "open", {}, {}

    def pick(self, r):
        return r.choice(("fewer", "more")), {}, {"amount": r.randrange(10**r.randrange(1, 20)) if r.random() < 0.9 else U64, "n": r.randrange(11) if r.random() < 0.95 else U64}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [0, 0]
        elif a["n"] > 9:
            return f"{name}: more than 9 decimals"
        elif name == "fewer":
            self.at["it"] = list(divmod(a["amount"], 10 ** a["n"]))
        elif a["amount"] * 10 ** a["n"] > U64:
            return LARGE
        else:
            self.at["it"] = [a["amount"] * 10 ** a["n"], 0]


class PriceQuote(Book):
    cells = {"quote": "Quote"}

    def start(self, r):
        return "open", {}, {}

    def pick(self, r):
        return "ask", {}, {k: r.randrange(10**r.randrange(1, 11)) * r.choice((1, 1, 1000)) if r.random() < 0.95 else U64 for k in ("amount", "price")}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [0, 0]
        elif a["amount"] * a["price"] > U64:
            return LARGE
        else:
            exact = a["amount"] * a["price"]
            self.at["it"] = [exact // 10**6, -(-exact // 10**6)]


class ScoreCard(Book):
    cells = {"card": "Card"}

    def __init__(self, r):
        super().__init__(r)
        self.points = []

    def start(self, r):
        return "open", {"judge": "ada"}, {}

    def pick(self, r):
        return "mark_one", {"judge": self.who(r, "ada")}, {"points": near(r, r.randrange(101))}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["judge"], 0, 0, 0, 0, 0]
            return
        if a["judge"] != self.at["it"][0]:
            return "mark_one: not the judge"
        if a["points"] > 100:
            return "mark_one: more than 100"
        self.points.append(a["points"])       # the whole list, which the program does not have
        p = self.points
        self.at["it"][1:] = len(p), sum(p), max(p), min(p), sum(p) // len(p)


class TaskStatus(Book):
    """Accounts: one board, and tasks that are made as the life goes on."""
    cells = {"board": "Board", "task": "Task"}
    opens = {"create_board": {"board"}, "create_task": {"task"}}
    steps = {"publish": ((0,), 1), "start": ((1,), 2), "submit": ((2,), 3), "approve": ((3,), 4), "request_changes": ((3,), 2), "cancel": ((0, 1, 2, 3), 5)}

    def types(self, name):
        return ("board", "task") if name == "create_task" else ("board",) if name == "create_board" else ("task",)

    def start(self, r):
        return "create_board", {"board": "board", "owner": "ada"}, {}

    def pick(self, r):
        tasks = [t for t in self.at if t != "board"]
        if not tasks or r.random() < 0.5:
            again = tasks and r.random() < 0.05
            return "create_task", {"board": "board", "task": r.choice(tasks) if again else f"task {len(tasks)}", "owner": self.who(r, "ada")}, {}
        task = r.choice(tasks)
        fits = [n for n, (old, _) in self.steps.items() if self.at[task][1] in old]
        return r.choice(fits) if fits and r.random() < 0.7 else r.choice(list(self.steps)), {"task": task, "owner": self.who(r, "ada")}, {}

    def do(self, name, a):
        if name == "create_board":
            self.at["board"] = [a["owner"], 0]
        elif name == "create_task":
            if a["owner"] != self.at["board"][0]:
                return "create_task: not the owner"
            if self.at["board"][1] == 16:
                return "create_task: the board is full"
            self.at["board"][1] += 1
            self.at[a["task"]] = [a["owner"], 0, 0]
        else:
            t, (old, new) = self.at[a["task"]], self.steps[name]
            if a["owner"] != t[0]:
                return f"{name}: not the owner"
            if t[1] not in old:
                return f"{name}: not from this status"
            t[1], t[2] = new, t[2] + 1


class PiggyBank(Book):
    cells = {"piggy": "Piggy"}

    def start(self, r):
        return "open", {}, {"cap": r.choice((0, 1, 100, 10**9, U64))}

    def pick(self, r):
        p = self.at.get("it", [0, 0])
        return "save", {}, {"amount": near(r, (p[0] - p[1]) // r.choice((1, 3, 9)))}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["cap"], 0]
            return
        p = self.at["it"]
        if p[1] + a["amount"] > U64:
            return LARGE
        if p[1] + a["amount"] > p[0]:
            return "save: over the cap"
        p[1] += a["amount"]


class KeyVault(Book):
    cells = {"vault": "Vault"}

    def start(self, r):
        return "open", {"owner": "ada"}, {"root": "keys 0"}

    def pick(self, r):
        return "rotate", {"owner": self.who(r, "ada")}, {"epoch": near(r, self.at["it"][2] if self.at else 0), "root": f"keys {r.randrange(9)}"}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["owner"], a["root"], 0]
            return
        v = self.at["it"]
        if a["owner"] != v[0]:
            return "rotate: not the owner"
        if a["epoch"] != v[2]:
            return "rotate: another epoch"
        v[1:] = a["root"], v[2] + 1


class SwapPool(Book):
    cells = {"pool": "Pool"}
    opens = {"create": {"it"}}

    def start(self, r):
        return "create", {"owner": "ada"}, {k: 0 if r.random() < 0.05 else r.randrange(1, 10**r.randrange(1, 19)) for k in "xy"}

    def pick(self, r):
        x, y = self.at["it"][1:] if self.at else (1, 1)
        amount = near(r, x // r.choice((1, 10, 1000)))
        net = amount - amount * 3 // 1000
        return "swap_x_for_y", {"trader": r.choice(PEOPLE)}, {"amount": amount, "minimum": near(r, net * y // (x + net))}

    def do(self, name, a):
        if name == "create":
            if not (a["x"] and a["y"]):
                return "create: an empty side"
            self.at["it"] = [a["owner"], a["x"], a["y"]]
            return
        p = self.at["it"]
        if not a["amount"]:
            return "swap: nothing"
        net = a["amount"] - a["amount"] * 3 // 1000
        if p[1] + net > U64:
            return LARGE
        out = net * p[2] // (p[1] + net)
        if not out or out < a["minimum"]:
            return "swap: below the minimum"
        if p[1] + a["amount"] > U64:
            return LARGE
        p[1:] = p[1] + a["amount"], p[2] - out


class PayOnce(Book):
    """The fund starts with 1 SOL. What it must keep for Solana's rent cannot be paid out."""
    cells = {"fund": "Fund"}
    RENT = (128 + 48) * 6960
    free = 10**9 - RENT

    def same(self, name):
        return ("owner", "to") if name == "pay" else ()

    def start(self, r):
        return "open", {"owner": "ada"}, {}

    def pick(self, r):
        if r.random() < 0.15:
            return "deposit", {"from": r.choice(PEOPLE)}, {"amount": r.choice((0, 1, r.randrange(2 * 10**8), U64))}
        return "pay", {"owner": self.who(r, "ada"), "to": r.choice(PEOPLE[1:]) if r.random() < 0.95 else "ada"}, {"invoice": f"invoice {r.randrange(25)}", "amount": near(r, self.free // r.choice((1, 20, 20, 20)))}

    def do(self, name, a):
        if name == "open":
            self.at["it"] = [a["owner"], 0]
        elif name == "deposit":
            if a["amount"] > 10**10 - self.paid[a["from"]]:
                return FUNDS
            self.paid[a["from"]] += a["amount"]
            self.free += a["amount"]
        elif a["owner"] != self.at["it"][0]:
            return "pay: not the owner"
        elif not a["amount"]:
            return "pay: nothing"
        elif (a["invoice"],) in self.used:
            return USED
        elif a["amount"] > self.free:
            return FUNDS
        else:
            self.mark(a["owner"], a["invoice"])
            self.paid[a["to"]] -= a["amount"]
            self.free -= a["amount"]
            self.at["it"][1] += a["amount"]


BOOKS = {"counter": Counter, "attendance": Attendance, "document_versions": DocumentVersions, "evidence_status": EvidenceStatus, "library_loan": LibraryLoan,
         "two_person_rule": TwoPersonRule, "tournament": Tournament, "classroom_poll": ClassroomPoll, "lab_quota": LabQuota, "unit_converter": UnitConverter,
         "price_quote": PriceQuote, "score_card": ScoreCard,
         # These were here before and had no book.
         "task_status": TaskStatus, "piggy_bank": PiggyBank, "key_vault": KeyVault, "swap_pool": SwapPool, "pay_once": PayOnce}
