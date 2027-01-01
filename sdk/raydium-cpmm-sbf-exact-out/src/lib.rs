#![no_std]

//! Quote-only sBPF build of Raydium cp-swap `CurveCalculator::swap_base_output`
//! at commit 3d69122790e97cd6aff24e8ba95940793773f58c.
//!
//! Same raw ABI as Crust `sbpf-wide-expr`: one writable 48-byte account and
//! 80-byte instruction data. Words: x, y, out, trade_rate, creator_rate,
//! protocol_rate, fund_rate, creator_on_input, maximum.
//! Writes the required input to the first eight bytes. This is the curve
//! math, not the deployed Anchor program.

use core::panic::PanicInfo;

#[panic_handler]
fn panic(_info: &PanicInfo) -> ! {
    loop {}
}

const FEE_RATE_DENOMINATOR_VALUE: u64 = 1_000_000;
const IX: usize = 10392;
const OUT: usize = 96;

fn ceil_div(n: u128, d: u128) -> Option<u128> {
    if d == 0 {
        return None;
    }
    n.checked_add(d)?.checked_sub(1)?.checked_div(d)
}

fn calculate_pre_fee_amount(post_fee_amount: u128, trade_fee_rate: u64) -> Option<u128> {
    if trade_fee_rate == 0 {
        Some(post_fee_amount)
    } else {
        let numerator = post_fee_amount.checked_mul(u128::from(FEE_RATE_DENOMINATOR_VALUE))?;
        let denominator =
            u128::from(FEE_RATE_DENOMINATOR_VALUE).checked_sub(u128::from(trade_fee_rate))?;
        ceil_div(numerator, denominator)
    }
}

fn swap_base_output(
    output_amount: u128,
    input_vault_amount: u128,
    output_vault_amount: u128,
    trade_fee_rate: u64,
    creator_fee_rate: u64,
    is_creator_fee_on_input: bool,
) -> Option<u128> {
    let actual_output_amount = if is_creator_fee_on_input {
        output_amount
    } else {
        calculate_pre_fee_amount(output_amount, creator_fee_rate)?
    };
    let numerator = input_vault_amount.checked_mul(actual_output_amount)?;
    let denominator = output_vault_amount.checked_sub(actual_output_amount)?;
    let input_amount_swapped = ceil_div(numerator, denominator)?;
    if is_creator_fee_on_input {
        calculate_pre_fee_amount(input_amount_swapped, trade_fee_rate + creator_fee_rate)
    } else {
        calculate_pre_fee_amount(input_amount_swapped, trade_fee_rate)
    }
}

#[no_mangle]
pub unsafe extern "C" fn entrypoint(input: *mut u8) -> u64 {
    if *(input as *const u64) != 1 {
        return 1;
    }
    if *input.add(10) != 1 {
        return 1;
    }
    if *(input.add(88) as *const u64) != 48 {
        return 1;
    }
    if *(input.add(IX) as *const u64) != 80 {
        return 1;
    }
    let owner = input.add(48) as *const u64;
    let prog_id = input.add(IX + 88) as *const u64;
    if *owner != *prog_id
        || *owner.add(1) != *prog_id.add(1)
        || *owner.add(2) != *prog_id.add(2)
        || *owner.add(3) != *prog_id.add(3)
    {
        return 1;
    }

    let words = input.add(IX + 8) as *const u64;
    let x = *words;
    let y = *words.add(1);
    let out = *words.add(2);
    let trade_rate = *words.add(3);
    let creator_rate = *words.add(4);
    let creator_on_input = *words.add(7);
    let maximum = *words.add(8);

    if out == 0 || creator_on_input > 1 {
        return 1;
    }
    // swap_base_output splits the creator fee by trade_rate + creator_rate.
    // Both zero with the creator fee on the input divides by zero and returns None.
    if creator_on_input == 1 && trade_rate.checked_add(creator_rate) == Some(0) {
        return 1;
    }
    let quoted = match swap_base_output(
        u128::from(out),
        u128::from(x),
        u128::from(y),
        trade_rate,
        creator_rate,
        creator_on_input == 1,
    ) {
        Some(v) => v,
        None => return 1,
    };
    let gross = match u64::try_from(quoted) {
        Ok(v) => v,
        Err(_) => return 1,
    };
    if gross == 0 || gross > maximum {
        return 1;
    }
    *(input.add(OUT) as *mut u64) = gross;
    0
}
