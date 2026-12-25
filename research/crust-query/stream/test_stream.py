"""Correctness gate for CQ stage 1. Run it before any timing.

    python3 test_stream.py /path/to/cq --jq /path/to/jq

The reference below reads JSON with its own small grammar and says exactly what CQ must print and whether it
must then refuse. Its idea of valid JSON is itself checked against Python's json module.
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
PRINTED = re.compile(rb'"[ !#-\[\]-~]*"|-?[1-9][0-9]{0,14}|0|true|false|null')
DEPTH = 253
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


def value(text, at, depth=0):
    def member(at):
        at = match(SPACE, text, match(STRING, text, at))
        if text[at:at + 1] != b":":
            raise Refused
        return value(text, match(SPACE, text, at + 1), depth + 1)

    start = text[at:at + 1]
    if start in (b"[", b"{"):
        close = b"]" if start == b"[" else b"}"
        end = items(text, at + 1, close, member if start == b"{" else lambda at: value(text, at, depth + 1))
        if depth >= DEPTH and not re.fullmatch(rb"[\[{][ \t\r\n]*[\]}]", text[at:end]):
            raise Refused
        return end
    return match(SCALAR, text, at)


def reference(text, key, raw):
    """(output, refused)"""
    out, at = [], match(SPACE, text, 0)
    try:
        while at < len(text):
            found = None

            def member(at):
                nonlocal found
                end = match(STRING, text, at)
                name = text[at + 1:end - 1]
                if b"\\" in name:
                    raise Refused
                at = match(SPACE, text, end)
                if text[at:at + 1] != b":":
                    raise Refused
                at = match(SPACE, text, at + 1)
                end = value(text, at)
                if name == key:
                    found = text[at:end]
                return end

            if text[at:at + 1] != b"{":
                raise Refused
            at = items(text, at + 1, b"}", member)
            shown = b"null" if found is None else found
            if not PRINTED.fullmatch(shown):
                raise Refused
            out.append(shown[1:-1] if raw and shown[:1] == b'"' else shown)
            at = match(SPACE, text, at)
    except Refused:
        return b"".join(o + b"\n" for o in out), True
    return b"".join(o + b"\n" for o in out), False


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
                           lambda: b"7" if plain else rng.choice([b"1.5", b"-0", b"2E3", b"0.0", b"1e-9", b"12345678901234567890"])])()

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
            held = self.scalar(self.rng.random() < .95) if name == b"a" else self.any(3)
            parts.append(self.space() + b'"' + name + b'"' + self.space() + b":" + self.space() + held + self.space())
        return b"{" + (b",".join(parts) or self.space()) + b"}"

    def stream(self):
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
    parser.add_argument("--cases", type=int, default=8000)
    parser.add_argument("--seed", type=int, default=20261225)
    options = parser.parse_args()
    cq, counts = str(options.cq.resolve()), {"clean": 0, "refused": 0, "jq_agreements": 0}
    with tempfile.TemporaryDirectory() as name:
        path = Path(name) / "case.json"

        def run(program, args, text, pipe):
            if pipe:
                return subprocess.run([program, *args], input=text, capture_output=True, timeout=60)
            path.write_bytes(text)
            with path.open("rb") as stdin:
                return subprocess.run([program, *args], stdin=stdin, capture_output=True, timeout=60)

        def check(text, raw=False, pipe=False, jq=True):
            args = ["-r" if raw else "-c", ".a"]
            want, refused = reference(text, b"a", raw)
            got = run(cq, args, text, pipe)
            assert (got.stdout, got.returncode, got.stderr[:4]) == (want, 2 if refused else 0, b"cq: " if refused else b""), \
                (text[:300], want[:300], refused, got)
            counts["refused" if refused else "clean"] += 1
            if jq and options.jq and not refused:
                other = run(str(options.jq.resolve()), args, text, False)
                assert (other.returncode, other.stdout) == (0, want), (text[:300], other)
                counts["jq_agreements"] += 1

        for text in FIXED:
            for raw in (False, True):
                check(text, raw, pipe=raw)
        documents = Documents(options.seed)
        for index in range(options.cases):
            text = documents.stream()
            if index % 2:
                text = documents.damage(text)
            single = text.strip(b" \t\r\n")
            try:
                whole = value(single, 0) == len(single)
            except Refused:
                whole = False
            # Python also takes lone surrogates; otherwise the two must agree.
            assert whole == python_accepts(single) or (not whole and re.search(rb"\\u[dD]", single)), single
            check(text, raw=index % 3 == 0, pipe=index % 5 == 0, jq=index % 4 == 0)
        # Outputs far larger than CQ's 64 KiB buffer, and single values near its size.
        check(b"".join(b'{"a":%d}\n' % n for n in range(60000)))
        check(b"{}" * 60000, pipe=True)
        for size in (65000, 65529, 65530, 65531):
            text = b'{"a":1}{"a":"' + b"x" * (size - 2) + b'"}{"a":2}'
            got = run(cq, [".a"], text, False)
            want = reference(text, b"a", False)[0] if size + 5 <= 65536 else b"1\n"
            assert (got.stdout, got.returncode) == (want, 0 if size + 5 <= 65536 else 2), size
        # A null, an integer or a string right where the buffer runs out.
        for size in range(65520, 65532):
            for last in (b"{}", b'{"a":123}', b'{"a":"xyz"}'):
                check(b'{"a":"' + b"x" * (size - 2) + b'"}' + last + b"{}")
        for args in ([], ["."], [".a.b"], [".a", "x", "y"], [".1"], [".a|.b"], ["-s", ".a"], ["-n", ".a"], ["empty"], ["add"]):
            got = run(cq, args, b"{}", False)
            assert got.returncode == 64 and not got.stdout, args
        assert run(cq, ["-n", "empty"], b"junk", False).returncode == 0
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
