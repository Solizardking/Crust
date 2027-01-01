//! Track G staking reward accounting, native solana-program raw ABI.
use solana_program::{account_info::AccountInfo, entrypoint, entrypoint::ProgramResult, pubkey::Pubkey};
#[path = "../../common_native.rs"]
mod c;
use c::*;
entrypoint!(process);
const SIZE: usize = 72;

fn process(program_id: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    if accounts.len() != 2 || data.len() != 17 { return Err(err(BAD_INPUT)); }
    let tag = data[0];
    let (amount, epoch) = (word(data, 1), word(data, 9));
    let s = &accounts[0];
    let who = &accounts[1];
    state_ok(s, program_id, SIZE)?;
    if !who.is_signer { return Err(err(NOT_SIGNER)); }
    let mut d = s.try_borrow_mut_data()?;
    if tag == 0 {
        if word(&d, 0) != 0 { return Err(err(ALREADY_INIT)); }
        put(&mut d, 0, 1);
        d[8..40].copy_from_slice(who.key.as_ref());
        put(&mut d, 40, 0);
        put(&mut d, 48, 0);
        put(&mut d, 56, epoch);
        put(&mut d, 64, amount);
        return Ok(());
    }
    if word(&d, 0) != 1 { return Err(err(NOT_INIT)); }
    if !key_eq(&d[8..40], who.key.as_ref()) { return Err(err(WRONG_SIGNER)); }
    if amount == 0 { return Err(err(REQUIRE)); }
    let last = word(&d, 56);
    if epoch < last { return Err(err(REQUIRE + 1)); }
    let (staked, rewards, pool) = (word(&d, 40), word(&d, 48), word(&d, 64));
    let w = muldiv(staked, epoch - last, 1000)?;
    match tag {
        1 => { put(&mut d, 40, add(staked, amount)?); put(&mut d, 48, add(rewards, w)?); }
        2 => {
            if amount > staked { return Err(err(REQUIRE + 2)); }
            put(&mut d, 40, staked - amount);
            put(&mut d, 48, add(rewards, w)?);
        }
        3 => {
            let acc = add(rewards, w)?;
            if acc < amount { return Err(err(REQUIRE + 3)); }
            if pool < amount { return Err(err(REQUIRE + 4)); }
            put(&mut d, 48, acc - amount);
            put(&mut d, 64, pool - amount);
        }
        _ => return Err(err(BAD_INPUT)),
    }
    put(&mut d, 56, epoch);
    Ok(())
}
