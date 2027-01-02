"""PROVIDERS.md as data: each statement with the page it came from and how it was learned. Writes providers.json again.

`measured`: read from the chain here. `search`: only what a search showed of that page on the day, and never opened. `none found`: nobody should take it for "no".
"""
import json
from pathlib import Path

PAGES = {"pyth upgrade": "https://docs.pyth.network/price-feeds/core/upgrade", "pyth post": "https://www.pyth.network/blog/the-pyth-core-upgrade", "pyth list": "https://www.pyth.network/pricing",
         "pyth svm": "https://docs.pyth.network/price-feeds/pro/integrate-as-consumer/svm", "chainlink svm": "https://docs.chain.link/data-streams/tutorials/solana-onchain-report-verification",
         "switchboard surge": "https://docs.switchboard.xyz/docs-by-chain/sui/surge", "switchboard guide": "https://docs.switchboard.xyz/ai-agents-llms/surge-subscription-guide",
         "switchboard crate": "https://docs.rs/switchboard-on-demand", "stork crate": "https://docs.rs/stork-solana-sdk"}
NONE = {"known": False, "how": "none found"}


def of(value, how, page):
    return {"known": True, "value": value, "how": how, "source": page if how == "measured" else PAGES[page]}


FACTS = ("free account on Solana today", "fresh in the first hour", "stated speed", "price", "right to use", "checkable on Solana", "documented availability")
TABLE = {
    "pyth": (of("yes, one", "measured", "../reading.json"), of("132 of 240 reads", "measured", "../receipt.json"), of("1 second in the cheapest plan", "search", "pyth post"), of("from $500 a month, Pro from $2,500", "search", "pyth list"),
             of("$500 plan: may be displayed, may not be passed on. Pro: limited", "search", "pyth list"), of("yes", "search", "pyth svm"), NONE),
    "chainlink": (of("yes, one", "measured", "../reading.json"), of("36 of 240 reads", "measured", "../receipt.json"), NONE, NONE, NONE, of("yes", "search", "chainlink svm"), NONE),
    "switchboard": (NONE, NONE, of("10 seconds free, 450 ms in Pro, from its page for Sui", "search", "switchboard surge"), of("2 feeds free, Pro about $3,000 a month in their token", "search", "switchboard guide"), NONE,
                    of("yes", "search", "switchboard crate"), NONE),
    "redstone": (NONE,) * 7,
    "stork": (NONE, NONE, NONE, NONE, NONE, of("yes, by the name of its crate", "search", "stork crate"), NONE),
}


def inventory():
    return {"schema": "crust/price-providers/v1", "looked up": "2027-01-01", "pages opened": 0, "providers": {name: dict(zip(FACTS, row)) for name, row in TABLE.items()},
            "recommendation": "none until the 24 hours are complete and reviewed, and the rights are answered in writing"}


if __name__ == "__main__":
    (Path(__file__).resolve().parent / "providers.json").write_text(json.dumps(inventory(), indent=1, ensure_ascii=False) + "\n")
