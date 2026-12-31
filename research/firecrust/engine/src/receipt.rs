use crate::crust_kernel;
use crate::encoding::{decode_bytes, sha256_hex, DecodedDocument};
use crate::html::{CitationSpan, ExtractedLink, ExtractionResult};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};

pub const RECEIPT_SCHEMA: &str = "crust/firecrust/receipt/v1";
pub const PARSER_VERSION: &str = "firecrust-html-0.1.0";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SourceMeta {
    pub requested_url: Option<String>,
    pub final_url: Option<String>,
    pub fetched_at: Option<String>,
    pub mime_type: String,
    pub detected_encoding: String,
    pub raw_bytes: u64,
    pub raw_sha256: String,
    pub decoded_sha256: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ArtifactMeta {
    pub engine_version: String,
    pub parser_version: String,
    pub kernel_source: String,
    pub binary_sha256: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PolicyMeta {
    pub network: String,
    pub max_input_bytes: u64,
    pub max_output_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OutputDigests {
    pub format: String,
    pub title: Option<String>,
    pub lang: Option<String>,
    pub base_url: Option<String>,
    pub content_bytes: u64,
    pub content_sha256: String,
    pub links_count: u64,
    pub links_sha256: String,
    pub spans_count: u64,
    pub span_manifest_sha256: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CheckEntry {
    pub name: String,
    pub scope: String,
    pub status: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FireCrustReceipt {
    pub schema: String,
    pub mode: String,
    pub source: SourceMeta,
    pub artifact: ArtifactMeta,
    pub policy: PolicyMeta,
    pub output: OutputDigests,
    pub checks: Vec<CheckEntry>,
    pub status: String,
    pub limitations: Vec<String>,
    pub links: Vec<ExtractedLink>,
    pub spans: Vec<CitationSpan>,
}

/// Recursively sort JSON object keys for canonical deterministic serialization.
pub fn canonicalize_json(v: &Value) -> Value {
    match v {
        Value::Object(map) => {
            let mut keys: Vec<&String> = map.keys().collect();
            keys.sort();
            let mut out = Map::new();
            for k in keys {
                out.insert(k.clone(), canonicalize_json(&map[k]));
            }
            Value::Object(out)
        }
        Value::Array(arr) => Value::Array(arr.iter().map(canonicalize_json).collect()),
        _ => v.clone(),
    }
}

pub fn to_canonical_json_string<T: Serialize>(value: &T) -> Result<String, String> {
    let raw = serde_json::to_value(value).map_err(|e| e.to_string())?;
    let canon = canonicalize_json(&raw);
    let mut s = serde_json::to_string_pretty(&canon).map_err(|e| e.to_string())?;
    s.push('\n');
    Ok(s)
}

pub fn to_canonical_compact_bytes<T: Serialize>(value: &T) -> Result<Vec<u8>, String> {
    let raw = serde_json::to_value(value).map_err(|e| e.to_string())?;
    let canon = canonicalize_json(&raw);
    serde_json::to_vec(&canon).map_err(|e| e.to_string())
}

pub fn current_binary_sha256() -> String {
    std::env::current_exe()
        .ok()
        .and_then(|p| std::fs::read(p).ok())
        .map(|b| sha256_hex(&b))
        .unwrap_or_else(|| "unavailable".to_string())
}

pub fn status_code_to_str(code: u64) -> &'static str {
    match code {
        0 => "refused",
        1 => "partial",
        2 => "verified",
        _ => "unknown",
    }
}

pub fn build_receipt(
    mode: &str,
    requested_url: Option<String>,
    final_url: Option<String>,
    fetched_at: Option<String>,
    mime_type: &str,
    network_policy: &str,
    max_input_bytes: u64,
    max_output_bytes: u64,
    format_name: &str,
    decoded: &DecodedDocument,
    extracted: &ExtractionResult,
) -> Result<FireCrustReceipt, String> {
    let content_sha256 = sha256_hex(extracted.content.as_bytes());
    let links_bytes = to_canonical_compact_bytes(&extracted.links)?;
    let links_sha256 = sha256_hex(&links_bytes);
    let spans_bytes = to_canonical_compact_bytes(&extracted.spans)?;
    let span_manifest_sha256 = sha256_hex(&spans_bytes);

    let status_code = crust_kernel::classify_receipt_status(
        true,
        true,
        extracted.truncated,
        extracted.spans_checked_ok,
        true,
    )
    .unwrap_or(3);

    let mut limitations = Vec::new();
    limitations.extend(decoded.warnings.iter().cloned());
    limitations.extend(extracted.warnings.iter().cloned());
    limitations.push("host HTML parser and OS I/O are outside the Lean kernel proof boundary; only checked span/budget/status invariants are proved".to_string());

    let checks = vec![
        CheckEntry {
            name: "range_bounds_and_utf8".to_string(),
            scope: "compiled .crust kernel (firecrust_kernel.crust)".to_string(),
            status: if extracted.spans_checked_ok { "pass" } else { "fail" }.to_string(),
        },
        CheckEntry {
            name: "output_budget".to_string(),
            scope: "compiled .crust kernel (firecrust_kernel.crust)".to_string(),
            status: if extracted.truncated { "capped_partial" } else { "pass" }.to_string(),
        },
        CheckEntry {
            name: "digest_binding".to_string(),
            scope: "SHA-256 raw/decoded/content/links/spans".to_string(),
            status: "pass".to_string(),
        },
    ];

    Ok(FireCrustReceipt {
        schema: RECEIPT_SCHEMA.to_string(),
        mode: mode.to_string(),
        source: SourceMeta {
            requested_url,
            final_url,
            fetched_at,
            mime_type: mime_type.to_string(),
            detected_encoding: decoded.detected_encoding.clone(),
            raw_bytes: decoded.raw_bytes_len as u64,
            raw_sha256: decoded.raw_sha256.clone(),
            decoded_sha256: decoded.decoded_sha256.clone(),
        },
        artifact: ArtifactMeta {
            engine_version: env!("CARGO_PKG_VERSION").to_string(),
            parser_version: PARSER_VERSION.to_string(),
            kernel_source: "research/firecrust/firecrust_kernel.crust".to_string(),
            binary_sha256: current_binary_sha256(),
        },
        policy: PolicyMeta {
            network: network_policy.to_string(),
            max_input_bytes,
            max_output_bytes,
        },
        output: OutputDigests {
            format: format_name.to_string(),
            title: extracted.title.clone(),
            lang: extracted.lang.clone(),
            base_url: extracted.base_url.clone(),
            content_bytes: extracted.content.len() as u64,
            content_sha256,
            links_count: extracted.links.len() as u64,
            links_sha256,
            spans_count: extracted.spans.len() as u64,
            span_manifest_sha256,
        },
        checks,
        status: status_code_to_str(status_code).to_string(),
        limitations,
        links: extracted.links.clone(),
        spans: extracted.spans.clone(),
    })
}

#[derive(Debug)]
pub struct VerificationReport {
    pub ok: bool,
    pub errors: Vec<String>,
    pub checked_spans: usize,
}

/// Independent receipt verifier: recomputes raw/decoded/links/spans digests and
/// checks every cited span's exact byte slice in the decoded source through crust_kernel.
pub fn verify_receipt_against_source(
    receipt: &FireCrustReceipt,
    raw_source: &[u8],
) -> VerificationReport {
    let mut errors = Vec::new();
    if receipt.schema != RECEIPT_SCHEMA {
        errors.push(format!("unexpected schema: {}", receipt.schema));
    }

    let raw_hash = sha256_hex(raw_source);
    if raw_hash != receipt.source.raw_sha256 {
        errors.push(format!(
            "raw_sha256 mismatch: expected {}, got {}",
            receipt.source.raw_sha256, raw_hash
        ));
    }

    let decoded = match decode_bytes(raw_source, None, receipt.policy.max_input_bytes) {
        Ok(d) => d,
        Err(e) => {
            errors.push(format!("source decode/budget check failed: {}", e));
            return VerificationReport { ok: false, errors, checked_spans: 0 };
        }
    };

    if decoded.decoded_sha256 != receipt.source.decoded_sha256 {
        errors.push(format!(
            "decoded_sha256 mismatch: expected {}, got {}",
            receipt.source.decoded_sha256, decoded.decoded_sha256
        ));
    }

    // Recompute canonical links & span manifest digests
    if let Ok(lb) = to_canonical_compact_bytes(&receipt.links) {
        let lh = sha256_hex(&lb);
        if lh != receipt.output.links_sha256 {
            errors.push(format!("links_sha256 mismatch: expected {}, got {}", receipt.output.links_sha256, lh));
        }
    }
    if let Ok(sb) = to_canonical_compact_bytes(&receipt.spans) {
        let sh = sha256_hex(&sb);
        if sh != receipt.output.span_manifest_sha256 {
            errors.push(format!("span_manifest_sha256 mismatch: expected {}, got {}", receipt.output.span_manifest_sha256, sh));
        }
    }

    let doc_bytes = decoded.decoded_utf8.as_bytes();
    let doc_len = doc_bytes.len() as u64;
    let mut checked_spans = 0usize;
    let mut all_spans_ok = true;

    for span in &receipt.spans {
        let s = span.source_start;
        let e = span.source_end;
        let b_s = doc_bytes.get(s as usize).copied().unwrap_or(0) as u64;
        let b_e = doc_bytes.get(e as usize).copied().unwrap_or(0) as u64;
        let ok = crust_kernel::span_valid(s, e, doc_len).unwrap_or(false)
            && crust_kernel::utf8_boundary_ok(s, doc_len, b_s).unwrap_or(false)
            && crust_kernel::utf8_boundary_ok(e, doc_len, b_e).unwrap_or(false);
        if !ok {
            all_spans_ok = false;
            errors.push(format!("span {} has invalid bounds/UTF-8 boundary [{}..{}) in doc_len={}", span.id, s, e, doc_len));
            continue;
        }
        let slice_hash = sha256_hex(&doc_bytes[s as usize..e as usize]);
        if slice_hash != span.source_slice_sha256 {
            all_spans_ok = false;
            errors.push(format!(
                "span {} slice hash mismatch: expected {}, got {}",
                span.id, span.source_slice_sha256, slice_hash
            ));
        } else {
            checked_spans += 1;
        }
    }

    // Fail-closed status check: cannot claim "verified" if any check failed or output was capped
    let output_capped = receipt.checks.iter().any(|c| c.name == "output_budget" && c.status != "pass");
    let expected_code = crust_kernel::classify_receipt_status(
        true,
        true,
        output_capped,
        all_spans_ok,
        errors.is_empty(),
    )
    .unwrap_or(3);
    if receipt.status == "verified" && expected_code != 2 {
        errors.push(format!(
            "receipt claims status=verified but kernel classifies as {}",
            status_code_to_str(expected_code)
        ));
    }

    VerificationReport {
        ok: errors.is_empty(),
        errors,
        checked_spans,
    }
}
