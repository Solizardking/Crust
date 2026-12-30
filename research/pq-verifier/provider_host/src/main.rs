//! Verifier-only bounded host ABI for Crust's PQ registry adapter.
//!
//! Reads one JSON request per line on stdin and emits one JSON response per line
//! on stdout. Performs NO key generation, NO signing, NO RPC, and NO file/network
//! I/O. Unknown or unsupported schemes always return status "unsupported" (fail closed).
#![forbid(unsafe_code)]

use serde_json::{Value, json};
use std::io::{self, BufRead, Write};
use std::time::Instant;

fn hex_decode(s: &str) -> Option<Vec<u8>> {
    if !s.len().is_multiple_of(2) {
        return None;
    }
    let mut out = Vec::with_capacity(s.len() / 2);
    for i in (0..s.len()).step_by(2) {
        out.push(u8::from_str_radix(&s[i..i + 2], 16).ok()?);
    }
    Some(out)
}

fn verify_ml_dsa_44(pk: &[u8], msg: &[u8], sig: &[u8]) -> bool {
    use ml_dsa::{EncodedSignature, EncodedVerifyingKey, MlDsa44, Signature, VerifyingKey};
    let Ok(ek) = EncodedVerifyingKey::<MlDsa44>::try_from(pk) else {
        return false;
    };
    let vk = VerifyingKey::<MlDsa44>::decode(&ek);
    let Ok(es) = EncodedSignature::<MlDsa44>::try_from(sig) else {
        return false;
    };
    let Some(s) = Signature::<MlDsa44>::decode(&es) else {
        return false;
    };
    vk.verify_with_context(msg, &[], &s)
}

fn verify_slh<P: slh_dsa::ParameterSet>(pk: &[u8], msg: &[u8], sig: &[u8]) -> bool {
    let Ok(vk) = slh_dsa::VerifyingKey::<P>::try_from(pk) else {
        return false;
    };
    let Ok(s) = slh_dsa::Signature::<P>::try_from(sig) else {
        return false;
    };
    vk.try_verify_with_context(msg, &[], &s).is_ok()
}

fn verify_fn_dsa_512(pk: &[u8], msg: &[u8], sig: &[u8]) -> bool {
    use fn_dsa::{DOMAIN_NONE, HASH_ID_RAW, VerifyingKey, VerifyingKeyStandard};
    let Some(vk) = VerifyingKeyStandard::decode(pk) else {
        return false;
    };
    vk.verify(sig, &DOMAIN_NONE, &HASH_ID_RAW, msg)
}

fn handle_request(req: &Value) -> Value {
    let Some(scheme_id) = req["scheme_id"].as_u64() else {
        return json!({"status": "unsupported", "reason": "missing scheme_id"});
    };
    let (Some(pk_hex), Some(msg_hex), Some(sig_hex)) = (
        req["public_key_hex"].as_str(),
        req["message_hex"].as_str(),
        req["signature_hex"].as_str(),
    ) else {
        return json!({"status": "invalid", "scheme_id": scheme_id, "reason": "missing hex field"});
    };
    let (Some(pk), Some(msg), Some(sig)) =
        (hex_decode(pk_hex), hex_decode(msg_hex), hex_decode(sig_hex))
    else {
        return json!({"status": "invalid", "scheme_id": scheme_id, "reason": "bad hex"});
    };

    let t0 = Instant::now();
    let (profile, status) = match scheme_id {
        0x0001 => {
            if pk.len() != 897 || sig.len() != 666 {
                ("fn-dsa-draft-0.4.0", "invalid")
            } else if verify_fn_dsa_512(&pk, &msg, &sig) {
                ("fn-dsa-draft-0.4.0", "valid")
            } else {
                ("fn-dsa-draft-0.4.0", "invalid")
            }
        }
        0x0010 => {
            if pk.len() != 32 || sig.len() != 7856 {
                ("slh-dsa-fips205", "invalid")
            } else if verify_slh::<slh_dsa::Sha2_128s>(&pk, &msg, &sig) {
                ("slh-dsa-fips205", "valid")
            } else {
                ("slh-dsa-fips205", "invalid")
            }
        }
        0x0011 => {
            if pk.len() != 32 || sig.len() != 7856 {
                ("slh-dsa-fips205", "invalid")
            } else if verify_slh::<slh_dsa::Shake128s>(&pk, &msg, &sig) {
                ("slh-dsa-fips205", "valid")
            } else {
                ("slh-dsa-fips205", "invalid")
            }
        }
        0x0020 => {
            if pk.len() != 1312 || sig.len() != 2420 {
                ("ml-dsa-fips204", "invalid")
            } else if verify_ml_dsa_44(&pk, &msg, &sig) {
                ("ml-dsa-fips204", "valid")
            } else {
                ("ml-dsa-fips204", "invalid")
            }
        }
        _ => ("unsupported", "unsupported"),
    };
    let elapsed_us = t0.elapsed().as_micros() as u64;
    json!({
        "status": status,
        "scheme_id": scheme_id,
        "profile": profile,
        "backend": "rust-reference-host-v1",
        "elapsed_us": elapsed_us,
    })
}

fn main() {
    let stdin = io::stdin();
    let mut stdout = io::stdout().lock();
    for line in stdin.lock().lines() {
        let Ok(line) = line else { break };
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let resp = match serde_json::from_str::<Value>(trimmed) {
            Ok(req) => handle_request(&req),
            Err(_) => json!({"status": "invalid", "reason": "malformed json"}),
        };
        let _ = writeln!(stdout, "{resp}");
        let _ = stdout.flush();
    }
}
