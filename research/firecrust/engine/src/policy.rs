use std::io;
use std::net::{IpAddr, Ipv4Addr, Ipv6Addr, SocketAddr, ToSocketAddrs};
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

/// Pluggable DNS resolver trait for single-resolve pinning and deterministic rebinding tests.
pub trait HostResolver: Send + Sync {
    fn resolve_host(&self, host: &str, port: u16) -> io::Result<Vec<SocketAddr>>;
}

/// Default OS DNS resolver.
pub struct SystemResolver;

impl HostResolver for SystemResolver {
    fn resolve_host(&self, host: &str, port: u16) -> io::Result<Vec<SocketAddr>> {
        (host, port).to_socket_addrs().map(|iter| iter.collect())
    }
}

/// Extract raw authority host substring BEFORE Url::parse normalizes decimal/octal/hex/shorthand IPs.
fn extract_raw_host(raw: &str) -> Option<&str> {
    let trimmed = raw.trim();
    let after_scheme = trimmed.split_once("://")?.1;
    let authority = after_scheme
        .split(['/', '?', '#'])
        .next()
        .unwrap_or(after_scheme);
    let host_port = authority.rsplit_once('@').map(|(_, hp)| hp).unwrap_or(authority);
    if host_port.starts_with('[') {
        let end = host_port.find(']')?;
        Some(&host_port[1..end])
    } else {
        Some(host_port.split(':').next().unwrap_or(host_port))
    }
}

/// Reject decimal, octal, hex, or shorthand IPv4 literals (e.g. 2130706433, 0x7f000001, 0177.0.0.1, 127.1).
fn check_no_noncanonical_ip_literal(raw_host: &str) -> Result<(), String> {
    let h = raw_host.trim().trim_end_matches('.');
    if h.is_empty() {
        return Err("URL missing host".to_string());
    }
    if h.contains(':') {
        return Ok(());
    }

    let labels: Vec<&str> = h.split('.').collect();
    let all_numeric = labels.iter().all(|lbl| {
        if lbl.is_empty() {
            return false;
        }
        if let Some(hex) = lbl.strip_prefix("0x").or_else(|| lbl.strip_prefix("0X")) {
            !hex.is_empty() && hex.bytes().all(|b| b.is_ascii_hexdigit())
        } else {
            lbl.bytes().all(|b| b.is_ascii_digit())
        }
    });

    if all_numeric {
        if labels.len() != 4 {
            return Err(format!("refused non-canonical IP literal host '{}'", raw_host));
        }
        for lbl in &labels {
            if lbl.starts_with("0x") || lbl.starts_with("0X") {
                return Err(format!("refused hex IP literal host '{}'", raw_host));
            }
            if lbl.len() > 1 && lbl.starts_with('0') {
                return Err(format!("refused octal/leading-zero IP literal host '{}'", raw_host));
            }
            if lbl.parse::<u8>().is_err() {
                return Err(format!("refused invalid numeric IP literal host '{}'", raw_host));
            }
        }
    }
    Ok(())
}

/// Validate URL scheme, raw host literal form, credentials, secret-bearing query params, and strip fragment.
pub fn validate_and_normalize_url(raw: &str) -> Result<Url, String> {
    if let Some(raw_host) = extract_raw_host(raw) {
        check_no_noncanonical_ip_literal(raw_host)?;
    }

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
    if o[0] == 0 {
        return false;
    }
    if o[0] == 100 && (o[1] & 0b1100_0000) == 64 {
        return false;
    }
    if o[0] == 169 && o[1] == 254 {
        return false;
    }
    if o[0] == 192 && o[1] == 0 && o[2] == 0 {
        return false;
    }
    if o[0] == 198 && (o[1] == 18 || o[1] == 19) {
        return false;
    }
    if o[0] >= 240 {
        return false;
    }
    true
}

pub fn is_public_ipv6(ip: Ipv6Addr) -> bool {
    let segs = ip.segments();

    if ip.is_loopback() || ip.is_unspecified() || ip.is_multicast() {
        return false;
    }
    // Reject IPv4-mapped IPv6 (::ffff:0:0/96) outright
    if ip.to_ipv4_mapped().is_some() {
        return false;
    }
    // Reject deprecated IPv4-compatible IPv6 (::0:0/96)
    if segs[0] == 0 && segs[1] == 0 && segs[2] == 0 && segs[3] == 0 && segs[4] == 0 && segs[5] == 0 {
        return false;
    }
    // Reject NAT64 well-known prefix (64:ff9b::/96) and local-use (64:ff9b:1::/48)
    if segs[0] == 0x0064 && segs[1] == 0xff9b {
        return false;
    }
    // Reject discard-only (100::/64)
    if segs[0] == 0x0100 && segs[1] == 0 && segs[2] == 0 && segs[3] == 0 {
        return false;
    }
    // Reject 6to4 (2002::/16)
    if segs[0] == 0x2002 {
        return false;
    }
    // Reject documentation (2001:db8::/32)
    if segs[0] == 0x2001 && segs[1] == 0x0db8 {
        return false;
    }
    // Reject unique local (fc00::/7)
    if (segs[0] & 0xfe00) == 0xfc00 {
        return false;
    }
    // Reject link-local (fe80::/10)
    if (segs[0] & 0xffc0) == 0xfe80 {
        return false;
    }
    true
}

pub fn check_ip_allowed_with_proxy(
    ip: IpAddr,
    allow_loopback_test: bool,
    allow_proxy_range: bool,
) -> Result<(), String> {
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

/// Resolve host ONCE via resolver, validate EVERY returned IP (rejecting any mixed
/// public/private answer set), and return the exact pinned SocketAddrs to connect to.
pub fn resolve_and_validate_addrs(
    url: &Url,
    policy: &NetworkPolicy,
    resolver: &dyn HostResolver,
) -> Result<Vec<SocketAddr>, String> {
    let host = url.host_str().ok_or_else(|| "missing host".to_string())?;
    let port = url.port_or_known_default().unwrap_or(80);
    let clean_host = host.trim_start_matches('[').trim_end_matches(']');
    let addrs = resolver
        .resolve_host(clean_host, port)
        .map_err(|e| format!("DNS resolution failed for {}: {}", host, e))?;
    if addrs.is_empty() {
        return Err(format!("DNS returned no addresses for {}", host));
    }
    for sa in &addrs {
        check_ip_allowed_with_proxy(sa.ip(), policy.allow_loopback_test, policy.allow_proxy_range)?;
    }
    Ok(addrs)
}

/// Convenience wrapper using the OS resolver.
pub fn resolve_and_validate_host(url: &Url, policy: &NetworkPolicy) -> Result<Vec<IpAddr>, String> {
    let addrs = resolve_and_validate_addrs(url, policy, &SystemResolver)?;
    Ok(addrs.into_iter().map(|sa| sa.ip()).collect())
}

/// Clean-room minimal robots.txt evaluator (User-agent: * and FireCrust, longest-match Allow/Disallow).
#[derive(Debug, Clone, Default)]
pub struct RobotsRules {
    pub rules: Vec<(bool, String)>,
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
