//! Track G vesting withdrawal, native solana-program raw ABI. Same layout and checks as the pinocchio lane.
use solana_program::{account_info::AccountInfo, entrypoint, entrypoint::ProgramResult, pubkey::Pubkey};
#[path = "../../common_native.rs"]
mod c;
use c::*;
entrypoint!(process);
const SIZE: usize = 80;

fn process(program_id: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    if accounts.len() != 2 || data.is_empty() { return Err(err(BAD_INPUT)); }
    let tag = data[0];
    let v = &accounts[0];
    let who = &accounts[1];
    state_ok(v, program_id, SIZE)?;
    if !who.is_signer { return Err(err(NOT_SIGNER)); }
    let mut d = v.try_borrow_mut_data()?;
    match tag {
        0 => {
            if data.len() != 33 { return Err(err(BAD_INPUT)); }
            let (total, start, cliff, duration) = (word(data, 1), word(data, 9), word(data, 17), word(data, 25));
            if word(&d, 0) != 0 { return Err(err(ALREADY_INIT)); }
            if total == 0 { return Err(err(REQUIRE)); }
            if duration == 0 { return Err(err(REQUIRE + 1)); }
            if cliff < start { return Err(err(REQUIRE + 2)); }
            if cliff > add(start, duration)? { return Err(err(REQUIRE + 3)); }
            put(&mut d, 0, 1);
            d[8..40].copy_from_slice(who.key.as_ref());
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
            if !key_eq(&d[8..40], who.key.as_ref()) { return Err(err(WRONG_SIGNER)); }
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
