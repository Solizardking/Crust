//! Track G SPL token transfer with CPI, pinocchio. Offline synthetic only.
//! transfer(amount u64): [source w, destination w, owner s, token program]
//! Checks: amount > 0, source and destination owned by the classic SPL Token program and 165 bytes,
//! same mint, owner signed. The token program enforces the source authority and balance.
#![no_std]
use pinocchio::{no_allocator, nostd_panic_handler, program_entrypoint, AccountView, Address, ProgramResult};
use pinocchio_token::instructions::Transfer;
#[path = "../../common_pinocchio.rs"]
mod c;
use c::*;
program_entrypoint!(process);
no_allocator!();
nostd_panic_handler!();

const TOKEN: Address = Address::from_str_const("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA");

fn process(_program_id: &Address, accounts: &mut [AccountView], data: &[u8]) -> ProgramResult {
    if accounts.len() != 4 || data.len() != 8 { return Err(err(BAD_INPUT)); }
    let amount = word(data, 0);
    let source = &accounts[0];
    let dest = &accounts[1];
    let owner = &accounts[2];
    let token = &accounts[3];
    if token.address() != &TOKEN { return Err(err(BAD_INPUT)); }
    if !source.is_writable() || !dest.is_writable() { return Err(err(BAD_INPUT)); }
    if !source.owned_by(&TOKEN) || !dest.owned_by(&TOKEN) { return Err(err(NOT_OWNED)); }
    if source.data_len() != 165 || dest.data_len() != 165 { return Err(err(BAD_INPUT)); }
    if !owner.is_signer() { return Err(err(NOT_SIGNER)); }
    if amount == 0 { return Err(err(REQUIRE + 0)); }
    {
        let s = source.try_borrow()?;
        let d = dest.try_borrow()?;
        if s[108] != 1 || d[108] != 1 { return Err(err(BAD_INPUT)); }
        if s[0..32] != d[0..32] { return Err(err(REQUIRE + 1)); }
    }
    Transfer { from: source, to: dest, authority: owner, amount, multisig_signers: &[] as &[AccountView] }.invoke()
}
