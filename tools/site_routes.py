#!/usr/bin/env python3
"""Write the All pages menu and sitemap.xml from site/routes.json, or check that they match it."""
import argparse
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
START, END = "<!-- routes: written by tools/site_routes.py -->", "<!-- /routes -->"
STATUSES = ("live", "devnet", "preview", "down")
KEYS = {"title", "url", "file", "status", "bar", "why_no_bar", "menu", "note"}
HOSTS = re.compile(r"https://(?:[a-z]+\.)?crust\.trade/|https://github\.com/Solizardking/Crust(?:/|$)")


def load(path=SITE / "routes.json") -> dict:
    """The registry, or ValueError. A typo must not drop a page without anyone noticing."""
    def pairs(items):
        keys = [k for k, _ in items]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate key")
        return dict(items)
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)
    if set(data) != {"schema", "about", "status", "groups"} or data["schema"] != "crust/site-routes/v1":
        raise ValueError("not a crust/site-routes/v1 file")
    if tuple(data["status"]) != STATUSES:
        raise ValueError("status list")
    seen = set()
    for group in data["groups"]:
        if set(group) != {"name", "routes"}:
            raise ValueError("group fields")
        for r in group["routes"]:
            if not {"title", "url"} <= set(r) <= KEYS:
                raise ValueError(f"fields of {r.get('title')}")
            if r.setdefault("status", "live") not in STATUSES:
                raise ValueError(f"status of {r['title']}")
            if not HOSTS.match(r["url"]) or r["url"] in seen or r["title"] in seen:
                raise ValueError(f"address or repeat: {r['title']}")
            if r.get("bar") is False and not r.get("why_no_bar"):
                raise ValueError(f"{r['title']}: say why it has no menu")
            seen |= {r["url"], r["title"]}
    return data


def routes(data):
    return [r for g in data["groups"] for r in g["routes"]]


def sitemap(data) -> str:
    urls = [r["url"] for r in routes(data) if r["status"] in ("live", "devnet") and "crust.trade" in r["url"]]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{html.escape(u)}</loc></url>\n" for u in urls) + "</urlset>\n")


def menu(data, here) -> str:
    out = []
    for group in data["groups"]:
        links = []
        for r in group["routes"]:
            if r["status"] == "down" or r.get("menu") is False:
                continue
            current = ' aria-current="page"' if r is here else ""
            tag = f" <small>{r['status']}</small>" if r["status"] != "live" else ""
            links.append(f'<a href="{html.escape(r["url"])}"{current}>{html.escape(r["title"])}{tag}</a>')
        out.append(f'<div><b>{html.escape(group["name"])}</b>{"".join(links)}</div>')
    return (f'{START}\n<nav class="routes" aria-label="All Crust pages"><details><summary>All pages</summary>'
            f'<div class="routes-all">\n' + "\n".join(out) + f"\n</div></details></nav>\n{END}\n")


def page(text: str, data, route) -> str:
    """The page with the current menu, one canonical address and, for a preview, noindex."""
    text = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", text, flags=re.S)
    text = text.replace('<link rel="stylesheet" href="/routes.css">\n', "")
    head = ""
    if not re.search(r'<link rel="canonical"', text):
        head += f'<link rel="canonical" href="{html.escape(route["url"])}">\n'
    if route["status"] == "preview" and not re.search(r'<meta name="robots"', text):
        head += '<meta name="robots" content="noindex">\n'
    title = re.search(r"</title>\n?", text)
    text = text[:title.end()].rstrip("\n") + "\n" + '<link rel="stylesheet" href="/routes.css">\n' + head + text[title.end():]
    skip = re.search(r'<a class="skip"[^>]*>.*?</a>[ \t]*\n?', text)
    body = skip or re.search(r"<body[^>]*>[ \t]*\n?", text) or re.search(r"(?=<header|<main)", text)
    before = text[:body.end()]
    return before + ("" if before.endswith("\n") else "\n") + menu(data, route) + text[body.end():]


def wanted(data) -> dict:
    out = {"sitemap.xml": sitemap(data)}
    for r in routes(data):
        name = r.get("file", "")
        if name.endswith(".html") and r.get("bar") is not False:
            out[name] = page((SITE / name).read_text(encoding="utf-8"), data, r)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    stale = [n for n, text in wanted(load()).items() if (SITE / n).read_text(encoding="utf-8") != text]
    if args.write:
        for name, text in wanted(load()).items():
            (SITE / name).write_text(text, encoding="utf-8", newline="\n")
        print("wrote " + (", ".join(stale) or "nothing new"))
        return 0
    if stale:
        print("out of date: " + ", ".join(stale) + "\nrun: python3 tools/site_routes.py --write", file=sys.stderr)
        return 1
    print("menu and sitemap match site/routes.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
