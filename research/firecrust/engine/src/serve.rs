use crate::crawl::{map_url, scrape_url};
use crate::encoding::decode_bytes;
use crate::html::{extract_html, OutputFormat};
use crate::policy::NetworkPolicy;
use crate::receipt::build_receipt;
use serde::Deserialize;
use serde_json::json;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};

const MAX_REQ_BODY: usize = 2 * 1024 * 1024;

#[derive(Deserialize)]
struct ExtractReq {
    html: String,
    format: Option<String>,
    base_url: Option<String>,
}

#[derive(Deserialize)]
struct ScrapeReq {
    url: String,
    formats: Option<Vec<String>>,
}

#[derive(Deserialize)]
struct MapReq {
    url: String,
    limit: Option<usize>,
}

fn send_json(stream: &mut TcpStream, status: u16, reason: &str, body: &serde_json::Value) {
    let payload = serde_json::to_string(body).unwrap_or_else(|_| "{}".to_string());
    let resp = format!(
        "HTTP/1.1 {} {}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        status,
        reason,
        payload.len(),
        payload
    );
    let _ = stream.write_all(resp.as_bytes());
    let _ = stream.flush();
}

fn is_allowed_host_header(host: &str) -> bool {
    let h = host.split(':').next().unwrap_or("").trim().to_ascii_lowercase();
    h == "127.0.0.1" || h == "localhost" || h == "[::1]" || h == "::1"
}

fn handle_client(mut stream: TcpStream, policy: &NetworkPolicy) {
    let _ = stream.set_read_timeout(Some(std::time::Duration::from_secs(10)));
    let mut reader = BufReader::new(stream.try_clone().unwrap());
    let mut request_line = String::new();
    if reader.read_line(&mut request_line).is_err() || request_line.trim().is_empty() {
        return;
    }
    let parts: Vec<&str> = request_line.split_whitespace().collect();
    if parts.len() < 2 {
        send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": "malformed request line"}));
        return;
    }
    let method = parts[0];
    let path = parts[1];

    let mut content_length: usize = 0;
    let mut host_header: Option<String> = None;
    loop {
        let mut line = String::new();
        if reader.read_line(&mut line).is_err() || line == "\r\n" || line == "\n" || line.is_empty() {
            break;
        }
        if let Some((k, v)) = line.split_once(':') {
            let kl = k.trim().to_ascii_lowercase();
            let val = v.trim().to_string();
            if kl == "content-length" {
                content_length = val.parse().unwrap_or(0);
            } else if kl == "host" {
                host_header = Some(val);
            }
        }
    }

    // DNS-rebinding protection: require loopback Host header
    if let Some(ref h) = host_header {
        if !is_allowed_host_header(h) {
            send_json(&mut stream, 403, "Forbidden", &json!({"success": false, "error": "disallowed Host header"}));
            return;
        }
    }

    if content_length > MAX_REQ_BODY {
        send_json(&mut stream, 413, "Payload Too Large", &json!({"success": false, "error": "request body exceeds limit"}));
        return;
    }

    let mut body = vec![0u8; content_length];
    if content_length > 0 && reader.read_exact(&mut body).is_err() {
        send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": "incomplete body"}));
        return;
    }

    match (method, path) {
        ("GET", "/health") => {
            send_json(&mut stream, 200, "OK", &json!({
                "status": "ok",
                "engine": "firecrust",
                "version": env!("CARGO_PKG_VERSION"),
                "mode": if policy.allow_loopback_test { "loopback_test" } else { "public_only" },
                "supported_endpoints": ["/health", "/v1/extract", "/v1/scrape", "/v1/map"]
            }));
        }
        ("POST", "/v1/extract") => {
            let req: ExtractReq = match serde_json::from_slice(&body) {
                Ok(r) => r,
                Err(e) => {
                    send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": e.to_string()}));
                    return;
                }
            };
            let fmt = match req.format.as_deref().unwrap_or("markdown") {
                "markdown" => OutputFormat::Markdown,
                "text" => OutputFormat::Text,
                other => {
                    send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": format!("unsupported format '{}'; supported: markdown, text", other)}));
                    return;
                }
            };
            match decode_bytes(req.html.as_bytes(), None, policy.max_input_bytes) {
                Ok(decoded) => {
                    let extracted = extract_html(&decoded.decoded_utf8, fmt, req.base_url.as_deref(), 512 * 1024);
                    let fmt_str = if fmt == OutputFormat::Markdown { "markdown" } else { "text" };
                    match build_receipt("loopback_api_extract", None, None, None, "text/html", "off", policy.max_input_bytes, 512 * 1024, fmt_str, &decoded, &extracted) {
                        Ok(receipt) => send_json(&mut stream, 200, "OK", &json!({"success": true, "data": {"markdown": extracted.content, "receipt": receipt}})),
                        Err(e) => send_json(&mut stream, 500, "Internal Server Error", &json!({"success": false, "error": e})),
                    }
                }
                Err(e) => send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": e})),
            }
        }
        ("POST", "/v1/scrape") => {
            let req: ScrapeReq = match serde_json::from_slice(&body) {
                Ok(r) => r,
                Err(e) => {
                    send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": e.to_string()}));
                    return;
                }
            };
            let fmt = if let Some(ref fmts) = req.formats {
                if fmts.iter().any(|f| f != "markdown" && f != "text") {
                    send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": "unsupported format requested; supported: markdown, text"}));
                    return;
                }
                if fmts.iter().any(|f| f == "text") && !fmts.iter().any(|f| f == "markdown") {
                    OutputFormat::Text
                } else {
                    OutputFormat::Markdown
                }
            } else {
                OutputFormat::Markdown
            };
            match scrape_url(&req.url, fmt, policy, 512 * 1024) {
                Ok(out) => send_json(&mut stream, 200, "OK", &json!({
                    "success": true,
                    "data": {
                        "markdown": out.content,
                        "metadata": {
                            "title": out.receipt.output.title,
                            "sourceURL": out.receipt.source.final_url,
                            "statusCode": out.status_code
                        },
                        "receipt": out.receipt
                    }
                })),
                Err(e) => send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": e})),
            }
        }
        ("POST", "/v1/map") => {
            let req: MapReq = match serde_json::from_slice(&body) {
                Ok(r) => r,
                Err(e) => {
                    send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": e.to_string()}));
                    return;
                }
            };
            let limit = req.limit.unwrap_or(50).min(500);
            match map_url(&req.url, limit, policy) {
                Ok(out) => send_json(&mut stream, 200, "OK", &json!({"success": true, "links": out.urls, "count": out.count})),
                Err(e) => send_json(&mut stream, 400, "Bad Request", &json!({"success": false, "error": e})),
            }
        }
        _ => {
            send_json(&mut stream, 404, "Not Found", &json!({"success": false, "error": "endpoint not found"}));
        }
    }
}

pub fn run_server(host: &str, port: u16, policy: NetworkPolicy) -> Result<(), String> {
    if host != "127.0.0.1" && host != "::1" && host != "localhost" {
        return Err(format!("refused non-loopback bind host '{}' (loopback-only by default)", host));
    }
    let addr = format!("{}:{}", host, port);
    let listener = TcpListener::bind(&addr).map_err(|e| format!("bind {} failed: {}", addr, e))?;
    eprintln!("firecrust serve listening on http://{}", addr);
    for stream in listener.incoming() {
        if let Ok(s) = stream {
            let p = policy.clone();
            std::thread::spawn(move || handle_client(s, &p));
        }
    }
    Ok(())
}
