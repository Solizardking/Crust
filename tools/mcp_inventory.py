#!/usr/bin/env python3
"""Write what the MCP registry and Git say into the files that repeat it.

    python3 tools/mcp_inventory.py            check: exit 1 if a file is out of date
    python3 tools/mcp_inventory.py --write    write studio/mcp-inventory.json, the portal's tool list, and the tool tables

``studio/mcp-inventory.json`` holds every tool with a hash of its input schema, and the merge commit of each pull request that
``studio/release_inventory.py`` names. The merges need the Git history of main. Without it (a shallow clone), the stored merges
are kept and the tool says so. No network is used.
"""
import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio import release_inventory as inv  # noqa: E402

PORTAL = "site/mcp-portal.html"
START, END = "<!-- tools: tools/mcp_inventory.py -->", "<!-- /tools -->"
TABLES = ("SKILL.md", "site/SKILL.md", "plugins/crust/README.md")
# These rows repeat the registry's description. The other rows were written by hand.
ROWS = ("crust_capabilities", "crust_stack_status", "crust_epoch_stakes_evidence", "crust_ecosystem_discovery")


def git_merges():
    """Merge and squash commits on the first-parent history, or None if this clone doesn't have all of it."""
    run = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)  # noqa: E731
    if run("rev-parse", "--is-shallow-repository").stdout.strip() != "false":
        return None
    found = {}
    for line in run("log", "--first-parent", "--format=%H%x09%P%x09%cI%x09%s").stdout.splitlines():
        commit, parents, at, subject = line.split("\t", 3)
        merge, squash = re.match(r"Merge pull request #(\d+) from ", subject), re.search(r"\(#(\d+)\)$", subject)
        if merge and len(parents.split()) == 2:
            found.setdefault(merge[1], {"commit": commit, "head": parents.split()[1], "at": at})
        elif squash:
            found.setdefault(squash[1], {"commit": commit, "head": None, "at": at})
    wanted = sorted({n for c in inv.COMPONENTS.values() for n in c["pulls"]})
    return {str(n): found.get(str(n)) for n in wanted}


def portal(text, tools):
    row = lambda t: f"<li><b>{t['name']}</b> {'' if t['read_only'] else '<i>Writes.</i> '}{html.escape(t['description'])}</li>"  # noqa: E731
    hosted = [t for t in tools if t["where"] == "hosted_and_local"]
    local = [t for t in tools if t["where"] != "hosted_and_local"]
    block = (f"{START}<details class=\"card\"><summary>{len(hosted)} tools on the server, after sign-in</summary><ul class=\"tools\">"
             + "".join(map(row, hosted)) + "</ul></details>"
             + f"<details class=\"card\"><summary>{len(local)} more in a local Studio only</summary><ul class=\"tools\">"
             + "".join(map(row, local)) + f"</ul></details>{END}")
    if text.count(START) != 1 or text.count(END) != 1:
        raise SystemExit(f"{PORTAL} needs one pair of tool markers")
    return text[:text.index(START)] + block + text[text.index(END) + len(END):]


def outputs():
    tools, merges = inv.listed_tools(), git_merges()
    if merges is None:
        print("no full Git history here: the stored merges are kept, not checked", file=sys.stderr)
        merges = json.loads(inv.FILE.read_text(encoding="utf-8"))["merges"]
    yield "studio/mcp-inventory.json", json.dumps({
        "schema": "crust/mcp-inventory/v1", "made_by": "tools/mcp_inventory.py", "merges": merges,
        "tools": [{k: v for k, v in t.items() if k != "description"} for t in tools]}, indent=1) + "\n"
    yield PORTAL, portal((ROOT / PORTAL).read_text(encoding="utf-8"), tools)
    said = {t["name"]: t["description"] for t in tools}
    for rel in TABLES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for name in ROWS:
            text, n = re.subn(rf"^( *)\| `{name}` \|.*\|$", lambda m: f"{m[1]}| `{name}` | {said[name]} |", text, flags=re.M)
            if n != 1:
                raise SystemExit(f"{rel} has {n} rows for {name}")
        yield rel, text


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    write, old = parser.parse_args().write, []
    for rel, text in outputs():
        path = ROOT / rel
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            old.append(rel)
            if write:
                path.write_text(text, encoding="utf-8")
    if old and not write:
        sys.exit("out of date, run tools/mcp_inventory.py --write: " + ", ".join(old))
    print(("wrote " + ", ".join(old)) if old else "all files match the registry and Git")


if __name__ == "__main__":
    main()
