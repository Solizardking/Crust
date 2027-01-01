//! Compare the generated `transfer` and `vault` clients to the pinned vectors
//! and to `u64` / `u8` boundary inputs.

use std::path::{Path, PathBuf};

use serde_json::Value;
use transfer_client::{
    decode_custom_error as transfer_error, transfer_instruction, TransferArgs,
};
use vault_client::{decode_custom_error as vault_error, vault_instruction, VaultArgs};

pub fn v3_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .canonicalize()
        .expect("fixtures/rootbit-abi-1/v3-abi10")
}

pub fn v2_dir() -> PathBuf {
    v3_dir()
        .parent()
        .expect("fixtures/rootbit-abi-1")
        .join("v2")
}

fn read_json(path: &Path) -> Result<Value, String> {
    let text =
        std::fs::read_to_string(path).map_err(|err| format!("read {}: {err}", path.display()))?;
    serde_json::from_str(&text).map_err(|err| format!("parse {}: {err}", path.display()))
}

fn hex_of(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        out.push(HEX[(byte >> 4) as usize] as char);
        out.push(HEX[(byte & 0xf) as usize] as char);
    }
    out
}

fn bytes_of(value: &Value, what: &str) -> Result<Vec<u8>, String> {
    let items = value
        .as_array()
        .ok_or_else(|| format!("{what} is not a byte array"))?;
    let mut out = Vec::with_capacity(items.len());
    for item in items {
        let byte = item
            .as_u64()
            .ok_or_else(|| format!("{what} contains a non-byte"))?;
        if byte > 255 {
            return Err(format!("{what} contains {byte}"));
        }
        out.push(byte as u8);
    }
    Ok(out)
}

fn bytes32(value: &Value, what: &str) -> Result<[u8; 32], String> {
    bytes_of(value, what)?
        .try_into()
        .map_err(|got: Vec<u8>| format!("{what} is {} bytes", got.len()))
}

fn u64_of(value: &Value, what: &str) -> Result<u64, String> {
    if let Some(number) = value.as_u64() {
        return Ok(number);
    }
    if let Some(text) = value.as_str() {
        return text
            .parse::<u64>()
            .map_err(|err| format!("{what} is not a u64: {err}"));
    }
    Err(format!("{what} is not a u64"))
}

fn expect_wire(got: &[u8], expected_hex: &str, what: &str) -> Result<(), String> {
    let rendered = hex_of(got);
    if rendered != expected_hex {
        return Err(format!("{what}: {rendered} != {expected_hex}"));
    }
    Ok(())
}

fn expect_byte_hex(got: &[u8], expected_hex: &str, what: &str) -> Result<(), String> {
    expect_wire(got, expected_hex, what)
}

fn check_error_table(
    errors: &Value,
    decode: fn(u32) -> Option<&'static str>,
    label: &str,
) -> Result<(), String> {
    let rows = errors
        .as_array()
        .ok_or_else(|| format!("{label}: errors is not an array"))?;
    if rows.len() != 3 {
        return Err(format!("{label}: expected 3 custom errors, got {}", rows.len()));
    }
    for row in rows {
        let code = row["code"].as_u64().ok_or("error code")? as u32;
        let name = row["name"].as_str().ok_or("error name")?;
        match decode(code) {
            Some(got) if got == name => {}
            other => {
                return Err(format!(
                    "{label}: error {code} decoded as {other:?}, expected {name}"
                ));
            }
        }
    }
    if decode(0).is_some() || decode(15).is_some() || decode(6000).is_some() {
        return Err(format!("{label}: decoder accepted a reserved or Anchor-offset code"));
    }
    Ok(())
}

fn check_meta_pair(
    got_signer: bool,
    got_writable: bool,
    row: &Value,
    label: &str,
    index: usize,
) -> Result<(), String> {
    let signer = row["is_signer"].as_bool().ok_or("is_signer")?;
    let writable = row["is_writable"].as_bool().ok_or("is_writable")?;
    if got_signer != signer || got_writable != writable {
        return Err(format!(
            "{label}: account {index} flags signer={got_signer} writable={got_writable}"
        ));
    }
    Ok(())
}

/// Rootbit's published transfer vector (quantity 18364758544493064720, nonce 128).
pub fn check_transfer_vectors() -> Result<(), String> {
    let root = v3_dir().join("transfer");
    let vectors = read_json(&root.join("expected-vectors.json"))?;
    let idl = read_json(&root.join("idl.anchor.json"))?;
    if vectors["program"] != "transfer" || vectors["instructionCount"] != 1 {
        return Err("transfer fixture must have one instruction".into());
    }
    if vectors["nativeWire"]["instructionDiscriminator"] != false {
        return Err("transfer wire records a discriminator".into());
    }
    let spec = &vectors["instructions"][0];
    if spec["name"] != "transfer" {
        return Err("instruction name".into());
    }
    let quantity = u64_of(&spec["inputs"]["quantity"], "quantity")?;
    let nonce = spec["inputs"]["nonce"]
        .as_u64()
        .ok_or("nonce is not a byte")?;
    if nonce > 255 {
        return Err(format!("nonce {nonce} does not fit in u8"));
    }
    let recipient = bytes32(&spec["inputs"]["recipient"]["bytes"], "recipient")?;
    expect_byte_hex(&recipient, spec["inputs"]["recipient"]["hex"].as_str().ok_or("recipient hex")?, "recipient")?;
    let program_id = bytes32(&vectors["programId"]["bytes"], "program id")?;
    let accounts = spec["accounts"]
        .as_array()
        .ok_or("accounts is not an array")?;
    if accounts.len() != 4 {
        return Err(format!("expected 4 accounts, found {}", accounts.len()));
    }
    let names = ["payer", "operator", "ledger", "asset"];
    let mut keys = Vec::with_capacity(4);
    for (index, row) in accounts.iter().enumerate() {
        if row["name"] != names[index] || row["index"] != index {
            return Err(format!("account {index} order or index mismatch"));
        }
        let key = bytes32(&row["bytes"], "account pubkey")?;
        expect_byte_hex(&key, row["hex"].as_str().ok_or("account hex")?, "account pubkey")?;
        keys.push(key);
    }
    let built = transfer_instruction(
        program_id,
        keys[0],
        keys[1],
        keys[2],
        keys[3],
        &TransferArgs {
            quantity,
            nonce: nonce as u8,
            recipient,
        },
    )
    .map_err(|err| format!("transfer_instruction failed: {err:?}"))?;
    if built.program_id != program_id {
        return Err("transfer program id was not copied".into());
    }
    let wire = bytes_of(&spec["wire"]["bytes"], "wire")?;
    let wire_hex = spec["wire"]["hex"].as_str().ok_or("wire hex")?;
    expect_wire(&wire, wire_hex, "rootbit transfer wire")?;
    expect_wire(&built.data, wire_hex, "generated transfer wire")?;
    if spec["wire"]["length"] != wire.len() {
        return Err("wire length field mismatch".into());
    }
    let disc = bytes_of(&spec["wire"]["discriminator"]["bytes"], "discriminator")?;
    let idl_disc = bytes_of(&idl["instructions"][0]["discriminator"], "idl discriminator")?;
    if idl_disc != disc || spec["wire"]["discriminator"]["onWire"] != false {
        return Err("discriminator metadata mismatch".into());
    }
    if built.data.len() >= disc.len() && built.data[..disc.len()] == disc[..] {
        return Err("native wire starts with the Anchor discriminator".into());
    }
    for (index, arg) in spec["wire"]["args"].as_array().ok_or("args")?.iter().enumerate() {
        let offset = arg["offset"].as_u64().ok_or("arg offset")? as usize;
        let length = arg["length"].as_u64().ok_or("arg length")? as usize;
        let expected = bytes_of(&arg["bytes"], "arg")?;
        if built.data[offset..offset + length] != expected[..] {
            return Err(format!("argument {index} bytes do not match the wire"));
        }
        if arg["name"] != ["quantity", "nonce", "recipient"][index] {
            return Err(format!("argument {index} name mismatch"));
        }
    }
    if built.accounts.len() != 4 {
        return Err("account meta count".into());
    }
    for (index, meta) in built.accounts.iter().enumerate() {
        if meta.pubkey != keys[index] {
            return Err(format!("account {index} pubkey mismatch"));
        }
        check_meta_pair(meta.is_signer, meta.is_writable, &accounts[index], "transfer", index)?;
    }
    check_error_table(&vectors["errors"], transfer_error, "transfer")?;
    Ok(())
}

/// The v2 vault vectors, replayed through the v3-abi10 generated client.
pub fn check_vault_vectors() -> Result<(), String> {
    let root = v3_dir().join("vault");
    let vectors = read_json(&v2_dir().join("expected-vectors.json"))?;
    let idl = read_json(&root.join("idl.anchor.json"))?;
    if vectors["program"] != "vault" || vectors["instructionCount"] != 1 {
        return Err("vault fixture must have one instruction".into());
    }
    let spec = &vectors["instructions"][0];
    if spec["name"] != "vault" {
        return Err("vault instruction name mismatch".into());
    }
    let amount = u64_of(&spec["inputs"]["amount"], "amount")?;
    let bump = spec["inputs"]["bump"]
        .as_u64()
        .ok_or("bump is not a byte")?;
    if bump > 255 {
        return Err(format!("bump {bump} does not fit in u8"));
    }
    let owner = bytes32(&spec["inputs"]["owner"]["bytes"], "owner")?;
    expect_byte_hex(&owner, spec["inputs"]["owner"]["hex"].as_str().ok_or("owner hex")?, "owner")?;
    let program_id = bytes32(&vectors["programId"]["bytes"], "program id")?;
    let accounts = spec["accounts"]
        .as_array()
        .ok_or("accounts is not an array")?;
    if accounts.len() != 4 {
        return Err(format!("expected 4 accounts, found {}", accounts.len()));
    }
    let names = ["authority", "delegate", "vault", "mint"];
    let mut keys = Vec::with_capacity(4);
    for (index, row) in accounts.iter().enumerate() {
        if row["name"] != names[index] || row["index"] != index {
            return Err(format!("vault account {index} order or index mismatch"));
        }
        keys.push(bytes32(&row["bytes"], "account pubkey")?);
    }
    let built = vault_instruction(
        program_id,
        keys[0],
        keys[1],
        keys[2],
        keys[3],
        &VaultArgs {
            amount,
            bump: bump as u8,
            owner,
        },
    )
    .map_err(|err| format!("vault_instruction failed: {err:?}"))?;
    let wire = bytes_of(&spec["wire"]["bytes"], "wire")?;
    let wire_hex = spec["wire"]["hex"].as_str().ok_or("wire hex")?;
    expect_wire(&wire, wire_hex, "v2 vault wire")?;
    expect_wire(&built.data, wire_hex, "generated vault wire")?;
    let disc = bytes_of(&spec["wire"]["discriminator"]["bytes"], "discriminator")?;
    let idl_disc = bytes_of(&idl["instructions"][0]["discriminator"], "idl discriminator")?;
    if idl_disc != disc || idl["rootbit"]["instructionDiscriminator"] != false {
        return Err("vault discriminator metadata mismatch".into());
    }
    if built.accounts.len() != 4 {
        return Err("vault account meta count".into());
    }
    for (index, meta) in built.accounts.iter().enumerate() {
        if meta.pubkey != keys[index] {
            return Err(format!("vault account {index} pubkey mismatch"));
        }
        check_meta_pair(meta.is_signer, meta.is_writable, &accounts[index], "vault", index)?;
    }
    check_error_table(&vectors["errors"], vault_error, "vault")?;
    Ok(())
}

/// Boundary inputs: u64 0, 2^32, 2^53-1, 2^53, 2^53+1, 2^63, u64::MAX and u8 0/255.
pub fn check_boundaries() -> Result<(), String> {
    let values: [(&str, &str); 9] = [
        ("0", "0000000000000000"),
        ("1", "0100000000000000"),
        ("4294967296", "0000000001000000"),
        ("9007199254740991", "ffffffffffff1f00"),
        ("9007199254740992", "0000000000002000"),
        ("9007199254740993", "0100000000002000"),
        ("9223372036854775808", "0000000000000080"),
        ("18364758544493064720", "1032547698badcfe"),
        ("18446744073709551615", "ffffffffffffffff"),
    ];
    let key: [u8; 32] = core::array::from_fn(|i| i as u8);
    let key_hex = hex_of(&key);
    for (decimal, le_hex) in values {
        let quantity: u64 = decimal
            .parse()
            .map_err(|err| format!("quantity {decimal}: {err}"))?;
        for byte in [0u8, 255u8] {
            let expected = format!("{le_hex}{byte:02x}{key_hex}");
            let built = transfer_instruction(
                [0u8; 32],
                [1u8; 32],
                [2u8; 32],
                [3u8; 32],
                [4u8; 32],
                &TransferArgs {
                    quantity,
                    nonce: byte,
                    recipient: key,
                },
            )
            .map_err(|err| format!("transfer boundary failed: {err:?}"))?;
            expect_wire(&built.data, &expected, "transfer u64/u8 boundary")?;
        }
        let amount: u64 = decimal
            .parse()
            .map_err(|err| format!("amount {decimal}: {err}"))?;
        for bump in [0u8, 255u8] {
            let expected = format!("{le_hex}{bump:02x}{key_hex}");
            let built = vault_instruction(
                [0u8; 32],
                [1u8; 32],
                [2u8; 32],
                [3u8; 32],
                [4u8; 32],
                &VaultArgs {
                    amount,
                    bump,
                    owner: key,
                },
            )
            .map_err(|err| format!("vault boundary failed: {err:?}"))?;
            expect_wire(&built.data, &expected, "vault u64/u8 boundary")?;
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    #[test]
    fn transfer_vectors_match() {
        super::check_transfer_vectors().unwrap_or_else(|err| panic!("{err}"));
    }

    #[test]
    fn vault_vectors_match() {
        super::check_vault_vectors().unwrap_or_else(|err| panic!("{err}"));
    }

    #[test]
    fn boundary_vectors_match() {
        super::check_boundaries().unwrap_or_else(|err| panic!("{err}"));
    }
}
