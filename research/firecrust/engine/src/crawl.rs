use crate::crust_kernel;
use crate::encoding::{decode_bytes, sha256_hex};
use crate::html::{extract_html, OutputFormat};
use crate::policy::{validate_and_normalize_url, NetworkPolicy};
use crate::receipt::{build_receipt, to_canonical_json_string, FireCrustReceipt};
use crate::transport::{fetch_robots, fetch_url_raw};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet, VecDeque};
use std::path::Path;
use url::Url;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ScrapeOutput {
    pub content: String,
    pub receipt: FireCrustReceipt,
    pub status_code: u16,
    pub elapsed_ms: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MapOutput {
    pub origin: String,
    pub urls: Vec<String>,
    pub count: usize,
    pub elapsed_ms: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CrawlPageEntry {
    pub url: String,
    pub depth: u64,
    pub status_code: u16,
    pub raw_bytes: u64,
    pub content_sha256: String,
    pub receipt_file: String,
    pub markdown_file: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CrawlManifest {
    pub schema: String,
    pub seed_url: String,
    pub pages_crawled: u64,
    pub total_bytes: u64,
    pub max_pages: u64,
    pub max_depth: u64,
    pub max_total_bytes: u64,
    pub pages: Vec<CrawlPageEntry>,
    pub refused: Vec<String>,
}

pub fn atomic_write(path: &Path, data: &[u8]) -> Result<(), String> {
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent).map_err(|e| format!("mkdir failed: {}", e))?;
    }
    let tmp = path.with_extension("tmp.firecrust");
    std::fs::write(&tmp, data).map_err(|e| format!("write temp failed: {}", e))?;
    std::fs::rename(&tmp, path).map_err(|e| format!("atomic rename failed: {}", e))?;
    Ok(())
}

pub fn scrape_url(
    raw_url: &str,
    format: OutputFormat,
    policy: &NetworkPolicy,
    max_output_bytes: u64,
) -> Result<ScrapeOutput, String> {
    let resp = fetch_url_raw(raw_url, policy)?;
    let decoded = decode_bytes(&resp.raw_bytes, resp.charset.as_deref(), policy.max_input_bytes)?;
    let extracted = extract_html(
        &decoded.decoded_utf8,
        format,
        Some(&resp.final_url),
        max_output_bytes,
    );
    let net_mode = if policy.allow_loopback_test {
        "loopback_test"
    } else {
        "public_only"
    };
    let fmt_name = match format {
        OutputFormat::Markdown => "markdown",
        OutputFormat::Text => "text",
    };
    let receipt = build_receipt(
        "live_scrape",
        Some(resp.requested_url),
        Some(resp.final_url),
        None,
        &resp.content_type,
        net_mode,
        policy.max_input_bytes,
        max_output_bytes,
        fmt_name,
        &decoded,
        &extracted,
    )?;
    Ok(ScrapeOutput {
        content: extracted.content,
        receipt,
        status_code: resp.status,
        elapsed_ms: resp.elapsed_ms,
    })
}

pub fn map_url(raw_url: &str, limit: usize, policy: &NetworkPolicy) -> Result<MapOutput, String> {
    let resp = fetch_url_raw(raw_url, policy)?;
    let origin_url = Url::parse(&resp.final_url).map_err(|e| e.to_string())?;
    let origin_host = origin_url.host_str().unwrap_or("").to_string();
    let origin_scheme = origin_url.scheme().to_string();
    let origin_port = origin_url.port_or_known_default();

    let decoded = decode_bytes(&resp.raw_bytes, resp.charset.as_deref(), policy.max_input_bytes)?;
    let extracted = extract_html(
        &decoded.decoded_utf8,
        OutputFormat::Markdown,
        Some(&resp.final_url),
        512 * 1024,
    );

    let mut set = BTreeSet::new();
    set.insert(resp.final_url.clone());
    for link in &extracted.links {
        if let Ok(u) = validate_and_normalize_url(&link.href) {
            if u.host_str() == Some(origin_host.as_str())
                && u.scheme() == origin_scheme
                && u.port_or_known_default() == origin_port
            {
                set.insert(u.to_string());
            }
        }
    }
    let urls: Vec<String> = set.into_iter().take(limit).collect();
    let count = urls.len();
    Ok(MapOutput {
        origin: format!("{}://{}", origin_scheme, origin_host),
        urls,
        count,
        elapsed_ms: resp.elapsed_ms,
    })
}

pub fn crawl_site(
    seed_url: &str,
    max_pages: u64,
    max_depth: u64,
    max_concurrency: u64,
    max_total_bytes: u64,
    max_output_bytes: u64,
    out_dir: &Path,
    policy: &NetworkPolicy,
) -> Result<CrawlManifest, String> {
    let seed = validate_and_normalize_url(seed_url)?;
    let origin_host = seed.host_str().unwrap_or("").to_string();
    let origin_scheme = seed.scheme().to_string();
    let origin_port = seed.port_or_known_default();

    let robots = if policy.respect_robots {
        fetch_robots(&seed, policy)
    } else {
        Default::default()
    };

    let mut per_page_policy = policy.clone();
    per_page_policy.respect_robots = false; // already checked with cached robots rules

    let mut queue: VecDeque<(String, u64)> = VecDeque::new();
    let mut seen: BTreeSet<String> = BTreeSet::new();
    queue.push_back((seed.to_string(), 0));
    seen.insert(seed.to_string());

    let mut pages_started: u64 = 0;
    let mut total_bytes: u64 = 0;
    let mut entries: BTreeMap<String, CrawlPageEntry> = BTreeMap::new();
    let mut refused: Vec<String> = Vec::new();

    std::fs::create_dir_all(out_dir).map_err(|e| format!("create out_dir failed: {}", e))?;

    while let Some((url_str, depth)) = queue.pop_front() {
        let can = crust_kernel::crawl_can_schedule(
            pages_started,
            max_pages,
            depth,
            max_depth,
            0,
            max_concurrency.max(1),
            total_bytes,
            max_total_bytes,
        )
        .unwrap_or(false);
        if !can {
            break;
        }

        if let Ok(u) = Url::parse(&url_str) {
            if policy.respect_robots && !robots.is_allowed(u.path()) {
                refused.push(format!("robots.txt disallowed: {}", url_str));
                continue;
            }
        }

        pages_started = crust_kernel::crawl_record_start(pages_started, max_pages)
            .unwrap_or(pages_started);

        match scrape_url(&url_str, OutputFormat::Markdown, &per_page_policy, max_output_bytes) {
            Ok(scraped) => {
                let raw_len = scraped.receipt.source.raw_bytes;
                let bcheck = crust_kernel::budget_check(total_bytes, raw_len, max_total_bytes)
                    .unwrap_or(2);
                if bcheck != 0 {
                    refused.push(format!("total byte budget exceeded on {}", url_str));
                    break;
                }
                total_bytes = crust_kernel::output_step(total_bytes, raw_len, max_total_bytes)
                    .unwrap_or(total_bytes);

                let slug = &sha256_hex(url_str.as_bytes())[..16];
                let md_name = format!("page_{}.md", slug);
                let rc_name = format!("page_{}.receipt.json", slug);
                atomic_write(&out_dir.join(&md_name), scraped.content.as_bytes())?;
                let rc_json = to_canonical_json_string(&scraped.receipt)?;
                atomic_write(&out_dir.join(&rc_name), rc_json.as_bytes())?;

                if depth < max_depth {
                    for link in &scraped.receipt.links {
                        if let Ok(u) = validate_and_normalize_url(&link.href) {
                            if u.host_str() == Some(origin_host.as_str())
                                && u.scheme() == origin_scheme
                                && u.port_or_known_default() == origin_port
                            {
                                let s = u.to_string();
                                if seen.insert(s.clone()) {
                                    queue.push_back((s, depth + 1));
                                }
                            }
                        }
                    }
                }

                entries.insert(
                    url_str.clone(),
                    CrawlPageEntry {
                        url: url_str,
                        depth,
                        status_code: scraped.status_code,
                        raw_bytes: raw_len,
                        content_sha256: scraped.receipt.output.content_sha256,
                        receipt_file: rc_name,
                        markdown_file: md_name,
                    },
                );
            }
            Err(e) => {
                refused.push(format!("{}: {}", url_str, e));
            }
        }
    }

    let pages: Vec<CrawlPageEntry> = entries.into_values().collect();
    refused.sort();
    let manifest = CrawlManifest {
        schema: "crust/firecrust/crawl-manifest/v1".to_string(),
        seed_url: seed.to_string(),
        pages_crawled: pages.len() as u64,
        total_bytes,
        max_pages,
        max_depth,
        max_total_bytes,
        pages,
        refused,
    };
    let manifest_json = to_canonical_json_string(&manifest)?;
    atomic_write(&out_dir.join("manifest.json"), manifest_json.as_bytes())?;
    Ok(manifest)
}
