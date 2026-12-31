"""Crust Crawler F4: offline-only, crash-resumable FireCrust fixture driver."""
import argparse
import hashlib
import ipaddress
import json
import re
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

SCHEMA = "crust/firecrust/crawler-journal/v1"
MAX_FIXTURE = 4 * 1024 * 1024
MAX_STATE = 32 * 1024 * 1024
MAX_LINKS = 256
MAX_FRONTIER = 1024


def digest(value):
    return hashlib.sha256(value).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def normalize(raw):
    """Conservative fixture URL subset: no IPs, queries, escapes or ambiguous path syntax."""
    if not isinstance(raw, str) or len(raw) > 2048:
        raise ValueError("invalid_url")
    if not raw.isascii() or any(ord(c) <= 32 or ord(c) == 127 for c in raw) or "\\" in raw:
        raise ValueError("ambiguous_url")
    try:
        u = urlsplit(raw)
        host = u.hostname or ""
        port = u.port
    except ValueError:
        raise ValueError("invalid_url") from None
    if u.scheme not in ("http", "https") or u.username is not None or u.password is not None:
        raise ValueError("unsafe_scheme_or_credentials")
    if u.query or "?" in raw.split("#", 1)[0]:
        raise ValueError("query_refused")
    if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}", host):
        raise ValueError("non_dns_host")
    if host.endswith((".localhost", ".local", ".internal", ".home", ".lan")):
        raise ValueError("non_public_host")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("ip_literal_refused")
    default = 443 if u.scheme == "https" else 80
    if port not in (None, default) or u.netloc.lower() not in (host, f"{host}:{default}"):
        raise ValueError("unsafe_authority")
    path = u.path or "/"
    if not re.fullmatch(r"/[A-Za-z0-9_./~-]*", path) or "//" in path or any(p in (".", "..") for p in path.split("/")):
        raise ValueError("ambiguous_path")
    return urlunsplit((u.scheme, host, path, "", ""))


def origin(url):
    u = urlsplit(url)
    return f"{u.scheme}://{u.netloc}"


def allowed(robots, url):
    # A deliberately restricted, explicit fixture policy, not a live RFC 9309 parser.
    rules = robots.get(origin(url))
    if rules is None:
        return False
    matches = [(len(prefix), decision == "allow") for decision, prefix in rules if urlsplit(url).path.startswith(prefix)]
    return max(matches, default=(0, True))[1]


def read_limited(path, limit):
    with Path(path).open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError("input exceeds limit")
    return data


def fixture(raw):
    if len(raw) > MAX_FIXTURE:
        raise ValueError("fixture exceeds limit")
    f = strict_json(raw)
    if not isinstance(f, dict) or set(f) != {"pages", "robots"}:
        raise ValueError("expected pages and robots")
    if not isinstance(f["pages"], dict) or not isinstance(f["robots"], dict) or len(f["pages"]) > MAX_FRONTIER:
        raise ValueError("invalid fixture maps")
    for url, html in f["pages"].items():
        if normalize(url) != url or not isinstance(html, str):
            raise ValueError("noncanonical fixture page")
    for host, rules in f["robots"].items():
        if origin(normalize(host + "/")) != host or not isinstance(rules, list) or len(rules) > MAX_LINKS:
            raise ValueError("invalid fixture robots")
        for rule in rules:
            if not isinstance(rule, list) or len(rule) != 2 or rule[0] not in ("allow", "disallow") or not isinstance(rule[1], str) or not re.fullmatch(r"/[A-Za-z0-9_./~-]*", rule[1]):
                raise ValueError("invalid fixture robots prefix")
    return f


class FireCrust:
    def __init__(self, binary):
        self.binary = Path(binary).resolve(strict=True)
        self.identity = digest(read_limited(self.binary, 128 * 1024 * 1024))

    def extract(self, url, raw, max_input, max_output, remaining):
        if digest(read_limited(self.binary, 128 * 1024 * 1024)) != self.identity:
            raise ValueError("engine binary changed")
        end = time.monotonic() + remaining
        def run(args):
            seconds = end - time.monotonic()
            if seconds <= 0:
                raise TimeoutError("crawl deadline")
            return subprocess.run([str(self.binary), *args], capture_output=True, check=True, timeout=seconds).stdout
        with tempfile.TemporaryDirectory(prefix="crust-crawler-") as folder:
            source = Path(folder) / "source.html"
            receipt_path = Path(folder) / "receipt.json"
            source.write_bytes(raw)
            markdown = run(["extract", "--fixture", str(source), "--base-url", url,
                            "--max-input-bytes", str(max_input), "--max-output-bytes", str(max_output),
                            "--format", "markdown", "--receipt", str(receipt_path)])
            receipt = strict_json(read_limited(receipt_path, MAX_FIXTURE))
            report = strict_json(run(["verify", str(receipt_path), "--source", str(source)]))
            if report.get("ok") is not True:
                raise ValueError("FireCrust verify failed")
            if receipt["artifact"]["binary_sha256"] != self.identity:
                raise ValueError("receipt engine identity mismatch")
            return markdown, receipt


def config(seed, origins, max_pages, max_depth, max_bytes, max_page_bytes, max_output, timeout):
    seed = normalize(seed)
    if not all(1 <= n <= cap for n, cap in ((max_pages, 100), (max_bytes, MAX_FIXTURE),
                    (max_page_bytes, 256 * 1024), (max_output, 128 * 1024), (timeout, 600))):
        raise ValueError("invalid limits")
    if not 0 <= max_depth <= 8:
        raise ValueError("invalid depth")
    origins = sorted(set(origins or [origin(seed)]))
    if len(origins) > 8 or any(origin(normalize(o + "/")) != o for o in origins) or origin(seed) not in origins:
        raise ValueError("invalid origin allowlist")
    return dict(seed=seed, origins=origins, max_pages=max_pages, max_depth=max_depth,
                max_bytes=max_bytes, max_page_bytes=max_page_bytes, max_output=max_output, timeout=timeout)


def initial(cfg):
    return dict(frontier=[[cfg["seed"], 0]], seen=[cfg["seed"]], journal=[], bytes=0)


def check_receipt(url, raw, markdown, receipt, cfg, engine):
    if (receipt["schema"] != "crust/firecrust/receipt/v1" or receipt["mode"] != "offline_fixture"
            or receipt["policy"]["network"] != "off" or receipt["status"] != "verified"
            or receipt["source"]["raw_bytes"] != len(raw) or receipt["source"]["raw_sha256"] != digest(raw)
            or receipt["source"]["final_url"] != url or receipt["output"]["content_sha256"] != digest(markdown)
            or receipt["output"]["content_bytes"] != len(markdown) or len(markdown) > cfg["max_output"]
            or receipt["artifact"]["binary_sha256"] != engine.identity
            or receipt["output"]["links_sha256"] != digest(canonical(receipt["links"]))):
        raise ValueError("unverified page receipt")
    links = receipt["links"]
    if len(links) > MAX_LINKS:
        raise ValueError("link budget exceeded")
    return [link["href"] for link in links]


def step(state, cfg, f, engine, remaining):
    """One deterministic FIFO transition; no operations on external URLs."""
    url, depth = state["frontier"].pop(0)
    event = {"url": url, "depth": depth, "discovered": [], "refused_links": []}
    raw = f["pages"].get(url)
    if origin(url) not in cfg["origins"]:
        event["reason"] = "origin_refused"
    elif not allowed(f["robots"], url):
        event["reason"] = "robots_refused_or_missing"
    elif raw is None:
        event["reason"] = "fixture_missing"
    else:
        raw = raw.encode("utf-8")
        if len(raw) > cfg["max_page_bytes"] or len(raw) > cfg["max_bytes"] - state["bytes"]:
            event["reason"] = "byte_budget"
        else:
            markdown, receipt = engine.extract(url, raw, cfg["max_page_bytes"], cfg["max_output"], remaining)
            links = check_receipt(url, raw, markdown, receipt, cfg, engine)
            state["bytes"] += len(raw)
            event.update(reason="verified", raw_sha256=digest(raw), receipt=receipt,
                         receipt_sha256=digest(canonical(receipt)), markdown=markdown.decode("utf-8"),
                         markdown_sha256=digest(markdown), raw_bytes=len(raw))
            for link in sorted(set(links)):
                reason = None
                try:
                    child = normalize(link)
                except ValueError as exc:
                    reason = str(exc)
                    child = None
                if child is not None:
                    if origin(child) not in cfg["origins"]:
                        reason = "origin_refused"
                    elif depth >= cfg["max_depth"]:
                        reason = "depth_budget"
                    elif child in state["seen"]:
                        reason = "duplicate"
                    elif len(state["seen"]) >= MAX_FRONTIER:
                        reason = "frontier_budget"
                if reason:
                    # Record a digest instead of copying a rejected link into this decision.
                    # The underlying local extraction receipt may contain the original href.
                    event["refused_links"].append({"href_sha256": digest(link.encode()), "reason": reason})
                else:
                    state["seen"].append(child)
                    entry = [child, depth + 1]
                    state["frontier"].append(entry)
                    event["discovered"].append(entry)
    event["previous_sha256"] = state["journal"][-1]["event_sha256"] if state["journal"] else None
    event["event_sha256"] = digest(canonical(event))
    state["journal"].append(event)


def run(db, raw, cfg, engine, steps=None, wall=time.time):
    """SQLite transaction per transition, restart by independently replaying committed prefix."""
    f = fixture(raw)
    binding = canonical({"schema": SCHEMA, "fixture_sha256": digest(raw), "config": cfg, "engine_sha256": engine.identity})
    db.execute("CREATE TABLE IF NOT EXISTS crawler (id INTEGER PRIMARY KEY CHECK(id=1), binding BLOB NOT NULL, deadline REAL NOT NULL, state BLOB NOT NULL)")
    db.commit()
    with db:
        db.execute("INSERT OR IGNORE INTO crawler VALUES (1,?,?,?)",
                   (binding, wall() + cfg["timeout"], canonical(initial(cfg))))
    # BEGIN IMMEDIATE serializes the complete verification and update, preventing stale writers.
    started = time.monotonic()
    completed = 0
    last_saved = None
    while True:
        db.execute("BEGIN IMMEDIATE")
        try:
            old_binding, deadline, saved = db.execute("SELECT binding,deadline,state FROM crawler WHERE id=1").fetchone()
            if old_binding != binding or len(saved) > MAX_STATE:
                raise ValueError("journal configuration, fixture or engine mismatch")
            def remaining():
                return min(deadline - wall(), cfg["timeout"] - (time.monotonic() - started))
            state = strict_json(saved)
            if saved != last_saved:
                # Rebuild from trusted fixture and exact extractor; hash-only edits cannot pass.
                replay = initial(cfg)
                if len(state["journal"]) > cfg["max_pages"]:
                    raise ValueError("journal exceeds page quota")
                for _ in state["journal"]:
                    if not replay["frontier"] or remaining() <= 0:
                        raise ValueError("journal replay exceeds bounds")
                    step(replay, cfg, f, engine, remaining())
                if canonical(replay) != saved:
                    raise ValueError("journal replay mismatch")
            # One committed attempt per normalized URL, including refused pages.
            if not state["frontier"] or len(state["journal"]) >= cfg["max_pages"] or (steps is not None and completed >= steps):
                db.commit()
                return state
            if remaining() <= 0:
                raise TimeoutError("crawl deadline")
            step(state, cfg, f, engine, remaining())
            if remaining() <= 0:
                raise TimeoutError("crawl deadline")
            encoded = canonical(state)
            if len(encoded) > MAX_STATE:
                raise ValueError("journal size cap")
            db.execute("UPDATE crawler SET state=? WHERE id=1", (encoded,))
            db.commit()
            last_saved = encoded
            completed += 1
        except BaseException:
            db.rollback()
            raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixture", required=True)
    p.add_argument("--engine", required=True, help="locally built FireCrust executable")
    p.add_argument("--journal", required=True, help="local SQLite database; reuse to resume")
    p.add_argument("--seed", required=True)
    p.add_argument("--origin", action="append")
    p.add_argument("--max-pages", type=int, default=20)
    p.add_argument("--max-depth", type=int, default=2)
    p.add_argument("--max-bytes", type=int, default=1024 * 1024)
    p.add_argument("--max-page-bytes", type=int, default=64 * 1024)
    p.add_argument("--max-output", type=int, default=32 * 1024)
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--steps", type=int)
    args = p.parse_args()
    if args.steps is not None and args.steps < 1:
        p.error("--steps must be positive")
    cfg = config(args.seed, args.origin, args.max_pages, args.max_depth, args.max_bytes,
                 args.max_page_bytes, args.max_output, args.timeout)
    with sqlite3.connect(args.journal, timeout=1, isolation_level="DEFERRED") as db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA trusted_schema=OFF")
        result = run(db, read_limited(args.fixture, MAX_FIXTURE), cfg, FireCrust(args.engine), args.steps)
    print(canonical({"schema": SCHEMA, "network": "offline_fixture", "state": result,
                     "state_sha256": digest(canonical(result))}).decode())


if __name__ == "__main__":
    main()
