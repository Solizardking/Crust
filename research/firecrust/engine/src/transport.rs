use crate::crust_kernel;
use crate::policy::{
    resolve_and_validate_addrs, validate_and_normalize_url, HostResolver, NetworkPolicy,
    RobotsRules, SystemResolver,
};
use std::io::{self, Read};
use std::net::SocketAddr;
use std::time::{Duration, Instant};
use url::Url;

pub const USER_AGENT: &str = "FireCrust/0.1.0 (+https://github.com/Solizardking/Crust)";

#[derive(Debug, Clone)]
pub struct FetchResponse {
    pub requested_url: String,
    pub final_url: String,
    pub status: u16,
    pub content_type: String,
    pub charset: Option<String>,
    pub raw_bytes: Vec<u8>,
    #[allow(dead_code)]
    pub redirects: Vec<String>,
    pub elapsed_ms: u64,
}

/// Single-hop pinned resolver passed to ureq so it connects ONLY to the pre-validated
/// SocketAddrs without ever re-invoking DNS (eliminates TOCTOU / DNS rebinding) while
/// preserving the original hostname for TLS SNI and the HTTP Host header.
struct PinnedResolver {
    expected_netloc: String,
    addrs: Vec<SocketAddr>,
}

impl ureq::Resolver for PinnedResolver {
    fn resolve(&self, netloc: &str) -> io::Result<Vec<SocketAddr>> {
        if !netloc.eq_ignore_ascii_case(&self.expected_netloc) {
            return Err(io::Error::new(
                io::ErrorKind::PermissionDenied,
                format!(
                    "pinned resolver refused unexpected netloc '{}' (expected '{}')",
                    netloc, self.expected_netloc
                ),
            ));
        }
        Ok(self.addrs.clone())
    }
}

fn parse_content_type(ct: &str) -> (String, Option<String>) {
    let mut parts = ct.split(';');
    let mime = parts
        .next()
        .unwrap_or("application/octet-stream")
        .trim()
        .to_ascii_lowercase();
    let mut charset = None;
    for p in parts {
        let p = p.trim();
        if let Some(rest) = p.strip_prefix("charset=").or_else(|| p.strip_prefix("CHARSET=")) {
            let cs = rest.trim_matches(|c| c == '"' || c == '\'').trim();
            if !cs.is_empty() {
                charset = Some(cs.to_ascii_lowercase());
            }
        }
    }
    (mime, charset)
}

pub fn fetch_robots_with_resolver(
    origin_url: &Url,
    policy: &NetworkPolicy,
    resolver: &dyn HostResolver,
) -> RobotsRules {
    let mut robots_url = origin_url.clone();
    robots_url.set_path("/robots.txt");
    robots_url.set_query(None);
    robots_url.set_fragment(None);
    let mut r_policy = policy.clone();
    r_policy.respect_robots = false;
    r_policy.max_input_bytes = 256 * 1024;
    match fetch_url_raw_with_resolver(robots_url.as_str(), &r_policy, resolver) {
        Ok(resp) if resp.status >= 200 && resp.status < 300 => {
            let text = String::from_utf8_lossy(&resp.raw_bytes);
            RobotsRules::parse(&text)
        }
        _ => RobotsRules::default(),
    }
}

pub fn fetch_robots(origin_url: &Url, policy: &NetworkPolicy) -> RobotsRules {
    fetch_robots_with_resolver(origin_url, policy, &SystemResolver)
}

/// Read response body in bounded 8 KiB chunks, enforcing BOTH byte cap (on decompressed bytes)
/// and wall-clock time cap while streaming.
fn read_bounded_stream<R: Read>(
    mut reader: R,
    max_bytes: u64,
    start: Instant,
    deadline: Duration,
) -> Result<Vec<u8>, String> {
    let mut out = Vec::new();
    let mut used: u64 = 0;
    let mut chunk = [0u8; 8192];

    loop {
        if start.elapsed() > deadline {
            return Err(format!(
                "response body exceeded wall-clock timeout ({} ms)",
                deadline.as_millis()
            ));
        }
        let n = match reader.read(&mut chunk) {
            Ok(0) => break,
            Ok(n) => n,
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) if e.kind() == io::ErrorKind::TimedOut || e.kind() == io::ErrorKind::WouldBlock => {
                return Err(format!(
                    "response body timed out while streaming ({} ms)",
                    deadline.as_millis()
                ));
            }
            Err(e) => return Err(format!("error reading response body: {}", e)),
        };

        if start.elapsed() > deadline {
            return Err(format!(
                "response body exceeded wall-clock timeout ({} ms)",
                deadline.as_millis()
            ));
        }

        let delta = n as u64;
        match crust_kernel::budget_check(used, delta, max_bytes) {
            Some(0) => {
                used = crust_kernel::output_step(used, delta, max_bytes).unwrap_or(used);
                out.extend_from_slice(&chunk[..n]);
            }
            _ => {
                return Err(format!(
                    "response body exceeded max_input_bytes ({}) while streaming",
                    max_bytes
                ));
            }
        }
    }
    Ok(out)
}

pub fn fetch_url_raw(raw_url: &str, policy: &NetworkPolicy) -> Result<FetchResponse, String> {
    fetch_url_raw_with_resolver(raw_url, policy, &SystemResolver)
}

/// Bounded HTTP/HTTPS fetch with single-resolve IP pinning per hop and streaming byte/time caps.
pub fn fetch_url_raw_with_resolver(
    raw_url: &str,
    policy: &NetworkPolicy,
    resolver: &dyn HostResolver,
) -> Result<FetchResponse, String> {
    let start = Instant::now();
    let deadline = Duration::from_millis(policy.timeout_ms);
    let mut current = validate_and_normalize_url(raw_url)?;
    let requested = current.to_string();
    let mut redirects = Vec::new();

    if policy.respect_robots {
        let rules = fetch_robots_with_resolver(&current, policy, resolver);
        if !rules.is_allowed(current.path()) {
            return Err(format!("refused by robots.txt for path '{}'", current.path()));
        }
    }

    for hop in 0..=policy.max_redirects {
        if start.elapsed() > deadline {
            return Err(format!("request exceeded timeout ({} ms)", policy.timeout_ms));
        }

        // 1. Resolve ONCE and validate EVERY returned IP (rejects mixed sets).
        let pinned_addrs = resolve_and_validate_addrs(&current, policy, resolver)?;
        let host = current.host_str().ok_or_else(|| "missing host".to_string())?;
        let port = current.port_or_known_default().unwrap_or(80);
        let expected_netloc = format!("{}:{}", host, port);

        // 2. Build a single-hop ureq Agent pinned to ONLY those validated SocketAddrs.
        //    SNI and HTTP Host remain current's hostname; DNS is never queried again for this hop.
        let remaining = deadline.saturating_sub(start.elapsed()).max(Duration::from_millis(1));
        let agent = ureq::AgentBuilder::new()
            .redirects(0)
            .timeout(remaining)
            .timeout_read(remaining)
            .user_agent(USER_AGENT)
            .resolver(PinnedResolver {
                expected_netloc,
                addrs: pinned_addrs,
            })
            .build();

        let resp_res = agent.get(current.as_str()).call();
        let resp = match resp_res {
            Ok(r) => r,
            Err(ureq::Error::Status(_code, r)) => r,
            Err(ureq::Error::Transport(t)) => {
                return Err(format!("transport error fetching {}: {}", current, t));
            }
        };

        let status = resp.status();
        if matches!(status, 301 | 302 | 303 | 307 | 308) {
            if hop >= policy.max_redirects {
                return Err(format!("exceeded max_redirects ({})", policy.max_redirects));
            }
            let loc = resp
                .header("location")
                .ok_or_else(|| format!("redirect {} missing Location header", status))?;
            let next_url = current
                .join(loc)
                .map_err(|e| format!("invalid redirect Location '{}': {}", loc, e))?;
            let validated = validate_and_normalize_url(next_url.as_str())?;
            redirects.push(format!("{} -> {}", status, validated));
            current = validated;
            continue;
        }

        let ct_header = resp.header("content-type").unwrap_or("text/html");
        let (mime, charset) = parse_content_type(ct_header);

        if let Some(cl) = resp.header("content-length") {
            if let Ok(len) = cl.trim().parse::<u64>() {
                if len > policy.max_input_bytes {
                    return Err(format!(
                        "refused response with Content-Length {} > max_input_bytes {}",
                        len, policy.max_input_bytes
                    ));
                }
            }
        }

        let buf = read_bounded_stream(resp.into_reader(), policy.max_input_bytes, start, deadline)?;

        return Ok(FetchResponse {
            requested_url: requested,
            final_url: current.to_string(),
            status,
            content_type: mime,
            charset,
            raw_bytes: buf,
            redirects,
            elapsed_ms: start.elapsed().as_millis() as u64,
        });
    }

    Err("redirect loop terminated without response".to_string())
}
