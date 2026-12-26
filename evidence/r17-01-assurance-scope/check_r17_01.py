#!/usr/bin/env python3
"""Verify R17-01 REPORT.md contains the quoted published wording verbatim
and the pinned source SHA-256 values. Offline; reads only REPORT.md."""
import json, pathlib, sys

here = pathlib.Path(__file__).resolve().parent
report = (here / "REPORT.md").read_text(encoding="utf-8")

quotes = [
    "Research software. No independent production audit is claimed.",
    "For education only. Not audited:",
    "proofs in Lean are not an audit.",
    "The programs are proven, not audited.",
    "Do not put in money that you cannot lose.",
    "What is proven, and what it assumes, is in `AUDIT.md` there.",
    "Lean cannot check that a",
    "A promise is worth no more than its assumptions.",
    "Still to be trusted, not proved:",
    "There is at the moment no theorem in this repository that ties a promise to the bytes.",
    "Outside the model:",
    "What stays conditional:",
    "no `CheckedArtifact` of a Percolator program is constructed in Lean",
    "Lean's kernel, with the axioms `propext`, `Classical.choice`, `Quot.sound` and no others.",
    "Only the program can sign for an address that it derives",
    "A call into Percolator Core that would succeed does succeed (`CoreAnswers`).",
    "Only the owner of an account changes its data or takes lamports from it.",
    "Nobody holds the key of the incinerator",
    "The token program does what p-token@v1.0.0 does",
    "The deployed bytes are the compiled Lean program.",
    "A failed transaction changes no account, except the fee that Solana takes.",
    "Nothing promises that a price feed or a matcher's quote is good",
    "Core, Insurance, Reward and Governance refuse Token-2022. Core also refuses wrapped SOL.",
    "the model does not count them",
]

hashes = [
    "85e555fc4b1445e10b94eb72e153d9fe1b36431f141215cabcee253c751c994e",
    "219d006902c7300af805201b85f5e90a9cee6c5eac4a1ce418ce1a71de53e18c",
    "0292aa02d955d63abd2d0523cbf84b8154dff504b506f505e60d682f341ad39d",
    "f2457df614f703e557f2671ad9a9c57bd986d9825e6bc3cd9171799a8ce2dfe7",
    "faf0ede1386621ae47c994a64f3cf47460c079ef9b319a0f0a14070739e81d56",
]

pins = [
    "54c7ebe641d4ea6b3f3f0e343fb0c023d74c83cd",
    "8504f03c9fceba94c1f2bf6dcb0d2b74b3236329",
    "9aa6ff63b80e403426ba4390a1e23ddefb0c7159",
]

checks = []
for q in quotes:
    checks.append({"check": f"quote present: {q[:60]}", "passed": q in report})
for h in hashes:
    checks.append({"check": f"source sha256 present: {h[:12]}", "passed": h in report})
for p in pins:
    checks.append({"check": f"pin present: {p[:10]}", "passed": p in report})
for label in ["Build | not run", "Runtime replay (LiteSVM/Agave) | not run",
              "Scoped proof | not run", "Lean exact-ELF proof | not run",
              "Deployment | not run"]:
    checks.append({"check": f"status line: {label}", "passed": label in report})

passed = sum(1 for c in checks if c["passed"])
result = {"slot": "R17-01", "checks_total": len(checks),
          "checks_passed": passed, "all_passed": passed == len(checks),
          "checks": checks}
print(json.dumps(result, indent=2))
sys.exit(0 if result["all_passed"] else 1)
