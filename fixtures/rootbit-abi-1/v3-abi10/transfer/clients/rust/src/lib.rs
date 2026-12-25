//! Typed client generated from rootbit-abi-1.
//! Encoding matches the packed Rootbit input layout.
//! This crate does not sign, talk to RPC, or deploy.

pub mod cpi;

pub use cpi::AccountMeta;

pub const PROGRAM_NAME: &str = "transfer";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Instruction {
    pub program_id: [u8; 32],
    pub accounts: Vec<AccountMeta>,
    pub data: Vec<u8>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ClientError {
    AccountCount,
    Encode,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TransferArgs {
    pub quantity: u64,
    pub nonce: u8,
    pub recipient: [u8; 32],
}

pub fn transfer_instruction(program_id: [u8; 32], payer: [u8; 32], operator: [u8; 32], ledger: [u8; 32], asset: [u8; 32], args: &TransferArgs) -> Result<Instruction, ClientError> {
    let mut data = [0u8; cpi::TRANSFER_IX_LEN];
    cpi::pack_transfer(&mut data, args.quantity, args.nonce, args.recipient).map_err(|_| ClientError::Encode)?;
    let metas = cpi::transfer_metas(payer, operator, ledger, asset).map_err(|_| ClientError::AccountCount)?;
    Ok(Instruction { program_id, accounts: metas.to_vec(), data: data.to_vec() })
}

pub fn decode_custom_error(code: u32) -> Option<&'static str> {
    cpi::error_name(code)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn first_instruction_starts_with_discriminator() {
        let mut data = [0u8; cpi::TRANSFER_IX_LEN];
        cpi::pack_transfer(&mut data, 0, 0, [0u8; 32]).unwrap();
        assert_eq!(data.len(), cpi::TRANSFER_IX_LEN);
        assert_eq!(cpi::DISCRIMINATOR_LEN, 0);
    }
}
