use crate::policy::{resolve_and_validate_host, validate_and_normalize_url, NetworkPolicy};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::time::{Duration, Instant};

const FIRECRAWL_V2_SCRAPE_URL: &str = "https://api.firecrawl.dev/v2/scrape";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FirecrawlScrapeResult {
    pub url: String,
    pub markdown: String,
    pub title: Option<String>,
    pub status_code: Option<u64>,
    pub elapsed_ms: u64,
}

/// Strictly opt-in Firecrawl API v2 comparator/fallback call.
/// Never called by default; reads FIRECRAWL_API_KEY only from env and never logs or persists it.
/// Validates the target URL with FireCrust's public-only policy before sending to Firecrawl.
pub fn firecrawl_v2_scrape(raw_url: &str, allow_proxy_range: bool) -> Result<FirecrawlScrapeResult, String> {
    let api_key = std::env::var("FIRECRAWL_API_KEY")
        .map_err(|_| "FIRECRAWL_API_KEY env var is not set (Firecrawl comparator is opt-in)".to_string())?;
    if api_key.trim().is_empty() {
        return Err("FIRECRAWL_API_KEY is empty".to_string());
    }

    let validated = validate_and_normalize_url(raw_url)?;
    let mut public_policy = NetworkPolicy::default();
    public_policy.allow_proxy_range = allow_proxy_range;
    let _ = resolve_and_validate_host(&validated, &public_policy)?;

    let start = Instant::now();
    let agent = ureq::AgentBuilder::new()
        .timeout(Duration::from_secs(30))
        .build();

    let payload = json!({
        "url": validated.as_str(),
        "formats": ["markdown"]
    });

    let resp = agent
        .post(FIRECRAWL_V2_SCRAPE_URL)
        .set("Authorization", &format!("Bearer {}", api_key.trim()))
        .set("Content-Type", "application/json")
        .send_string(&payload.to_string())
        .map_err(|e| format!("Firecrawl v2 API request failed: {}", e))?;

    let body_str = resp
        .into_string()
        .map_err(|e| format!("Firecrawl v2 response read failed: {}", e))?;
    let val: Value = serde_json::from_str(&body_str)
        .map_err(|e| format!("Firecrawl v2 JSON decode failed: {}", e))?;

    if !val.get("success").and_then(|v| v.as_bool()).unwrap_or(false) {
        let msg = val.get("error").and_then(|v| v.as_str()).unwrap_or("unknown Firecrawl error");
        return Err(format!("Firecrawl v2 returned error: {}", msg));
    }

    let data = val.get("data").unwrap_or(&Value::Null);
    let markdown = data
        .get("markdown")
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .to_string();
    let meta = data.get("metadata").unwrap_or(&Value::Null);
    let title = meta.get("title").and_then(|v| v.as_str()).map(|s| s.to_string());
    let status_code = meta.get("statusCode").and_then(|v| v.as_u64());

    Ok(FirecrawlScrapeResult {
        url: validated.to_string(),
        markdown,
        title,
        status_code,
        elapsed_ms: start.elapsed().as_millis() as u64,
    })
}
