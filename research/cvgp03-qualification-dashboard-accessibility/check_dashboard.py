#!/usr/bin/env python3
"""Offline accessibility/markup checker for the CV-GP-03 mock dashboard.

Stdlib only, no network. Usage: python3 check_dashboard.py [dashboard.html]
Exit 0 and print OK when every check passes; exit 1 listing failures otherwise.
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

STATUSES = ("pass", "fail", "unknown", "not-run")
STATUS_TEXT = {"pass": "Pass", "fail": "Fail", "unknown": "Unknown", "not-run": "Not run"}


class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.attrs = []
        self.text = []
        self.rows = []          # data-status values in document order
        self.buttons = []       # (data-filter, aria-pressed)
        self.th_scopes = []
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.attrs.append((tag, a))
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "tr" and "data-status" in a:
            self.rows.append(a["data-status"])
        if tag == "button" and "data-filter" in a:
            self.buttons.append((a["data-filter"], a.get("aria-pressed")))
        if tag == "th":
            self.th_scopes.append(a.get("scope"))
        if tag == "a":
            self.links.append(a.get("href", ""))

    def handle_data(self, data):
        self.text.append(data)


def check(html: str) -> list:
    failures = []
    low = html.lower()
    c = Collector()
    c.feed(html)
    text = " ".join("".join(c.text).split())

    def need(cond, msg):
        if not cond:
            failures.append(msg)

    need('lang="en"' in low, "html lang=en missing")
    need("<title>" in low and "fictional" in low.split("<title>")[1].split("</title>")[0],
         "title must say fictional")
    for landmark in ("header", "nav", "main", "footer"):
        need(landmark in c.tags, f"landmark <{landmark}> missing")
    need('class="skip-link"' in html and 'href="#main"' in html, "skip link to #main missing")
    need("main" in c.ids, 'id="main" target missing')
    need(":focus-visible" in html and "outline" in html, "visible focus style missing")
    need("prefers-reduced-motion" in html, "reduced-motion rule missing")
    need("<caption>" in low, "table caption missing")
    need(c.th_scopes and all(s in ("col", "row") for s in c.th_scopes),
         "every th needs scope=col or scope=row")
    # Offline: no external resources, no network APIs, no forms/controls.
    need(not re.search(r'(src|href)\s*=\s*"https?://', html), "external resource reference found")
    for banned in ("fetch(", "xmlhttprequest", "websocket", "<form", "<input", "<iframe", "<img"):
        need(banned not in low, f"banned construct present: {banned}")
    need(all(h.startswith("#") for h in c.links), "all links must be in-page anchors")
    # Fictional framing and no operational claims.
    need("fictional records only" in text.lower(), "fictional-records notice missing")
    need("no operational controls" in text.lower(), "no-operational-controls statement missing")
    # Statuses: all four present, text-labelled, unknown/not-run distinct.
    for s in STATUSES:
        need(c.rows.count(s) >= 1, f"no record with status {s}")
        need(STATUS_TEXT[s] in text, f"status text {STATUS_TEXT[s]!r} missing")
        need(f"status-{s}" in html, f"status class for {s} missing")
    need(len(c.rows) == 8, f"expected 8 fictional records, got {len(c.rows)}")
    # Filters: one per status plus all, aria-pressed present, exactly one true.
    filters = [f for f, _ in c.buttons]
    need(sorted(filters) == sorted(["all", *STATUSES]), f"filter set wrong: {filters}")
    need(all(p in ("true", "false") for _, p in c.buttons), "aria-pressed missing on a filter")
    need(sum(1 for _, p in c.buttons if p == "true") == 1, "exactly one filter must start pressed")
    need('aria-live="polite"' in html, "polite live region for filter summary missing")
    need('aria-label="Filter records by status"' in html, "filter group label missing")
    need('aria-label="Page sections"' in html, "nav label missing")
    # Status must not be colour-alone: symbol + text via ::before and label text.
    for s in STATUSES:
        need(f".status-{s}::before" in html, f"non-colour symbol for {s} missing")
    return failures


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name("dashboard.html")
    failures = check(path.read_text(encoding="utf-8"))
    if failures:
        for f in failures:
            print(f"FAIL {f}")
        return 1
    print(f"OK {path.name}: landmarks, skip link, focus, labels, 8 fictional records, "
          "pass/fail/unknown/not-run text states, offline (no external refs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
