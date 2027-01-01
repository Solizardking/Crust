//! Track G escrow settlement (SOL), pinocchio raw ABI. Offline synthetic only.
//! State (80 B): initialized u64 | buyer [32] | seller [32] | amount u64
//! 0 open(seller [32], amount u64): [deal w, buyer w s, system program]  -- buyer pays amount in via System CPI
//! 1 release: [deal w, buyer w s, seller w]  -- amount to seller, rest (incl. reserve) to buyer, deal closed
//! 2 refund:  [deal w, seller s, buyer w]    -- everything to buyer, deal closed
#![no_std]
use pinocchio::{no_allocator, nostd_panic_handler, program_entrypoint, AccountView, Address, ProgramResult};
use pinocchio_system::instructions::Transfer;
#[path = "../../common_pinocchio.rs"]
mod c;
use c::*;
program_entrypoint!(process);
no_allocator!();
nostd_panic_handler!();

const SIZE: usize = 80;
// Crust's reserve rule: 6,960 lamports per byte of data plus 128 bytes.
const RESERVE: u64 = 6960 * (SIZE as u64 + 128);

fn process(program_id: &Address, accounts: &mut [AccountView], data: &[u8]) -> ProgramResult {
    if accounts.len() != 3 || data.is_empty() { return Err(err(BAD_INPUT)); }
    let tag = data[0];
    match tag {
        0 => {
            if data.len() != 41 { return Err(err(BAD_INPUT)); }
            let amount = word(data, 33);
            let (d0, rest) = accounts.split_at_mut(1);
            let deal = &mut d0[0];
            let buyer = &rest[0];
            let system = &rest[1];
            state_ok(deal, program_id, SIZE)?;
            if !buyer.is_signer() || !buyer.is_writable() { return Err(err(NOT_SIGNER)); }
            if system.address() != &Address::default() { return Err(err(BAD_INPUT)); }
            {
                let d = deal.try_borrow()?;
                if word(&d, 0) != 0 { return Err(err(ALREADY_INIT)); }
            }
            if amount == 0 { return Err(err(REQUIRE + 0)); }
            Transfer { from: buyer, to: deal, lamports: amount }.invoke()?;
            if deal.lamports() < add(RESERVE, amount)? { return Err(err(REQUIRE + 1)); }
            let mut d = deal.try_borrow_mut()?;
            put(&mut d, 0, 1);
            d[8..40].copy_from_slice(buyer.address().as_ref());
            d[40..72].copy_from_slice(&data[1..33]);
            put(&mut d, 72, amount);
            Ok(())
        }
        1 | 2 => {
            if data.len() != 1 { return Err(err(BAD_INPUT)); }
            let (d0, rest) = accounts.split_at_mut(1);
            let deal = &mut d0[0];
            let (s1, s2) = rest.split_at_mut(1);
            let second = &mut s1[0];
            let third = &mut s2[0];
            state_ok(deal, program_id, SIZE)?;
            let (buyer_key, seller_key, amount, total) = {
                let d = deal.try_borrow()?;
                if word(&d, 0) != 1 { return Err(err(NOT_INIT)); }
                let mut b = [0u8; 32];
                let mut s = [0u8; 32];
                b.copy_from_slice(&d[8..40]);
                s.copy_from_slice(&d[40..72]);
                (b, s, word(&d, 72), deal.lamports())
            };
            if tag == 1 {
                // release: second = buyer (signer, writable), third = seller (writable)
                if !second.is_signer() { return Err(err(NOT_SIGNER)); }
                if !key_eq(second.address().as_ref(), &buyer_key) { return Err(err(REQUIRE + 2)); }
                if !key_eq(third.address().as_ref(), &seller_key) { return Err(err(REQUIRE + 3)); }
                if !second.is_writable() || !third.is_writable() { return Err(err(BAD_INPUT)); }
                let to_buyer = sub(total, amount)?;
                deal.set_lamports(0);
                third.set_lamports(add(third.lamports(), amount)?);
                second.set_lamports(add(second.lamports(), to_buyer)?);
            } else {
                // refund: second = seller (signer), third = buyer (writable)
                if !second.is_signer() { return Err(err(NOT_SIGNER)); }
                if !key_eq(second.address().as_ref(), &seller_key) { return Err(err(REQUIRE + 4)); }
                if !key_eq(third.address().as_ref(), &buyer_key) { return Err(err(REQUIRE + 5)); }
                if !third.is_writable() { return Err(err(BAD_INPUT)); }
                deal.set_lamports(0);
                third.set_lamports(add(third.lamports(), total)?);
            }
            deal.close()?;
            Ok(())
        }
        _ => Err(err(BAD_INPUT)),
    }
}
