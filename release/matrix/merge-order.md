# In which order the drafts fit together

**This is a plan for the owner. Nothing was merged.** [#1463](https://github.com/Solizardking/Crust/pull/1463) came later and was not in the trial. Base: main at `1b43b79427ae4cd02219707df2546585517fdd97`, on 2 January 2027.

Every line can wait, but an arrow means: the left one first. Each draft is listed with the commit that was tried. If it has moved since, try again.

| | What | Drafts |
|---|---|---|
| 1 | Validator: hashes, old programs | [#1439](https://github.com/Solizardking/Crust/pull/1439) `29f2e6bd62fa` → [#1441](https://github.com/Solizardking/Crust/pull/1441) `b77447ed6d57` |
| 2 | Validator: ends of epochs, and what they stand on | [#1394](https://github.com/Solizardking/Crust/pull/1394) `4f4a752c3203` → [#1427](https://github.com/Solizardking/Crust/pull/1427) `4192b5296328` → [#1430](https://github.com/Solizardking/Crust/pull/1430) `c58f91b39077` → [#1437](https://github.com/Solizardking/Crust/pull/1437) `44812cb23e9c` |
| 3 | Afterglow and the private vote networks | [#1415](https://github.com/Solizardking/Crust/pull/1415) `577dccd8e4b5` → [#1422](https://github.com/Solizardking/Crust/pull/1422) `ca0b38f0b7b2` → [#1423](https://github.com/Solizardking/Crust/pull/1423) `2ff0da31dc2a` → [#1424](https://github.com/Solizardking/Crust/pull/1424) `aa5dcfd33e89` |
| 4 | Client and crustDAS | [#1447](https://github.com/Solizardking/Crust/pull/1447) `4741d3137b42` |
| 5 | The proposal for the SDK | [#1451](https://github.com/Solizardking/Crust/pull/1451) `edce3344437d` |
| 6 | Crust402: receipts | [#1452](https://github.com/Solizardking/Crust/pull/1452) `c92e8dab4469` |
| 7 | Crust402: checks beside other tools | [#1442](https://github.com/Solizardking/Crust/pull/1442) `0c173085b87f` → [#1443](https://github.com/Solizardking/Crust/pull/1443) `cbe9d39f15d0` |
| 8 | Terminal | [#1446](https://github.com/Solizardking/Crust/pull/1446) `4643cb55380b` |
| 9 | Percolator, M32 to M39 | [#1438](https://github.com/Solizardking/Crust/pull/1438) `d842e638d596` → [#1440](https://github.com/Solizardking/Crust/pull/1440) `c9a5ed1630a5` → [#1445](https://github.com/Solizardking/Crust/pull/1445) `cbb701a507f9` → [#1457](https://github.com/Solizardking/Crust/pull/1457) `ce53d31a5a6f` → [#1459](https://github.com/Solizardking/Crust/pull/1459) `c808fe59751d` → [#1461](https://github.com/Solizardking/Crust/pull/1461) `cfd44f464848` → [#1463](https://github.com/Solizardking/Crust/pull/1463) `3b7e0c775abe` |
| 10 | Prices | [#1432](https://github.com/Solizardking/Crust/pull/1432) `97ee2ed16564` → [#1444](https://github.com/Solizardking/Crust/pull/1444) `c4c27d86ef08` → [#1448](https://github.com/Solizardking/Crust/pull/1448) `c040f8bb4d81` → [#1462](https://github.com/Solizardking/Crust/pull/1462) `8806f69c7d10` |
| 11 | Programs, proved examples and the public challenge | [#1449](https://github.com/Solizardking/Crust/pull/1449) `62159e23c440` → [#1453](https://github.com/Solizardking/Crust/pull/1453) `b6ae94a7c17d` → [#1454](https://github.com/Solizardking/Crust/pull/1454) `9adf80f8adc0` → [#1455](https://github.com/Solizardking/Crust/pull/1455) `f3718644edb5` |
| 12 | Foundry, factory, source passport | [#1456](https://github.com/Solizardking/Crust/pull/1456) `9c13131a179f` → [#1458](https://github.com/Solizardking/Crust/pull/1458) `ae6ca3f0ee7f` → [#1460](https://github.com/Solizardking/Crust/pull/1460) `188fe99b1645` |
| 13 | This matrix | [#1450](https://github.com/Solizardking/Crust/pull/1450) |

Lines 1 to 8 do not depend on each other. Before any of them: your sign-off on each commit, a look at the licenses, and hosted checks that run again. Today those fail before their first step, because the account is
locked over billing. **A merge to main changes crust.trade at once**, so merge when you can look at the site.

## Tried together

All of them were merged in this order into a local copy that was never pushed.

| | |
|---|---|
| Merges without a conflict | 15 of 17 |
| With one | [#1459](https://github.com/Solizardking/Crust/pull/1459) and [#1458](https://github.com/Solizardking/Crust/pull/1458), both against drafts before them, and both only in the list of evidence cards: `scripts/proof_explorer.py`, its test, and two written files |
| How it was solved | keep both lists (22 files, 50 of them offered, 76 passports), then write the pages again with the commands below |
| Every test file alone, on the first 15 | 191 files. 189 pass, after two repairs. After the last two drafts, the five files that they could touch ran again and pass |

```bash
python3 scripts/proof_explorer.py && python3 scripts/passport_card.py --write && python3 tools/mcp_inventory.py --write && python3 tools/site_routes.py --write
```

Two test files fail, and **they fail on main too**: `test_creator_spotlight_browser` needs a browser package, and one check in `test_release` stumbles over a byte that is not UTF-8.

Two things only showed up together, and no draft alone had them:

- The test of `/api/proofs/receipt/` now asks for more than 60 files in one minute, which is the site's own limit. The limit is right. Each test should start with an empty minute, and that goes into whichever of
  [#1458](https://github.com/Solizardking/Crust/pull/1458) and [#1459](https://github.com/Solizardking/Crust/pull/1459) comes second.
- The lab list left out the proof receipt of M30, so `tests/test_lab.py` fails from [#1432](https://github.com/Solizardking/Crust/pull/1432) on. [#1462](https://github.com/Solizardking/Crust/pull/1462) repairs it.

## Not in this list

Drafts that wait for somebody else, or for a decision: [#1435](https://github.com/Solizardking/Crust/pull/1435) and [#1436](https://github.com/Solizardking/Crust/pull/1436) (wondxpt), [#1360](https://github.com/Solizardking/Crust/pull/1360) (webski101), [#1263](https://github.com/Solizardking/Crust/pull/1263) and [#1313](https://github.com/Solizardking/Crust/pull/1313) (ready, the owner has to sign and choose), [#1310](https://github.com/Solizardking/Crust/pull/1310) and [#1322](https://github.com/Solizardking/Crust/pull/1322) (the pool), [#1407](https://github.com/Solizardking/Crust/pull/1407) (kept as it is),
and 18 older drafts that newer ones replace.
