//! Track G SPL token transfer with CPI, native solana-program. Same checks as the pinocchio lane.
use solana_program::{
    account_info::AccountInfo, entrypoint, entrypoint::ProgramResult, instruction::{AccountMeta, Instruction},
    program::invoke, pubkey::Pubkey,
};
#[path = "../../common_native.rs"]
mod c;
use c::*;
entrypoint!(process);

fn process(_program_id: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    if accounts.len() != 4 || data.len() != 8 { return Err(err(BAD_INPUT)); }
    let amount = word(data, 0);
    let source = &accounts[0];
    let dest = &accounts[1];
    let owner = &accounts[2];
    let token = &accounts[3];
    let token_id = pinocchio_token_id();
    if *token.key != token_id { return Err(err(BAD_INPUT)); }
    if !source.is_writable || !dest.is_writable { return Err(err(BAD_INPUT)); }
    if *source.owner != token_id || *dest.owner != token_id { return Err(err(NOT_OWNED)); }
    if source.data_len() != 165 || dest.data_len() != 165 { return Err(err(BAD_INPUT)); }
    if !owner.is_signer { return Err(err(NOT_SIGNER)); }
    if amount == 0 { return Err(err(REQUIRE)); }
    {
        let s = source.try_borrow_data()?;
        let d = dest.try_borrow_data()?;
        if s[108] != 1 || d[108] != 1 { return Err(err(BAD_INPUT)); }
        if s[0..32] != d[0..32] { return Err(err(REQUIRE + 1)); }
    }
    let mut ix = Vec::with_capacity(9);
    ix.push(3u8);
    ix.extend_from_slice(&amount.to_le_bytes());
    invoke(
        &Instruction {
            program_id: token_id,
            accounts: vec![AccountMeta::new(*source.key, false), AccountMeta::new(*dest.key, false), AccountMeta::new_readonly(*owner.key, true)],
            data: ix,
        },
        &[source.clone(), dest.clone(), owner.clone(), token.clone()],
    )
}

fn pinocchio_token_id() -> Pubkey {
    Pubkey::from_str_const("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
}
