use crate::policy::{resolve_and_validate_host, validate_and_normalize_url, NetworkPolicy, RobotsRules};
use std::io::Read;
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

pub fn fetch_robots(origin_url: &Url, policy: &NetworkPolicy) -> RobotsRules {
    let mut robots_url = origin_url.clone();
    robots_url.set_path("/robots.txt");
    robots_url.set_query(None);
    robots_url.set_fragment(None);
    let mut r_policy = policy.clone();
    r_policy.respect_robots = false;
    r_policy.max_input_bytes = 256 * 1024;
    match fetch_url_raw(robots_url.as_str(), &r_policy) {
        Ok(resp) if resp.status >= 200 && resp.status < 300 => {
            let text = String::from_utf8_lossy(&resp.raw_bytes);
            RobotsRules::parse(&text)
        }
        _ => RobotsRules::default(),
    }
}

/// Bounded HTTP/HTTPS fetch with post-DNS IP checks at every redirect hop.
pub fn fetch_url_raw(raw_url: &str, policy: &NetworkPolicy) -> Result<FetchResponse, String> {
    let start = Instant::now();
    let mut current = validate_and_normalize_url(raw_url)?;
    let requested = current.to_string();
    let mut redirects = Vec::new();

    if policy.respect_robots {
        let rules = fetch_robots(&current, policy);
        if !rules.is_allowed(current.path()) {
            return Err(format!("refused by robots.txt for path '{}'", current.path()));
        }
    }

    let agent = ureq::AgentBuilder::new()
        .redirects(0)
        .timeout(Duration::from_millis(policy.timeout_ms))
        .user_agent(USER_AGENT)
        .build();

    for hop in 0..=policy.max_redirects {
        // Post-DNS IP policy check BEFORE connecting on every hop!
        let _ips = resolve_and_validate_host(&current, policy)?;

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

        // Enforce Content-Length early refusal if declared over limit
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

        // Bounded streaming read (+1 byte sentinel to detect overflow/decompression bomb)
        let mut reader = resp.into_reader().take(policy.max_input_bytes + 1);
        let mut buf = Vec::new();
        reader
            .read_to_end(&mut buf)
            .map_err(|e| format!("error reading response body: {}", e))?;
        if (buf.len() as u64) > policy.max_input_bytes {
            return Err(format!(
                "response body exceeded max_input_bytes ({})",
                policy.max_input_bytes
            ));
        }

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
