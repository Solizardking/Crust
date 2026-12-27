#![no_std]
#![allow(dead_code)]
//! no_std CPI helpers generated from rootbit-abi-1.
//! Compatible with solana-program / Anchor CPI: pack bytes and metas only.

pub const PROGRAM_NAME: &str = "transfer";
pub const DISCRIMINATOR_LEN: usize = 0;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct AccountMeta {
    pub pubkey: [u8; 32],
    pub is_signer: bool,
    pub is_writable: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CpiError {
    BufferTooSmall,
    AccountCount,
}

pub const TRANSFER_IX_LEN: usize = 41;

pub fn pack_transfer(out: &mut [u8], quantity: u64, nonce: u8, recipient: [u8; 32]) -> Result<usize, CpiError> {
    if out.len() < TRANSFER_IX_LEN { return Err(CpiError::BufferTooSmall); }
    out[0..8].copy_from_slice(&quantity.to_le_bytes());
    out[8..9].copy_from_slice(&nonce.to_le_bytes());
    out[9..41].copy_from_slice(&recipient);
    Ok(TRANSFER_IX_LEN)
}

pub fn transfer_metas(payer: [u8; 32], operator: [u8; 32], ledger: [u8; 32], asset: [u8; 32]) -> Result<[AccountMeta; 4], CpiError> {
    Ok([
        AccountMeta { pubkey: payer, is_signer: true, is_writable: true },
        AccountMeta { pubkey: operator, is_signer: true, is_writable: false },
        AccountMeta { pubkey: ledger, is_signer: false, is_writable: true },
        AccountMeta { pubkey: asset, is_signer: false, is_writable: false },
    ])
}

pub fn error_name(code: u32) -> Option<&'static str> {
    match code {
        16 => Some("MissingApproval"),
        17 => Some("LimitExceeded"),
        18 => Some("ZeroQuantity"),
        _ => None,
    }
}
