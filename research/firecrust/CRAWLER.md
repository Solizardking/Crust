# Crust Crawler (F4 offline preview)

Crust Crawler is a single-worker deterministic, bounded and resumable frontier over an explicitly supplied local fixture corpus. It calls the existing FireCrust CLI `extract` and `verify` for every admitted document; it does not implement another HTML extractor. It is not a hosted or public web crawler.

```sh
cd research/firecrust/engine && cargo build --release
cd ../../..
python3 research/firecrust/scripts/crawler.py --fixture research/firecrust/fixtures/crawler.json --engine research/firecrust/engine/target/release/firecrust --seed https://docs.example.org/ --journal /tmp/crust-crawler.sqlite --steps 1
# Resume using the same arguments without --steps 1 (before the original deadline).
python3 research/firecrust/scripts/crawler.py --fixture research/firecrust/fixtures/crawler.json --engine research/firecrust/engine/target/release/firecrust --seed https://docs.example.org/ --journal /tmp/crust-crawler.sqlite
python3 -B -m unittest discover -s research/firecrust/scripts -p test_crawler.py
```

The fixture is a JSON object mapping canonical URL identifiers to UTF-8 HTML strings and exact origins to explicit literal-path allow/disallow rules. No DNS or HTTP occurs. The seed origin alone is permitted by default; additional exact origins require explicit `--origin` arguments (include the seed origin). Missing robots policies fail closed. This intentionally restricted rule format is not a general live robots.txt implementation. URLs with IP literals, credentials, queries, nondefault ports, ambiguous paths, encoded paths, internal host suffixes or non-HTTP(S) schemes are refused; fragments and default ports normalize away. Domain names are identifiers only, not authenticated public destinations.

Each attempted page consumes a page quota, including missing/robots/byte-refused pages. Successful pages must pass the existing engine's verification and wrapper checks for raw bytes, output hash, link hash, URL, engine hash and verified status. Frontier admission is deterministic, bounded and deduplicated. Rejected links include reason codes and hashed hrefs (underlying extraction receipts can still contain original link text; keep all local evidence private). Limits include total accepted input bytes, per-page bytes, per-page output, attempts, depth, frontier and link count, journal size, and original time budget. The operator supplies a trusted local FireCrust binary; no untrusted executables or live fetched data should be used.

SQLite commits a full transition, including the receipt, markdown, frontier and hash-chained journal, atomically. Interrupted work is replayed on restart, with the committed prefix independently regenerated from the pinned fixture and matching executable before resuming. A rewritten hash chain alone does not pass. Resume must use identical fixture bytes, config and engine hash. A deadline is persisted across restart; a running process also uses a monotonic limit. The local clock, journal directory, executable, and SQLite filesystem are trusted; hostile filesystem changes, clock rollback across process restarts, deliberate journal truncation to a valid prefix and externally authenticated receipts are outside the guarantee. Do not point at untrusted databases or files. No wall-clock uptime claim; deadline expiry requires a new crawl.

## Verification status

Nine focused Python tests pass using a fake extractor, in-memory SQLite and synthetic fixtures (deterministic restart/rollback, URL restrictions, byte/depth/page quotas, robots, altered receipt, recomputed-hash mutation, config/fixture binding, persisted deadline). The actual filesystem journal and locally built native FireCrust integration need replay by an independent reviewer: the review environment had no Cargo or writable scratch. Do not claim live crawling, RFC 9309 compliance, formal correctness of this scheduler, or production readiness.

## Live integration gate (F5 held)

The merged F1/F3 transport hardening in #1337 provides DNS/IP pinning and streaming caps but its existing crawl/robots/redirect behavior is not reused for public requests here. Before any public/network crawler, independently review per-hop origin enforcement *before* contacting redirects, fail-closed robots retrieval and per-hop rules, DNS rebinding/TLS/proxy constraints, DNS and body deadlines, total budget across all traffic, crawl-delay/rate limits, cancellation, durable cross-process locking, content sensitivity and adverse filesystem restart. No hosted endpoint, MCP write tool, Studio panel, API keys or Firecrawl credits in this branch.
