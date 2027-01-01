//! Track G vesting withdrawal, pinocchio raw ABI. Offline synthetic only.
//! State (80 B): initialized u64 | beneficiary [32] | total | withdrawn | start | cliff | duration
//! ix 0 open(total,start,cliff,duration): [v writable, beneficiary signer]
//! ix 1 withdraw(now,amount): [v writable, beneficiary signer]
#![no_std]
use pinocchio::{no_allocator, nostd_panic_handler, program_entrypoint, AccountView, Address, ProgramResult};
#[path = "../../common_pinocchio.rs"]
mod c;
use c::*;
program_entrypoint!(process);
no_allocator!();
nostd_panic_handler!();

const SIZE: usize = 80;

fn process(program_id: &Address, accounts: &mut [AccountView], data: &[u8]) -> ProgramResult {
    if accounts.len() != 2 || data.is_empty() { return Err(err(BAD_INPUT)); }
    let tag = data[0];
    let (st, who) = accounts.split_at_mut(1);
    let v = &mut st[0];
    let who = &who[0];
    state_ok(v, program_id, SIZE)?;
    if !who.is_signer() { return Err(err(NOT_SIGNER)); }
    let mut d = v.try_borrow_mut()?;
    match tag {
        0 => {
            if data.len() != 33 { return Err(err(BAD_INPUT)); }
            let (total, start, cliff, duration) = (word(data, 1), word(data, 9), word(data, 17), word(data, 25));
            if word(&d, 0) != 0 { return Err(err(ALREADY_INIT)); }
            if total == 0 { return Err(err(REQUIRE + 0)); }
            if duration == 0 { return Err(err(REQUIRE + 1)); }
            if cliff < start { return Err(err(REQUIRE + 2)); }
            if cliff > add(start, duration)? { return Err(err(REQUIRE + 3)); }
            put(&mut d, 0, 1);
            d[8..40].copy_from_slice(who.address().as_ref());
            put(&mut d, 40, total);
            put(&mut d, 48, 0);
            put(&mut d, 56, start);
            put(&mut d, 64, cliff);
            put(&mut d, 72, duration);
            Ok(())
        }
        1 => {
            if data.len() != 17 { return Err(err(BAD_INPUT)); }
            let (now, amount) = (word(data, 1), word(data, 9));
            if word(&d, 0) != 1 { return Err(err(NOT_INIT)); }
            if !key_eq(&d[8..40], who.address().as_ref()) { return Err(err(WRONG_SIGNER)); }
            if amount == 0 { return Err(err(REQUIRE + 4)); }
            let (total, withdrawn, start, cliff, duration) = (word(&d, 40), word(&d, 48), word(&d, 56), word(&d, 64), word(&d, 72));
            let vested = if now < cliff { 0 } else if now >= add(start, duration)? { total } else { muldiv(total, now - start, duration)? };
            if vested < withdrawn { return Err(err(REQUIRE + 5)); }
            if amount > vested - withdrawn { return Err(err(REQUIRE + 6)); }
            put(&mut d, 48, add(withdrawn, amount)?);
            Ok(())
        }
        _ => Err(err(BAD_INPUT)),
    }
}
