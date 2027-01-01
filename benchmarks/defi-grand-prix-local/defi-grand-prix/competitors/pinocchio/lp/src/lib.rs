//! Track G liquidity pool deposits and withdrawals, pinocchio raw ABI. Accounting ledger only
//! (no token custody), same rules as Crust research/liquidity-pools/program/fictional_lp_pool.crust.
//! Pool (96 B): initialized u64 | authority [32] | reserve_a | reserve_b | lp_supply | bucket_a | bucket_b | fee_bps | protocol_bps
//! Position (80 B): initialized u64 | pool [32] | holder [32] | shares
//! 0 create_pool(fee_bps, protocol_bps): [pool w, authority s]
//! 1 open_position: [position w, pool, holder s]
//! 2 initial_deposit(amount_a, amount_b, claimed_shares): [pool w, position w, holder s]
//! 3 deposit(amount_a, max_b): [pool w, position w, holder s]
//! 4 redeem(shares): [pool w, position w, holder s]
#![no_std]
use pinocchio::{no_allocator, nostd_panic_handler, program_entrypoint, AccountView, Address, ProgramResult};
#[path = "../../common_pinocchio.rs"]
mod c;
use c::*;
program_entrypoint!(process);
no_allocator!();
nostd_panic_handler!();

const POOL: usize = 96;
const POS: usize = 80;
const MAX: u64 = 4294967295;

fn ceil_div(x: u64, d: u64) -> Result<u64, pinocchio::error::ProgramError> {
    if d == 0 { return Err(err(OVERFLOW)); }
    Ok(x / d + if x % d != 0 { 1 } else { 0 })
}

fn process(program_id: &Address, accounts: &mut [AccountView], data: &[u8]) -> ProgramResult {
    if data.is_empty() { return Err(err(BAD_INPUT)); }
    let tag = data[0];
    match tag {
        0 => {
            if accounts.len() != 2 || data.len() != 17 { return Err(err(BAD_INPUT)); }
            let (fee, protocol) = (word(data, 1), word(data, 9));
            let (p, a) = accounts.split_at_mut(1);
            let pool = &mut p[0];
            state_ok(pool, program_id, POOL)?;
            if !a[0].is_signer() { return Err(err(NOT_SIGNER)); }
            let mut d = pool.try_borrow_mut()?;
            if word(&d, 0) != 0 { return Err(err(ALREADY_INIT)); }
            if fee > 1000 { return Err(err(REQUIRE + 0)); }
            if protocol > fee { return Err(err(REQUIRE + 1)); }
            for i in (0..POOL).step_by(8) { put(&mut d, i, 0); }
            put(&mut d, 0, 1);
            d[8..40].copy_from_slice(a[0].address().as_ref());
            put(&mut d, 80, fee);
            put(&mut d, 88, protocol);
            Ok(())
        }
        1 => {
            if accounts.len() != 3 || data.len() != 1 { return Err(err(BAD_INPUT)); }
            let (p, rest) = accounts.split_at_mut(1);
            let pos = &mut p[0];
            let pool = &rest[0];
            let holder = &rest[1];
            state_ok(pos, program_id, POS)?;
            if !pool.owned_by(program_id) || pool.data_len() != POOL { return Err(err(NOT_OWNED)); }
            if !holder.is_signer() { return Err(err(NOT_SIGNER)); }
            let pd = pool.try_borrow()?;
            if word(&pd, 0) != 1 { return Err(err(NOT_INIT)); }
            drop(pd);
            let mut d = pos.try_borrow_mut()?;
            if word(&d, 0) != 0 { return Err(err(ALREADY_INIT)); }
            put(&mut d, 0, 1);
            d[8..40].copy_from_slice(pool.address().as_ref());
            d[40..72].copy_from_slice(holder.address().as_ref());
            put(&mut d, 72, 0);
            Ok(())
        }
        2 | 3 | 4 => {
            let want = if tag == 2 { 25 } else if tag == 3 { 17 } else { 9 };
            if accounts.len() != 3 || data.len() != want { return Err(err(BAD_INPUT)); }
            let (p, rest) = accounts.split_at_mut(1);
            let pool = &mut p[0];
            let (p1, p2) = rest.split_at_mut(1);
            let pos = &mut p1[0];
            let holder = &p2[0];
            state_ok(pool, program_id, POOL)?;
            state_ok(pos, program_id, POS)?;
            let mut pool_key = [0u8; 32]; pool_key.copy_from_slice(pool.address().as_ref());
            if !holder.is_signer() { return Err(err(NOT_SIGNER)); }
            let mut dd = pool.try_borrow_mut()?;
            let mut sd = pos.try_borrow_mut()?;
            if word(&dd, 0) != 1 || word(&sd, 0) != 1 { return Err(err(NOT_INIT)); }
            if !key_eq(&sd[8..40], &pool_key) || !key_eq(&sd[40..72], holder.address().as_ref()) {
                return Err(err(WRONG_SIGNER));
            }
            let (ra, rb, supply, shares) = (word(&dd, 40), word(&dd, 48), word(&dd, 56), word(&sd, 72));
            match tag {
                2 => {
                    let (a, b, claimed) = (word(data, 1), word(data, 9), word(data, 17));
                    if supply != 0 || ra != 0 || rb != 0 { return Err(err(REQUIRE + 0)); }
                    if a == 0 || b == 0 { return Err(err(REQUIRE + 1)); }
                    if a > MAX || b > MAX { return Err(err(REQUIRE + 2)); }
                    if claimed == 0 || claimed > MAX { return Err(err(REQUIRE + 3)); }
                    if shares != 0 { return Err(err(REQUIRE + 4)); }
                    let prod = mul(a, b)?;
                    if mul(claimed, claimed)? > prod { return Err(err(REQUIRE + 5)); }
                    if claimed < MAX && mul(claimed + 1, claimed + 1)? <= prod { return Err(err(REQUIRE + 6)); }
                    put(&mut dd, 40, a);
                    put(&mut dd, 48, b);
                    put(&mut dd, 56, claimed);
                    put(&mut sd, 72, claimed);
                }
                3 => {
                    let (a, max_b) = (word(data, 1), word(data, 9));
                    if supply == 0 || ra == 0 || rb == 0 { return Err(err(REQUIRE + 0)); }
                    if a == 0 || a > MAX || max_b > MAX { return Err(err(REQUIRE + 1)); }
                    let matched_b = ceil_div(mul(a, rb)?, ra)?;
                    let minted = muldiv(a, supply, ra)?;
                    if matched_b > MAX { return Err(err(REQUIRE + 2)); }
                    let nra = add(ra, a)?;
                    let nrb = add(rb, matched_b)?;
                    let nsup = add(supply, minted)?;
                    if nra > MAX || nrb > MAX || nsup > MAX { return Err(err(REQUIRE + 3)); }
                    if minted == 0 { return Err(err(REQUIRE + 4)); }
                    if matched_b > max_b { return Err(err(REQUIRE + 5)); }
                    if shares > supply { return Err(err(REQUIRE + 6)); }
                    let nsh = add(shares, minted)?;
                    if nsh > MAX { return Err(err(REQUIRE + 7)); }
                    put(&mut dd, 40, nra);
                    put(&mut dd, 48, nrb);
                    put(&mut dd, 56, nsup);
                    put(&mut sd, 72, nsh);
                }
                _ => {
                    let sh = word(data, 1);
                    if supply == 0 || ra == 0 || rb == 0 { return Err(err(REQUIRE + 0)); }
                    if sh == 0 || sh > MAX { return Err(err(REQUIRE + 1)); }
                    if sh > shares { return Err(err(REQUIRE + 2)); }
                    let out_a = muldiv(sh, ra, supply)?;
                    let out_b = muldiv(sh, rb, supply)?;
                    if out_a == 0 && out_b == 0 { return Err(err(REQUIRE + 3)); }
                    put(&mut dd, 40, ra - out_a);
                    put(&mut dd, 48, rb - out_b);
                    put(&mut dd, 56, supply - sh);
                    put(&mut sd, 72, shares - sh);
                }
            }
            Ok(())
        }
        _ => Err(err(BAD_INPUT)),
    }
}
