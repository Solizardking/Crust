#!/usr/bin/env python3
"""Build site/proofs.json, the passports that crust.trade/proofs shows.

    python3 scripts/proof_explorer.py            write it (needs the git history, for the pinned commits)
    python3 scripts/proof_explorer.py --check    fail if it is stale
    python3 scripts/proof_explorer.py --live     also compare the pinned reviews with GitHub as it is now

A passport is a view on evidence that is already in this repository. It adds no evidence and no verdict. Nobody writes
a status: each one is worked out here, from the bytes, a receipt's own words, a named rerun, or a dated chain reading.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio.verification_mcp import ARTIFACTS  # noqa: E402
from studio.proof_passports import ARCHIVE, MOST  # noqa: E402
from verify import evidence_set  # noqa: E402

SCHEMA = "crust/proof-explorer/v1"
OUT = ROOT / "site/proofs.json"
RUNS = "evidence/passports/runs.json"
REPLAYS = "evidence/passports/replays.json"
SETS = ("examples/evidence-set/agent_budget.json",)
REPO = "Solizardking/Crust"
SHA, COMMIT = re.compile(r"[0-9a-f]{64}"), re.compile(r"[0-9a-f]{40}")

# The states. Only the first two are ever green on the page.
STATES = {
    "checked": "This build worked it out from the bytes.",
    "repeated": "Someone other than the author did it again, and what they wrote names the commit, the receipt and the program by hash.",
    "recorded": "The author's own run says so. If someone else says they repeated it, no pinned evidence shows it.",
    "observed": "Read once, on the date shown. It may have changed since.",
    "refuted": "It was checked and it is false.",
    "unknown": "The evidence doesn't say.",
    "not_run": "Nobody has done this.",
    "not_applicable": "It makes no sense for this kind of evidence.",
}
CHECKS = {
    "schema_valid": "The receipt has a format that this build knows, with every field it needs",
    "hash_match": "The evidence file has the pinned SHA-256",
    "kernel_checked_model": "The Lean kernel accepted theorems about a model that a person wrote",
    "executable_checked": "A checker proved rules about these exact compiled bytes",
    "runtime_replayed": "The program ran in a Solana VM and gave the expected result",
    "independently_replayed": "Someone other than the author repeated the result",
    "deployment_bytes_match": "The program on the network has the same bytes",
    "authenticated_state": "Chain data was proved against Solana's consensus, without trusting an RPC server",
}
ALWAYS = [
    "That the program is safe, or that its rules are the ones you would want. A rule that nobody wrote is not checked.",
    "That it was audited. A proof answers one written question; an audit looks for the questions nobody wrote.",
]
# What the 20 other files of the server's allowlist are: title, kind, network, and what they don't show.
FILES = {
    "exact-canary-lean": ("Debit check, exact bytes in Lean", "bytes", None, "It models the instructions of this one 232-byte program, not all of sBPF."),
    "once-lean": ("Why a value is accepted once", "model", None, "That a compiled program has the two facts the theorem starts from."),
    "percolator-devnet": ("Percolator test market on Devnet", "observation", "devnet", "Anything about today's market, or about real money."),
    "percolator-soak": ("Percolator on recorded mainnet prices", "observation", "local", "It ran on a local node. No market on mainnet was used or qualified."),
    "percolator-local": ("Percolator oracle, local rehearsal", "runtime", "local", "That a price is true, or that a live network behaves the same."),
    "amm-pool": ("AMM test pool on Devnet", "observation", "devnet", "It's a list of addresses. Nothing in it was proved, and the tokens are worthless."),
    "amm-research": ("AMM speed and size research", "measurement", "local", "Its program isn't the one in the Devnet pool."),
    "validator-replay": ("Validator replay of 68 blocks", "runtime", "local", "A whole bank hash, consensus or voting."),
    "validator-voting-gate": ("What must pass before voting", "design", None, "It's a list of requirements. Voting is NO-GO."),
    "lean-client": ("Client savings cap, local replay", "runtime", "local", "Anything outside this one made-up accounting example."),
    "lean-client-journal": ("Client journal replay", "runtime", "local", "Anything outside the recorded streams."),
    "agent-constitution-m0": ("Agent rules, first Lean model", "model", None, "That any agent or program follows the model."),
    "agent-constitution-m1": ("Agent rules with 64-bit limits", "model", None, "That any agent or program follows the model."),
    "agent-evidence": ("Agent Kit evidence bundle", "runtime", "local", "That an agent is safe to give money to."),
    "crust402-model": ("Crust402 payment rules, test only", "model", None, "That any program, wallet or service follows the model, or that anybody paid."),
    "crust402-runs": ("Crust402 simulator against Lean, test only", "measurement", "local", "A payment. Every name and amount in it is made up."),
    "crust402-index": ("Crust402 list of evidence, test only", "design", None, "It's a list. It names what was not run, and it proves nothing by itself."),
    "x402-release": ("x402 escrow release, exact bytes", "bytes", "local", "That it's deployed or audited, or that the other four escrow instructions exist as programs."),
    "foundry-pay-once": ("Pay each invoice once, all steps", "runtime", "local", "That the compiled bytes do what the Lean model says. They were only compared, on 1,200 calls."),
    "crust402-workbench": ("Crust402 invoice and delivery, simulated", "measurement", "local", "A payment. Every name and amount in it is made up, and nobody signed."),
}
# Catalog records whose own words say which kind of proof they hold. The tests hold these lists to those words.
LEAN = {"EV-0001", "EV-0012", "EV-0018", "EV-0022", "EV-0023", "EV-0034", "EV-0035", "EV-0036"}
BYTES = {"EV-0011", "EV-0024"}
VM = {"EV-0013", "EV-0031"}
REVOKED = {}   # content ID -> reason. A revoked passport stays here, and the page shows the reason in its place.
# Shown with no status at all: none of it is on main yet.
WAITING = [
    {"title": "Proof of Memecoiners: a lesson with three programs", "url": f"https://github.com/{REPO}/pull/1406",
     "note": "A draft. Its first version has 52 proved rules, four programs broken on purpose, and two that pass every rule and still let the wrong person spend. No one from outside has checked it."},
    {"title": "Afterglow: a finality receipt and a Votor safety proof", "url": f"https://github.com/{REPO}/pull/1407",
     "note": "A draft. The receipt comes from a test network with one validator. It says nothing about mainnet, and voting is NO-GO."},
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True)


def pinned(path):
    """A file here, and the last commit that changed it. Refused if the file has changes that nobody committed."""
    raw, commit = (ROOT / path).read_bytes(), git("log", "-1", "--format=%H", "--", path).stdout.decode().strip()
    if not COMMIT.fullmatch(commit) or git("show", f"{commit}:{path}").stdout != raw:
        raise ValueError(f"{path} isn't committed")
    return raw, commit


def once(pairs):
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError("a key is there twice")
    return dict(pairs)


def read_json(raw):
    def refuse(text):
        raise ValueError(f"{text} is not a number")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=once, parse_constant=refuse)


def evidence(path, raw_sha, commit, size=None, repository=REPO):
    """`served` is True if this site has the exact bytes: the file itself, or its copy in the archive if it has changed."""
    return {"path": path, "sha256": raw_sha, "bytes": size, "url": f"https://github.com/{repository}/blob/{commit}/{path}",
            "served": repository == REPO and size is not None and size <= MOST}


def moved(rows):
    """The files that the site serves and that have changed since their commit: SHA-256 -> bytes, from the git history."""
    out = {}
    for e in (e for p in rows for e in p["evidence"] if e["served"]):
        now = ROOT / e["path"]
        if not now.is_file() or now.is_symlink() or sha(now.read_bytes()) != e["sha256"]:
            out[e["sha256"]] = git("show", f"{e['url'].split('/')[6]}:{e['path']}").stdout
    return out


def status(**known):
    """The whole vector, in one order. What isn't given was not run."""
    if set(known) - set(CHECKS) or any(state not in STATES or not why for state, why in known.values()):
        raise ValueError("unknown check or state")
    nobody = ("not_run", "Nobody has done this.")
    return {k: dict(zip(("state", "why"), known.get(k, nobody))) for k in CHECKS}


def passport(adapter, key, title, kind, track, claim, result, author, revision, files, state, limits, *, network=None, artifact=None,
             source=None, replay=None, obligations=(), assumptions=(), tool=None, commands=(), checks=(), runs=(), deployment=None, as_of=None):
    if not files and adapter != "catalog":
        raise ValueError(f"{key}: no evidence")
    # The ID covers what the evidence is, not who has checked it since. A link stays good when someone repeats it.
    ident = {"adapter": adapter, "key": key, "revision": revision, "evidence": [[f["path"], f["sha256"]] for f in files],
             "artifact": artifact and artifact["sha256"]}
    return {"id": sha(json.dumps(ident, sort_keys=True, separators=(",", ":")).encode()), "adapter": adapter, "key": key,
            "title": title, "kind": kind, "track": track, "network": network, "as_of": as_of, "author": author, "claim": claim,
            "result": result, "revision": revision, "source": source, "artifact": artifact, "status": state,
            "obligations": list(obligations), "assumptions": list(assumptions), "tool": tool or {}, "evidence": files,
            "commands": list(commands), "checks": list(checks), "runs": list(runs), "replay": replay, "deployment": deployment,
            "not_shown": [*limits, *ALWAYS]}


NA_MODEL = ("not_applicable", "A model has no compiled bytes.")
NO_CHAIN = ("not_applicable", "It uses no chain data.")
HASHED = ("checked", "Hashed when this page was built, at the commit shown.")


def consensus(row):
    return ("not_run", "The network reading came from an RPC server. Nobody proved it against consensus.") if row else NO_CHAIN


def runs_for(book, raw_sha, key):
    """Reruns by the author, only while the evidence still has the bytes that they were about."""
    return [{k: r[k] for k in ("at", "by", "command", "found", "tool")} for r in book["runs"]
            if r["evidence_sha256"] == raw_sha and r["key"] == key]


REPLAY = {"record", "revision", "receipts", "artifact_sha256", "by", "review_url", "review_sha256", "tools", "platform", "matched", "scope", "withdrawn"}
REVIEW = {"schema", "id", "url", "login", "created_at", "updated_at", "body"}


def replay_for(data, r):
    """The replay of one catalog record that policy 1 accepts, or None.

    A name and an outcome in the catalog are a claim. This needs what the reviewer wrote, kept here by its hash: from
    their own account, never edited, and naming the full commit, every pinned receipt and the program. An entry that
    doesn't fit its record stops the build, so nothing goes green by a mistake.
    """
    found = [x for x in data["replays"] if x["record"] == r["id"]]
    if not found:
        return None
    x, why = found[0], f"{REPLAYS}: {r['id']}"
    if len(found) != 1 or set(x) != REPLAY:
        raise ValueError(f"{why}: wrong fields")
    if r["id"] in LEAN | BYTES or r["kind"] in ("proof", "counterexample"):
        raise ValueError(f"{why}: a proof also needs its theorem and axioms pinned, which policy 1 has no place for")
    if not x["receipts"] or x["revision"] != r["revision"] or sorted(x["receipts"]) != sorted(y["sha256"] for y in r["receipts"]):
        raise ValueError(f"{why}: it is about another commit or other receipts")
    if not all(SHA.fullmatch(h) for h in (*x["receipts"], x["artifact_sha256"], x["review_sha256"])) or not COMMIT.fullmatch(x["revision"]):
        raise ValueError(f"{why}: not a hash")
    if x["by"].lower() == r["author"].lower() or not any(
            (c["by"], c["url"], c["outcome"]) == (x["by"], x["review_url"], "same_result") for c in r["checks"]):
        raise ValueError(f"{why}: the record has no such check by someone else")
    raw = (ROOT / ARCHIVE / x["review_sha256"]).read_bytes()
    review = read_json(raw)
    if sha(raw) != x["review_sha256"] or set(review) != REVIEW or review["schema"] != "crust/github-comment/v1":
        raise ValueError(f"{why}: the review isn't the pinned one")
    if (review["login"], review["url"]) != (x["by"], x["review_url"]) or review["created_at"] != review["updated_at"]:
        raise ValueError(f"{why}: another account wrote the review, or it was edited")
    needs = [x["revision"], *x["receipts"], x["artifact_sha256"], x["platform"], *x["tools"], *x["matched"]]
    if not x["tools"] or not x["matched"] or not x["scope"] or not all(n and n in review["body"] for n in needs):
        raise ValueError(f"{why}: the review doesn't say all of that")
    return {**x, "at": review["created_at"], "bytes": len(raw)}


def reading(book, name, elf_sha):
    row = next((d for d in book["deployments"] if d["program"] == name and d["elf_sha256"] == elf_sha), None)
    if row is None:
        return None, ("not_run", "Nobody has compared it with a network.")
    when = f"Compared with {row['cluster']} at slot {row['slot']:,} on {row['at'][:10]}, through an RPC server."
    if row["status"] != "match":
        return row, ("refuted", when + " The bytes differ.")
    return row, ("observed", when + (" Its owner can still replace the program." if row["upgradeable"] else ""))


def from_programs(book):
    path = "verify/receipts/program-proofs.json"
    raw, commit = pinned(path)
    data = read_json(raw)
    if data.get("schema") != "crust/program-proofs/v1" or not data["programs"] or not data["limits"]:
        raise ValueError(f"{path}: unknown format")
    site = {p["program"]: p for p in read_json((ROOT / "site/programs.json").read_bytes())["programs"]}
    for p in data["programs"]:
        name, elf = p["program"], {"sha256": p["elf_sha256"], "bytes": p["elf_bytes"], "kind": "Solana program (sBPF)"}
        if not SHA.fullmatch(elf["sha256"]) or p["status"] not in ("proved", "refuted", "unknown"):
            raise ValueError(f"{path}: {name}")
        source = site[name]["source_path"]
        _, at = pinned(source)
        row, deployed = reading(book, name, elf["sha256"])
        found = {"proved": ("recorded", f"The receipt says proved, on {p['paths']} paths."),
                 "refuted": ("refuted", "The receipt has a counterexample."),
                 "unknown": ("unknown", "The checker gave no answer.")}[p["status"]]
        yield passport(
            "program-proof", name, f"Program: {name}", "bytes", "Compiler", p["claim"][0].upper() + p["claim"][1:] + ".",
            f"{p['status'].capitalize()} on {p['paths']} paths through the compiled program.", "Solizardking", commit,
            [evidence(path, sha(raw), commit, len(raw))],
            status(schema_valid=("checked", "crust/program-proofs/v1"), hash_match=HASHED, executable_checked=found,
                   kernel_checked_model=("not_applicable", "A solver checked the bytes. No Lean model is part of it."),
                   deployment_bytes_match=deployed, authenticated_state=consensus(row)),
            ["Compute limits, the loader, or bugs in Solana itself."], network="devnet" if row else None, artifact=elf,
            source={"path": source, "url": f"https://github.com/{REPO}/blob/{at}/{source}", "sha256": sha((ROOT / source).read_bytes())},
            obligations=[{"group": "bytes", "id": p["claim"], "verdict": p["status"], "reason": None}], assumptions=data["limits"],
            tool={"checker": "verify/programs.py"}, commands=[f"python3 -m verify.programs {name}"],
            runs=runs_for(book, sha(raw), name), deployment=row)


def from_finance(book):
    path = "verify/receipts/finance-proofs.json"
    raw, commit = pinned(path)
    d = read_json(raw)
    if d.get("schema") != "crust/verify-finance/v1" or not d["results"]:
        raise ValueError(f"{path}: unknown format")
    good = all(r["status"] == "proved" for r in d["results"])
    yield passport(
        "finance-proof", "finance-program", "Finance program, three operations", "bytes", "Compiler",
        "For these operations, the compiled program and the written specification always agree.",
        f"{sum(r['status'] == 'proved' for r in d['results'])} of {len(d['results'])} proved.", "Solizardking", commit,
        [evidence(path, sha(raw), commit, len(raw))],
        status(schema_valid=("checked", d["schema"]), hash_match=HASHED,
               executable_checked=("recorded", "The receipt says proved for all of them.") if good else ("unknown", "Not all of them are decided."),
               kernel_checked_model=("not_applicable", "A solver checked the bytes. No Lean model is part of it."),
               authenticated_state=NO_CHAIN),
        ["The other operations of this program. Only the ones listed were proved."],
        artifact={"sha256": d["elf_sha256"], "bytes": d["elf_bytes"], "kind": "Solana program (sBPF)"},
        obligations=[{"group": "bytes", "id": r["name"], "verdict": r["status"], "reason": None} for r in d["results"]],
        assumptions=[d["scope"]], tool={"solver": d["solver"]},
        commands=["python3 -m verify finance OUT.json " + " ".join(str(r["opcode"]) for r in d["results"] if r["opcode"])],
        runs=runs_for(book, sha(raw), "finance-program"))


def from_sets(book):
    for path in SETS:
        raw, commit = pinned(path)
        data = evidence_set.load(raw)   # refuses anything that isn't the one canonical spelling
        kinds = {r["kind"]: r for r in data["rows"]}

        def state(kind, name):
            if kind not in kinds:
                return "not_run", "The set has no such row."
            verdicts = [o["verdict"] for o in kinds[kind]["obligations"]]
            if "refuted" in verdicts:
                return "refuted", "The set has a counterexample."
            done = verdicts.count("proved")
            return ("recorded" if done == len(verdicts) else "unknown"), f"{done} of {len(verdicts)} {name} proved in the author's run."
        exe = kinds.get("executable")
        rows = [{"group": "bytes" if r["kind"] == "executable" else "model", **o} for r in data["rows"] for o in r["obligations"]]
        source = exe["source"] if exe else data["rows"][0]["source"]
        same = sha((ROOT / source["path"]).read_bytes()) == source["sha256"]
        _, at = pinned(source["path"])
        yield passport(
            "evidence-set", Path(path).stem, data["subject"], "bytes" if exe else "model", "Compiler",
            "The agent's owner sets a limit, and spending never passes it.",
            f"{sum(o['verdict'] == 'proved' for o in rows)} of {len(rows)} proved: rules on the compiled bytes and theorems on a Lean model, side by side.",
            "Solizardking", commit, [evidence(path, sha(raw), commit, len(raw))],
            status(schema_valid=("checked", data["schema"]), hash_match=HASHED, kernel_checked_model=state("model", "theorems"),
                   executable_checked=state("executable", "rules"), authenticated_state=NO_CHAIN),
            ["That the Lean model and the compiled program are the same thing. A person has to judge that.",
             "Who may call each instruction, except where a rule says so."],
            artifact=exe and {**exe["artifact"], "kind": "Solana program (sBPF)"},
            source={"path": source["path"], "sha256": source["sha256"], "url": f"https://github.com/{REPO}/blob/{at}/{source['path']}"} if same else None,
            obligations=rows, assumptions=[a for r in data["rows"] for a in r["assumptions"]],
            tool={k: v for r in data["rows"] for k, v in r["tool"].items()}, commands=[f"python3 -m verify.evidence_set check {path}"],
            runs=runs_for(book, sha(raw), Path(path).stem))


def from_files(book):
    rest = set(ARTIFACTS) - {"program-proofs", "finance-proofs"}
    if rest != set(FILES):
        raise ValueError(f"the server's allowlist changed: {sorted(rest ^ set(FILES))}")
    for key, (title, kind, network, limit) in FILES.items():
        track, path, scope = ARTIFACTS[key]
        raw, commit = pinned(path)
        lean, data = path.endswith(".lean"), read_json(raw) if path.endswith(".json") else {}
        runs = runs_for(book, sha(raw), key)
        kernel = ("recorded", "The author's run shown below: Lean accepted the file.") if lean and runs else \
            ("unknown", "The file is here, but no kernel run is recorded for it.") if lean else ("not_applicable", "It isn't a Lean file.")
        schema = data.get("schema")
        has_chain = kind == "observation"
        elf, size = data.get("elf_sha256"), data.get("elf_bytes")
        row, deployed = None, ("not_run", "Nobody has compared it with a network.")
        if key == "exact-canary-lean":   # the theorems are about bytes that stand in the file itself
            image = bytes(int(x) for x in re.search(r"pinnedELF : List UInt8 := \[([\d,\s]+)\]", raw.decode())[1].split(","))
            elf, size = sha(image), len(image)
            row, deployed = reading(book, "checked-debit", elf)
        release = data.get("binary_proof", {}) if key == "x402-release" else None
        if release:
            elf, size = data["binary"]["sha256"], data["binary"]["bytes"]
            if (release["elf_sha256"], release["result"]["status"]) != (elf, "proved"):
                raise ValueError(f"{path}: the proof is about other bytes")
        steps = data["steps"] if schema == "crust/foundry-receipt/draft-1" else None
        if steps:
            elf, size = steps["build"]["elf_sha256"], steps["build"]["elf_bytes"]
            kernel = ("recorded", f"The author's receipt: Lean accepted {len(steps['lean']['theorems'])} theorems about a model that a person wrote.")
        yield passport(
            "file", key, title, kind, {"verification": "Compiler", "perps": "Percolator", "amm": "AMM", "validator": "Validator",
                                       "lean-client": "Client", "agent-kit": "Agent Kit", "payments": "Payments"}[track],
            (scope[0].upper() + scope[1:]).removesuffix("; kernel check not run") + ".", "Lean accepted it in the author's run." if lean and runs else "Read the file for its results.",
            "webski101" if key == "lean-client-journal" else "Solizardking", commit, [evidence(path, sha(raw), commit, len(raw))],
            status(schema_valid=("not_applicable", "Source text, not a receipt.") if not data else
                   ("unknown", f"It says {schema}. This build has no strict reader for that."),
                   hash_match=HASHED, kernel_checked_model=kernel,
                   executable_checked=("recorded", f"The author's receipt: {release['solver']} proved these bytes against the rules on {release['result']['paths']} paths.") if release else
                   ("recorded", f"The author's receipt: {steps['rules']['proved']} of {steps['rules']['stated']} written rules proved by {steps['rules']['checker']}.") if steps else
                   ("not_applicable", "It proves nothing about compiled bytes.") if key != "exact-canary-lean" else
                   (kernel[0], "The file holds the program's bytes, and its theorems are about them."),
                   runtime_replayed=("recorded", "The receipt is from a local run.") if kind == "runtime" or release else
                   ("not_applicable", "Nothing runs.") if kind in ("model", "design") else ("unknown", "Read the receipt for what ran."),
                   deployment_bytes_match=NA_MODEL if kind in ("model", "design") else deployed,
                   authenticated_state=consensus(row or has_chain)),
            [limit], network=row["cluster"] if row else network, deployment=row, as_of=data.get("date") or data.get("as_of") if has_chain or kind == "measurement" else None,
            artifact={"sha256": elf, "bytes": size, "kind": "Solana program (sBPF)"} if isinstance(elf, str) and SHA.fullmatch(elf) else None,
            commands=["python3 research/foundry/golden.py check evidence/foundry/pay_once"] if steps else ["python3 research/crust402/crust402.py record"] if track == "payments" and lean else [f"lean {path}"] if lean else [f"sha256sum {path}"], tool={"lean": "4.36.0"} if lean else {}, runs=runs)


def from_catalog(book):
    data = read_json((ROOT / "site/evidence-catalog.json").read_bytes())
    if data.get("schema") != "crust/evidence-catalog/v1":
        raise ValueError("evidence-catalog.json: unknown format")
    replays = book["replays"]
    if set(replays) != {"schema", "policy", "replays"} or (replays["schema"], replays["policy"]) != ("crust/passport-replays/v1", 1):
        raise ValueError(f"{REPLAYS}: unknown format")
    if {x["record"] for x in replays["replays"]} - {r["id"] for r in data["records"]}:
        raise ValueError(f"{REPLAYS}: no such record")
    for r in data["records"]:
        key, proof, local = r["id"], r["kind"] in ("proof", "counterexample"), r["repository"] == REPO
        files, matched = [], []
        for x in r["receipts"]:
            shown = git("show", f"{r['revision']}:{x['path']}") if local else None
            ok = shown is not None and shown.returncode == 0
            if ok and sha(shown.stdout) != x["sha256"]:
                raise ValueError(f"{key}: {x['path']} isn't the pinned file")
            matched.append(ok)
            files.append(evidence(x["path"], x["sha256"], r["revision"], len(shown.stdout) if ok else None, r["repository"]))
        again = [c for c in r["checks"] if c["by"].lower() != r["author"].lower()]
        who = ", ".join(sorted({c["by"] for c in again}))
        claimed = ", ".join(sorted({c["by"] for c in again if c["outcome"] == "same_result"}))
        replay = replay_for(replays, r)
        said, by = "recorded", "The record says so." + (f" {claimed} says it repeated, but nothing pins what was run." if claimed else "")
        if replay and replay["withdrawn"]:
            second = ("unknown", f"The replay by {replay['by']} was withdrawn: {replay['withdrawn']}")
        elif replay:
            second = ("repeated", f"By {replay['by']} on {replay['platform']}. Their review names the commit, the receipt and the program by hash.")
        elif claimed:
            second = ("unknown", f"{claimed} says so in a linked comment. It doesn't pin the commit, the receipt and the program, so it doesn't count here.")
        else:
            second = ("unknown", f"{who} reviewed it or repeated a part.") if again else ("not_run", "Only the author has run it.")
        unsure = ("unknown", "The record doesn't say which kind of proof it is.") if proof else ("not_applicable", "It isn't a proof.")
        kernel = ("refuted", "Lean showed that the rule is false.") if key == "EV-0002" else (said, by) if key in LEAN else \
            ("not_applicable", "The proof is on the compiled bytes.") if key in BYTES else unsure
        exact = (said, by) if key in BYTES else ("not_applicable", "The record is about a model, not compiled bytes.") if key in LEAN | {"EV-0002"} else unsure
        yield passport(
            "catalog", key, r["title"], {"proof": "bytes" if key in BYTES else "model" if key in LEAN else "proof", "counterexample": "refuted",
                                         "test": "runtime", "benchmark": "measurement", "build": "measurement", "review": "design"}.get(r["kind"], r["kind"]),
            r["track"], r["claim"], r["result"], r["author"], r["revision"], files,
            status(schema_valid=("checked", "A record of crust/evidence-catalog/v1. Its receipts keep their own formats."),
                   hash_match=("checked", "Hashed at the pinned commit.") if matched and all(matched) else
                   ("not_run", "The record pins no receipt file.") if not files else ("unknown", "The file is in another repository."),
                   kernel_checked_model=kernel, executable_checked=exact,
                   runtime_replayed=(said, by) if key in VM else ("unknown", "Read the result for what ran."),
                   independently_replayed=second,
                   authenticated_state=NO_CHAIN),
            [r["limit"]], source={"path": r["source"].split("/", 7)[-1], "url": r["source"], "sha256": None},
            checks=r["checks"], replay=replay, commands=[f"git show {r['revision']}:{f['path']} | sha256sum" for f in files] if local else [])


ADAPTERS = (from_sets, from_programs, from_finance, from_files, from_catalog)


def build():
    if git("rev-parse", "--is-shallow-repository").stdout.strip() != b"false":   # it would name the wrong commits
        raise SystemExit("This clone lacks the full history. Run git fetch --unshallow --filter=blob:none first.")
    book = read_json((ROOT / RUNS).read_bytes())
    if book.get("schema") != "crust/passport-runs/v1":
        raise ValueError(f"{RUNS}: unknown format")
    book["replays"] = read_json((ROOT / REPLAYS).read_bytes())
    rows = [p for adapter in ADAPTERS for p in adapter(book)]
    if len({p["id"] for p in rows}) != len(rows) or set(REVOKED) - {p["id"] for p in rows}:
        raise ValueError("two passports share an ID, or a revoked one is missing")
    return {"schema": SCHEMA, "states": STATES, "checks": CHECKS, "count": len(rows), "passports": rows, "waiting": WAITING,
            "revoked": REVOKED, "note": "A passport is a reading aid. It is not an audit, a certificate or a signature."}


def archived(data):
    """What the archive must hold, and nothing else: moved files and pinned reviews. SHA-256 -> bytes."""
    reviews = [p["replay"]["review_sha256"] for p in data["passports"] if p["replay"]]
    return {**moved(data["passports"]), **{h: (ROOT / ARCHIVE / h).read_bytes() for h in reviews}}


def live(data, repo):
    for x in (p["replay"] for p in data["passports"] if p["replay"]):
        got = subprocess.run(["gh", "api", f"repos/{repo}/issues/comments/{x['review_url'].rsplit('-', 1)[1]}"], capture_output=True)
        if got.returncode:
            sys.exit(f"{x['record']}: the review couldn't be read. {got.stderr.decode().strip()[:200]}")
        now, kept = json.loads(got.stdout), read_json((ROOT / ARCHIVE / x["review_sha256"]).read_bytes())
        if [now.get(k) for k in ("id", "html_url", "updated_at", "body")] != [kept[k] for k in ("id", "url", "updated_at", "body")] or now["user"]["login"] != kept["login"]:
            sys.exit(f"{x['record']}: GitHub doesn't have that review as it is pinned here")
        print(f"{x['record']}: the review by {x['by']} is the same on GitHub")


def encoded(data=None):
    return json.dumps(data or build(), ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace('{"id":', '\n{"id":') + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--live", nargs="?", const=REPO, metavar="OWNER/NAME")
    args, data = parser.parse_args(), build()
    text, keep, folder = encoded(data), archived(data), ROOT / ARCHIVE
    if args.live:
        live(data, args.live)
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            sys.exit("site/proofs.json is stale. Run python3 scripts/proof_explorer.py")
        if {f.name: f.read_bytes() for f in folder.iterdir()} != keep:
            sys.exit(f"{ARCHIVE} is stale. Run python3 scripts/proof_explorer.py")
        print(f"site/proofs.json and the {len(keep)} archived files are up to date")
    else:
        for name, raw in keep.items():
            (folder / name).write_bytes(raw)
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT.relative_to(ROOT)}: {text.count(chr(10) + '{')} passports, {len(text):,} bytes, {len(keep)} archived files")


if __name__ == "__main__":
    main()
