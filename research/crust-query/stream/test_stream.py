"""Correctness gate for CQ. Run it before any timing.

    python3 test_stream.py /path/to/cq --jq /path/to/jq

Random filters run on random and damaged input. The model below, which shares no code with CQ, says exactly what must be
printed and whether CQ must then refuse. Its idea of valid JSON is checked against Python's json module, and every
accepted answer is checked against jq.
"""
import argparse
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SPACE = re.compile(rb"[ \t\r\n]*")
# A \\u escape is one character, or a high surrogate followed by a low one. jq refuses lone halves.
UNIT = rb"u(?:(?![dD][89a-fA-F])[0-9a-fA-F]{4}|[dD][89abAB][0-9a-fA-F]{2}\\u[dD][c-fC-F][0-9a-fA-F]{2})"
STRING = re.compile(rb'"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|' + UNIT + rb'))*"')
SCALAR = re.compile(STRING.pattern + rb"|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][-+]?[0-9]+)?|true|false|null")
PLAIN = re.compile(rb"[ !#-\[\]-~]*")
NUMBER = re.compile(rb"-?([0-9]+)(?:\.([0-9]{1,6}))?")
DEPTH = 253
OUT = 1 << 20
NAMES = 34  # bytes of type names CQ keeps in front of the filter
sys.setrecursionlimit(20000)


class Refused(Exception):
    pass


def match(pattern, text, at):
    found = pattern.match(text, at)
    if not found:
        raise Refused
    return found.end()


def items(text, at, close, one):
    """Comma-separated items after an opening bracket."""
    at = match(SPACE, text, at)
    if text[at:at + 1] == close:
        return at + 1
    while True:
        at = match(SPACE, text, one(at))
        if text[at:at + 1] == close:
            return at + 1
        if text[at:at + 1] != b",":
            raise Refused
        at = match(SPACE, text, at + 1)


def value(text, at, depth=0, most=DEPTH):
    def member(at):
        at = match(SPACE, text, match(STRING, text, at))
        if text[at:at + 1] != b":":
            raise Refused
        return value(text, match(SPACE, text, at + 1), depth + 1, most)

    start = text[at:at + 1]
    if start in (b"[", b"{"):
        close = b"]" if start == b"[" else b"}"
        end = items(text, at + 1, close, member if start == b"{" else lambda at: value(text, at, depth + 1, most))
        if depth >= most and not re.fullmatch(rb"[\[{][ \t\r\n]*[\]}]", text[at:end]):
            raise Refused
        return end
    return match(SCALAR, text, at)


# ------------------------------------------------------------ the model of a filter
# Values are Python objects: None, False, True, Raw for text from the input, int for computed numbers and str for strings
# from the filter or from `type`.
class Raw(bytes):
    pass


RANK = {b"n": 0, b"f": 1, b"t": 2, b'"': 4, b"[": 5, b"{": 6}
TYPES = ["null", "boolean", "boolean", "number", "string", "array", "object"]


def rank(v):
    if v is None or v is False or v is True:
        return {None: 0, False: 1, True: 2}[v]
    return 3 if type(v) is int else 4 if type(v) is str else RANK.get(v[:1], 3)


def integer(v):
    if type(v) is int:
        return v
    if rank(v) != 3 or not re.fullmatch(rb"-?[0-9]{1,15}", v) or v == b"-0":
        raise Refused
    return int(v)


def text_of(v):
    body = v.encode() if type(v) is str else v[1:-1]
    if not PLAIN.fullmatch(body):
        raise Refused
    return body


def key(v):
    kind = rank(v)
    if kind > 4:
        raise Refused
    return kind, integer(v) if kind == 3 else text_of(v) if kind == 4 else 0


def compare(op, a, b):
    if rank(a) != rank(b):
        a, b = rank(a), rank(b)
    else:
        a, b = key(a), key(b)
    return {"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]


def run(node, record, fields):
    kind = node[0]
    if kind == "field":
        return fields.get(node[1].encode())
    if kind == "literal":
        return node[1]
    if kind == "self":
        return record
    if kind == "type":
        return TYPES[rank(run(node[1], record, fields))]
    left, right = run(node[2], record, fields), run(node[3], record, fields)
    op = node[1]
    if op == "//":
        return left if rank(left) >= 2 else right
    if op in ("and", "or"):
        yes = rank(left) >= 2, rank(right) >= 2
        return all(yes) if op == "and" else any(yes)
    if op == "%":
        a, b = integer(left), integer(right)
        if b == 0:
            raise Refused
        return (abs(a) % abs(b)) * (-1 if a < 0 else 1)
    return compare(op, left, right)


def shown(v, raw, compact):
    kind = rank(v)
    if kind < 3:
        return [b"null", b"false", b"true"][kind]
    if type(v) is int:
        return str(v).encode()
    if kind == 3:
        found = NUMBER.fullmatch(v)
        if not found or len(found[1]) + len(found[2] or b"") > 15 or v[:1] == b"-" and not v.strip(b"-0."):
            raise Refused
        return bytes(v)
    if kind == 4:
        return text_of(v) if raw else b'"' + text_of(v) + b'"'
    if not compact:
        raise Refused
    out, close, seen = [], b"]" if kind == 5 else b"}", set()

    def one(at):
        name = b""
        if kind == 6:
            end = match(STRING, v, at)
            name = b'"' + text_of(Raw(v[at:end])) + b'":'
            if name in seen:
                raise Refused
            seen.add(name)
            at = match(SPACE, v, match(SPACE, v, end) + 1)
        end = value(v, at, 0, 10**6)
        out.append(name + shown(Raw(v[at:end]), False, True))
        return end

    items(v, 1, close, one)
    return v[:1] + b",".join(out) + close


def reference(text, query, raw, compact):
    """(output, refused) for a query = (each, test, output); `test` may be None."""
    each, test, output = query
    size, out, at = NAMES + len(source(query).encode()), [], match(SPACE, text, 0)
    entries = {"self": 0, "object": len(output[1]) if output[0] == "object" else 0}.get(output[0], 1)
    if output == ("self",) and test is None and not each:
        entries = 1  # a written-out `.`

    def record(at):
        fields, start = {}, at

        def member(at):
            end = match(STRING, text, at)
            name = text[at + 1:end - 1]
            if b"\\" in name:
                raise Refused
            at = match(SPACE, text, end)
            if text[at:at + 1] != b":":
                raise Refused
            at = match(SPACE, text, at + 1)
            end = value(text, at, 0, DEPTH - each)
            fields[name] = Raw(text[at:end])
            return end

        if text[at:at + 1] != b"{":
            raise Refused
        end = items(text, at + 1, b"}", member)
        whole = Raw(text[start:end])
        if (end - start + size + 40) * (entries + 1) > OUT:
            raise Refused
        if test is None or rank(run(test, whole, fields)) >= 2:
            if output[0] == "object":
                if not compact:
                    raise Refused
                parts = [b'"%s":%s' % (name.encode(), shown(run(e, whole, fields), False, True)) for name, e in output[1]]
                out.append(b"{" + b",".join(parts) + b"}")
            else:
                out.append(shown(run(output, whole, fields), raw, compact))
        return end

    try:
        while at < len(text):
            if each:
                if text[at:at + 1] != b"[":
                    raise Refused
                at = items(text, at + 1, b"]", record)
            else:
                at = record(at)
            at = match(SPACE, text, at)
    except Refused:
        return b"".join(o + b"\n" for o in out), True
    return b"".join(o + b"\n" for o in out), False


STRENGTH = {"//": 1, "or": 2, "and": 3, "==": 4, "!=": 4, "<": 4, "<=": 4, ">": 4, ">=": 4, "%": 5}


def write(node, floor=0):
    """jq source for an expression, with only the parentheses that jq's precedence needs."""
    kind = node[0]
    if kind == "field":
        return "." + node[1]
    if kind == "self":
        return "."
    if kind == "literal":
        return json.dumps(node[1])
    if kind == "type":
        text = write(node[1], 0) + " | type"
        return f"({text})" if floor > 0 else text
    mine = STRENGTH[node[1]]
    # // groups to the right, comparisons do not group, the rest group to the left.
    left, right = write(node[2], mine + (mine in (1, 4))), write(node[3], mine + (mine != 1))
    text = f"{left} {node[1]} {right}"
    return f"({text})" if mine < floor else text


def source(query):
    each, test, output = query
    parts = [".[]"] * each + ([f"select({write(test)})"] if test else [])
    if output[0] == "object":
        entry = lambda name, e: name if e == ("field", name) else f"{name}: {write(e, 9)}"  # noqa: E731
        parts.append("{" + ", ".join(entry(*e) for e in output[1]) + "}")
    elif output != ("self",) or not parts:
        parts.append(write(output))
    return " | ".join(parts)


class Queries:
    def __init__(self, seed):
        self.rng = random.Random(seed)

    def expr(self, depth):
        rng, kind = self.rng, self.rng.random()
        if depth == 0 or kind < .3:
            return rng.choice([lambda: ("field", rng.choice(["a", "a", "b", "id", "aa", "zz"]))] * 4 + [
                lambda: ("literal", rng.choice([0, 1, 2, 3, 7, 10, 500, 10**14])), lambda: ("literal", rng.choice(["", "a", "b", "id", "~"])),
                lambda: ("literal", rng.choice([None, True, False])), lambda: ("self",)])()
        if kind < .38:
            return ("type", self.expr(depth - 1))
        op = rng.choice(["//", "//", "and", "or", "%", "==", "!=", "<", "<=", ">", ">="])
        return ("binary", op, self.expr(depth - 1), self.expr(depth - 1))

    def query(self):
        rng = self.rng
        each, test = rng.random() < .3, self.expr(rng.randint(1, 3)) if rng.random() < .6 else None
        kind = rng.random()
        if kind < .25:
            output = ("self",)
        elif kind < .65:
            output = self.expr(rng.randint(0, 3))
        else:
            names = rng.sample(["a", "b", "id", "aa", "zz", "k", "type", "and"], rng.randint(1, 4))
            output = ("object", [(n, ("field", n) if rng.random() < .4 else self.expr(rng.randint(0, 2))) for n in names])
        return each, test, output


def python_accepts(text):
    def refuse(_):
        raise ValueError
    try:
        json.loads(text.decode("latin-1"), parse_constant=refuse)
        return True
    except ValueError:
        return False


FIXED = [b"", b" \n", b"{}", b"{ }", b'{"a":1}', b'{"a":0}', b'{"a":-5}', b'{"a":-0}', b'{"a":01}', b'{"a":1.0}', b'{"a":1e3}',
         b'{"a":999999999999999}', b'{"a":1000000000000000}', b'{"a":"x"}', b'{"a":""}', b'{"a":"\\n"}', b'{"a":"\\q"}',
         b'{"a":"\xc3\xa9"}', b'{"b":"\xc3\xa9","a":2}', b'{"a":"\x7f"}', b'{"a":"\x01"}', b'{"a":true}{"a":false} {"a":null}',
         b'{"a":[1]}', b'{"a":{}}', b'{"b":[1,{"a":3}],"a":4}', b'{"a":1,"a":2}', b'{"\\u0061":1}', b'{"b":{"\\u0061":1},"a":7}',
         b'{"a":1,}', b'{"a" 1}', b'{a:1}', b"{'a':1}", b'{"a":1', b'{"a":"x', b'{"a":tru}', b'{"a":nulll}', b'[1]', b"1", b"null",
         b'{"a":1}]', b'{"a":1}x', b'{"b":[],"c":[[],{}],"a":1}', b'{"b":[1,],"a":1}', b'{"b":[,1],"a":1}', b'{"b":{"x":1,},"a":1}',
         b'{"b":[1}],"a":1}', b'{"b":{"x":1]},"a":1}', b'{"b":-,"a":1}', b'{"b":1.,"a":1}', b'{"b":.5,"a":1}', b'{"b":1e,"a":1}',
         b'{"b":-1.5E+10,"a":1}', b'{"b":"\\u12g4","a":1}', b'{"b":"\\ud800","a":1}', b'{"b":"\\ud83d\\ude00","a":1}',
         b'{"b":"\\uDBFF\\uDFFF","a":1}', b'{"b":"\\udc00","a":1}', b'{"b":"\\ud83d\\u0041","a":1}', b'{"b":"\\ud83dx","a":1}', b'{"b":"\\ud7ff\\ue000","a":1}', b'{"aa":1,"":2}', b"\xef\xbb\xbf{}", b"{}\0",
         b'{"b":' + b"[" * 253 + b"]" * 253 + b',"a":1}', b'{"b":' + b"[" * 254 + b"]" * 254 + b',"a":1}',
         b'{"b":' + b"[" * 255 + b"]" * 255 + b',"a":1}']


class Documents:
    def __init__(self, seed):
        self.rng = random.Random(seed)

    def space(self):
        return b"".join(self.rng.choice([b" ", b"\n", b"\t", b"\r"]) for _ in range(self.rng.choice([0, 0, 0, 0, 1, 2])))

    def text(self, plain):
        pieces = [b"a", b"b", b"id", b" ", b"0", b"}", b"]", b",", b":", b"~", b"/"]
        if not plain:
            pieces += [b"\\n", b'\\"', b"\\\\", b"\\u00e9", b"\\ud83d\\ude00", b"\\ud83d", b"\\udfff", b"\\/", b"\xc3\xa9", b"\xff", b"\x7f"]
        return b'"' + b"".join(self.rng.choice(pieces) for _ in range(self.rng.randrange(5))) + b'"'

    def scalar(self, plain):
        rng = self.rng
        return rng.choice([lambda: str(rng.randrange(-10**rng.randint(1, 14), 10**rng.randint(1, 15))).encode(),
                           lambda: self.text(plain), lambda: rng.choice([b"true", b"false", b"null"]),
                           lambda: self.rng.choice([b"7", b"0", b"1", b"1.5", b"2.50", b"-0.25", b"10"]) if plain else rng.choice([b"1.5", b"-0", b"2E3", b"0.0", b"1e-9", b"12345678901234567890"])])()

    def any(self, depth):
        rng, kind = self.rng, self.rng.random()
        if depth == 0 or kind < .5:
            return self.scalar(False)
        one = (lambda: self.any(depth - 1)) if kind < .75 else \
            (lambda: self.text(False) + self.space() + b":" + self.space() + self.any(depth - 1))
        inside = b",".join(self.space() + one() + self.space() for _ in range(rng.randrange(4)))
        return b"[" + inside + b"]" if kind < .75 else b"{" + inside + b"}"

    def object(self):
        parts = []
        for _ in range(self.rng.randrange(5)):
            name = self.rng.choice([b"a", b"a", b"b", b"aa", b"", b"id", b"\xc3\xa9"])
            held = self.scalar(self.rng.random() < .97) if self.rng.random() < .7 else self.any(3)
            parts.append(self.space() + b'"' + name + b'"' + self.space() + b":" + self.space() + held + self.space())
        return b"{" + (b",".join(parts) or self.space()) + b"}"

    def stream(self, each=False):
        if each:
            arrays = (b"[" + (b",".join(self.space() + self.object() + self.space() for _ in range(self.rng.randrange(4)))
                              or self.space()) + b"]" + self.space() for _ in range(self.rng.randrange(1, 3)))
            return self.space() + b"".join(arrays)
        return self.space() + b"".join(self.object() + self.space() for _ in range(self.rng.randrange(5)))

    def damage(self, raw):
        rng, raw = self.rng, bytearray(raw)
        for _ in range(rng.randint(1, 2)):
            at, new = rng.randrange(len(raw) + 1), bytes([rng.choice(b'0159{}[],,::""\\  \n-+.eEtrufalsn\0\x80')])
            how = rng.randrange(3)
            raw[at:at + (how > 0)] = b"" if how == 1 else new
        return bytes(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cq", type=Path)
    parser.add_argument("--jq", type=Path)
    parser.add_argument("--cases", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=20261225)
    options = parser.parse_args()
    cq = str(options.cq.resolve())
    counts = {"clean": 0, "refused": 0, "clean_with_output": 0, "jq_agreements": 0, "distinct_filters": set()}
    with tempfile.TemporaryDirectory() as name:
        path = Path(name) / "case.json"

        def start(program, args, text, pipe=False):
            if pipe:
                return subprocess.run([program, *args], input=text, capture_output=True, timeout=60)
            path.write_bytes(text)
            with path.open("rb") as stdin:
                return subprocess.run([program, *args], stdin=stdin, capture_output=True, timeout=60)

        def check(text, query, raw=False, compact=True, pipe=False, jq=True):
            args = ["-" + "c" * compact + "r" * raw] if raw or compact else []
            args.append(source(query))
            want, refused = reference(text, query, raw, compact)
            got = start(cq, args, text, pipe)
            assert (got.stdout, got.returncode, got.stderr[:4]) == (want, 2 if refused else 0, b"cq: " if refused else b""), \
                f"{args}\n{text[:400]}\nmodel {want[:300]} refused={refused}\ncq    {got.stdout[:300]} {got.returncode} {got.stderr[:200]}"
            counts["refused" if refused else "clean"] += 1
            counts["clean_with_output"] += bool(want) and not refused
            counts["distinct_filters"].add(args[-1])
            if jq and options.jq and not refused:
                other = start(str(options.jq.resolve()), args, text)
                assert (other.returncode, other.stdout) == (0, want), f"{args}\n{text[:400]}\nmodel {want[:300]}\njq    {other}"
                counts["jq_agreements"] += 1

        a, whole = (False, None, ("field", "a")), (False, None, ("self",))
        for text in FIXED:
            for raw in (False, True):
                check(text, a, raw, pipe=raw)
            check(text, whole)
            check(b"[" + text + b"]", (True, None, ("self",)))
        documents, queries = Documents(options.seed), Queries(options.seed + 1)
        for index in range(options.cases):
            query = queries.query() if index % 8 else a
            text = documents.stream(query[0])
            if index % 4 == 0:
                text = documents.damage(text)
                single = text.strip(b" \t\r\n")
                try:
                    valid = value(single, 0) == len(single)
                except Refused:
                    valid = False
                # Python also takes lone surrogates; otherwise the two must agree.
                assert valid == python_accepts(single) or (not valid and re.search(rb"\\u[dD]", single)), single
            check(text, query, raw=index % 3 == 0, compact=index % 7 != 0, pipe=index % 5 == 0)
        # Output far beyond the 1 MiB buffer, and records near the most CQ will take.
        many = b"".join(b'{"a":%d,"b":[%d, 2.5]}\n' % (n, n) for n in range(90000))
        for query in (a, whole, (False, ("binary", ">", ("field", "a"), ("literal", 500)), ("object", [("a", ("field", "a")), ("b", ("field", "b"))]))):
            check(many, query)
        check(b"[" + b",".join(b'{"a":%d}' % n for n in range(300000)) + b"]", (True, None, ("field", "a")), pipe=True)
        for left in (-7, -3, 0, 5):
            for right in (-3, 3, 7, 1):
                check(b'{"a":%d,"b":%d}' % (left, right), (False, None, ("binary", "%", ("field", "a"), ("field", "b"))))
        limit = OUT // 2 - 40 - NAMES - 2
        for size in (limit - 1, limit, limit + 1):
            check(b'{"a":1}{"a":"' + b"x" * (size - 8) + b'"}{"a":2}', a)
        keys = b",".join(b'"k%d":%d' % (n, n) for n in range(1000))
        check(b"{" + keys + b"}", whole)
        check(b"{" + keys + b',"k7":1}', whole)
        check(b'{"b":[{"x":1},{"x":1,"y":{"x":2}},{"y":1,"x":{"y":1},"y":2}]}', whole)

        for text in (".a.b", ".a[0]", ".a?", "..", ".1", ".a.", "add", "empty", ".a + 1", "1.5", ".a | .b", ".a | type | .b", ".a | type == .b", ".a | type == .", "(.a | type != (.b))", ".a | type == type", "(.a | type | .)",
                     ".a == 1 == 2", ".a < 1 < 2", "{a: 1 + 2}", "{a: .a % 2}", "{a: .a | type}", "{a, a}", "{}", "{a", "{(.a): 1}", "select(.a", "select()",
                     "select(.a) .b", "select(.a) | select(.b)", "selects(.a)", ".a, .b", "[.a]", '"\\n"', '"\u00e9"', "(.a", ".a)", "", " ", ".a //",
                     "// .a", ".a or", "not", ".a | not", ".a |= 1", "1000000000000000", "007", ".a andb", ".aand .b", ".[] | .[]", ".[0]"):
            got = start(cq, ["-c", text], b'{"a":1}')
            assert got.returncode == 3 and not got.stdout, (text, got)
        for args in ([], ["-s", ".a"], ["-n", ".a"], [".a", "x", "y"], ["--arg", ".a"]):
            got = start(cq, args, b"{}")
            assert got.returncode == 64 and not got.stdout, args
        assert start(cq, ["-n", "empty"], b"junk").returncode == 0
    counts["distinct_filters"] = len(counts["distinct_filters"])
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
