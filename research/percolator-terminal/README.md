# Percolator terminal: a page to look, not to trade

A local preview of one page that shows a Percolator market, the age of its price and the evidence behind it. **There is no wallet, no order and no signature in it.** It is not in the sitemap, and search engines are asked to skip it.

| Desktop | Phone |
|---|---|
| ![The terminal on a wide screen](pictures/terminal-1280.png) | ![The terminal on a phone](pictures/terminal-390.png) |

The numbers in these pictures were read on January 1, 2027, at 15:29 UTC.

```bash
cd site && python3 -m http.server 8080
```

Then open `http://localhost:8080/percolator-terminal-preview.html`. The status service answers only pages on `https://crust.trade`, so a local copy shows "Not available" for everything live. That is what it should do. The recorded parts work.

## Where each number comes from

| On the page | Source | Live? |
|---|---|---|
| Devnet market, age of its price, keeper's wallet | `GET` from our status service, every 15 seconds | yes, until the answer is older than the limit it states |
| SOL-PERP | The same service, which reads Imperial's public book. For comparison only | yes, same rule |
| SOL / USD prices | One recorded hour of two mainnet accounts, [#1444](https://github.com/Solizardking/Crust/pull/1444) | no, and it says so |
| SOL / USD story | A local run with made-up prices in the exact program file `0b123066…` | no |
| Receipts, costs, Crust402 | `site/terminal-data.json`, made by `build.py` from receipts in fixed commits, each with a checked SHA-256 | no |

`build.py` stops if a receipt has changed. Nobody types a number into the page.

## What each state looks like

| State | What you see |
|---|---|
| Open | Green dot, price and its age against the limit |
| Price too old | "Paused, price too old". No position can be previewed |
| Service away, broken answer, or an old answer | "Not available", and a dash where the price was. An old number never stays on the screen |
| A reading is missing | A gap in the line |
| No such market (BTC, ETH) | "Not supported", no number |
| Recorded or made up | Purple dot, and the words "Recorded, not live" or "made up" |

Green is used only for a market that answered just now. No receipt is called verified, because nobody else has repeated one.

## A walk for a developer

1. Choose SOL / USD and look at the age of the price.
2. Open **Market story** and go through nine steps. Beside each number of the program stands what a separate book expected.
3. Open **Receipts**, then M34. Compare the program's hash with your own build.
4. Open **Guide** for what is open and what is not.

Keys: `/` searches, arrows move through markets, tabs and the chart.

## The look

We followed one idea from the terminal of Dark x402: markets on the left, the chart in the middle, a panel on the right, details below. We could not open their page from here, so this comes from a description only. No code, picture, name or color is theirs. The logo, the lobster, the purple and the green are Crust's, as [`DESIGN.md`](../../DESIGN.md) says.

Nothing here hides who paid whom. Crust402 has rules that are proved for a model. It has no privacy.

## Tests

```bash
python3 research/percolator-terminal/build.py
python3 -m unittest discover -s research/percolator-terminal
NODE_PATH=$(npm root -g) node research/percolator-terminal/browser_check.cjs
```

The last one opens the real page in Chromium with its real content policy, at widths of 1280, 820, 390 and 320 pixels. It plays the status service itself, so that every state above is seen. It also checks that the page only reads, and only from that one service.

**Not run:** Firefox, Safari, a real phone, a screen reader, and a review by somebody else. The page is not deployed.

## Before it could go online

1. The drafts that it quotes are reviewed.
2. Somebody other than the author repeats one receipt.
3. The owner says yes. A merge to `main` puts it online at once.

None of this opens a market for real money. That stays **NO-GO**.
