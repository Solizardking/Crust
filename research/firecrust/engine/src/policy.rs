use std::net::{IpAddr, Ipv4Addr, Ipv6Addr, ToSocketAddrs};
use url::Url;

const SECRET_QUERY_KEYS: &[&str] = &[
    "api_key",
    "apikey",
    "token",
    "access_token",
    "refresh_token",
    "secret",
    "password",
    "passwd",
    "auth",
    "authorization",
    "sig",
    "signature",
    "key",
    "session",
    "session_id",
    "jwt",
    "bearer",
    "x-api-key",
];

#[derive(Debug, Clone)]
pub struct NetworkPolicy {
    pub allow_loopback_test: bool,
    pub allow_proxy_range: bool,
    pub max_redirects: usize,
    pub max_input_bytes: u64,
    pub timeout_ms: u64,
    pub respect_robots: bool,
}

impl Default for NetworkPolicy {
    fn default() -> Self {
        Self {
            allow_loopback_test: false,
            allow_proxy_range: false,
            max_redirects: 5,
            max_input_bytes: 2 * 1024 * 1024, // 2 MiB default cap
            timeout_ms: 15_000,
            respect_robots: true,
        }
    }
}

/// Validate URL scheme, credentials, secret-bearing query params, and normalize fragment.
pub fn validate_and_normalize_url(raw: &str) -> Result<Url, String> {
    let mut url = Url::parse(raw.trim()).map_err(|e| format!("invalid URL: {}", e))?;
    match url.scheme() {
        "http" | "https" => {}
        other => return Err(format!("disallowed URL scheme: {}", other)),
    }
    if !url.username().is_empty() || url.password().is_some() {
        return Err("refused URL with embedded credentials".to_string());
    }
    if url.host_str().is_none() {
        return Err("URL missing host".to_string());
    }
    for (k, _) in url.query_pairs() {
        let kl = k.to_ascii_lowercase();
        if SECRET_QUERY_KEYS.iter().any(|&s| s == kl) {
            return Err(format!("refused URL containing secret-bearing query parameter '{}'", k));
        }
    }
    url.set_fragment(None);
    Ok(url)
}

pub fn is_public_ipv4(ip: Ipv4Addr) -> bool {
    let o = ip.octets();
    if ip.is_loopback()
        || ip.is_private()
        || ip.is_link_local()
        || ip.is_broadcast()
        || ip.is_documentation()
        || ip.is_unspecified()
        || ip.is_multicast()
    {
        return false;
    }
    // 100.64.0.0/10 (CGNAT / RFC 6598)
    if o[0] == 100 && (o[1] & 0b1100_0000) == 64 {
        return false;
    }
    // 0.0.0.0/8 ("this network")
    if o[0] == 0 {
        return false;
    }
    // 198.18.0.0/15 (benchmarking)
    if o[0] == 198 && (o[1] == 18 || o[1] == 19) {
        return false;
    }
    // 240.0.0.0/4 (reserved)
    if o[0] >= 240 {
        return false;
    }
    true
}

pub fn is_public_ipv6(ip: Ipv6Addr) -> bool {
    if let Some(v4) = ip.to_ipv4_mapped() {
        return is_public_ipv4(v4);
    }
    if ip.is_loopback() || ip.is_unspecified() || ip.is_multicast() {
        return false;
    }
    let segs = ip.segments();
    // Unique local fc00::/7
    if (segs[0] & 0xfe00) == 0xfc00 {
        return false;
    }
    // Link-local fe80::/10
    if (segs[0] & 0xffc0) == 0xfe80 {
        return false;
    }
    // Documentation 2001:db8::/32
    if segs[0] == 0x2001 && segs[1] == 0x0db8 {
        return false;
    }
    true
}

pub fn check_ip_allowed_with_proxy(ip: IpAddr, allow_loopback_test: bool, allow_proxy_range: bool) -> Result<(), String> {
    if allow_proxy_range {
        if let IpAddr::V4(v4) = ip {
            let o = v4.octets();
            if o[0] == 198 && (o[1] == 18 || o[1] == 19) {
                return Ok(());
            }
        }
    }
    check_ip_allowed(ip, allow_loopback_test)
}

pub fn check_ip_allowed(ip: IpAddr, allow_loopback_test: bool) -> Result<(), String> {
    if allow_loopback_test && ip.is_loopback() {
        return Ok(());
    }
    let ok = match ip {
        IpAddr::V4(v4) => is_public_ipv4(v4),
        IpAddr::V6(v6) => is_public_ipv6(v6),
    };
    if ok {
        Ok(())
    } else {
        Err(format!("refused non-public/reserved IP address: {}", ip))
    }
}

/// Resolve host DNS and validate every resolved IP against the policy (fail closed).
pub fn resolve_and_validate_host(url: &Url, policy: &NetworkPolicy) -> Result<Vec<IpAddr>, String> {
    let host = url.host_str().ok_or_else(|| "missing host".to_string())?;
    let port = url.port_or_known_default().unwrap_or(80);
    let addrs: Vec<IpAddr> = (host, port)
        .to_socket_addrs()
        .map_err(|e| format!("DNS resolution failed for {}: {}", host, e))?
        .map(|sa| sa.ip())
        .collect();
    if addrs.is_empty() {
        return Err(format!("DNS returned no addresses for {}", host));
    }
    for &ip in &addrs {
        check_ip_allowed_with_proxy(ip, policy.allow_loopback_test, policy.allow_proxy_range)?;
    }
    Ok(addrs)
}

/// Clean-room minimal robots.txt evaluator (User-agent: * and FireCrust, longest-match Allow/Disallow).
#[derive(Debug, Clone, Default)]
pub struct RobotsRules {
    pub rules: Vec<(bool, String)>, // (is_allow, path_prefix)
    pub crawl_delay_secs: Option<u64>,
}

impl RobotsRules {
    pub fn parse(body: &str) -> Self {
        let mut out = Self::default();
        let mut active = false;
        let mut saw_rule_in_group = false;

        for raw_line in body.lines() {
            let line = raw_line.split('#').next().unwrap_or("").trim();
            if line.is_empty() {
                continue;
            }
            let Some((k, v)) = line.split_once(':') else {
                continue;
            };
            let key = k.trim().to_ascii_lowercase();
            let val = v.trim();
            if key == "user-agent" {
                if saw_rule_in_group {
                    active = false;
                    saw_rule_in_group = false;
                }
                let ua = val.to_ascii_lowercase();
                if ua == "*" || ua.contains("firecrust") {
                    active = true;
                }
            } else if active {
                saw_rule_in_group = true;
                match key.as_str() {
                    "disallow" if !val.is_empty() => out.rules.push((false, val.to_string())),
                    "allow" if !val.is_empty() => out.rules.push((true, val.to_string())),
                    "crawl-delay" => {
                        if let Ok(secs) = val.parse::<u64>() {
                            out.crawl_delay_secs = Some(secs.min(60));
                        }
                    }
                    _ => {}
                }
            }
        }
        out
    }

    pub fn is_allowed(&self, path: &str) -> bool {
        let mut best_len: usize = 0;
        let mut allowed = true;
        for (is_allow, prefix) in &self.rules {
            if path.starts_with(prefix.as_str()) && prefix.len() >= best_len {
                if prefix.len() > best_len || *is_allow {
                    best_len = prefix.len();
                    allowed = *is_allow;
                }
            }
        }
        allowed
    }
}
