use crate::crust_kernel;
use sha2::{Digest, Sha256};

#[derive(Debug, Clone)]
pub struct DecodedDocument {
    pub raw_bytes_len: usize,
    pub raw_sha256: String,
    pub decoded_utf8: String,
    pub decoded_sha256: String,
    pub detected_encoding: String,
    pub warnings: Vec<String>,
}

pub fn sha256_hex(data: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(data);
    let digest = hasher.finalize();
    let mut out = String::with_capacity(64);
    for b in digest {
        use std::fmt::Write;
        let _ = write!(&mut out, "{:02x}", b);
    }
    out
}

/// Clean-room Windows-1252 decoding table for 0x80..=0x9F.
fn decode_cp1252_byte(b: u8) -> char {
    match b {
        0x80 => '€', // €
        0x82 => '‚', // ‚
        0x83 => 'ƒ', // ƒ
        0x84 => '„', // „
        0x85 => '…', // …
        0x86 => '†', // †
        0x87 => '‡', // ‡
        0x88 => 'ˆ', // ˆ
        0x89 => '‰', // ‰
        0x8A => 'Š', // Š
        0x8B => '‹', // ‹
        0x8C => 'Œ', // Œ
        0x8E => 'Ž', // Ž
        0x91 => '‘', // ‘
        0x92 => '’', // ’
        0x93 => '“', // “
        0x94 => '”', // ”
        0x95 => '•', // •
        0x96 => '–', // –
        0x97 => '—', // —
        0x98 => '˜', // ˜
        0x99 => '™', // ™
        0x9A => 'š', // š
        0x9B => '›', // ›
        0x9C => 'œ', // œ
        0x9E => 'ž', // ž
        0x9F => 'Ÿ', // Ÿ
        _ => b as char,
    }
}

fn sniff_meta_charset(raw: &[u8]) -> Option<String> {
    let head = &raw[..raw.len().min(2048)];
    let lower: String = head.iter().map(|&b| (b as char).to_ascii_lowercase()).collect();
    if let Some(idx) = lower.find("charset=") {
        let rest = &lower[idx + 8..];
        let trimmed = rest.trim_start_matches(|c: char| c == '"' || c == '\'' || c.is_ascii_whitespace());
        let end = trimmed
            .find(|c: char| c == '"' || c == '\'' || c == ';' || c == '>' || c.is_ascii_whitespace())
            .unwrap_or(trimmed.len());
        let cs = trimmed[..end].trim();
        if !cs.is_empty() {
            return Some(cs.to_string());
        }
    }
    None
}

pub fn decode_bytes(
    raw: &[u8],
    header_charset: Option<&str>,
    max_input_bytes: u64,
) -> Result<DecodedDocument, String> {
    let check = crust_kernel::budget_check(0, raw.len() as u64, max_input_bytes)
        .ok_or_else(|| "crust_kernel::budget_check trapped".to_string())?;
    if check != 0 {
        return Err(format!(
            "input exceeds max_input_bytes ({} > {})",
            raw.len(),
            max_input_bytes
        ));
    }

    let raw_sha256 = sha256_hex(raw);
    let mut warnings = Vec::new();

    // Strip UTF-8 BOM if present in decoded representation while preserving raw_sha256.
    let (slice, bom_utf8) = if raw.starts_with(&[0xEF, 0xBB, 0xBF]) {
        (&raw[3..], true)
    } else {
        (raw, false)
    };

    let declared = header_charset
        .map(|s| s.trim().to_ascii_lowercase())
        .or_else(|| sniff_meta_charset(slice));

    let (decoded_utf8, detected_encoding) = if bom_utf8 {
        match std::str::from_utf8(slice) {
            Ok(s) => (s.to_string(), "utf-8-bom".to_string()),
            Err(_) => {
                warnings.push("invalid UTF-8 sequences replaced with U+FFFD".to_string());
                (String::from_utf8_lossy(slice).into_owned(), "utf-8-bom-lossy".to_string())
            }
        }
    } else if matches!(
        declared.as_deref(),
        Some("windows-1252" | "cp1252" | "iso-8859-1" | "latin1" | "latin-1")
    ) {
        let mut s = String::with_capacity(slice.len() + slice.len() / 8);
        for &b in slice {
            s.push(decode_cp1252_byte(b));
        }
        (s, declared.unwrap_or_else(|| "windows-1252".to_string()))
    } else {
        match std::str::from_utf8(slice) {
            Ok(s) => (s.to_string(), "utf-8".to_string()),
            Err(_) => {
                warnings.push("non-UTF-8 input decoded as windows-1252 fallback".to_string());
                let mut s = String::with_capacity(slice.len() + slice.len() / 8);
                for &b in slice {
                    s.push(decode_cp1252_byte(b));
                }
                (s, "windows-1252-fallback".to_string())
            }
        }
    };

    let decoded_sha256 = sha256_hex(decoded_utf8.as_bytes());
    Ok(DecodedDocument {
        raw_bytes_len: raw.len(),
        raw_sha256,
        decoded_utf8,
        decoded_sha256,
        detected_encoding,
        warnings,
    })
}
