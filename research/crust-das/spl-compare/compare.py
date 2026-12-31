#!/usr/bin/env python3
"""Compare the decoder with the published SPL crates on generated and captured accounts.

    cargo build --release --locked
    python3 compare.py target/release/crust-das-spl-compare [--count 200000] [--seed 1] [--out receipt.json]

Rules: what the decoder reads, SPL reads the same; what SPL reads and the decoder refuses is counted
with the decoder's reason, and only the reasons in STRICTER are allowed.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import random
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from crust_das.decoders import EXTENSION_NAMES, DecodeError, DecodedMint, decode_spl_account  # noqa: E402
from crust_das.schema import SPL_TOKEN_2022_PROGRAM_ID, SPL_TOKEN_PROGRAM_ID, pubkey_to_base58  # noqa: E402

IDS = {"legacy": SPL_TOKEN_PROGRAM_ID, "2022": SPL_TOKEN_2022_PROGRAM_ID}
# Layouts that SPL reads and the decoder refuses on purpose: no SPL instruction writes them.
STRICTER = (
    "non-zero padding in Token-2022 extended mint",
    "non-zero trailing bytes after Uninitialized",
    "truncated TLV header",
    "duplicate Token-2022 extension",
    "TokenMetadata spoofed mint identity",
    "TokenMetadata trailing bytes",
    "basis points > 10000",
    "MemoTransfer must be 1 boolean byte",
    "is on the wrong kind of account",
)
SIZES = {1: 108, 2: 8, 3: 32, 4: 65, 5: 295, 6: 1, 7: 0, 8: 1, 9: 0, 10: 52, 11: 1, 12: 32, 13: 0, 14: 64, 15: 1,
         18: 64, 20: 64, 22: 64, 25: 56, 26: 33, 27: 0}
ON_MINT = (1, 3, 4, 6, 9, 10, 12, 14, 18, 19, 20, 22, 25, 26)
ON_ACCOUNT = (2, 5, 7, 8, 11, 13, 15, 27)
PUBKEY = hashlib.sha256(b"the account").digest()
U64 = (0, 1, 2, 2**32 - 1, 2**63 - 1, 2**63, 2**64 - 2, 2**64 - 1)


def text(r: random.Random) -> bytes:
    raw = "".join(r.choice("aZ0 é🦞\n") for _ in range(r.choice((0, 1, 5, 40)))).encode()
    return struct.pack("<I", len(raw)) + raw


def option(r: random.Random) -> bytes:
    """An optional key, with or without the old key's bytes left behind."""
    return struct.pack("<I", r.choice((0, 0, 1))) + r.choice((bytes(32), r.randbytes(32)))


def number(r: random.Random) -> bytes:
    return struct.pack("<Q", r.choice(U64) if r.random() < 0.6 else r.randrange(2**64))


def extension(r: random.Random, kind: int) -> bytes:
    if kind == 19:
        extra = r.choice((0, 0, 1, 3))
        value = r.choice((bytes(32), r.randbytes(32))) + (PUBKEY if r.random() < 0.95 else r.randbytes(32))
        value += text(r) + text(r) + text(r) + struct.pack("<I", extra) + b"".join(text(r) for _ in range(2 * extra))
    elif kind == 1:
        fee = lambda: number(r) + number(r) + struct.pack("<H", r.choice((0, 1, 9_999, 10_000)))
        value = r.choice((bytes(32), r.randbytes(32))) + r.randbytes(32) + number(r) + fee() + fee()
    elif kind in (8, 6, 11, 15):
        value = bytes([r.choice((0, 1))])
    elif kind in (18, 20, 22):
        value = r.choice((bytes(32), r.randbytes(32))) + r.choice((bytes(32), r.randbytes(32)))
    else:
        value = r.randbytes(SIZES[kind])
    return struct.pack("<HH", kind, len(value)) + value


def account(r: random.Random) -> tuple[str, bytes]:
    program, is_mint = r.choice(("legacy", "2022", "2022")), r.random() < 0.5
    if is_mint:
        data = option(r) + number(r) + bytes([r.randrange(256), 1]) + option(r)
    else:
        native = struct.pack("<I", r.choice((0, 0, 1))) + r.choice((bytes(8), number(r)))
        data = r.randbytes(64) + number(r) + option(r) + bytes([r.choice((1, 1, 2))]) + native + number(r) + option(r)
    if program == "2022" and r.random() < 0.8:
        kinds = ON_MINT if is_mint else ON_ACCOUNT
        chosen = r.sample(kinds, r.randrange(min(5, len(kinds)) + 1))
        data = data.ljust(165, b"\0") + bytes([1 if is_mint else 2]) + b"".join(extension(r, k) for k in chosen)
        data += bytes(r.choice((0, 0, 0, 1, 2, 3, 4, 9)))
    return program, data


def mutated(r: random.Random, data: bytes) -> bytes:
    raw = bytearray(data)
    for _ in range(r.choice((1, 1, 2))):
        how, at = r.randrange(6), r.randrange(max(1, len(raw)))
        if how == 0:
            del raw[at:]
        elif how == 1:
            raw += r.randbytes(r.choice((1, 2, 4, 40)))
        elif how == 2 and len(raw) > 166:
            at = r.randrange(165, len(raw))
            raw[at] = r.choice((0, 1, 2, 7, 28, 29, 255))
        elif how == 3 and len(raw) > 166:
            raw += raw[166:]                              # every extension twice
        elif raw:
            raw[at if at < len(raw) else 0] = r.choice((0, 1, 2, 3, 255))
    return bytes(raw)


def captured() -> list[tuple[str, bytes]]:
    names = {identity: name for name, identity in IDS.items()}
    found = []
    for name in ("local_agave_fixture.json", "synthetic_lifecycle.json"):
        for event in json.loads((HERE.parent / "fixtures" / name).read_text(encoding="utf-8"))["events"]:
            if event["owner"] in names and event["data_b64"]:
                found.append((names[event["owner"]], base64.b64decode(event["data_b64"]), event["pubkey"]))
    return found


def run(binary: str, corpus: list[tuple]) -> dict:
    lines = [f"{one[0]} {kind} {one[1].hex()}\n" for one in corpus for kind in ("mint", "account")]
    done = subprocess.run([binary], input="".join(lines), capture_output=True, text=True, check=True)
    read = [json.loads(line) for line in done.stdout.splitlines()]
    assert len(read) == 2 * len(corpus)
    counts, reasons, wrong = Counter(), Counter(), []
    for at, one in enumerate(corpus):
        program, data = one[:2]
        pubkey = one[2] if len(one) > 2 else pubkey_to_base58(PUBKEY)
        theirs = {"mint": read[2 * at], "account": read[2 * at + 1]}
        try:
            decoded = decode_spl_account(pubkey, IDS[program], data)
        except DecodeError as exc:
            if theirs["mint"] is None and theirs["account"] is None:
                counts["both refuse"] += 1
            else:
                reason = next((known for known in STRICTER if known in str(exc)), None)
                counts["only the decoder refuses"] += 1
                reasons[reason or f"NOT ALLOWED: {exc}"] += 1
                if reason is None:
                    wrong.append((program, data.hex(), str(exc)))
            continue
        kind = "mint" if isinstance(decoded, DecodedMint) else "account"
        ours = decoded.to_dict()
        listed = {str(entry["type_id"]) for entry in ours["unsupported_extensions"]}
        ids = {name: str(number) for number, name in EXTENSION_NAMES.items()}
        extensions = {**{ids[name]: value for name, value in ours["extensions"].items()}, **dict.fromkeys(listed)}
        given = theirs[kind]
        if given is None:
            # SPL refuses extension numbers it does not know; the decoder keeps the account and lists them.
            unknown = any(int(number) not in EXTENSION_NAMES for number in listed)
            counts["decoder lists an extension that SPL does not know" if unknown else "ONLY THE DECODER READS"] += 1
            if not unknown:
                wrong.append((program, data.hex(), "SPL refuses"))
            continue
        same = all(ours[name] == value for name, value in given.items() if name != "extensions")
        same = same and extensions == {**dict.fromkeys(listed), **given.get("extensions", {})}
        counts["same" if same else "DIFFERENT"] += 1
        if not same:
            wrong.append((program, data.hex(), "fields differ"))
        if listed & {"4", "5", "16", "17", "24"} and ours.get("amount", None) is not None:
            wrong.append((program, data.hex(), "a confidential balance is shown"))
    return {"counts": dict(sorted(counts.items())), "decoder_refuses_because": dict(sorted(reasons.items())), "wrong": wrong}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("binary")
    parser.add_argument("--count", type=int, default=200_000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    r = random.Random(args.seed)
    valid = [account(r) for _ in range(args.count // 2)]
    changed = [(program, mutated(r, data)) for program, data in valid]
    parts = {name: run(args.binary, corpus) for name, corpus in (("captured and fixture", captured()), ("well-formed", valid), ("mutated", changed))}
    wrong = [one for part in parts.values() for one in part.pop("wrong")]
    receipt = {
        "schema": "crust/das-spl-compare/v1",
        "seed": args.seed,
        "crates": {"spl-token-interface": "3.0.0", "spl-token-2022-interface": "4.0.0"},
        "corpus_sha256": hashlib.sha256(b"".join(p.encode() + d for p, d in valid + changed)).hexdigest(),
        "machine": platform.machine(),
        "accounts": {name: sum(part["counts"].values()) for name, part in parts.items()},
        "parts": parts,
        "wrong": len(wrong),
    }
    text_ = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    print(text_, end="")
    for one in wrong[:5]:
        print("WRONG", *one, file=sys.stderr)
    if args.out and not wrong:
        args.out.write_text(text_, encoding="utf-8")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
