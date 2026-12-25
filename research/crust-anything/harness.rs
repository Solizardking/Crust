// CA-06 differential harness: runs the *original* Rust bodies (copied verbatim
// from the pinned rust-lang/regex tree) on synthetic inputs and prints results.
// Offline, no network, no unsafe.

fn is_hex(c: char) -> bool {
    ('0' <= c && c <= '9') || ('a' <= c && c <= 'f') || ('A' <= c && c <= 'F')
}

fn is_meta_character(c: char) -> bool {
    match c {
        '\\' | '.' | '+' | '*' | '?' | '(' | ')' | '|' | '[' | ']' | '{'
        | '}' | '^' | '$' | '#' | '&' | '-' | '~' => true,
        _ => false,
    }
}

fn is_escapeable_character(c: char) -> bool {
    // Certainly escapable if it's a meta character.
    if is_meta_character(c) {
        return true;
    }
    // Any character that isn't ASCII is definitely not escapable. There's
    // no real need to allow things like \☃ right?
    if !c.is_ascii() {
        return false;
    }
    // Otherwise, we basically say that everything is escapable unless it's a
    // letter or digit. Things like \3 are either octal (when enabled) or an
    // error, and we should keep it that way. Otherwise, letters are reserved
    // for adding new syntax in a backwards compatible way.
    match c {
        '0'..='9' | 'A'..='Z' | 'a'..='z' => false,
        // While not currently supported, we keep these as not escapable to
        // give us some flexibility with respect to supporting the \< and
        // \> word boundary assertions in the future. By rejecting them as
        // escapable, \< and \> will result in a parse error. Thus, we can
        // turn them into something else in the future without it being a
        // backwards incompatible change.
        //
        // OK, now we support \< and \>, and we need to retain them as *not*
        // escapable here since the escape sequence is significant.
        '<' | '>' => false,
        _ => true,
    }
}

fn is_word_byte(c: u8) -> bool {
    match c {
        b'_' | b'0'..=b'9' | b'a'..=b'z' | b'A'..=b'Z' => true,
        _ => false,
    }
}

fn div_ceil(lhs: usize, rhs: usize) -> usize {
    if lhs % rhs == 0 {
        lhs / rhs
    } else {
        (lhs / rhs) + 1
    }
}

fn is_valid_cap_letter(b: u8) -> bool {
    matches!(b, b'0'..=b'9' | b'a'..=b'z' | b'A'..=b'Z' | b'_')
}

fn main() {
    let mut out = String::new();
    for b in 0u32..=127 {
        let c = char::from_u32(b).unwrap();
        out.push_str(&format!("byte {} {} {} {} {}\n",
            b,
            is_hex(c) as u8,
            is_meta_character(c) as u8,
            is_escapeable_character(c) as u8,
            is_word_byte(b as u8) as u8,
        ));
    }
    for c in ['é', 'ß', 'Ω', '中', '😀'] {
        out.push_str(&format!("char {} {} {} {}\n",
            c as u32,
            is_hex(c) as u8,
            is_meta_character(c) as u8,
            is_escapeable_character(c) as u8,
        ));
    }
    for &(a, b) in &[
        (0usize, 1usize), (1, 1), (9, 3), (10, 3), (11, 3), (12, 3), (13, 5),
        (100, 7), (255, 16), (1_000_000, 3), (usize::MAX - 1, 2), (usize::MAX, 1),
    ] {
        out.push_str(&format!("div_ceil {} {} {}\n", a, b, div_ceil(a, b)));
    }
    for b in 0u8..=255 {
        out.push_str(&format!("cap {} {}\n", b, is_valid_cap_letter(b) as u8));
    }
    print!("{}", out);
}
