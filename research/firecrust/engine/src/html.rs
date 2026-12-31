use crate::crust_kernel;
use crate::encoding::sha256_hex;
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use url::Url;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OutputFormat {
    Markdown,
    Text,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct CitationSpan {
    pub id: u64,
    pub kind: String,
    pub source_start: u64,
    pub source_end: u64,
    pub source_slice_sha256: String,
    pub extracted_text: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct ExtractedLink {
    pub href: String,
    pub text: String,
    pub source_start: u64,
    pub source_end: u64,
}

#[derive(Debug, Clone)]
pub struct ExtractionResult {
    pub title: Option<String>,
    pub lang: Option<String>,
    pub base_url: Option<String>,
    pub content: String,
    pub links: Vec<ExtractedLink>,
    pub spans: Vec<CitationSpan>,
    pub warnings: Vec<String>,
    pub truncated: bool,
    pub spans_checked_ok: bool,
}

/// Decode common HTML named & numeric entities deterministically.
pub fn decode_entities(input: &str) -> String {
    if !input.contains('&') {
        return input.to_string();
    }
    let bytes = input.as_bytes();
    let mut out = String::with_capacity(input.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'&' {
            if let Some(semi_rel) = input[i + 1..].find(';') {
                if semi_rel <= 12 {
                    let entity = &input[i + 1..i + 1 + semi_rel];
                    if let Some(decoded) = resolve_entity(entity) {
                        out.push_str(&decoded);
                        i += semi_rel + 2;
                        continue;
                    }
                }
            }
        }
        let ch = input[i..].chars().next().unwrap();
        out.push(ch);
        i += ch.len_utf8();
    }
    out
}

fn resolve_entity(ent: &str) -> Option<String> {
    if let Some(hex) = ent.strip_prefix("#x").or_else(|| ent.strip_prefix("#X")) {
        let cp = u32::from_str_radix(hex, 16).ok()?;
        let ch = char::from_u32(cp)?;
        return Some(ch.to_string());
    }
    if let Some(dec) = ent.strip_prefix('#') {
        let cp = dec.parse::<u32>().ok()?;
        let ch = char::from_u32(cp)?;
        return Some(ch.to_string());
    }
    let s = match ent {
        "amp" => "&",
        "lt" => "<",
        "gt" => ">",
        "quot" => "\"",
        "apos" | "#39" => "'",
        "nbsp" => " ",
        "mdash" => "\u{2014}",
        "ndash" => "\u{2013}",
        "hellip" => "\u{2026}",
        "copy" => "\u{00A9}",
        "reg" => "\u{00AE}",
        "trade" => "\u{2122}",
        "laquo" => "\u{00AB}",
        "raquo" => "\u{00BB}",
        "ldquo" => "\u{201C}",
        "rdquo" => "\u{201D}",
        "lsquo" => "\u{2018}",
        "rsquo" => "\u{2019}",
        "bull" => "\u{2022}",
        "middot" => "\u{00B7}",
        "times" => "\u{00D7}",
        "euro" => "\u{20AC}",
        _ => return None,
    };
    Some(s.to_string())
}

fn normalize_ws(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut prev_ws = true;
    for ch in s.chars() {
        if ch.is_whitespace() {
            if !prev_ws {
                out.push(' ');
                prev_ws = true;
            }
        } else {
            out.push(ch);
            prev_ws = false;
        }
    }
    if out.ends_with(' ') {
        out.pop();
    }
    out
}

fn parse_attr(tag_inner: &str, attr_name: &str) -> Option<String> {
    let bytes = tag_inner.as_bytes();
    let mut i = 0;
    while i < bytes.len() && !bytes[i].is_ascii_whitespace() && bytes[i] != b'/' {
        i += 1;
    }
    while i < bytes.len() {
        while i < bytes.len() && (bytes[i].is_ascii_whitespace() || bytes[i] == b'/') {
            i += 1;
        }
        if i >= bytes.len() {
            break;
        }
        let name_start = i;
        while i < bytes.len()
            && !bytes[i].is_ascii_whitespace()
            && bytes[i] != b'='
            && bytes[i] != b'/'
        {
            i += 1;
        }
        let name = &tag_inner[name_start..i];
        while i < bytes.len() && bytes[i].is_ascii_whitespace() {
            i += 1;
        }
        let mut val = String::new();
        if i < bytes.len() && bytes[i] == b'=' {
            i += 1;
            while i < bytes.len() && bytes[i].is_ascii_whitespace() {
                i += 1;
            }
            if i < bytes.len() && (bytes[i] == b'"' || bytes[i] == b'\'') {
                let q = bytes[i];
                i += 1;
                let v_start = i;
                while i < bytes.len() && bytes[i] != q {
                    i += 1;
                }
                val = decode_entities(&tag_inner[v_start..i]);
                if i < bytes.len() && bytes[i] == q {
                    i += 1;
                }
            } else {
                let v_start = i;
                while i < bytes.len() && !bytes[i].is_ascii_whitespace() && bytes[i] != b'>' {
                    i += 1;
                }
                val = decode_entities(&tag_inner[v_start..i]);
            }
        }
        if name.eq_ignore_ascii_case(attr_name) {
            return Some(val);
        }
    }
    None
}

fn canonicalize_href(href: &str, base: Option<&Url>) -> Option<String> {
    let trimmed = href.trim();
    if trimmed.is_empty() || trimmed.starts_with('#') {
        return None;
    }
    let lower = trimmed.to_ascii_lowercase();
    if lower.starts_with("javascript:") || lower.starts_with("data:") || lower.starts_with("mailto:") {
        return None;
    }
    let resolved = if let Some(b) = base {
        b.join(trimmed).ok()?
    } else {
        Url::parse(trimmed).ok()?
    };
    if resolved.scheme() != "http" && resolved.scheme() != "https" {
        return None;
    }
    let mut clean = resolved;
    clean.set_fragment(None);
    Some(clean.to_string())
}

struct OutputWriter {
    buf: String,
    used: u64,
    max_bytes: u64,
    truncated: bool,
}

impl OutputWriter {
    fn new(max_bytes: u64) -> Self {
        Self {
            buf: String::new(),
            used: 0,
            max_bytes,
            truncated: false,
        }
    }

    fn push_str(&mut self, s: &str) -> bool {
        if self.truncated {
            return false;
        }
        let delta = s.len() as u64;
        match crust_kernel::budget_check(self.used, delta, self.max_bytes) {
            Some(0) => {
                let next = crust_kernel::output_step(self.used, delta, self.max_bytes)
                    .unwrap_or(self.used);
                self.buf.push_str(s);
                self.used = next;
                true
            }
            _ => {
                self.truncated = true;
                false
            }
        }
    }
}

/// Deterministic, bounded HTML-to-Markdown/Text extractor with exact byte-range citation spans.
pub fn extract_html(
    decoded: &str,
    format: OutputFormat,
    base_url_hint: Option<&str>,
    max_output_bytes: u64,
) -> ExtractionResult {
    let bytes = decoded.as_bytes();
    let doc_len = bytes.len() as u64;

    let mut title: Option<String> = None;
    let mut lang: Option<String> = None;
    let mut base_url_str: Option<String> = base_url_hint.map(|s| s.to_string());
    let mut warnings: Vec<String> = Vec::new();

    let mut out = OutputWriter::new(max_output_bytes);
    let mut spans: Vec<CitationSpan> = Vec::new();
    let mut links: Vec<ExtractedLink> = Vec::new();
    let mut seen_links: BTreeSet<(String, String)> = BTreeSet::new();
    let mut spans_checked_ok = true;

    let mut skip_tag: Option<String> = None;
    let mut in_title = false;
    let mut title_buf = String::new();
    let mut in_pre = false;
    let mut pre_buf = String::new();
    let mut pre_start: Option<usize> = None;
    let mut pre_end: usize = 0;

    let mut in_code_inline = false;
    let mut heading_level: Option<u8> = None;
    let mut list_depth: usize = 0;
    let mut in_blockquote = false;

    let mut block_kind: Option<&'static str> = None;
    let mut block_text = String::new();
    let mut block_start: Option<usize> = None;
    let mut block_end: usize = 0;

    let mut anchor_href: Option<String> = None;
    let mut anchor_text = String::new();
    let mut anchor_start: usize = 0;

    let mut in_table = false;
    let mut table_rows: Vec<(bool, Vec<(String, usize, usize)>)> = Vec::new();
    let mut current_row: Vec<(String, usize, usize)> = Vec::new();
    let mut current_row_is_header = false;
    let mut in_cell = false;
    let mut cell_text = String::new();
    let mut cell_start: Option<usize> = None;
    let mut cell_end: usize = 0;

    let record_span = |spans: &mut Vec<CitationSpan>,
                       spans_checked_ok: &mut bool,
                       kind: &str,
                       start: usize,
                       end: usize,
                       extracted: &str| {
        let s = start as u64;
        let e = end as u64;
        let b_start = if start < bytes.len() { bytes[start] as u64 } else { 0 };
        let b_end = if end < bytes.len() { bytes[end] as u64 } else { 0 };
        let valid = crust_kernel::span_valid(s, e, doc_len).unwrap_or(false)
            && crust_kernel::utf8_boundary_ok(s, doc_len, b_start).unwrap_or(false)
            && crust_kernel::utf8_boundary_ok(e, doc_len, b_end).unwrap_or(false);
        if !valid {
            *spans_checked_ok = false;
            return;
        }
        let slice_hash = sha256_hex(&bytes[start..end]);
        let id = spans.len() as u64;
        spans.push(CitationSpan {
            id,
            kind: kind.to_string(),
            source_start: s,
            source_end: e,
            source_slice_sha256: slice_hash,
            extracted_text: extracted.to_string(),
        });
    };

    let flush_block = |out: &mut OutputWriter,
                       spans: &mut Vec<CitationSpan>,
                       spans_checked_ok: &mut bool,
                       block_kind: &mut Option<&'static str>,
                       block_text: &mut String,
                       block_start: &mut Option<usize>,
                       block_end: &mut usize,
                       heading_level: Option<u8>,
                       list_depth: usize,
                       in_blockquote: bool| {
        let cleaned = normalize_ws(block_text);
        if !cleaned.is_empty() {
            let kind = block_kind.unwrap_or("paragraph");
            if let Some(s) = *block_start {
                if *block_end >= s {
                    record_span(spans, spans_checked_ok, kind, s, *block_end, &cleaned);
                }
            }
            if !out.buf.is_empty() && !out.buf.ends_with("\n\n") && kind != "list_item" {
                if out.buf.ends_with('\n') {
                    out.push_str("\n");
                } else {
                    out.push_str("\n\n");
                }
            }
            match format {
                OutputFormat::Markdown => match kind {
                    "heading" => {
                        let lvl = heading_level.unwrap_or(1).clamp(1, 6) as usize;
                        out.push_str(&"#".repeat(lvl));
                        out.push_str(" ");
                        out.push_str(&cleaned);
                        out.push_str("\n\n");
                    }
                    "list_item" => {
                        let indent = "  ".repeat(list_depth.saturating_sub(1));
                        if !out.buf.is_empty() && !out.buf.ends_with('\n') {
                            out.push_str("\n");
                        }
                        out.push_str(&indent);
                        out.push_str("- ");
                        out.push_str(&cleaned);
                        out.push_str("\n");
                    }
                    "blockquote" => {
                        out.push_str("> ");
                        out.push_str(&cleaned);
                        out.push_str("\n\n");
                    }
                    _ => {
                        if in_blockquote {
                            out.push_str("> ");
                        }
                        out.push_str(&cleaned);
                        out.push_str("\n\n");
                    }
                },
                OutputFormat::Text => {
                    out.push_str(&cleaned);
                    out.push_str("\n");
                }
            }
        }
        block_text.clear();
        *block_start = None;
        *block_end = 0;
        *block_kind = None;
    };

    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'<' {
            if decoded[i..].starts_with("<!--") {
                if let Some(end_rel) = decoded[i + 4..].find("-->") {
                    i = i + 4 + end_rel + 3;
                } else {
                    warnings.push(format!("unclosed HTML comment at byte {}", i));
                    break;
                }
                continue;
            }
            if decoded[i..].starts_with("<!") || decoded[i..].starts_with("<?") {
                if let Some(gt_rel) = decoded[i..].find('>') {
                    i += gt_rel + 1;
                } else {
                    warnings.push(format!("unclosed declaration at byte {}", i));
                    break;
                }
                continue;
            }

            let tag_open = i;
            let mut j = i + 1;
            let mut quote: Option<u8> = None;
            while j < bytes.len() {
                let b = bytes[j];
                if let Some(q) = quote {
                    if b == q {
                        quote = None;
                    }
                } else if b == b'"' || b == b'\'' {
                    quote = Some(b);
                } else if b == b'>' {
                    break;
                }
                j += 1;
            }
            if j >= bytes.len() {
                warnings.push(format!("unclosed tag starting at byte {}", tag_open));
                break;
            }
            let tag_inner = decoded[i + 1..j].trim();
            i = j + 1;

            if tag_inner.is_empty() {
                continue;
            }
            let is_closing = tag_inner.starts_with('/');
            let name_slice = if is_closing { &tag_inner[1..] } else { tag_inner };
            let name_end = name_slice
                .find(|c: char| c.is_ascii_whitespace() || c == '/')
                .unwrap_or(name_slice.len());
            let tag_name = name_slice[..name_end].to_ascii_lowercase();

            if let Some(ref st) = skip_tag {
                if is_closing && &tag_name == st {
                    skip_tag = None;
                }
                continue;
            }
            if !is_closing
                && matches!(
                    tag_name.as_str(),
                    "script" | "style" | "noscript" | "template" | "svg"
                )
            {
                if !tag_inner.ends_with('/') {
                    skip_tag = Some(tag_name);
                }
                continue;
            }

            match tag_name.as_str() {
                "html" if !is_closing => {
                    if lang.is_none() {
                        lang = parse_attr(tag_inner, "lang").filter(|s| !s.is_empty());
                    }
                }
                "base" if !is_closing => {
                    if let Some(href) = parse_attr(tag_inner, "href") {
                        if !href.trim().is_empty() {
                            base_url_str = Some(href.trim().to_string());
                        }
                    }
                }
                "title" => {
                    if !is_closing {
                        in_title = true;
                        title_buf.clear();
                    } else {
                        in_title = false;
                        let t = normalize_ws(&decode_entities(&title_buf));
                        if !t.is_empty() {
                            title = Some(t);
                        }
                    }
                }
                "h1" | "h2" | "h3" | "h4" | "h5" | "h6" => {
                    flush_block(
                        &mut out, &mut spans, &mut spans_checked_ok, &mut block_kind,
                        &mut block_text, &mut block_start, &mut block_end,
                        heading_level, list_depth, in_blockquote,
                    );
                    if !is_closing {
                        heading_level = tag_name[1..].parse::<u8>().ok();
                        block_kind = Some("heading");
                    } else {
                        heading_level = None;
                    }
                }
                "p" | "div" | "section" | "article" | "header" | "footer" | "main" => {
                    flush_block(
                        &mut out, &mut spans, &mut spans_checked_ok, &mut block_kind,
                        &mut block_text, &mut block_start, &mut block_end,
                        heading_level, list_depth, in_blockquote,
                    );
                    if !is_closing && tag_name == "p" {
                        block_kind = Some("paragraph");
                    }
                }
                "blockquote" => {
                    flush_block(
                        &mut out, &mut spans, &mut spans_checked_ok, &mut block_kind,
                        &mut block_text, &mut block_start, &mut block_end,
                        heading_level, list_depth, in_blockquote,
                    );
                    in_blockquote = !is_closing;
                    if !is_closing {
                        block_kind = Some("blockquote");
                    }
                }
                "ul" | "ol" => {
                    flush_block(
                        &mut out, &mut spans, &mut spans_checked_ok, &mut block_kind,
                        &mut block_text, &mut block_start, &mut block_end,
                        heading_level, list_depth, in_blockquote,
                    );
                    if !is_closing {
                        list_depth = list_depth.saturating_add(1);
                    } else {
                        list_depth = list_depth.saturating_sub(1);
                        if list_depth == 0 && format == OutputFormat::Markdown && !out.buf.ends_with("\n\n") {
                            out.push_str("\n");
                        }
                    }
                }
                "li" => {
                    flush_block(
                        &mut out, &mut spans, &mut spans_checked_ok, &mut block_kind,
                        &mut block_text, &mut block_start, &mut block_end,
                        heading_level, list_depth, in_blockquote,
                    );
                    if !is_closing {
                        block_kind = Some("list_item");
                    }
                }
                "pre" => {
                    flush_block(
                        &mut out, &mut spans, &mut spans_checked_ok, &mut block_kind,
                        &mut block_text, &mut block_start, &mut block_end,
                        heading_level, list_depth, in_blockquote,
                    );
                    if !is_closing {
                        in_pre = true;
                        pre_buf.clear();
                        pre_start = None;
                        pre_end = 0;
                    } else if in_pre {
                        in_pre = false;
                        let code = decode_entities(&pre_buf).trim_end().to_string();
                        if !code.is_empty() {
                            if let Some(s) = pre_start {
                                if pre_end >= s {
                                    record_span(&mut spans, &mut spans_checked_ok, "code", s, pre_end, &code);
                                }
                            }
                            match format {
                                OutputFormat::Markdown => {
                                    let fence = "\x60\x60\x60";
                                    out.push_str(fence);
                                    out.push_str("\n");
                                    out.push_str(&code);
                                    out.push_str("\n");
                                    out.push_str(fence);
                                    out.push_str("\n\n");
                                }
                                OutputFormat::Text => {
                                    out.push_str(&code);
                                    out.push_str("\n");
                                }
                            }
                        }
                    }
                }
                "code" if !in_pre => {
                    if !is_closing {
                        in_code_inline = true;
                        if format == OutputFormat::Markdown {
                            block_text.push('\x60');
                        }
                    } else if in_code_inline {
                        in_code_inline = false;
                        if format == OutputFormat::Markdown {
                            block_text.push('\x60');
                        }
                    }
                }
                "br" => {
                    if !in_pre {
                        block_text.push(' ');
                    }
                }
                "hr" => {
                    flush_block(
                        &mut out, &mut spans, &mut spans_checked_ok, &mut block_kind,
                        &mut block_text, &mut block_start, &mut block_end,
                        heading_level, list_depth, in_blockquote,
                    );
                    if format == OutputFormat::Markdown {
                        out.push_str("---\n\n");
                    }
                }
                "a" => {
                    if !is_closing {
                        anchor_href = parse_attr(tag_inner, "href");
                        anchor_text.clear();
                        anchor_start = tag_open;
                    } else {
                        if let Some(raw_href) = anchor_href.take() {
                            let label = normalize_ws(&anchor_text);
                            let base_parsed = base_url_str.as_deref().and_then(|u| Url::parse(u).ok());
                            let final_href = canonicalize_href(&raw_href, base_parsed.as_ref())
                                .unwrap_or_else(|| raw_href.trim().to_string());
                            if !final_href.is_empty() && !final_href.starts_with('#') {
                                let key = (final_href.clone(), label.clone());
                                if seen_links.insert(key) {
                                    links.push(ExtractedLink {
                                        href: final_href.clone(),
                                        text: label.clone(),
                                        source_start: anchor_start as u64,
                                        source_end: i as u64,
                                    });
                                }
                                if format == OutputFormat::Markdown && !label.is_empty() {
                                    if in_cell {
                                        cell_text.push_str(&format!("[{}]({})", label, final_href));
                                    } else {
                                        block_text.push_str(&format!("[{}]({})", label, final_href));
                                    }
                                } else if !label.is_empty() {
                                    if in_cell {
                                        cell_text.push_str(&label);
                                    } else {
                                        block_text.push_str(&label);
                                    }
                                }
                            }
                        }
                        anchor_text.clear();
                    }
                }
                "table" => {
                    flush_block(
                        &mut out, &mut spans, &mut spans_checked_ok, &mut block_kind,
                        &mut block_text, &mut block_start, &mut block_end,
                        heading_level, list_depth, in_blockquote,
                    );
                    if !is_closing {
                        in_table = true;
                        table_rows.clear();
                    } else if in_table {
                        in_table = false;
                        if !current_row.is_empty() {
                            table_rows.push((current_row_is_header, std::mem::take(&mut current_row)));
                        }
                        if !table_rows.is_empty() {
                            let max_cols = table_rows.iter().map(|(_, r)| r.len()).max().unwrap_or(0);
                            for (r_idx, (_is_hdr, row)) in table_rows.iter().enumerate() {
                                for (txt, s, e) in row {
                                    if !txt.is_empty() && e >= s {
                                        record_span(&mut spans, &mut spans_checked_ok, "table_cell", *s, *e, txt);
                                    }
                                }
                                match format {
                                    OutputFormat::Markdown => {
                                        out.push_str("|");
                                        for c in 0..max_cols {
                                            let cell = row.get(c).map(|x| x.0.as_str()).unwrap_or("");
                                            out.push_str(" ");
                                            out.push_str(&cell.replace('|', "\\|"));
                                            out.push_str(" |");
                                        }
                                        out.push_str("\n");
                                        if r_idx == 0 {
                                            out.push_str("|");
                                            for _ in 0..max_cols {
                                                out.push_str(" --- |");
                                            }
                                            out.push_str("\n");
                                        }
                                    }
                                    OutputFormat::Text => {
                                        let line: Vec<&str> = row.iter().map(|x| x.0.as_str()).collect();
                                        out.push_str(&line.join(" | "));
                                        out.push_str("\n");
                                    }
                                }
                            }
                            if format == OutputFormat::Markdown {
                                out.push_str("\n");
                            }
                        }
                        table_rows.clear();
                    }
                }
                "tr" if in_table => {
                    if !is_closing {
                        if !current_row.is_empty() {
                            table_rows.push((current_row_is_header, std::mem::take(&mut current_row)));
                        }
                        current_row_is_header = false;
                    } else if !current_row.is_empty() {
                        table_rows.push((current_row_is_header, std::mem::take(&mut current_row)));
                    }
                }
                "th" | "td" if in_table => {
                    if !is_closing {
                        in_cell = true;
                        cell_text.clear();
                        cell_start = None;
                        cell_end = 0;
                        if tag_name == "th" {
                            current_row_is_header = true;
                        }
                    } else if in_cell {
                        in_cell = false;
                        let cleaned = normalize_ws(&cell_text);
                        let s = cell_start.unwrap_or(tag_open);
                        let e = cell_end.max(s);
                        current_row.push((cleaned, s, e));
                        cell_text.clear();
                    }
                }
                _ => {}
            }
        } else {
            let text_start = i;
            while i < bytes.len() && bytes[i] != b'<' {
                i += 1;
            }
            let text_end = i;
            if skip_tag.is_some() {
                continue;
            }
            let raw_text = &decoded[text_start..text_end];
            if in_title {
                title_buf.push_str(raw_text);
                continue;
            }
            if in_pre {
                if pre_start.is_none() {
                    pre_start = Some(text_start);
                }
                pre_end = text_end;
                pre_buf.push_str(raw_text);
                continue;
            }
            let decoded_text = decode_entities(raw_text);
            if anchor_href.is_some() {
                anchor_text.push_str(&decoded_text);
                if in_cell {
                    if cell_start.is_none() && !decoded_text.trim().is_empty() {
                        cell_start = Some(text_start);
                    }
                    if !decoded_text.trim().is_empty() {
                        cell_end = text_end;
                    }
                } else {
                    if block_start.is_none() && !decoded_text.trim().is_empty() {
                        block_start = Some(text_start);
                    }
                    if !decoded_text.trim().is_empty() {
                        block_end = text_end;
                    }
                }
                continue;
            }
            if in_cell {
                if cell_start.is_none() && !decoded_text.trim().is_empty() {
                    cell_start = Some(text_start);
                }
                if !decoded_text.trim().is_empty() {
                    cell_end = text_end;
                }
                cell_text.push_str(&decoded_text);
                continue;
            }
            if !decoded_text.trim().is_empty() {
                if block_start.is_none() {
                    block_start = Some(text_start);
                }
                block_end = text_end;
            }
            block_text.push_str(&decoded_text);
        }
    }

    flush_block(
        &mut out, &mut spans, &mut spans_checked_ok, &mut block_kind,
        &mut block_text, &mut block_start, &mut block_end,
        heading_level, list_depth, in_blockquote,
    );

    if out.truncated {
        warnings.push(format!("output capped at max_output_bytes={}", max_output_bytes));
    }

    links.sort_by(|a, b| a.href.cmp(&b.href).then(a.text.cmp(&b.text)));

    ExtractionResult {
        title,
        lang,
        base_url: base_url_str,
        content: out.buf.trim_end().to_string() + if out.buf.is_empty() { "" } else { "\n" },
        links,
        spans,
        warnings,
        truncated: out.truncated,
        spans_checked_ok,
    }
}
