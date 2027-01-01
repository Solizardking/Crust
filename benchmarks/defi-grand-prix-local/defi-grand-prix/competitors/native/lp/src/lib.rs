//! Track G liquidity pool deposits and withdrawals, native solana-program raw ABI. Same rules as the pinocchio lane.
use solana_program::{account_info::AccountInfo, entrypoint, entrypoint::ProgramResult, program_error::ProgramError, pubkey::Pubkey};
#[path = "../../common_native.rs"]
mod c;
use c::*;
entrypoint!(process);
const POOL: usize = 96;
const POS: usize = 80;
const MAX: u64 = 4294967295;

fn ceil_div(x: u64, d: u64) -> Result<u64, ProgramError> {
    if d == 0 { return Err(err(OVERFLOW)); }
    Ok(x / d + if x % d != 0 { 1 } else { 0 })
}

fn process(program_id: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    if data.is_empty() { return Err(err(BAD_INPUT)); }
    let tag = data[0];
    match tag {
        0 => {
            if accounts.len() != 2 || data.len() != 17 { return Err(err(BAD_INPUT)); }
            let (fee, protocol) = (word(data, 1), word(data, 9));
            let pool = &accounts[0];
            state_ok(pool, program_id, POOL)?;
            if !accounts[1].is_signer { return Err(err(NOT_SIGNER)); }
            let mut d = pool.try_borrow_mut_data()?;
            if word(&d, 0) != 0 { return Err(err(ALREADY_INIT)); }
            if fee > 1000 { return Err(err(REQUIRE)); }
            if protocol > fee { return Err(err(REQUIRE + 1)); }
            for i in (0..POOL).step_by(8) { put(&mut d, i, 0); }
            put(&mut d, 0, 1);
            d[8..40].copy_from_slice(accounts[1].key.as_ref());
            put(&mut d, 80, fee);
            put(&mut d, 88, protocol);
            Ok(())
        }
        1 => {
            if accounts.len() != 3 || data.len() != 1 { return Err(err(BAD_INPUT)); }
            let pos = &accounts[0];
            let pool = &accounts[1];
            let holder = &accounts[2];
            state_ok(pos, program_id, POS)?;
            if pool.owner != program_id || pool.data_len() != POOL { return Err(err(NOT_OWNED)); }
            if !holder.is_signer { return Err(err(NOT_SIGNER)); }
            {
                let pd = pool.try_borrow_data()?;
                if word(&pd, 0) != 1 { return Err(err(NOT_INIT)); }
            }
            let mut d = pos.try_borrow_mut_data()?;
            if word(&d, 0) != 0 { return Err(err(ALREADY_INIT)); }
            put(&mut d, 0, 1);
            d[8..40].copy_from_slice(pool.key.as_ref());
            d[40..72].copy_from_slice(holder.key.as_ref());
            put(&mut d, 72, 0);
            Ok(())
        }
        2 | 3 | 4 => {
            let want = if tag == 2 { 25 } else if tag == 3 { 17 } else { 9 };
            if accounts.len() != 3 || data.len() != want { return Err(err(BAD_INPUT)); }
            let pool = &accounts[0];
            let pos = &accounts[1];
            let holder = &accounts[2];
            state_ok(pool, program_id, POOL)?;
            state_ok(pos, program_id, POS)?;
            if !holder.is_signer { return Err(err(NOT_SIGNER)); }
            let mut dd = pool.try_borrow_mut_data()?;
            let mut sd = pos.try_borrow_mut_data()?;
            if word(&dd, 0) != 1 || word(&sd, 0) != 1 { return Err(err(NOT_INIT)); }
            if !key_eq(&sd[8..40], pool.key.as_ref()) || !key_eq(&sd[40..72], holder.key.as_ref()) {
                return Err(err(WRONG_SIGNER));
            }
            let (ra, rb, supply, shares) = (word(&dd, 40), word(&dd, 48), word(&dd, 56), word(&sd, 72));
            match tag {
                2 => {
                    let (a, b, claimed) = (word(data, 1), word(data, 9), word(data, 17));
                    if supply != 0 || ra != 0 || rb != 0 { return Err(err(REQUIRE)); }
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
                    if supply == 0 || ra == 0 || rb == 0 { return Err(err(REQUIRE)); }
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
                    if supply == 0 || ra == 0 || rb == 0 { return Err(err(REQUIRE)); }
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
