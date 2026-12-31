# FireCrust Clean-Room Provenance & Licensing Log

**License:** Apache-2.0 (annotated in `REUSE.toml` for `research/firecrust/**`).

## Clean-Room Boundary
- **Original implementation:** All code, fixtures, HTML tokenizer/extractor, source-range mapper, receipt schema/verifier, SSRF/IP policy, `robots.txt` evaluator, loopback HTTP server, `.crust` kernel (`firecrust_kernel.crust`), and Lean 4.36.0 proofs (`FireCrustProof.lean`) were authored from scratch.
- **Upstream inspiration boundary:** We inspected the public README/GUIDE/BENCHMARKS of `firecrawl/firecrawl-blood` (pinned at `ef95ed56ad4974ffe068f5117b1899ce08607dd5`, AGPL-3.0) solely to understand public CLI/API concepts and upstream-reported benchmark baselines. Zero AGPL code, cleaning rules, layout heuristics, test fixtures, assets, or branding were copied.
- **Upstream benchmark attribution:** Numbers from `firecrawl-blood` are always labeled as *upstream-reported* and never mixed with FireCrust's measured results.
- **Opt-in Firecrawl API v2 comparator:** `engine/src/firecrawl_compat.rs` is an optional, disabled-by-default HTTP client against the documented public Firecrawl v2 REST API (`POST https://api.firecrawl.dev/v2/scrape`). It is never invoked unless the caller explicitly passes `--firecrawl` and provides `FIRECRAWL_API_KEY` in the environment. No key is ever logged or persisted.

## Dependency License Inventory (`cargo metadata`)
Audited across all **87** direct and transitive Rust crates in `engine/Cargo.lock`:
- **Copyleft crates (AGPL / GPL / LGPL / MPL):** **0**
- **Direct dependencies (all `MIT OR Apache-2.0`):**
  - `flate2` 1.2.0
  - `serde` 1.0.230
  - `serde_json` 1.0.158
  - `sha2` 0.10.9
  - `ureq` 2.12.1 (uses `rustls` + `ring` + `webpki-roots` for audited TLS)
  - `url` 2.5.9
- **Transitive permissive licenses:** `MIT OR Apache-2.0`, `Apache-2.0`, `MIT`, `Unicode-3.0` (`icu_*` IDNA tables), `ISC` (`rustls-webpki`, `untrusted`), `BSD-3-Clause` (`subtle`), `CDLA-Permissive-2.0` (`webpki-roots`), `Zlib` (`zlib-rs`), `0BSD`, `Unlicense`.

## Name Collision Audit (2026-12-30)
Checked for `firecrust`:
- **npm:** HTTP 404 (unclaimed)
- **PyPI:** HTTP 404 (unclaimed)
- **crates.io:** HTTP 404 (unclaimed)
- **GitHub:** `Solizardking/firecrust` is 404 (unclaimed). Public GitHub has unrelated pizza-themed student React projects and one empty repo `umarsahir/firecrust`; no competing web-extraction engine.
