#!/usr/bin/env python3
"""Proof passport cards: one picture and one metadata file for each passport, the same bytes on every machine.

  python3 scripts/passport_card.py --write             the cards of site/proofs.json, into site/cards/
  python3 scripts/passport_card.py --check             fails when a card is missing or differs
  python3 scripts/passport_card.py make FACTS.json --base https://your.site/cards/ --out DIR
                                                       a card about your own work, marked as not reviewed
  python3 scripts/passport_card.py verify CARD.json    recomputes a card and its picture

A file's name is its own SHA-256, so a card can't change behind its address. site/cards/ only grows:
when a passport changes, it gets a new card and the old one stays. Nothing here has a key or uses a network.
research/passport-nft/README.md says what is proved about the format and what isn't.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
CARDS = ROOT / "site/cards"
BASE = "https://crust.trade/cards/"
SCHEMA = "crust/passport-nft/v1"
RENDERER = "crust/card-svg/1"
HOME = "https://github.com/Solizardking/Crust"
KINDS = ("bytes", "model", "proof", "refuted", "runtime", "measurement", "observation", "design")
STATES = ("checked", "repeated", "recorded", "observed", "refuted", "unknown", "not_run", "not_applicable")
CHECKS = ("schema_valid", "hash_match", "kernel_checked_model", "executable_checked", "runtime_replayed", "independently_replayed",
          "deployment_bytes_match", "authenticated_state")
FIELDS = ("origin", "passport", "title", "repository", "revision", "kind", "artifact", "status", "receipts", "scope", "renderer", "art")
SCOPE = ("claim", "result", "obligations", "assumptions", "tool", "not_shown")
# The only lines a card may print about its evidence. Commitment.headline in Lean chooses the same one.
HEADLINES = {"unreviewed": ("Not reviewed by Crust", "#a1a1aa"), "refuted": ("Refuted claim", "#f87171"), "repeated": ("Repeated by someone else", "#14F195"),
             "exactBytes": ("Exact program bytes · author’s run", "#c4a1ff"), "model": ("Proof on a model · author’s run", "#c4a1ff"),
             "run": ("Ran in a VM · author’s run", "#c4a1ff"), "record": ("Record only", "#a1a1aa")}
MOST = 200_000


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def text(value, most=200) -> str:
    """One line of ordinary text. A second spelling of the same letters, or a letter that can't be seen, is refused."""
    if type(value) is not str or not 0 < len(value.encode()) <= most or unicodedata.normalize("NFC", value) != value \
            or any(unicodedata.category(c)[0] == "C" or unicodedata.category(c) in ("Zl", "Zp") for c in value):
        raise ValueError(f"not one line of plain text of at most {most} bytes: {str(value)[:60]!r}")
    return value


# --- the commitment: PassportNft/Codec.lean describes the same bytes ---

def write_field(raw: bytes) -> bytes:
    return len(raw).to_bytes(4, "little") + raw


def valid(c: dict) -> bool:
    size = {k: len(c[k]) for k in FIELDS}
    return (c["origin"] in (b"\0", b"\1") and size["passport"] == size["scope"] == size["art"] == 32 and 0 < size["title"] <= 200
            and 0 < size["repository"] <= 200 and size["revision"] == 20 and size["kind"] == 1 and c["kind"][0] < 8 and size["artifact"] in (0, 32)
            and size["status"] == 8 and max(c["status"]) < 8 and size["receipts"] % 32 == 0 and size["receipts"] <= 1024 and 0 < size["renderer"] <= 64)


def encode(c: dict) -> bytes:
    if set(c) != set(FIELDS) or not valid(c):
        raise ValueError("not a valid commitment")
    return b"".join(map(write_field, [SCHEMA.encode(), *(c[k] for k in FIELDS)]))


def decode(raw: bytes) -> dict:
    found = []
    for _ in range(len(FIELDS) + 1):
        size = int.from_bytes(raw[:4], "little")
        if len(raw) < 4 or len(raw) < 4 + size:
            raise ValueError("the commitment is cut off")
        found.append(raw[4:4 + size])
        raw = raw[4 + size:]
    c = dict(zip(FIELDS, found[1:]))
    if raw or found[0] != SCHEMA.encode() or not valid(c):
        raise ValueError("not a valid commitment")
    return c


def headline(c: dict) -> str:
    has = lambda i, *states: c["status"][i] in states
    return ("unreviewed" if c["origin"] != b"\0" else "refuted" if c["kind"] == b"\3" else "repeated" if has(5, 1) else
            "exactBytes" if has(3, 0, 1, 2) else "model" if has(2, 0, 1, 2) else "run" if has(4, 0, 1, 2) else "record")


# --- the picture ---

def lines(title: str, width: int, most: int) -> list[str]:
    out = [""]
    for word in title.split():
        if out[-1] and len(out[-1]) + 1 + len(word) > width:
            out.append("")
        out[-1] = (out[-1] + " " + word).strip()
    out = [x if len(x) <= width else x[:width - 1] + "…" for x in out]
    return out if len(out) <= most else out[:most - 1] + [out[most - 1][:width - 1] + "…"]


# Half a lobster, seen from above, with x = 0 on its back. The other half is the mirror image, so it has exactly two claws. They overlap by one unit, or a seam shows.
CLAW = ("M30 -36 C62 -52 92 -66 104 -100 C82 -118 78 -156 104 -184 C108 -160 116 -150 128 -144 C130 -164 142 -182 160 -190 "
        "C176 -154 160 -112 128 -96 C114 -58 78 -28 34 -14 Z")
HALF = "".join(f'<path d="{d}"/>' for d in (CLAW, "M0 -88 C26 -82 38 -52 36 -20 L30 22 L0 26 Z", "M0 32 L29 28 L26 48 L0 52 Z", "M0 58 L25 54 L22 74 L0 78 Z",
                                                "M0 84 L21 80 L18 98 L0 102 Z", "M0 108 L16 104 C34 118 38 138 30 152 C16 150 6 144 0 136 Z"))
LEGS = "".join(f'<path d="M34 {y} L{66 - i * 4} {y + 10} L{76 - i * 6} {y + 34}"/>' for i, y in enumerate((-14, 2, 16))) + '<path d="M10 -86 C16 -130 40 -170 44 -214"/>'
LOBSTER = (f'<g id="half" transform="translate(-1 0)" fill="url(#shell)">{HALF}<g fill="none" stroke="url(#shell)" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">{LEGS}</g></g>'
           '<use href="#half" transform="scale(-1 1)"/><circle cx="14" cy="-78" r="5" fill="#09090b"/><circle cx="-14" cy="-78" r="5" fill="#09090b"/>')
LOGO = '<path d="M0 14L14 0H34L48 14Z"/><path d="M0 34L14 20H34L48 34Z"/><path d="M0 54L14 40H34L48 54Z"/>'


def seal(digest: bytes) -> str:
    """Rings of dashes, one for each byte of the passport's ID. They identify it and carry no rarity."""
    out = []
    for ring in range(4):
        radius, part = 262 + 17 * ring, digest[ring * 8:ring * 8 + 8]
        dash = " ".join(f"{6 + (b >> 4) * 3} {5 + (b & 15) * 2}" for b in part)
        out.append(f'<circle r="{radius}" stroke-dasharray="{dash}" stroke-opacity="0.{85 - ring * 17}" transform="rotate({part[0] * 360 // 256})"/>')
    return "".join(out)


def picture(c: dict) -> bytes:
    """An SVG with no script, no link and no outside file. Only whole numbers, so every machine writes the same bytes."""
    label, colour = HEADLINES[headline(c)]
    title, ident = c["title"].decode(), c["passport"].hex()
    head = lines(title, 30, 2)
    grid = "".join(f"M{x} 0V1200M0 {x}H1200" for x in range(60, 1200, 60))
    row = lambda y, name, value: (f'<text x="90" y="{y}" font-size="24" fill="#a1a1aa">{name}</text>'
                                  f'<text x="330" y="{y}" font-size="26" fill="#fafafa" font-family="ui-monospace,Menlo,Consolas,monospace">{value}</text>')
    group = lambda h: " ".join(h[i:i + 4] for i in range(0, 24, 4)) + " …"
    top = 838 if len(head) == 2 else 872
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 1200" width="1200" height="1200" role="img" aria-label="{escape(title, {chr(34): "&quot;"})}: {label}" '
           'font-family="Inter,\'Helvetica Neue\',Arial,sans-serif"><defs>'
           '<linearGradient id="sol" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#9945FF"/><stop offset="1" stop-color="#14F195"/></linearGradient>'
           '<linearGradient id="shell" gradientUnits="userSpaceOnUse" x1="0" y1="-190" x2="0" y2="150"><stop offset="0" stop-color="#ffb27a"/><stop offset="1" stop-color="#e2501f"/></linearGradient>'
           '<radialGradient id="glow"><stop offset="0" stop-color="#9945FF" stop-opacity="0.42"/><stop offset="1" stop-color="#9945FF" stop-opacity="0"/></radialGradient></defs>'
           '<rect width="1200" height="1200" fill="#050507"/>'
           f'<path d="{grid}" stroke="#ffffff" stroke-opacity="0.04" fill="none"/>'
           '<rect x="24" y="24" width="1152" height="1152" rx="44" fill="none" stroke="url(#sol)" stroke-width="4"/>'
           f'<g transform="translate(90 84)" fill="url(#sol)">{LOGO}</g>'
           '<text x="160" y="124" font-size="34" font-weight="700" letter-spacing="3" fill="#fafafa">PROOF PASSPORT</text>'
           f'<text x="1110" y="122" font-size="26" text-anchor="end" fill="#a1a1aa" font-family="ui-monospace,Menlo,Consolas,monospace">{ident[:8]}</text>'
           f'<g transform="translate(600 462)"><circle r="380" fill="url(#glow)"/><g fill="none" stroke="url(#sol)" stroke-width="8">{seal(c["passport"])}</g>'
           f'<g transform="translate(0 14)">{LOBSTER}</g></g>'
           + "".join(f'<text x="90" y="{top + 64 * i}" font-size="56" font-weight="700" letter-spacing="-1" fill="#fafafa">{escape(x)}</text>' for i, x in enumerate(head))
           + f'<circle cx="100" cy="956" r="10" fill="{colour}"/><text x="126" y="966" font-size="30" font-weight="600" fill="{colour}">{label}</text>'
           + row(1026, "Passport", group(ident)) + row(1070, "Program", group(c["artifact"].hex()) if c["artifact"] else "none")
           + '<text x="90" y="1128" font-size="20" fill="#a1a1aa">This picture is not the proof. Open the passport and check it yourself.</text></svg>\n')
    return svg.encode()


# --- the metadata ---

def card(c: dict, scope: dict, base: str, url: str) -> tuple[bytes, bytes]:
    """The metadata and the picture. The commitment comes last, where the Lean checker looks for it."""
    if not re.fullmatch(r"https://[a-z0-9.-]+(?:/[A-Za-z0-9._~-]+)*/", base) or len(base) > 120:
        raise ValueError("the base must be a plain https folder that ends with /")
    if set(scope) != set(SCOPE):
        raise ValueError("wrong scope fields")
    c = {**c, "scope": hashlib.sha256(canonical(scope)).digest(), "renderer": RENDERER.encode(), "art": bytes(32)}
    art = picture(c)
    c["art"] = hashlib.sha256(art).digest()
    raw, label, image = encode(c), HEADLINES[headline(c)][0], base + sha(art) + ".svg"
    title = text(c["title"].decode())
    receipts = c["receipts"].hex()
    data = {
        "name": "Proof Passport: " + title,
        "description": f"{scope['claim']} {scope['result']} This card records evidence. It is not an audit, it doesn’t say that a program is safe, and owning it gives no role, vote or payment.",
        "image": image, "external_url": url,
        "attributes": [{"trait_type": "Evidence", "value": label}, {"trait_type": "Kind", "value": KINDS[c["kind"][0]]}],
        "properties": {"category": "image", "files": [{"uri": image, "type": "image/svg+xml"}]},
        "crust": {"schema": SCHEMA, "reviewed": c["origin"] == b"\0", "passport": c["passport"].hex(), "repository": c["repository"].decode(), "revision": c["revision"].hex(),
                  "artifact": c["artifact"].hex() or None, "status": {k: STATES[s] for k, s in zip(CHECKS, c["status"])},
                  "receipts": [receipts[i:i + 64] for i in range(0, len(receipts), 64)], "scope": scope, "renderer": RENDERER, "art": sha(art)},
        "commitment": raw.hex()}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode() + b"\n", art


def once(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key appears twice")
    return found


def load(raw: bytes):
    if len(raw) > MOST:
        raise ValueError("the file is too big")
    def refuse(value):
        raise ValueError(f"not an exact number: {value}")
    return json.loads(raw.decode(), object_pairs_hook=once, parse_float=refuse, parse_constant=refuse)


def verify(raw: bytes) -> tuple[dict, bytes]:
    """Rebuild a card from its own commitment and scope. Anything that isn't exactly the same is refused."""
    try:
        data = load(raw)
        c = decode(bytes.fromhex(data["commitment"]))
        base = data["image"].rpartition("/")[0] + "/"
        url = data["external_url"]
        if type(url) is not str or not re.fullmatch(r"https://[\x21-\x7e]{1,300}", url):
            raise ValueError("bad external_url")
        again, art = card(c, data["crust"]["scope"], base, url)
    except (KeyError, TypeError, AttributeError, IndexError, UnicodeError, RecursionError) as error:
        raise ValueError(f"not a passport card: {error}") from None
    if again != raw:
        raise ValueError("the card doesn't follow from its commitment")
    return c, art


# --- whose card it is ---

def of_passport(p: dict) -> tuple[bytes, bytes]:
    repository = next((e["url"].split("/blob/")[0] for e in p["evidence"]), HOME)
    c = {"origin": b"\0", "passport": bytes.fromhex(p["id"]), "title": text(p["title"]).encode(), "repository": repository.encode(), "revision": bytes.fromhex(p["revision"]),
         "kind": bytes([KINDS.index(p["kind"])]), "artifact": bytes.fromhex(p["artifact"]["sha256"]) if p["artifact"] else b"",
         "status": bytes(STATES.index(p["status"][k]["state"]) for k in CHECKS), "receipts": b"".join(bytes.fromhex(e["sha256"]) for e in p["evidence"])}
    return card(c, {k: p[k] for k in SCOPE}, BASE, "https://crust.trade/proofs#" + p["id"])


OWN = {"title", "claim", "result", "kind", "repository", "revision", "url", "program", "receipts", "assumptions", "tool", "not_shown"}


def of_anyone(facts: dict, folder: Path, base: str) -> tuple[bytes, bytes]:
    """A card about someone's own work. Every check stays "not run", because nobody here ran one."""
    if type(facts) is not dict or set(facts) != OWN:
        raise ValueError("needs exactly these fields: " + ", ".join(sorted(OWN)))
    for k in ("receipts", "assumptions", "not_shown"):
        if type(facts[k]) is not list or len(facts[k]) > 32:
            raise ValueError(f"{k} must be a list of at most 32")
    if not facts["not_shown"]:
        raise ValueError("not_shown must say at least one thing that your evidence does not show")
    if type(facts["tool"]) is not dict or len(facts["tool"]) > 16:
        raise ValueError("tool must map names to versions")
    if not re.fullmatch(r"[0-9a-f]{40}", str(facts["revision"])) or facts["kind"] not in KINDS:
        raise ValueError("revision must be a whole Git commit and kind one of " + ", ".join(KINDS))
    if not re.fullmatch(r"https://[\x21-\x7e]{1,190}", str(facts["url"])) or not re.fullmatch(r"https://[\x21-\x7e]{1,190}", str(facts["repository"])):
        raise ValueError("url and repository must be https links")

    def digest(name):
        path = (folder / text(name)).resolve()
        if not path.is_relative_to(folder.resolve()) or not path.is_file():
            raise ValueError(f"not a file beside your facts: {name}")
        return hashlib.sha256(path.read_bytes()).digest()
    program = digest(facts["program"]) if facts["program"] else b""
    receipts = b"".join(map(digest, facts["receipts"]))
    scope = {"claim": text(facts["claim"], 1000), "result": text(facts["result"], 1000), "obligations": [], "assumptions": [text(x, 1000) for x in facts["assumptions"]],
             "tool": {text(k): text(v) for k, v in facts["tool"].items()}, "not_shown": [text(x, 1000) for x in facts["not_shown"]]}
    known = {**facts, "program": program.hex(), "receipts": receipts.hex()}
    c = {"origin": b"\1", "passport": hashlib.sha256(canonical(known)).digest(), "title": text(facts["title"]).encode(), "repository": facts["repository"].encode(),
         "revision": bytes.fromhex(facts["revision"]), "kind": bytes([KINDS.index(facts["kind"])]), "artifact": program, "status": bytes([6] * 8), "receipts": receipts}
    return card(c, scope, base, facts["url"])


def build(now: dict) -> dict[str, bytes]:
    """Every file of site/cards/: what is there already, the cards of today, and the list."""
    files, cards = {}, {}
    passports = json.loads((ROOT / "site/proofs.json").read_bytes())
    for p in passports["passports"]:
        if p["id"] in passports["revoked"]:
            continue
        meta, art = of_passport(p)
        files[sha(meta) + ".json"], files[sha(art) + ".svg"] = meta, art
        cards[p["id"]] = {"title": p["title"], "card": sha(meta), "art": sha(art), "headline": headline(decode(bytes.fromhex(json.loads(meta)["commitment"])))}
    index = {"schema": "crust/passport-cards/v1", "base": BASE, "headlines": {k: v[0] for k, v in HEADLINES.items()}, "cards": cards}
    files["index.json"] = json.dumps(index, ensure_ascii=False, separators=(",", ":")).replace('},"', '},\n"').encode() + b"\n"
    for name, raw in now.items():
        if name not in files and re.fullmatch(r"[0-9a-f]{64}\.(json|svg)", name):
            if sha(raw) != name[:64]:
                raise ValueError(f"{name} no longer has its own hash")
            files[name] = raw
    return files


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    sub = parser.add_subparsers(dest="do")
    make = sub.add_parser("make")
    make.add_argument("facts", type=Path)
    make.add_argument("--base", required=True)
    make.add_argument("--out", type=Path, required=True)
    sub.add_parser("verify").add_argument("card", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.do == "make":
            meta, art = of_anyone(load(args.facts.read_bytes()), args.facts.resolve().parent, args.base)
            args.out.mkdir(parents=True, exist_ok=True)
            for raw, end in ((meta, ".json"), (art, ".svg")):
                (args.out / (sha(raw) + end)).write_bytes(raw)
            print(f"{args.out / (sha(meta) + '.json')}\n{args.out / (sha(art) + '.svg')}\nPut both files at {args.base} and then mint the card at https://crust.trade/mint")
            return 0
        if args.do == "verify":
            raw = args.card.read_bytes()
            c, art = verify(raw)
            if args.card.name != sha(raw) + ".json":
                raise ValueError("the file's name is not its SHA-256")
            beside = args.card.with_name(sha(art) + ".svg")
            if not beside.is_file() or beside.read_bytes() != art:
                raise ValueError(f"the picture {beside.name} is missing or different")
            print(f"The card and its picture are intact: {c['title'].decode()}. {HEADLINES[headline(c)][0]}.\nThis identifies the files. It doesn't repeat the proof.")
            return 0
        now = {p.name: p.read_bytes() for p in CARDS.iterdir()} if CARDS.is_dir() else {}
        files = build(now)
        kept = {"issued.json"}
        if args.write:
            CARDS.mkdir(exist_ok=True)
            for name, raw in files.items():
                if now.get(name) != raw:
                    (CARDS / name).write_bytes(raw)
        elif {k: v for k, v in now.items() if k not in kept} != files:
            print("site/cards is out of date. Run: python3 scripts/passport_card.py --write", file=sys.stderr)
            return 1
        print(f"{len(files)} files of site/cards are up to date")
        return 0
    except (ValueError, OSError) as error:
        print(f"Refused: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
