"""IMP-08 local read-only bot prototype (terminal, offline).

Commands: list | search <text> | card <LABEL>
There is deliberately no command that trades, signs, connects a
wallet, or touches the network.
"""
import sys

from .catalog import render_card, search, validate


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    validate()
    if not argv or argv[0] == "list":
        for pair in search():
            print(f"{pair['label']}  ({pair['venue']})  fee {pair['fee_bps']} bps")
        return 0
    if argv[0] == "search" and len(argv) == 2:
        hits = search(argv[1])
        for pair in hits:
            print(f"{pair['label']}  ({pair['venue']})  fee {pair['fee_bps']} bps")
        if not hits:
            print("No fictional pair matches.")
        return 0
    if argv[0] == "card" and len(argv) == 2:
        try:
            print(render_card(argv[1]))
        except ValueError as exc:
            print(str(exc))
            return 2
        return 0
    print("Usage: python3 -m research.imp08.bot [list | search <text> | card <LABEL>]")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
