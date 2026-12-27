//! Compare the generated `transfer` client to `expected-vectors.json`,
//! including boundary cases (u64 0 / 2^64-1 / above 2^53, u8 0 / 255).

use std::path::{Path, PathBuf};

use serde_json::Value;
use transfer_client::{decode_custom_error, transfer_instruction, TransferArgs};

pub fn fixture_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .canonicalize()
        .expect("fixtures/rootbit-abi-1/v3-abi10/transfer")
}

pub fn repo_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../../../../..")
        .canonicalize()
        .expect("Crust repository root")
}

fn read_json(path: &Path) -> Result<Value, String> {
    let text = std::fs::read_to_string(path)
        .map_err(|err| format!("read {}: {err}", path.display()))?;
    serde_json::from_str(&text).map_err(|err| format!("parse {}: {err}", path.display()))
}

fn bytes_of(value: &Value, what: &str) -> Result<Vec<u8>, String> {
    value
        .as_array()
        .ok_or_else(|| format!("{what} is not a byte array"))?
        .iter()
        .map(|item| {
            let byte = item.as_u64().ok_or_else(|| format!("{what} non-byte"))?;
            u8::try_from(byte).map_err(|_| format!("{what} contains {byte}"))
        })
        .collect()
}

fn bytes32(value: &Value, what: &str) -> Result<[u8; 32], String> {
    bytes_of(value, what)?
        .try_into()
        .map_err(|got: Vec<u8>| format!("{what} is {} bytes", got.len()))
}

fn hex_of(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

pub fn check_vectors() -> Result<(), String> {
    let root = fixture_dir();
    let vectors = read_json(&root.join("expected-vectors.json"))?;
    let idl = read_json(&root.join("idl.anchor.json"))?;
    let manifest = read_json(&root.join("clients/abi.json"))?;
    if vectors["program"] != "transfer" || vectors["instructionCount"] != 1 {
        return Err("fixture program mismatch".into());
    }
    if vectors["nativeWire"]["instructionDiscriminator"] != false {
        return Err("native wire records a discriminator".into());
    }
    let spec = &vectors["instructions"][0];
    let program_id = bytes32(&vectors["programId"]["bytes"], "program id")?;
    let accounts = spec["accounts"].as_array().ok_or("accounts")?;
    let names = ["payer", "operator", "ledger", "asset"];
    let pairs = [(true, true), (true, false), (false, true), (false, false)];
    if accounts.len() != 4 {
        return Err("expected 4 accounts".into());
    }
    let mut keys = Vec::new();
    for (i, account) in accounts.iter().enumerate() {
        if account["name"] != names[i] || account["index"] != i {
            return Err(format!("account {i} name/index"));
        }
        if account["is_signer"] != pairs[i].0 || account["is_writable"] != pairs[i].1 {
            return Err(format!("account {i} flags"));
        }
        keys.push(bytes32(&account["bytes"], "account pubkey")?);
    }

    let cases = vectors["cases"].as_array().ok_or("cases")?;
    if cases.len() < 4 {
        return Err("expected canonical + boundary cases".into());
    }
    for case in cases {
        let name = case["name"].as_str().unwrap_or("?");
        let amount: u64 = case["inputs"]["quantity"]
            .as_str()
            .ok_or("u64 input is not a decimal string")?
            .parse()
            .map_err(|err| format!("{name} u64: {err}"))?;
        let small = case["inputs"]["nonce"]
            .as_u64()
            .ok_or("u8 input")?;
        let small = u8::try_from(small).map_err(|_| format!("{name} u8 out of range"))?;
        let key = bytes32(&case["inputs"]["recipient"]["bytes"], "pubkey input")?;
        let built = transfer_instruction(
            program_id,
            keys[0], keys[1], keys[2], keys[3],
            &TransferArgs {
                quantity: amount,
                nonce: small,
                recipient: key,
            },
        )
        .map_err(|err| format!("{name} client failed: {err:?}"))?;
        if built.program_id != program_id {
            return Err(format!("{name} program id"));
        }
        let wire = bytes_of(&case["wire"]["bytes"], "wire")?;
        if built.data != wire || hex_of(&built.data) != case["wire"]["hex"] {
            return Err(format!(
                "{name} wire {} != {}",
                hex_of(&built.data),
                case["wire"]["hex"]
            ));
        }
        if built.accounts.len() != 4 {
            return Err(format!("{name} meta count"));
        }
        for (i, meta) in built.accounts.iter().enumerate() {
            if meta.pubkey != keys[i]
                || meta.is_signer != pairs[i].0
                || meta.is_writable != pairs[i].1
            {
                return Err(format!("{name} account {i} meta mismatch"));
            }
        }
    }

    let disc = bytes_of(&spec["wire"]["discriminator"]["bytes"], "discriminator")?;
    if spec["wire"]["discriminator"]["onWire"] != false
        || spec["wire"]["discriminator"]["preimage"] != "global:transfer"
    {
        return Err("discriminator metadata".into());
    }
    if bytes_of(&idl["instructions"][0]["discriminator"], "idl disc")? != disc {
        return Err("Anchor IDL discriminator mismatch".into());
    }
    if idl["rootbit"]["instructionDiscriminator"] != false {
        return Err("Anchor IDL marks native discriminator present".into());
    }

    let errors = vectors["errors"].as_array().ok_or("errors")?;
    for row in errors {
        let code = row["code"].as_u64().ok_or("error code")? as u32;
        if decode_custom_error(code) != row["name"].as_str() {
            return Err(format!("error {code} decode mismatch"));
        }
    }
    if decode_custom_error(0).is_some() || decode_custom_error(6000).is_some() {
        return Err("error decoder applied an offset".into());
    }
    for (label, table) in [("idl", &idl["errors"]), ("manifest", &manifest["errors"])] {
        let rows = table.as_array().ok_or("error table")?;
        let same = rows.len() == errors.len()
            && rows.iter().zip(errors).all(|(got, want)| {
                got["code"] == want["code"]
                    && got["name"] == want["name"]
                    && got["msg"] == want["msg"]
            });
        if !same {
            return Err(format!("{label} error table mismatch"));
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    #[test]
    fn transfer_vectors_match() {
        super::check_vectors().unwrap_or_else(|err| panic!("{err}"));
    }
}
