"""Reads the recorded evidence and refuses anything that is not exactly what was recorded.

Nothing here runs a proof. A program's receipt is shown only when the receipt, the ELF and the
source all have their pinned bytes and the receipt passes the schema below.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parent
MANIFEST_PIN = "df6a5e95dff489ee21574e61d801f225ba5a6c510e9b01f254c66396a42f0e20"
MAX_FILE = 262_144
MAX_DEPTH = 12
STATUSES = ("SOURCE_ONLY", "MODEL_KERNEL_CHECKED", "COMPILED_RULES_CHECKED", "LOCAL_VM_REPLAYED",
            "INDEPENDENTLY_REPRODUCED", "DEPLOYED_BYTES_MATCHED", "UNKNOWN", "REFUSED", "FAILED")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


class Refused(ValueError):
    """The evidence is missing, changed or malformed. The message is safe to show."""


def digest(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def canonical(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=1, ensure_ascii=True, allow_nan=False) + "\n").encode()


def _object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise Refused("repeated JSON key")
        out[key] = value
    return out


def _constant(name):
    raise Refused(f"{name} is not JSON")


def parse(raw: bytes, limit: int = MAX_FILE):
    """Strict JSON: bounded size and depth, UTF-8, no repeated keys, no NaN."""
    if len(raw) > limit:
        raise Refused("too large")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused("not UTF-8") from None
    depth, quoted, skip = 0, False, False
    for c in text:
        if skip:
            skip = False
        elif quoted:
            skip, quoted = c == "\\", c != '"'
        elif c == '"':
            quoted = True
        elif c in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise Refused("nested too deeply")
        elif c in "]}":
            depth -= 1
    try:
        return json.loads(text, object_pairs_hook=_object, parse_constant=_constant)
    except Refused:
        raise
    except ValueError:
        raise Refused("not valid JSON") from None


def read(root: Path, relative: str, limit: int = MAX_FILE) -> bytes:
    """One regular file under ``root``. ``relative`` comes from this package or its pinned manifest, never from a caller."""
    path = root / relative
    try:
        if path.resolve() != root.resolve() / relative:
            raise Refused("evidence path is a link")
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except (OSError, RuntimeError):
        raise Refused("evidence is missing") from None
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise Refused("evidence is not a file")
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise Refused("evidence is too large")
    return raw


def _need(ok, what):
    if not ok:
        raise Refused(what)


def _count(v):
    return type(v) is int and v >= 0


def _text(v, size=600):
    return type(v) is str and 0 < len(v) <= size


def _fields(value, required, optional=()):
    _need(type(value) is dict, "expected an object")
    _need(set(required) <= set(value), "missing field")
    _need(set(value) <= set(required) | set(optional), "unknown field")


RECEIPT = ("schema", "program", "network", "source_sha256", "elf_sha256", "elf_bytes", "toolchain",
           "bytes", "rules", "limits", "status", "seconds")
BYTE_STATUS = ("proved", "broken", "unknown", "not proved")
RULE_STATUS = ("proved", "broken", "unknown")


def check_schema(r) -> dict:
    """The exact shape of a ``crust/program-proof/v1`` receipt. True is not 1 here."""
    _fields(r, RECEIPT)
    _need(r["schema"] == "crust/program-proof/v1", "unknown receipt schema")
    _need(type(r["program"]) is str and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", r["program"]), "bad program name")
    _need(r["network"] in ("both", "devnet", "mainnet"), "bad network")
    for key in ("source_sha256", "elf_sha256"):
        _need(type(r[key]) is str and HEX64.match(r[key]), f"bad {key}")
    _need(_count(r["elf_bytes"]) and r["elf_bytes"], "bad elf_bytes")
    _need(type(r["seconds"]) in (int, float) and r["seconds"] >= 0, "bad seconds")
    t = r["toolchain"]
    _fields(t, ("crust", "compiler_sha256", "z3"))
    _need(_text(t["crust"], 40) and _text(t["z3"], 40), "bad toolchain")
    _need(type(t["compiler_sha256"]) is str and HEX64.match(t["compiler_sha256"]), "bad compiler digest")
    b = r["bytes"]
    _fields(b, ("status", "paths", "queries"), ("lemmas",))
    _need(b["status"] in BYTE_STATUS, "bad byte status")
    lemmas = b.get("lemmas", {"-": {"paths": 0, "queries": 0}})
    _need(type(lemmas) is dict and lemmas, "bad lemmas")
    for part in (b, *lemmas.values()):
        _need(type(part) is dict and _count(part.get("paths")) and _count(part.get("queries")), "bad byte counts")
        _need(part is b or set(part) == {"paths", "queries"}, "unknown field")
    _need(type(r["limits"]) is list and r["limits"] and all(_text(x) for x in r["limits"]), "bad limits")
    _need(type(r["rules"]) is list and 0 < len(r["rules"]) <= 500, "no rules")
    seen = set()
    for rule in r["rules"]:
        _fields(rule, ("instruction", "rule", "line", "status"), ("reason", "example"))
        _need(_text(rule["instruction"], 64) and _text(rule["rule"]) and _count(rule["line"]), "bad rule")
        _need(rule["status"] in RULE_STATUS, "bad rule status")
        key = (rule["instruction"], rule["rule"], rule["line"])
        _need(key not in seen, "repeated rule")
        seen.add(key)
        if rule["status"] == "proved":
            _need("reason" not in rule and "example" not in rule, "a proved rule has a counterexample")
        else:
            _need(_text(rule.get("reason")), "an unproved rule has no reason")
        if "example" in rule:
            _fields(rule["example"], ("values", "before", "after"))
            _need(all(type(v) is dict for v in rule["example"].values()), "bad counterexample")
    all_proved = b["status"] == "proved" and all(x["status"] == "proved" for x in r["rules"])
    _need(r["status"] == ("proved" if all_proved else "not proved"), "the status does not follow from the rules")
    return r


def rule_keys(r) -> list:
    return [(x["instruction"], x["rule"]) for x in r["rules"]]


class Store:
    """The evidence under one folder. Every call reads the files again, so a change after start is noticed."""

    def __init__(self, root: Path = ROOT, pin: str = MANIFEST_PIN):
        self.root, self.pin = Path(root), pin

    def manifest(self) -> dict:
        raw = read(self.root, "MANIFEST.json")
        _need(digest(raw) == self.pin, "the manifest is not the pinned one")
        return parse(raw)

    def file(self, m: dict, name: str) -> bytes:
        entry = m["files"].get(name)
        _need(entry is not None, "evidence is not in the manifest")
        raw = read(self.root, name)
        _need(len(raw) == entry["bytes"] and digest(raw) == entry["sha256"], "evidence does not match its pin")
        return raw

    def _receipt(self, m: dict, entry: dict) -> tuple[bytes, dict]:
        raw = self.file(m, entry["receipt"])
        r = check_schema(parse(raw))
        _need(r["program"] == entry["program"], "the receipt is for another program")
        _need(r["source_sha256"] == digest(self.file(m, entry["source"])), "the receipt is for another source")
        _need(r["toolchain"] == m["toolchain"], "the receipt is from another toolchain")
        return raw, r

    def program(self, name: str) -> dict:
        """A recorded passing program, or Refused."""
        m = self.manifest()
        entry = self._entry(m, name)
        raw, r = self._receipt(m, entry)
        elf = self.file(m, entry["elf"])
        _need(r["elf_sha256"] == digest(elf) and r["elf_bytes"] == len(elf), "the receipt is for another ELF")
        _need(r["status"] == "proved", "the recorded proof did not pass")
        again_raw, again = self._receipt(m, {**entry, "receipt": entry["replay"]})
        drop = lambda x: {k: v for k, v in x.items() if k != "seconds"}
        _need(drop(again) == drop(r), "the replay differs from the first receipt")
        lean = entry.get("lean")
        if lean:
            for part in ("model", "audit", "audit_output", "false_claim", "false_claim_output"):
                self.file(m, lean[part])
        return {
            "program": name, "title": entry["title"], "about": entry["about"],
            "source_sha256": r["source_sha256"], "elf_sha256": r["elf_sha256"], "elf_bytes": r["elf_bytes"],
            "receipt_sha256": digest(raw), "replay_receipt_sha256": digest(again_raw),
            "declared_rules": len(r["rules"]), "recorded_pass": sum(x["status"] == "proved" for x in r["rules"]),
            "rules": [{"instruction": x["instruction"], "rule": x["rule"], "status": x["status"]} for x in r["rules"]],
            "limits": r["limits"], "not_covered": entry["not_covered"], "checks": self._checks(m, entry),
            "broken_versions": [self.broken(n) for n, b in sorted(m["broken"].items()) if b["program"] == name],
            "rule_gaps": [self.gap(n) for n, g in sorted(m["gaps"].items()) if g["program"] == name],
        }

    @staticmethod
    def _entry(m: dict, name: str) -> dict:
        _need(type(name) is str and name in m["programs"], "unknown program")
        return m["programs"][name]

    @staticmethod
    def _checks(m: dict, entry: dict) -> dict:
        """Separate questions with separate answers, not steps of a ladder."""
        unknown = lambda why: {"status": "UNKNOWN", "scope": why}
        lean = entry.get("lean")
        return {
            "compiled_rules": {"status": "COMPILED_RULES_CHECKED", "checked_at": m["recorded"],
                               "scope": "The rules in the source hold for the compiled bytes, under Crust's model of sBPF.",
                               "checker": f"crust {m['toolchain']['crust']}, z3 {m['toolchain']['z3']}"},
            "lean_model": ({"status": "MODEL_KERNEL_CHECKED", "checked_at": m["recorded"], "scope": lean["scope"],
                            "checker": lean["checker"], "axioms": lean["axioms"]} if lean else
                           unknown("There is no Lean model of this program.")),
            "virtual_machine": unknown("Not run in LiteSVM or an Agave VM."),
            "independent_person": unknown("Two recorded runs, both by the project's own AI agents. Nobody else has reported one."),
            "deployed_bytes": unknown("Not compared with any deployed program."),
        }

    def broken(self, name: str) -> dict:
        """A program with one guard changed, whose proof must have failed on a rule and for no other reason."""
        m = self.manifest()
        _need(type(name) is str and name in m["broken"], "unknown broken version")
        entry = m["broken"][name]
        raw, r = self._receipt(m, entry)
        bad = [x for x in r["rules"] if x["status"] != "proved"]
        _need(r["status"] == "not proved" and r["bytes"]["status"] == "proved", "the broken version did not fail on a rule")
        _need([(x["instruction"], x["rule"]) for x in bad] == [tuple(entry["breaks"])] and bad[0]["status"] == "broken"
              and "example" in bad[0], "the broken version failed on another rule")
        return {"name": name, "program": entry["program"], "change": entry["change"], "status": "FAILED",
                "receipt_sha256": digest(raw), "source_sha256": r["source_sha256"],
                "recorded_pass": len(r["rules"]) - 1, "declared_rules": len(r["rules"]), "broken_rule": bad[0]}

    def gap(self, name: str) -> dict:
        """A version with a guard removed that still proves, because no declared rule asks for that guard."""
        m = self.manifest()
        _need(type(name) is str and name in m["gaps"], "unknown gap")
        entry = m["gaps"][name]
        raw, r = self._receipt(m, entry)
        _need(r["status"] == "proved", "this version no longer proves")
        return {"name": name, "program": entry["program"], "change": entry["change"], "meaning": entry["meaning"],
                "receipt_sha256": digest(raw), "source_sha256": r["source_sha256"],
                "recorded_pass": len(r["rules"]), "declared_rules": len(r["rules"])}

    def raw(self, name: str, kind: str) -> tuple[bytes, str]:
        """The original bytes of a checked file, and a file name for them."""
        self.program(name)
        m = self.manifest()
        path = self._entry(m, name)[{"receipt": "receipt", "replay": "replay", "source": "source"}[kind]]
        return self.file(m, path), path.rsplit("/", 1)[-1]

    def catalog(self) -> dict:
        """Every program. One whose evidence does not check is listed as REFUSED, with no numbers."""
        m = self.manifest()
        programs = []
        for name in m["programs"]:
            try:
                programs.append(self.program(name))
            except Refused as e:
                programs.append({"program": name, "status": "REFUSED", "reason": str(e)})
        return {
            "schema": "crust/proof-of-memecoiners/v2", "recorded": m["recorded"], "source_commit": m["source_commit"],
            "toolchain": m["toolchain"], "manifest_sha256": self.pin,
            "manifest_signature": None, "origin": m["origin"], "status_words": list(STATUSES),
            "proof_executed_by_service": False, "deployed": False, "mainnet_ready": False,
            "participants_independently_verified": 0, "participant_goal": 10, "programs": programs,
        }


def compare(store: Store, name: str, raw: bytes) -> dict:
    """Compare somebody's receipt with the recorded one. A receipt is its author's word, so a match is not a proof."""
    r = check_schema(parse(raw))
    _need(r["program"] == name, "the receipt is for another program")
    mine = check_schema(parse(store.raw(name, "receipt")[0]))
    missing = [list(k) for k in rule_keys(mine) if k not in rule_keys(r)]
    differences = [k for k in RECEIPT if k != "seconds" and r[k] != mine[k]]
    return {"program": name, "matches": not differences, "differences": differences, "missing_rules": missing,
            "self_reported": True, "status": "UNKNOWN",
            "note": "This compares two files. It does not show that anyone ran the proof. Rebuild it to find out."}
