#!/usr/bin/env python3
"""Write preview.html from the receipt, after checking the receipt. No script, no request, no wallet, no button.

    PYTHONPATH=. python research/linked-receipt/page.py [--lean LEAN]
"""
import argparse
import statistics
from html import escape
from pathlib import Path

import check

HERE = Path(__file__).resolve().parent
STYLE = """:root{color-scheme:dark light;--back:#0d0b14;--card:#171425;--text:#f3f0ff;--soft:#b8b1d0;--line:#2f2947;--good:#14F195;--brand:#b388ff}
@media(prefers-color-scheme:light){:root{--back:#faf9ff;--card:#fff;--text:#1a1529;--soft:#5a5273;--line:#dcd6ee;--good:#04774a;--brand:#6d28d9}}
*{box-sizing:border-box}body{margin:0;background:var(--back);color:var(--text);font:16px/1.55 system-ui,sans-serif}
main{max-width:920px;margin:auto;padding:32px 16px 64px}h1{font-size:clamp(1.6rem,5vw,2.4rem);line-height:1.15;margin:0 0 12px}h2{margin:40px 0 8px;font-size:1.3rem}
p{max-width:68ch}.soft{color:var(--soft)}.box{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:12px}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--line);vertical-align:top}tr:last-child td,tr:last-child th{border-bottom:0}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}.yes{color:var(--good);font-weight:600}.no{font-weight:600}code{overflow-wrap:anywhere;font-size:.85em}
.note{border-left:4px solid var(--brand);padding:4px 16px}"""
ANSWERS = {"0": "accepted", "21": "refused (21)", "27": "refused (27)"}


def table(head, rows, right=()):
    cell = lambda tag, n, value: f'<{tag}{" scope=col" if tag == "th" else ""}{" class=n" if n in right else ""}>{value}</{tag}>'
    line = lambda tag, row: "<tr>" + "".join(cell(tag, n, v) for n, v in enumerate(row)) + "</tr>"
    return f'<div class=box tabindex=0 role=region aria-label="{escape(head[0])}"><table><thead>{line("th", head)}</thead><tbody>{"".join(line("td", r) for r in rows)}</tbody></table></div>'


def page(raw, report):
    if report["differences"]:
        raise SystemExit("the receipt does not hold, so there is no page")
    receipt = check.load(raw)
    amm, price = receipt["amm"], receipt["price"]
    swaps = [call for call in amm["calls"] if call["name"].startswith("swap") and call["seen"]["agave-4.5.2"][0] == "0"]
    accepted = sum(call["seen"]["agave-4.5.2"][0] == "0" for call in amm["calls"])
    names = {"agave-4.5.2": "Agave 4.5.2, the bank of the network's own software", "crust-cv17": "Crust's own bank (research, does not vote)", "litesvm-solders-0.29.0": "LiteSVM of solders 0.29.0"}
    runs = [(escape(names[r]), len(amm["calls"]), accepted, len(amm["calls"]) - accepted, f'{statistics.mean(int(c["seen"][r][4]) for c in swaps):.2f}', "<span class=yes>same as the model</span>") for r in check.RUNTIMES]
    proof = {"proved": "<span class=yes>checked by Lean when this page was made</span>", "not_run": "<span class=no>not run when this page was made</span>"}.get(report["path_theorems"], "<span class=no>unknown</span>")
    rows = [(escape(c["name"]), int(c["time"]) - int(c["in_force_from"]), escape(c["kind"]), ANSWERS[c["error"]]) for c in price["calls"]]
    return f"""<!doctype html>
<html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv=Content-Security-Policy content="default-src 'none'; style-src 'unsafe-inline'"><title>Crust: one receipt for AMM, validator and market</title><style>{STYLE}</style></head>
<body><main><h1>One receipt for the AMM, the validator and the market</h1>
<p>Everything below is read from one file, and the file was checked again before this page was written.</p>
<p class=note><strong>Research preview.</strong> Made-up pools and a private test market. No live price, no real funds, and no Crust validator votes on any network.</p>
<h2>The AMM in three runtimes</h2>
<p>The same {len(amm["calls"])} calls in each. Error, pool and compute units have to be the same in all three, and error, pool and log the same as in the model.</p>
{table(("Runtime", "Calls", "Accepted", "Refused", "Units per swap, with logs", "Result"), runs, (1, 2, 3, 4))}
<p class=soft>Units per swap: the average of the {len(swaps)} swaps of the frozen benchmark. 200 of them are the two log calls.</p>
<h2>The proof</h2>
{table(("What", "Status"), [("79 theorems about the paths of this program, for all inputs", proof), ("16 paths with the 128-bit division, and one for pools of another length", "<span class=no>no theorem, only tested</span>"), ("Independent review", "<span class=no>none yet</span>")])}
<h2>The market with an old price</h2>
<p>A private cluster of Agave 4.5.2 with real signed prices. The limit is {price["limit_seconds"]} seconds.</p>
{table(("Call", "Age of the price in force, seconds", "Kind", "Answer"), rows, (1,))}
<h2>Check it yourself</h2>
<p>Program <code>{amm["files"][check.FILES[0]]}</code><br>Receipt <code>{report["receipt"]}</code><br>Validator commit <code>{amm["validator_commit"]}</code><br>Market commit <code>{price["market_commit"]}</code></p>
</main></body></html>
"""


def main():
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--lean")
    raw = (HERE / "receipt.json").read_bytes()
    text = page(raw, check.report(raw, options.parse_args().lean))
    (HERE / "preview.html").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
