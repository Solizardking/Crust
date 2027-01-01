"""Writes `site/terminal-data.json`, everything that the terminal shows without asking a server. Every number comes from a pinned receipt.

    python build.py --write
    python build.py            # exit 1 if the file is out of date, or if a pinned receipt is another one

M32, M34 and Crust402 are draft pull requests, so receipts are read from pinned commits (`git fetch origin COMMIT` first if one is not here).
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT, REPO = ROOT / "site/terminal-data.json", "https://github.com/Solizardking/Crust"
M32, M34 = "d842e638d59614f8b9a090a63f8e1050168e50fc", "30cf98a59f37066f4e65724bfd7fc6c1959ff64d"
M35, SETTLEMENT = "1fff2aee53b1f63c616bc6769943be1e8d604a08", "b6eacf0016bb371489463866e797fda948a78800"
CRUST402, MAIN = "0c173085b87f6dcb4f98eb16b41961baf4cdd87e", "1b43b79427ae4cd02219707df2546585517fdd97"
PINNED = {"m32": (M32, "research/percolator-oracle/m32/receipt.json", "f08c18560234d929855fd2a296d9831e864efb8c8f6af80f43fcf9621a82f210"),
          "m34": (M34, "research/percolator-oracle/m34/receipt.json", "61f841dfc6d1e9fe3a5b5b512764227cfe1bfce98fe0233038f8ec405c223aec"),
          "load": (M34, "research/percolator-oracle/m34/keeper-load.json", "798e4856a610bd771f98e12cb9b8fbbeea9f54e09006fcfa4ce1b1c560e494ee"),
          "m35": (M35, "research/percolator-oracle/m35/receipt.json", "bcbab94f42f77b4dc54b2145cc7a384ecb1715519d4e2bb41eafedc1fac6c0ec"),
          "batch": (M35, "research/percolator-oracle/m35/batch.json", "dcfe45c2a4925e9d56b001fdfbfdef9718540b7b68d95495371eeaf6363d7251"),
          "prices": ("c4c27d86ef08ab6d0bfcf14e4f3676f2a10648a9", "research/percolator-oracle/candidates/chart.json", "0673e6a133242eef3048b5f6d48b6c19ab995476fc7ff6fabff947b4317f7166"),
          "settlement": (SETTLEMENT, "research/crust402/settlement/receipt.json", "38caf71dbf0851c20ef04d73f337f8720a9eba735dd41d8f0c9aa122e9e55acc"),
          "crust402": (CRUST402, "research/crust402/receipt.json", "07c856104b97efc9bb4823a145caa5f0ea79a8b241efd04ab607b7a76a3cb6e2"),
          "x402": (MAIN, "native/receipts/x402-release.json", "43696ae04a8af668e982eff8de494c269fc774e1f9925eb97af08bfe2474969a")}
GATES = [("Work on paper and in tests", "GO", "Local programs, models and receipts. Nothing leaves the machine."),
         ("Devnet test market", "GO", "It runs now, with worthless test tokens and the owner's limits."),
         ("Watching public prices", "GO", "Reading only."),
         ("A market for real money", "NO-GO", "Needs a price source with a license and confidence, an independent repeat, an outside review, working CI, and the owner's yes.")]


class Missing(Exception):
    pass


def pinned(name):
    commit, path, digest = PINNED[name]
    done = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True)
    if done.returncode:
        raise Missing(f"commit {commit} is not here")
    if sha256(done.stdout).hexdigest() != digest:
        raise SystemExit(f"{path} at {commit} is not the pinned receipt")
    return json.loads(done.stdout), {"receipt": f"{REPO}/blob/{commit}/{path}", "receipt_sha256": digest}


def evidence():
    m32, at32 = pinned("m32")
    m34, at34 = pinned("m34")
    pay, at402 = pinned("crust402")
    release, atx = pinned("x402")
    (m35, at35), (settled, atset) = pinned("m35"), pinned("settlement")
    files = [{"name": f"M27 {k}", "sha256": p["sha256"], "bytes": p["bytes"]} for k, p in sorted(m32["programs"].items(), reverse=True)]
    runs, checks = ({f(p) for p in m32["programs"].values()} for f in (lambda p: p["lives"], lambda p: p["count"]["checks"]))
    t = m34["totals"]
    return [
        dict(id="m32", title="M32: whole lives of a market", status="Run by the author, draft", pull=f"{REPO}/pull/1438", artifacts=files, **at32,
             counts=[["Lives", f"{runs.pop()} different, each in {len(files)} program files"], ["Comparisons", f"{checks.pop():,} in each file"], ["Different", str(sum(p["different"] for p in m32["programs"].values()))]],
             covers="Opening, trading, gains, losses, taking money out and closing, with four traders, against a separate book.",
             missing="Real prices, a cluster, a bankrupt trader, more than 100 slots, an independent repeat."),
        dict(id="m34", title="M34: fees, funding, liquidation", status="Run by the author, draft", pull=f"{REPO}/pull/1440",
             artifacts=[{"name": k, **v} for k, v in m34["programs"].items()], **at34,
             counts=[["Runs", f"{t['runs']} of {t['different stories']} different stories"], ["Runs that closed their market", str(t["runs that closed their market"])], ["Comparisons", f"{t['comparisons']:,}"], ["Different", str(t["different"])]],
             covers="Trading fees, account fees, funding, liquidation and two markets in one account, against a separate book.",
             missing="Liquidations and two markets end with the market still open. Real prices and an independent repeat."),
        dict(id="m35", title="M35: who is settled when", status="Run by the author, draft", pull=f"{REPO}/pull/1445",
             artifacts=[{"name": k, **v} for k, v in m35["programs"].items()], **at35,
             counts=[["Runs", str(sum(r["times played"] for r in m35["rows"]))], ["Accounts compared with Lean", f"{m35['lean']['accounts computed']:,}"], ["Different", str(m35["lean"]["different"])]],
             covers="Proved for the arithmetic: no schedule of settlements gives all traders together more than nothing. Compared with the exact program files.",
             missing="A proof about the bytes, fees, liquidations, a size that changes, an independent repeat."),
        dict(id="crust402", title="Crust402: payments with a permission", status="Run by the author, test only", pull=f"{REPO}/pull/1442", artifacts=[], **at402,
             counts=[["Theorems", str(len(pay["theorems"]))], ["Events compared with Lean", f"{pay['events']:,}"], ["Different", str(pay["different"])]],
             covers="A Lean model: one service, one asset, a limit, one receipt for one quote, delivery only after payment.",
             missing="Any program, signature, real payment or privacy."),
        dict(id="settlement", title="Crust402: a payment that was seen on a network", status="Run by the author, test only", pull=f"{REPO}/pull/1443", artifacts=[], **atset,
             counts=[["Theorems", str(len(settled["theorems"]))], ["Events compared with Lean", f"{settled['events']:,}"], ["Different", str(settled["different"])]],
             covers="A Lean model: delivery only after a final transfer that fits the invoice, and one transfer for one invoice.",
             missing="A real transfer, the signature, the network's answer, privacy."),
        dict(id="x402-release", title="x402 escrow release", status="Run by the author, not deployed", pull=None, artifacts=[{"name": "x402_release", "sha256": release["binary"]["sha256"], "bytes": release["binary"]["bytes"]}], **atx,
             counts=[["Rules proved", str(release["rules_proof"]["obligations"])], ["Paths of the bytes", str(release["binary_proof"]["result"]["paths"])]],
             covers="One instruction: these exact bytes follow the written release rules.", missing="The other four instructions, signatures, consensus and a deployment.")]


def prices():
    """The hour of public readings from #1444, as it is in that pull request."""
    chart, at = pinned("prices")
    return {**chart, "day": time.strftime("%Y-%m-%d", time.gmtime(chart["began"])), "pull": f"{REPO}/pull/1444", **at}


def settlement():
    """Where the payment test stands. What nobody has run says so."""
    model, at = pinned("settlement")
    return {"rows": [{"what": a, "state": b, "why": c} for a, b, c in (
        ("The rule", "CHECKED BY US", f"A model with {len(model['theorems'])} theorems, and {model['events']:,} made-up events with the same answers as Lean. Not a proof about a program."),
        ("Is the test route up?", "NOT CHECKED", "This page does not ask it."),
        ("One test payment", "NOT RUN", "It needs the owner's yes and signature, and a tool that signs the exact invoice."),
        ("Checked by somebody else", "NOT RUN", "Nobody has repeated it yet."),
        ("Privacy, and safety against quantum computers", "NOT SHOWN", "Nothing here hides who paid, or how much."),
        ("Real money", "NO-GO", "No route, no wallet, no signature."))], **at}


def build():
    (load, at), (batch, at_batch) = pinned("load"), pinned("batch")
    one, *_, most = [r for r in load["several settlements in one transaction"] if r.get("lamports for each")]
    return {"schema": "crust/terminal-data/v1", "label": "recorded, not live", "evidence": evidence(), "gates": [{"what": a, "state": b, "why": c} for a, b, c in GATES],
            "story": json.loads((HERE / "story.json").read_text()), "prices": prices(), "settlement": settlement(),
            "together": {"before": batch["before"][0]["lamports for one price change"], "after": batch["after"][0]["lamports for one price change"], "traders": batch["traders"], "same": batch["the same bytes in all accounts after every price change"], **at_batch},
            "settling": {"one": one["lamports for each"], "most": most["settlements"], "most_each": round(most["lamports for each"], 1), **at}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    text = json.dumps(build(), ensure_ascii=False, separators=(",", ":")) + "\n"
    if parser.parse_args().write:
        OUT.write_text(text, encoding="utf-8")
    elif OUT.read_text(encoding="utf-8") != text:
        sys.exit("site/terminal-data.json is out of date: python build.py --write")
    print(f"site/terminal-data.json: {len(text):,} bytes")


if __name__ == "__main__":
    main()
