"""Draws one-page.svg from the receipts in this folder. No number in it is typed by hand.

    python picture.py > one-page.svg
"""
import json
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORANGE, GREEN, VIOLET, TEXT, QUIET, LINE = "#ff7a33", "#14f195", "#b28aff", "#f4efe9", "#b3aaa1", "#3a322b"


def lines(x, y, rows, size=15, color=QUIET, step=23, weight=400):
    return "".join(f'<text x="{x}" y="{y + i * step}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(row)}</text>' for i, row in enumerate(rows))


def main():
    proof, vm, again = (json.loads((HERE / f).read_text()) for f in ("bytes.json", "vm.json", "recheck-m38-linux.json"))
    program, checkers = proof["program"], proof["checkers"]
    broken = proof["mistakes, and where the proof fails"]
    accepted = sum(c["status"] == "accepted" for c in checkers.values())
    steps = (
        ("1", "Source", ["settle_wide.crust", "one instruction,", "full 64-bit numbers,", "products of 128 bits", "", f"sha256 {program['source_sha256'][:12]}…"], "made by us"),
        ("2", "Bytes", ["settle_wide.so", f"{program['bytes']:,} bytes", f"{program['instructions']} instructions", "", "", f"sha256 {program['sha256'][:12]}…"], "the same on each build"),
        ("3", "Scoped proof", [f"{len(proof['theorems'])} theorems in Lean", f"{accepted} of {len(checkers)} Lean checkers", "accept them,", "and Crust's checker too", f"{len(broken) - proof['accepted although wrong']} of {len(broken)} mistakes", "are refused"], "checked by the author"),
        ("4", "Local replay", [f"{vm['calls']:,} calls in a", "local virtual machine", f"{vm['different']} different", f"{vm['compute units']['lowest']} to {vm['compute units']['highest']} compute units", "", "no network"], "run by the author"),
        ("5", "Passport", ["names the commit,", "the source, the bytes,", "each statement and", "what it rests on", "", "proves nothing itself"], "waits for a reviewer"),
    )
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240 760" role="img" aria-labelledby="t d" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif">',
           '<title id="t">M39 on one page: source, bytes, proof, replay, passport</title>',
           f'<desc id="d">Five steps from the source to the passport. Everything was made and checked by the author. {vm["calls"]} calls, {vm["different"]} different. Nobody else has checked it yet, and it says nothing about Percolator\'s own program.</desc>',
           '<rect width="1240" height="760" fill="#000"/>',
           lines(40, 66, ["One small settlement, from its source to its passport"], 32, TEXT, weight=700),
           lines(40, 100, ["got = size × (to − from) ÷ 10²¹, rounded down, for every size and every two indexes of 64 bits. Made-up numbers, no money, no market."], 17)]
    for i, (number, title, rows, state) in enumerate(steps):
        x = 40 + i * 236
        out.append(f'<rect x="{x}" y="140" width="216" height="290" rx="14" fill="#0e0b09" stroke="{ORANGE if i == 2 else LINE}" stroke-width="{2 if i == 2 else 1}"/>')
        out.append(lines(x + 18, 174, [f"{number}  {title}"], 17, TEXT, weight=700))
        out.append(lines(x + 18, 212, rows))
        out.append(f'<line x1="{x + 18}" y1="384" x2="{x + 198}" y2="384" stroke="{LINE}"/>')
        out.append(lines(x + 18, 411, [state], 14, VIOLET if i == 4 else ORANGE, weight=600))
        if i < 4:
            out.append(f'<path d="M{x + 219} 285 l10 0 m-5 -5 l5 5 l-5 5" stroke="{TEXT}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
    for x, color, title, rows in (
        (40, GREEN, "What it proves", ["These bytes put the right rounded number", "in the account, with its sign. Nothing", "overflows, and nothing else is changed.", "Upstream states the same formula for its", "wide settlement. Here it has 64 bits."]),
        (440, ORANGE, "What it does not prove", ["Anything about Percolator's own program.", "Funding, a position that stays in the account,", "fees, losses too large to pay, several assets.", "Who may call, a price, or a market.", "A real market stays NO-GO."]),
        (840, VIOLET, "Who has checked it", ["The author, on Linux x86-64.", f"M38, again from a new clone:", f"{again['proof']['result'].lower()}, {again['ordinary calls against reference.py']['calls']:,} more calls, same author.", "Another person: NOT RUN", "On ARM64, in GitHub's checks: NOT RUN"])):
        out.append(f'<rect x="{x}" y="470" width="360" height="200" rx="14" fill="#0e0b09" stroke="{LINE}"/><rect x="{x}" y="490" width="4" height="34" fill="{color}"/>')
        out.append(lines(x + 22, 514, [title], 18, TEXT, weight=700) + lines(x + 22, 550, rows, 15))
    out.append(lines(40, 716, ["Crust, research/percolator-oracle/m39. Independent work, not by the Percolator or Solana teams, and not approved by them. Drawn from the receipts in this folder."], 14))
    return "\n".join([*out, "</svg>"])


if __name__ == "__main__":
    print(main())
