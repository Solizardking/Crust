mod crawl;
#[allow(dead_code)]
mod crust_kernel;
mod encoding;
mod firecrawl_compat;
mod html;
mod policy;
mod receipt;
mod serve;
mod transport;

use crate::crawl::{crawl_site, map_url, scrape_url};
use crate::encoding::decode_bytes;
use crate::firecrawl_compat::firecrawl_v2_scrape;
use crate::html::{extract_html, OutputFormat};
use crate::policy::NetworkPolicy;
use crate::receipt::{build_receipt, to_canonical_json_string, verify_receipt_against_source, FireCrustReceipt};
use serde_json::json;
use std::path::{Path, PathBuf};
use std::time::Instant;

const VERSION: &str = env!("CARGO_PKG_VERSION");

fn usage() {
    eprintln!(
        "FireCrust {} — clean-room, local-first, proof-oriented web extraction engine\n\
         Usage:\n\
         \tfirecrust --version\n\
         \tfirecrust extract --fixture FILE [--format markdown|text] [--receipt OUT] [--base-url URL] [--max-input-bytes N] [--max-output-bytes N]\n\
         \tfirecrust verify RECEIPT --source FILE\n\
         \tfirecrust scrape URL [--format markdown|text] [--receipt OUT] [--allow-loopback-test] [--no-robots] [--max-input-bytes N] [--max-output-bytes N]\n\
         \tfirecrust map URL [--limit N] [--allow-loopback-test] [--no-robots]\n\
         \tfirecrust crawl URL [--limit N] [--max-depth N] [--concurrency N] [--max-bytes N] [--out DIR] [--allow-loopback-test] [--no-robots]\n\
         \tfirecrust serve [--host 127.0.0.1] [--port 3002] [--allow-loopback-test]\n\
         \tfirecrust compare URL --firecrawl [--out OUT]\n\
         \tfirecrust bench --corpus-dir DIR [--workers N] [--runs N]",
        VERSION
    );
}

fn get_flag(args: &[String], name: &str) -> Option<String> {
    args.windows(2)
        .find(|w| w[0] == name)
        .map(|w| w[1].clone())
}

fn has_flag(args: &[String], name: &str) -> bool {
    args.iter().any(|a| a == name)
}

fn parse_format(s: Option<String>) -> Result<OutputFormat, String> {
    match s.as_deref().unwrap_or("markdown") {
        "markdown" => Ok(OutputFormat::Markdown),
        "text" => Ok(OutputFormat::Text),
        other => Err(format!("unsupported format '{}' (expected markdown or text)", other)),
    }
}

fn run_bench(corpus_dir: &Path, workers: usize, runs: usize) -> Result<(), String> {
    let mut files: Vec<PathBuf> = std::fs::read_dir(corpus_dir)
        .map_err(|e| format!("read corpus dir failed: {}", e))?
        .filter_map(|e| e.ok().map(|x| x.path()))
        .filter(|p| p.extension().and_then(|s| s.to_str()) == Some("html"))
        .collect();
    files.sort();
    if files.is_empty() {
        return Err("no .html files found in corpus dir".to_string());
    }

    let payloads: Vec<Vec<u8>> = files
        .iter()
        .map(|p| std::fs::read(p).map_err(|e| e.to_string()))
        .collect::<Result<_, _>>()?;
    let total_bytes: usize = payloads.iter().map(|b| b.len()).sum();

    // Warmup
    for raw in payloads.iter().take(32) {
        let dec = decode_bytes(raw, None, 4 * 1024 * 1024)?;
        let _ = extract_html(&dec.decoded_utf8, OutputFormat::Markdown, None, 512 * 1024);
    }

    let mut run_secs = Vec::with_capacity(runs);
    let mut pages_per_sec = Vec::with_capacity(runs);
    let mut total_spans: usize = 0;

    for _ in 0..runs {
        let t0 = Instant::now();
        let w = workers.max(1);
        let chunk_size = (payloads.len() + w - 1) / w;
        let spans_this_run: usize = std::thread::scope(|s| {
            let mut handles = Vec::new();
            for chunk in payloads.chunks(chunk_size) {
                handles.push(s.spawn(move || {
                    let mut local_spans = 0usize;
                    for raw in chunk {
                        if let Ok(dec) = decode_bytes(raw, None, 4 * 1024 * 1024) {
                            let ext = extract_html(&dec.decoded_utf8, OutputFormat::Markdown, None, 512 * 1024);
                            local_spans += ext.spans.len();
                        }
                    }
                    local_spans
                }));
            }
            handles.into_iter().map(|h| h.join().unwrap_or(0)).sum()
        });
        let dt = t0.elapsed().as_secs_f64();
        total_spans = spans_this_run;
        run_secs.push(dt);
        pages_per_sec.push(payloads.len() as f64 / dt);
    }

    let mut sorted_pps = pages_per_sec.clone();
    sorted_pps.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let median_pps = sorted_pps[sorted_pps.len() / 2];

    let report = json!({
        "pages": payloads.len(),
        "total_html_bytes": total_bytes,
        "workers": workers,
        "runs": runs,
        "spans_extracted_per_run": total_spans,
        "run_seconds": run_secs,
        "pages_per_sec": pages_per_sec,
        "median_pages_per_sec": median_pps
    });
    println!("{}", serde_json::to_string_pretty(&report).unwrap());
    Ok(())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() || has_flag(&args, "--help") || has_flag(&args, "-h") {
        usage();
        return;
    }
    if has_flag(&args, "--version") || args[0] == "version" {
        println!("firecrust {}", VERSION);
        return;
    }

    let res: Result<(), String> = match args[0].as_str() {
        "extract" => (|| {
            let fixture = get_flag(&args, "--fixture").ok_or("missing --fixture FILE")?;
            let format = parse_format(get_flag(&args, "--format"))?;
            let base_url = get_flag(&args, "--base-url");
            let max_in: u64 = get_flag(&args, "--max-input-bytes")
                .and_then(|s| s.parse().ok())
                .unwrap_or(2 * 1024 * 1024);
            let max_out: u64 = get_flag(&args, "--max-output-bytes")
                .and_then(|s| s.parse().ok())
                .unwrap_or(512 * 1024);
            let raw = std::fs::read(&fixture).map_err(|e| format!("read {}: {}", fixture, e))?;
            let decoded = decode_bytes(&raw, None, max_in)?;
            let extracted = extract_html(&decoded.decoded_utf8, format, base_url.as_deref(), max_out);
            let fmt_str = if format == OutputFormat::Markdown { "markdown" } else { "text" };
            let receipt = build_receipt(
                "offline_fixture",
                None,
                base_url,
                None,
                "text/html",
                "off",
                max_in,
                max_out,
                fmt_str,
                &decoded,
                &extracted,
            )?;
            if let Some(rc_path) = get_flag(&args, "--receipt") {
                let json = to_canonical_json_string(&receipt)?;
                std::fs::write(&rc_path, json).map_err(|e| format!("write {}: {}", rc_path, e))?;
            }
            print!("{}", extracted.content);
            Ok(())
        })(),
        "verify" => (|| {
            let rc_path = args.get(1).ok_or("missing RECEIPT path")?;
            let src_path = get_flag(&args, "--source").ok_or("missing --source FILE")?;
            let rc_bytes = std::fs::read_to_string(rc_path).map_err(|e| format!("read {}: {}", rc_path, e))?;
            let rc: FireCrustReceipt = serde_json::from_str(&rc_bytes).map_err(|e| format!("parse receipt: {}", e))?;
            let raw = std::fs::read(&src_path).map_err(|e| format!("read {}: {}", src_path, e))?;
            let report = verify_receipt_against_source(&rc, &raw);
            let out = json!({
                "ok": report.ok,
                "checked_spans": report.checked_spans,
                "status": rc.status,
                "errors": report.errors
            });
            println!("{}", serde_json::to_string_pretty(&out).unwrap());
            if !report.ok {
                return Err("receipt verification failed".to_string());
            }
            Ok(())
        })(),
        "scrape" => (|| {
            let url = args.get(1).ok_or("missing URL")?;
            let format = parse_format(get_flag(&args, "--format"))?;
            let mut pol = NetworkPolicy::default();
            pol.allow_loopback_test = has_flag(&args, "--allow-loopback-test");
            pol.allow_proxy_range = has_flag(&args, "--allow-proxy-range");
            if has_flag(&args, "--no-robots") {
                pol.respect_robots = false;
            }
            if let Some(v) = get_flag(&args, "--max-input-bytes").and_then(|s| s.parse().ok()) {
                pol.max_input_bytes = v;
            }
            let max_out: u64 = get_flag(&args, "--max-output-bytes")
                .and_then(|s| s.parse().ok())
                .unwrap_or(512 * 1024);
            let out = scrape_url(url, format, &pol, max_out)?;
            if let Some(rc_path) = get_flag(&args, "--receipt") {
                let json = to_canonical_json_string(&out.receipt)?;
                std::fs::write(&rc_path, json).map_err(|e| format!("write {}: {}", rc_path, e))?;
            }
            print!("{}", out.content);
            Ok(())
        })(),
        "map" => (|| {
            let url = args.get(1).ok_or("missing URL")?;
            let limit: usize = get_flag(&args, "--limit").and_then(|s| s.parse().ok()).unwrap_or(50);
            let mut pol = NetworkPolicy::default();
            pol.allow_loopback_test = has_flag(&args, "--allow-loopback-test");
            if has_flag(&args, "--no-robots") {
                pol.respect_robots = false;
            }
            let out = map_url(url, limit, &pol)?;
            println!("{}", serde_json::to_string_pretty(&out).unwrap());
            Ok(())
        })(),
        "crawl" => (|| {
            let url = args.get(1).ok_or("missing URL")?;
            let limit: u64 = get_flag(&args, "--limit").and_then(|s| s.parse().ok()).unwrap_or(20);
            let max_depth: u64 = get_flag(&args, "--max-depth").and_then(|s| s.parse().ok()).unwrap_or(2);
            let conc: u64 = get_flag(&args, "--concurrency").and_then(|s| s.parse().ok()).unwrap_or(2);
            let max_bytes: u64 = get_flag(&args, "--max-bytes").and_then(|s| s.parse().ok()).unwrap_or(10 * 1024 * 1024);
            let out_dir = get_flag(&args, "--out").unwrap_or_else(|| "./firecrust_evidence".to_string());
            let mut pol = NetworkPolicy::default();
            pol.allow_loopback_test = has_flag(&args, "--allow-loopback-test");
            if has_flag(&args, "--no-robots") {
                pol.respect_robots = false;
            }
            let manifest = crawl_site(url, limit, max_depth, conc, max_bytes, 512 * 1024, Path::new(&out_dir), &pol)?;
            println!("{}", serde_json::to_string_pretty(&manifest).unwrap());
            Ok(())
        })(),
        "serve" => (|| {
            let host = get_flag(&args, "--host").unwrap_or_else(|| "127.0.0.1".to_string());
            let port: u16 = get_flag(&args, "--port").and_then(|s| s.parse().ok()).unwrap_or(3002);
            let mut pol = NetworkPolicy::default();
            pol.allow_loopback_test = has_flag(&args, "--allow-loopback-test");
            serve::run_server(&host, port, pol)
        })(),
        "compare" => (|| {
            let url = args.get(1).ok_or("missing URL")?;
            if !has_flag(&args, "--firecrawl") {
                return Err("compare requires explicit --firecrawl opt-in flag".to_string());
            }
            let mut pol = NetworkPolicy::default();
            pol.allow_proxy_range = has_flag(&args, "--allow-proxy-range");
            let local = scrape_url(url, OutputFormat::Markdown, &pol, 512 * 1024)?;
            let remote = firecrawl_v2_scrape(url, pol.allow_proxy_range)?;
            let comparison = json!({
                "url": url,
                "firecrust_native": {
                    "elapsed_ms": local.elapsed_ms,
                    "status_code": local.status_code,
                    "title": local.receipt.output.title,
                    "markdown_bytes": local.content.len(),
                    "links_count": local.receipt.output.links_count,
                    "spans_count": local.receipt.output.spans_count,
                    "receipt_status": local.receipt.status,
                    "raw_sha256": local.receipt.source.raw_sha256,
                    "content_sha256": local.receipt.output.content_sha256
                },
                "firecrawl_v2_hosted": {
                    "elapsed_ms": remote.elapsed_ms,
                    "status_code": remote.status_code,
                    "title": remote.title,
                    "markdown_bytes": remote.markdown.len()
                }
            });
            let text = serde_json::to_string_pretty(&comparison).unwrap();
            if let Some(out_path) = get_flag(&args, "--out") {
                std::fs::write(&out_path, &text).map_err(|e| e.to_string())?;
            }
            println!("{}", text);
            Ok(())
        })(),
        "bench" => (|| {
            let dir = get_flag(&args, "--corpus-dir").ok_or("missing --corpus-dir DIR")?;
            let workers: usize = get_flag(&args, "--workers").and_then(|s| s.parse().ok()).unwrap_or(8);
            let runs: usize = get_flag(&args, "--runs").and_then(|s| s.parse().ok()).unwrap_or(5);
            run_bench(Path::new(&dir), workers, runs)
        })(),
        other => Err(format!("unknown subcommand '{}'", other)),
    };

    if let Err(e) = res {
        eprintln!("firecrust error: {}", e);
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::policy::{check_ip_allowed, validate_and_normalize_url, RobotsRules};
    use std::io::{Read, Write};
    use std::net::{IpAddr, Ipv4Addr, Ipv6Addr, TcpListener};

    #[test]
    fn test_f0_article_extract_and_verify() {
        let raw = include_bytes!("../../fixtures/article.html");
        let dec = decode_bytes(raw, None, 1024 * 1024).unwrap();
        let ext = extract_html(&dec.decoded_utf8, OutputFormat::Markdown, None, 256 * 1024);
        assert_eq!(ext.title.as_deref(), Some("FireCrust Clean-Room Extraction Fixture"));
        assert_eq!(ext.lang.as_deref(), Some("en"));
        assert!(!ext.content.contains("ignore-me-untrusted-script"));
        assert!(ext.content.contains("# FireCrust Architecture Overview"));
        assert!(ext.content.contains("| Stage | Scope | Status |"));
        assert!(ext.links.iter().any(|l| l.href == "https://docs.example.org/guide/security.html"));
        assert!(ext.links.iter().any(|l| l.href == "https://example.com/spec"));
        assert!(ext.spans.len() >= 10);
        assert!(ext.spans_checked_ok);

        let rc = build_receipt("offline_fixture", None, None, None, "text/html", "off", 1024 * 1024, 256 * 1024, "markdown", &dec, &ext).unwrap();
        assert_eq!(rc.status, "verified");
        let rep = verify_receipt_against_source(&rc, raw);
        assert!(rep.ok, "verify errors: {:?}", rep.errors);
        assert_eq!(rep.checked_spans, rc.spans.len());

        // Negative control: tampered span hash must fail verification
        let mut tampered = rc.clone();
        tampered.spans[0].source_slice_sha256 = "0".repeat(64);
        let rep_bad = verify_receipt_against_source(&tampered, raw);
        assert!(!rep_bad.ok);
    }

    #[test]
    fn test_f0_malformed_and_latin1_fixtures() {
        let raw_mal = include_bytes!("../../fixtures/malformed.html");
        let dec_mal = decode_bytes(raw_mal, None, 1024 * 1024).unwrap();
        let ext_mal = extract_html(&dec_mal.decoded_utf8, OutputFormat::Markdown, None, 256 * 1024);
        assert!(!ext_mal.content.contains("must not leak"));
        assert!(!ext_mal.content.contains("hidden comment"));
        assert!(ext_mal.content.contains("Broken Nesting Test"));
        assert!(!ext_mal.warnings.is_empty());

        let raw_l1 = include_bytes!("../../fixtures/latin1_mixed.html");
        let dec_l1 = decode_bytes(raw_l1, None, 1024 * 1024).unwrap();
        assert_ne!(dec_l1.raw_sha256, dec_l1.decoded_sha256);
        assert!(dec_l1.decoded_utf8.contains("Café — Résumé"));
        assert!(dec_l1.decoded_utf8.contains("12€"));
        let ext_l1 = extract_html(&dec_l1.decoded_utf8, OutputFormat::Markdown, None, 256 * 1024);
        let rc = build_receipt("offline_fixture", None, None, None, "text/html", "off", 1024 * 1024, 256 * 1024, "markdown", &dec_l1, &ext_l1).unwrap();
        assert!(verify_receipt_against_source(&rc, raw_l1).ok);
    }

    #[test]
    fn test_f0_negative_controls_caps_and_tampering() {
        let raw_big = include_bytes!("../../fixtures/neg_oversized.html");
        // Input cap refusal
        assert!(decode_bytes(raw_big, None, 1024).is_err());

        // Output cap -> status must be partial, never verified
        let dec = decode_bytes(raw_big, None, 1024 * 1024).unwrap();
        let ext = extract_html(&dec.decoded_utf8, OutputFormat::Markdown, None, 128);
        assert!(ext.truncated);
        let mut rc = build_receipt("offline_fixture", None, None, None, "text/html", "off", 1024 * 1024, 128, "markdown", &dec, &ext).unwrap();
        assert_eq!(rc.status, "partial");

        // Trying to forge status="verified" on a capped receipt must fail verification
        rc.status = "verified".to_string();
        assert!(!verify_receipt_against_source(&rc, raw_big).ok);
    }

    #[test]
    fn test_f1_url_and_ssrf_policy_refusals() {
        assert!(validate_and_normalize_url("file:///etc/passwd").is_err());
        assert!(validate_and_normalize_url("javascript:alert(1)").is_err());
        assert!(validate_and_normalize_url("https://user:pass@example.com/").is_err());
        assert!(validate_and_normalize_url("https://example.com/?api_key=secret123").is_err());
        assert!(validate_and_normalize_url("https://example.com/page#frag").unwrap().as_str() == "https://example.com/page");

        // Private/loopback/CGNAT/IPv4-mapped IPv6 must all be refused by default
        assert!(check_ip_allowed(IpAddr::V4(Ipv4Addr::new(127, 0, 0, 1)), false).is_err());
        assert!(check_ip_allowed(IpAddr::V4(Ipv4Addr::new(10, 0, 0, 1)), false).is_err());
        assert!(check_ip_allowed(IpAddr::V4(Ipv4Addr::new(169, 254, 169, 254)), false).is_err());
        assert!(check_ip_allowed(IpAddr::V4(Ipv4Addr::new(100, 64, 0, 1)), false).is_err());
        assert!(check_ip_allowed(IpAddr::V6(Ipv6Addr::LOCALHOST), false).is_err());
        assert!(check_ip_allowed(IpAddr::V6("::ffff:127.0.0.1".parse().unwrap()), false).is_err());
        assert!(check_ip_allowed(IpAddr::V4(Ipv4Addr::new(93, 184, 216, 34)), false).is_ok());

        let robots = RobotsRules::parse("User-agent: *\nDisallow: /private\nAllow: /private/public\n");
        assert!(!robots.is_allowed("/private/secret"));
        assert!(robots.is_allowed("/private/public/doc"));
        assert!(robots.is_allowed("/docs"));
    }

    #[test]
    fn test_f1_local_simulated_origin_scrape_and_refusals() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let stop = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
        let stop_srv = stop.clone();
        let handle = std::thread::spawn(move || {
            while !stop_srv.load(std::sync::atomic::Ordering::SeqCst) {
                if let Ok((mut s, _)) = listener.accept() {
                    let mut buf = [0u8; 2048];
                    let n = s.read(&mut buf).unwrap_or(0);
                    let req = String::from_utf8_lossy(&buf[..n]);
                    let resp = if req.starts_with("GET /robots.txt ") {
                        let body = "User-agent: *\nDisallow: /forbidden\n";
                        format!("HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}", body.len(), body)
                    } else if req.starts_with("GET /ok ") {
                        let body = "<html><head><title>Local</title></head><body><h1>Hello</h1><p><a href=\"/page2\">Next</a> <a href=\"/forbidden\">Blocked</a></p></body></html>";
                        format!("HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}", body.len(), body)
                    } else if req.starts_with("GET /page2 ") {
                        let body = "<html><head><title>Page Two</title></head><body><h2>Second Page</h2><p>Crawled deterministically.</p></body></html>";
                        format!("HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}", body.len(), body)
                    } else if req.starts_with("GET /redir-private ") {
                        "HTTP/1.1 302 Found\r\nLocation: http://169.254.169.254/latest/meta-data/\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".to_string()
                    } else {
                        "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".to_string()
                    };
                    let _ = s.write_all(resp.as_bytes());
                }
            }
        });

        // Default public-only policy MUST refuse loopback
        let pub_pol = NetworkPolicy::default();
        assert!(scrape_url(&format!("http://127.0.0.1:{}/ok", port), OutputFormat::Markdown, &pub_pol, 65536).is_err());

        // Loopback test mode: /ok succeeds, /forbidden refused by robots.txt, /redir-private refused on hop!
        let mut test_pol = NetworkPolicy::default();
        test_pol.allow_loopback_test = true;
        let ok = scrape_url(&format!("http://127.0.0.1:{}/ok", port), OutputFormat::Markdown, &test_pol, 65536).unwrap();
        assert!(ok.content.contains("# Hello"));
        assert_eq!(ok.receipt.status, "verified");

        let blocked = scrape_url(&format!("http://127.0.0.1:{}/forbidden", port), OutputFormat::Markdown, &test_pol, 65536);
        assert!(blocked.is_err(), "expected /forbidden to be blocked by robots.txt");

        // Bounded crawl: respects robots.txt, crawls /ok and /page2, refuses /forbidden, writes deterministic manifest
        let tmp_dir = std::env::temp_dir().join(format!("firecrust_crawl_test_{}", port));
        let manifest = crawl_site(
            &format!("http://127.0.0.1:{}/ok", port),
            10,
            2,
            2,
            1024 * 1024,
            65536,
            &tmp_dir,
            &test_pol,
        ).unwrap();
        assert_eq!(manifest.pages_crawled, 2);
        assert!(manifest.refused.iter().any(|r| r.contains("/forbidden")));
        assert!(tmp_dir.join("manifest.json").exists());
        let _ = std::fs::remove_dir_all(&tmp_dir);

        // Redirect hop to private/metadata IP must be refused
        test_pol.respect_robots = false;
        let ssrf_hop = scrape_url(&format!("http://127.0.0.1:{}/redir-private", port), OutputFormat::Markdown, &test_pol, 65536);
        assert!(ssrf_hop.is_err(), "expected redirect to 169.254.169.254 to be refused");

        stop.store(true, std::sync::atomic::Ordering::SeqCst);
        let _ = std::net::TcpStream::connect(format!("127.0.0.1:{}", port));
        let _ = handle.join();
    }

    #[test]
    fn test_f2_crust_kernel_invariants() {
        assert_eq!(crust_kernel::span_valid(0, 10, 10), Some(true));
        assert_eq!(crust_kernel::span_valid(11, 10, 20), Some(false));
        assert_eq!(crust_kernel::span_valid(0, 21, 20), Some(false));
        assert_eq!(crust_kernel::utf8_is_cont(0x80), Some(true));
        assert_eq!(crust_kernel::utf8_is_cont(0xBF), Some(true));
        assert_eq!(crust_kernel::utf8_is_cont(0xC2), Some(false));
        assert_eq!(crust_kernel::budget_check(u64::MAX, 1, u64::MAX), Some(1)); // overflow
        assert_eq!(crust_kernel::budget_check(100, 50, 120), Some(2)); // over limit
        assert_eq!(crust_kernel::budget_check(100, 20, 120), Some(0)); // ok
        assert_eq!(crust_kernel::classify_receipt_status(false, true, false, true, true), Some(0)); // refused
        assert_eq!(crust_kernel::classify_receipt_status(true, true, true, true, true), Some(1)); // partial
        assert_eq!(crust_kernel::classify_receipt_status(true, true, false, true, true), Some(2)); // verified
        assert_eq!(crust_kernel::classify_receipt_status(true, true, false, true, false), Some(3)); // unknown
    }

    #[test]
    fn test_sec_noncanonical_ip_literals_and_ipv6_ranges() {
        for bad in &[
            "http://2130706433/",
            "http://2852039166/",
            "http://0x7f000001/",
            "http://0x7f.0.0.1/",
            "http://0177.0.0.1/",
            "http://017700000001/",
            "http://127.1/",
            "http://10.1/",
        ] {
            assert!(
                validate_and_normalize_url(bad).is_err(),
                "expected non-canonical IP literal to be refused: {}",
                bad
            );
        }

        for ip_str in &[
            "0.0.0.0",
            "0.1.2.3",
            "127.0.0.1",
            "10.0.0.1",
            "172.16.0.1",
            "192.168.1.1",
            "169.254.169.254",
            "100.64.0.1",
            "198.18.0.1",
            "::",
            "::1",
            "::ffff:127.0.0.1",
            "::ffff:93.184.216.34",
            "::127.0.0.1",
            "::169.254.169.254",
            "64:ff9b::7f00:1",
            "64:ff9b::a9fe:a9fe",
            "64:ff9b:1::1",
            "fe80::1",
            "fc00::1",
            "2002:7f00:1::1",
        ] {
            let ip: IpAddr = ip_str.parse().unwrap();
            assert!(
                check_ip_allowed(ip, false).is_err(),
                "expected non-public/reserved IP to be refused: {}",
                ip_str
            );
        }
    }

    #[test]
    fn test_sec_dns_pinning_mixed_answers_and_rebinding_refusal() {
        use crate::policy::{resolve_and_validate_addrs, HostResolver};
        use crate::transport::fetch_url_raw_with_resolver;
        use std::net::SocketAddr;
        use std::sync::atomic::{AtomicUsize, Ordering};

        struct FakeResolver {
            calls: AtomicUsize,
            answers: Vec<Vec<SocketAddr>>,
        }
        impl HostResolver for FakeResolver {
            fn resolve_host(&self, _host: &str, _port: u16) -> std::io::Result<Vec<SocketAddr>> {
                let idx = self.calls.fetch_add(1, Ordering::SeqCst);
                let list = self.answers.get(idx).or_else(|| self.answers.last()).cloned().unwrap_or_default();
                Ok(list)
            }
        }

        // 1. Mixed public + private answer set MUST be refused
        let mixed = FakeResolver {
            calls: AtomicUsize::new(0),
            answers: vec![vec![
                "93.184.216.34:80".parse().unwrap(),
                "127.0.0.1:80".parse().unwrap(),
            ]],
        };
        let pub_pol = NetworkPolicy::default();
        let u = validate_and_normalize_url("http://mixed.example.test/").unwrap();
        assert!(resolve_and_validate_addrs(&u, &pub_pol, &mixed).is_err());

        // 2. Single-hop DNS pinning: lookup #1 returns local server, lookup #2 would return 169.254.169.254.
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let stop = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
        let stop_srv = stop.clone();
        let srv = std::thread::spawn(move || {
            while !stop_srv.load(Ordering::SeqCst) {
                if let Ok((mut s, _)) = listener.accept() {
                    let mut buf = [0u8; 1024];
                    let n = s.read(&mut buf).unwrap_or(0);
                    let req = String::from_utf8_lossy(&buf[..n]);
                    let resp = if req.starts_with("GET /ok ") {
                        let b = "<html><body><h1>Pinned</h1></body></html>";
                        format!("HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}", b.len(), b)
                    } else if req.starts_with("GET /rebind ") {
                        format!("HTTP/1.1 302 Found\r\nLocation: http://rebind.example.test:{}/step2\r\nContent-Length: 0\r\nConnection: close\r\n\r\n", port)
                    } else {
                        "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".to_string()
                    };
                    let _ = s.write_all(resp.as_bytes());
                }
            }
        });

        let mut test_pol = NetworkPolicy::default();
        test_pol.allow_loopback_test = true;
        test_pol.respect_robots = false;

        let pinned_resolver = FakeResolver {
            calls: AtomicUsize::new(0),
            answers: vec![
                vec![format!("127.0.0.1:{}", port).parse().unwrap()],
                vec![format!("169.254.169.254:{}", port).parse().unwrap()],
            ],
        };
        let ok_resp = fetch_url_raw_with_resolver(
            &format!("http://pinned.example.test:{}/ok", port),
            &test_pol,
            &pinned_resolver,
        )
        .unwrap();
        assert_eq!(ok_resp.status, 200);
        assert_eq!(pinned_resolver.calls.load(Ordering::SeqCst), 1);

        // 3. Rebinding on redirect hop: hop 2 rebinds to 169.254.169.254 -> REFUSED!
        let rebind_resolver = FakeResolver {
            calls: AtomicUsize::new(0),
            answers: vec![
                vec![format!("127.0.0.1:{}", port).parse().unwrap()],
                vec![format!("169.254.169.254:{}", port).parse().unwrap()],
            ],
        };
        let rebind_err = fetch_url_raw_with_resolver(
            &format!("http://rebind.example.test:{}/rebind", port),
            &test_pol,
            &rebind_resolver,
        );
        assert!(rebind_err.is_err(), "expected rebind to 169.254.169.254 on hop 2 to be refused");
        assert!(rebind_err.unwrap_err().contains("169.254.169.254"));

        // 4. Rebinding to 127.0.0.1 under default public-only policy -> REFUSED!
        let loopback_rebind = FakeResolver {
            calls: AtomicUsize::new(0),
            answers: vec![vec!["127.0.0.1:80".parse().unwrap()]],
        };
        let pub_err = fetch_url_raw_with_resolver("http://rebind-loopback.example.test/", &pub_pol, &loopback_rebind);
        assert!(pub_err.is_err());

        stop.store(true, Ordering::SeqCst);
        let _ = std::net::TcpStream::connect(format!("127.0.0.1:{}", port));
        let _ = srv.join();
    }

    #[test]
    fn test_sec_streaming_caps_oversized_gzip_bomb_and_slow_drip() {
        use flate2::write::GzEncoder;
        use flate2::Compression;

        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let stop = std::sync::Arc::new(std::sync::atomic::AtomicBool::new(false));
        let stop_srv = stop.clone();

        let mut gz = GzEncoder::new(Vec::new(), Compression::best());
        gz.write_all(&vec![b'A'; 65536]).unwrap();
        let gz_bomb = gz.finish().unwrap();
        assert!(gz_bomb.len() < 1024);

        let srv = std::thread::spawn(move || {
            while !stop_srv.load(std::sync::atomic::Ordering::SeqCst) {
                if let Ok((mut s, _)) = listener.accept() {
                    let mut buf = [0u8; 1024];
                    let n = s.read(&mut buf).unwrap_or(0);
                    let req = String::from_utf8_lossy(&buf[..n]);
                    if req.starts_with("GET /oversized ") {
                        let hdr = "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n";
                        let _ = s.write_all(hdr.as_bytes());
                        let _ = s.write_all(&vec![b'X'; 32768]);
                    } else if req.starts_with("GET /gzip-bomb ") {
                        let hdr = format!(
                            "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Encoding: gzip\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                            gz_bomb.len()
                        );
                        let _ = s.write_all(hdr.as_bytes());
                        let _ = s.write_all(&gz_bomb);
                    } else if req.starts_with("GET /slow-drip ") {
                        let hdr = "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n";
                        let _ = s.write_all(hdr.as_bytes());
                        for _ in 0..10 {
                            if s.write_all(b"0123456789abcdef").is_err() {
                                break;
                            }
                            let _ = s.flush();
                            std::thread::sleep(std::time::Duration::from_millis(120));
                        }
                    }
                }
            }
        });

        let mut pol = NetworkPolicy::default();
        pol.allow_loopback_test = true;
        pol.respect_robots = false;
        pol.max_input_bytes = 2048;
        pol.timeout_ms = 350;

        let e1 = transport::fetch_url_raw(&format!("http://127.0.0.1:{}/oversized", port), &pol);
        assert!(e1.is_err(), "expected oversized stream to be cut off");
        assert!(e1.unwrap_err().contains("max_input_bytes"));

        let e2 = transport::fetch_url_raw(&format!("http://127.0.0.1:{}/gzip-bomb", port), &pol);
        assert!(e2.is_err(), "expected gzip bomb to be cut off at decompressed cap");
        assert!(e2.unwrap_err().contains("max_input_bytes"));

        let t0 = Instant::now();
        let e3 = transport::fetch_url_raw(&format!("http://127.0.0.1:{}/slow-drip", port), &pol);
        assert!(e3.is_err(), "expected slow-drip body to be cut off by timeout");
        assert!(t0.elapsed().as_millis() < 1000, "slow-drip was not cut off promptly: {:?}", t0.elapsed());

        stop.store(true, std::sync::atomic::Ordering::SeqCst);
        let _ = std::net::TcpStream::connect(format!("127.0.0.1:{}", port));
        let _ = srv.join();
    }
}
