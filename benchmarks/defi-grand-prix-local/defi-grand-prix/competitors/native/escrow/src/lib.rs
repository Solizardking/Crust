//! Track G escrow settlement (SOL), native solana-program raw ABI. Same layout and checks as the pinocchio lane.
use solana_program::{
    account_info::AccountInfo, entrypoint, entrypoint::ProgramResult, instruction::{AccountMeta, Instruction},
    program::invoke, pubkey::Pubkey,
};
#[path = "../../common_native.rs"]
mod c;
use c::*;
entrypoint!(process);
const SIZE: usize = 80;
const RESERVE: u64 = 6960 * (SIZE as u64 + 128);

fn process(program_id: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    if accounts.len() != 3 || data.is_empty() { return Err(err(BAD_INPUT)); }
    let tag = data[0];
    let deal = &accounts[0];
    match tag {
        0 => {
            if data.len() != 41 { return Err(err(BAD_INPUT)); }
            let amount = word(data, 33);
            let buyer = &accounts[1];
            let system = &accounts[2];
            state_ok(deal, program_id, SIZE)?;
            if !buyer.is_signer || !buyer.is_writable { return Err(err(NOT_SIGNER)); }
            if *system.key != Pubkey::default() { return Err(err(BAD_INPUT)); }
            {
                let d = deal.try_borrow_data()?;
                if word(&d, 0) != 0 { return Err(err(ALREADY_INIT)); }
            }
            if amount == 0 { return Err(err(REQUIRE)); }
            let mut ix = Vec::with_capacity(12);
            ix.extend_from_slice(&2u32.to_le_bytes());
            ix.extend_from_slice(&amount.to_le_bytes());
            invoke(
                &Instruction { program_id: Pubkey::default(), accounts: vec![AccountMeta::new(*buyer.key, true), AccountMeta::new(*deal.key, false)], data: ix },
                &[buyer.clone(), deal.clone(), system.clone()],
            )?;
            if deal.lamports() < add(RESERVE, amount)? { return Err(err(REQUIRE + 1)); }
            let mut d = deal.try_borrow_mut_data()?;
            put(&mut d, 0, 1);
            d[8..40].copy_from_slice(buyer.key.as_ref());
            d[40..72].copy_from_slice(&data[1..33]);
            put(&mut d, 72, amount);
            Ok(())
        }
        1 | 2 => {
            if data.len() != 1 { return Err(err(BAD_INPUT)); }
            state_ok(deal, program_id, SIZE)?;
            let second = &accounts[1];
            let third = &accounts[2];
            let (buyer_key, seller_key, amount, total) = {
                let d = deal.try_borrow_data()?;
                if word(&d, 0) != 1 { return Err(err(NOT_INIT)); }
                let mut b = [0u8; 32];
                let mut s = [0u8; 32];
                b.copy_from_slice(&d[8..40]);
                s.copy_from_slice(&d[40..72]);
                (b, s, word(&d, 72), deal.lamports())
            };
            if tag == 1 {
                if !second.is_signer { return Err(err(NOT_SIGNER)); }
                if !key_eq(second.key.as_ref(), &buyer_key) { return Err(err(REQUIRE + 2)); }
                if !key_eq(third.key.as_ref(), &seller_key) { return Err(err(REQUIRE + 3)); }
                if !second.is_writable || !third.is_writable { return Err(err(BAD_INPUT)); }
                let to_buyer = sub(total, amount)?;
                **deal.try_borrow_mut_lamports()? = 0;
                **third.try_borrow_mut_lamports()? = add(third.lamports(), amount)?;
                **second.try_borrow_mut_lamports()? = add(second.lamports(), to_buyer)?;
            } else {
                if !second.is_signer { return Err(err(NOT_SIGNER)); }
                if !key_eq(second.key.as_ref(), &seller_key) { return Err(err(REQUIRE + 4)); }
                if !key_eq(third.key.as_ref(), &buyer_key) { return Err(err(REQUIRE + 5)); }
                if !third.is_writable { return Err(err(BAD_INPUT)); }
                **deal.try_borrow_mut_lamports()? = 0;
                **third.try_borrow_mut_lamports()? = add(third.lamports(), total)?;
            }
            deal.resize(0)?;
            deal.assign(&Pubkey::default());
            Ok(())
        }
        _ => Err(err(BAD_INPUT)),
    }
}
