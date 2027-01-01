// Shared raw-ABI helpers for the Track G competitor programs (pinocchio).
use pinocchio::{error::ProgramError, AccountView};

pub const BAD_INPUT: u32 = 1;
pub const NOT_OWNED: u32 = 2;
pub const WRONG_SIGNER: u32 = 3;
pub const NOT_SIGNER: u32 = 4;
pub const ALREADY_INIT: u32 = 5;
pub const NOT_INIT: u32 = 6;
pub const REQUIRE: u32 = 10; // logical requirement failed (plus index)
pub const OVERFLOW: u32 = 40;

pub fn err(e: u32) -> ProgramError { ProgramError::Custom(e) }

pub fn word(b: &[u8], i: usize) -> u64 { u64::from_le_bytes(b[i..i + 8].try_into().unwrap()) }
pub fn put(b: &mut [u8], i: usize, v: u64) { b[i..i + 8].copy_from_slice(&v.to_le_bytes()); }

pub fn key_eq(a: &[u8], b: &[u8]) -> bool { a.len() == 32 && b.len() == 32 && a == b }

/// floor(a*b/c) with a 128-bit product; division by zero or a result above u64 fails.
pub fn muldiv(a: u64, b: u64, c: u64) -> Result<u64, ProgramError> {
    if c == 0 { return Err(err(OVERFLOW)); }
    let r = (a as u128) * (b as u128) / (c as u128);
    if r > u64::MAX as u128 { return Err(err(OVERFLOW)); }
    Ok(r as u64)
}
pub fn add(a: u64, b: u64) -> Result<u64, ProgramError> { a.checked_add(b).ok_or(err(OVERFLOW)) }
pub fn sub(a: u64, b: u64) -> Result<u64, ProgramError> { a.checked_sub(b).ok_or(err(OVERFLOW)) }
pub fn mul(a: u64, b: u64) -> Result<u64, ProgramError> { a.checked_mul(b).ok_or(err(OVERFLOW)) }

pub fn state_ok(a: &AccountView, program_id: &pinocchio::Address, size: usize) -> Result<(), ProgramError> {
    if !a.is_writable() { return Err(err(BAD_INPUT)); }
    if !a.owned_by(program_id) { return Err(err(NOT_OWNED)); }
    if a.data_len() != size { return Err(err(BAD_INPUT)); }
    Ok(())
}
