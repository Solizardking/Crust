#![no_std]

use pinocchio::{AccountView, Address, ProgramResult, error::ProgramError,
    no_allocator, nostd_panic_handler};

/// # Safety
/// The loader supplies the aligned Solana instruction buffer.
#[no_mangle]
pub unsafe extern "C" fn entrypoint(input: *mut u8) -> u64 {
    if unsafe { input.cast::<u64>().read_unaligned() } != 2 {
        return REJECT.into();
    }
    unsafe { pinocchio::entrypoint::process_entrypoint::<2>(input, process_instruction) }
}
no_allocator!();
nostd_panic_handler!();

const REJECT: ProgramError = ProgramError::Custom(1);
const HEADER: &[u8;8] = b"CTC1\0\0\0\0";

#[inline(always)]
fn word(data: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(data[offset..offset+8].try_into().unwrap())
}

#[inline(always)]
fn process_instruction(program: &Address, accounts: &[AccountView], ix: &[u8]) -> ProgramResult {
    let [src, dst] = accounts else { return Err(REJECT) };
    if ix.len() != 24 || src.address() == dst.address() ||
        !src.is_signer() || !src.is_writable() || !dst.is_writable() ||
        src.executable() || dst.executable() || !src.owned_by(program) ||
        !dst.owned_by(program) || src.data_len() != 96 || dst.data_len() != 96 {
        return Err(REJECT);
    }
    // The runtime gives distinct writable program-owned accounts for this
    // top-level slice; the address/length/owner guards precede both views.
    let left = unsafe { src.borrow_unchecked_mut() };
    let right = unsafe { dst.borrow_unchecked_mut() };
    if &left[..8] != HEADER || &right[..8] != HEADER ||
        &left[40..72] != src.address().as_ref() || left[8..40] != right[8..40] {
        return Err(REJECT);
    }
    let epoch = word(left,88);
    let nonce = word(left,80);
    let amount = word(ix,0);
    if epoch == 0 || word(right,88) == 0 || epoch != word(ix,16) ||
        nonce != word(ix,8) || amount == 0 { return Err(REJECT); }
    let next_nonce = nonce.checked_add(1).ok_or(REJECT)?;
    let next_left = word(left,72).checked_sub(amount).ok_or(REJECT)?;
    let next_right = word(right,72).checked_add(amount).ok_or(REJECT)?;
    left[72..80].copy_from_slice(&next_left.to_le_bytes());
    right[72..80].copy_from_slice(&next_right.to_le_bytes());
    left[80..88].copy_from_slice(&next_nonce.to_le_bytes());
    Ok(())
}
