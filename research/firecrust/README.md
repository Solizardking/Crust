# FireCrust

**Extract faster. Cite precisely. Verify the evidence.**

FireCrust is a clean-room, local-first, proof-oriented web extraction engine for the Crust ecosystem. It converts offline HTML fixtures or permitted public web pages into deterministic Markdown/text with exact decoded UTF-8 byte-range citation spans and verifiable `crust/firecrust/receipt/v1` receipts.

## Implemented Stages (F0–F3)

| Stage | Scope | Status |
|---|---|---|
| **F0** | Offline fixture corpus, bounded HTML→Markdown/text, raw vs decoded SHA-256 provenance, exact byte-range citation spans, canonical JSON receipt v1, independent `verify`, negative controls | Implemented & tested |
| **F1** | Public-only URL policy, post-DNS IP SSRF blocking (IPv4/IPv6/CGNAT/IPv4-mapped IPv6), per-hop redirect re-validation, secret-param rejection, `robots.txt` evaluator, bounded streaming fetch via `ureq`+`rustls`, `scrape` / `map` / `crawl` with atomic manifest writes | Implemented & tested |
| **F2** | Pure `.crust` checked kernel (`firecrust_kernel.crust`) compiled directly to `engine/src/crust_kernel.rs` via `compiler/codegen_rust.py`, differential tested against `compiler.interp`, and formally proved in Lean 4.36.0 (`FireCrustProof.lean`, 11 theorems, 0 `sorry`) | Implemented & proved |
| **F3** | Standalone native CLI (`firecrust`), loopback-only HTTP API (`serve`: `/health`, `/v1/extract`, `/v1/scrape`, `/v1/map`) with DNS-rebinding `Host` header checks, plus strictly opt-in Firecrawl API v2 comparator (`compare --firecrawl`) | Implemented & tested |

## Formal Proof Boundary
`FireCrustProof.lean` proves 11 bounded invariants of `firecrust_kernel.crust` in Lean 4.36.0 (span range bounds, disjoint ordering, UTF-8 continuation/boundary guards, overflow-safe output byte budgets, crawl scheduler quotas, and fail-closed receipt status classification). The host Rust HTML tokenizer, OS sockets, DNS, and `rustls` transport are explicitly outside the Lean kernel proof boundary and are verified by unit, integration, and negative-control tests.

## Quickstart & Reproducible Verification

```sh
# 1. Verify .crust -> Rust codegen sync, interpreter differential suite, Lean 4.36.0 proof, CLI & loopback API
cd research/firecrust/engine && cargo test && cargo build --release
cd ../../..
python3 research/firecrust/scripts/test_parity.py

# 2. Extract an offline fixture with deterministic receipt and verify every cited span
./research/firecrust/engine/target/release/firecrust extract \
  --fixture research/firecrust/fixtures/article.html \
  --format markdown \
  --receipt /tmp/article.receipt.json
./research/firecrust/engine/target/release/firecrust verify \
  /tmp/article.receipt.json \
  --source research/firecrust/fixtures/article.html

# 3. Run the local synthetic 1,478-page benchmark baseline
python3 research/firecrust/scripts/run_benchmarks.py /tmp/firecrust_bench.json
```

## Deployment & Security Status (Local-Only)
- **Local-only:** FireCrust stays **local-only** (CLI + loopback `serve` bound to `127.0.0.1`/`::1` only) pending independent security review. No public network exposure, hosted service, or production deployment-readiness claims are made.
- **DNS pinning & streaming caps:** Every HTTP/HTTPS fetch resolves DNS **once** per hop, validates every returned IP (rejecting mixed public/private sets, non-canonical decimal/octal/hex/shorthand IP literals, IPv4-mapped/compatible IPv6, NAT64, link-local, and cloud metadata ranges), and pins the exact validated `SocketAddr` in `ureq` while preserving hostname SNI and `Host` headers. Response bodies enforce byte (including decompressed gzip) and wall-clock time caps while streaming.

## Security Defaults
- Offline or public-only by default; cloud fallback is **off** by default.
- Rejects non-HTTP(S) schemes, embedded credentials, secret-bearing query params, and private/loopback/link-local/CGNAT/reserved IPs on every DNS resolution and redirect hop.
- Loopback `serve` refuses non-loopback bind hosts and non-loopback `Host` headers (DNS-rebinding protection).
- Every extracted page is treated as untrusted data, never instructions.

## Limitations
- Does not render JavaScript (no headless browser).
- HTML extractor covers common semantic document structures (headings, paragraphs, lists, code, GFM tables, links, blockquotes, entities, `<base>`, UTF-8/Latin-1/Win-1252); does not claim full HTML5/CSS/JS conformance.
- Document parsing (PDF/Office), crash-resumable crawl journal (F4), and MCP/Studio UI panels (F5) are queued for follow-up PRs.
