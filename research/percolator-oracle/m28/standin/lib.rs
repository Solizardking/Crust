//! Stands in for Chainlink's program on a private test cluster only: it writes the instruction's data into its account.
//! It checks no signer. Never deploy it to a public network.
#![no_std]

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}

/// One account whose data has as many bytes as the instruction has.
///
/// # Safety
/// The runtime calls this with its own input.
#[no_mangle]
pub unsafe extern "C" fn entrypoint(input: *mut u8) -> u64 {
    let size = (input.add(88) as *const u64).read() as usize;
    if (input as *const u64).read() != 1 || size % 8 != 0 {
        return 1;
    }
    let data = input.add(96) as *mut u64;
    let after = input.add(96 + size + 10_240 + 8);
    if (after as *const u64).read() as usize != size {
        return 2;
    }
    let from = after.add(8) as *const u64;
    let mut at = 0;
    while at < size / 8 {
        data.add(at).write_volatile(from.add(at).read_volatile());
        at += 1;
    }
    0
}
