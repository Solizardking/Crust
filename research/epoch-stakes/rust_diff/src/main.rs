//! Clean-room independent Rust verifier for the Crust Epoch-Stakes wire ABI.
//! Zero external dependencies; zero upstream source copied.
//! Reads raw snapshot bytes from a file path passed as argv[1] and prints JSON.

use std::collections::HashSet;
use std::env;
use std::fs;
use std::process;

const HEADER_LEN: usize = 24;
const ENTRY_LEN: usize = 40;
const MAX_ENTRIES: usize = 65535;

fn u16_le(b: &[u8], off: usize) -> u16 {
    u16::from_le_bytes([b[off], b[off + 1]])
}

fn u64_le(b: &[u8], off: usize) -> u64 {
    u64::from_le_bytes([
        b[off],
        b[off + 1],
        b[off + 2],
        b[off + 3],
        b[off + 4],
        b[off + 5],
        b[off + 6],
        b[off + 7],
    ])
}

fn verify(data: &[u8], slot_kind: &str) -> Result<(u64, u64, u16, u16, u16, u16, &'static str), String> {
    if data.len() < HEADER_LEN {
        return Err("buffer too short for 24-byte header".to_string());
    }
    let epoch = u64_le(data, 0);
    let total_stake = u64_le(data, 8);
    let count = u16_le(data, 16) as usize;
    let super_idx = u16_le(data, 18);
    let slow_idx = u16_le(data, 20);
    let fast_idx = u16_le(data, 22);

    let used = HEADER_LEN + count * ENTRY_LEN;
    if data.len() < used {
        return Err("buffer truncated for count".to_string());
    }
    if data[used..].iter().any(|&x| x != 0) {
        return Err("non-zero padding past used_len".to_string());
    }

    if count == 0 {
        if slot_kind == "previous" && data[..HEADER_LEN].iter().all(|&x| x == 0) {
            return Ok((0, 0, 0, 0, 0, 0, "valid_empty_previous_skipped"));
        }
        return Err("zero count only allowed for canonical all-zero previous".to_string());
    }
    if count > MAX_ENTRIES || total_stake == 0 {
        return Err("invalid count or zero total_stake".to_string());
    }

    let addr_base = HEADER_LEN + 8 * count;
    let mut seen: HashSet<[u8; 32]> = HashSet::with_capacity(count);
    let mut sum: u64 = 0;
    let mut prev: Option<(u64, [u8; 32])> = None;

    let t128 = total_stake as u128;
    let mut exp_slow: Option<u16> = None;
    let mut exp_super: Option<u16> = None;
    let mut exp_fast: Option<u16> = None;

    for i in 0..count {
        let s = u64_le(data, HEADER_LEN + 8 * i);
        if s == 0 {
            return Err("zero stake entry".to_string());
        }
        let mut key = [0u8; 32];
        key.copy_from_slice(&data[addr_base + 32 * i..addr_base + 32 * (i + 1)]);
        if !seen.insert(key) {
            return Err("duplicate vote account key".to_string());
        }
        if let Some((ps, pk)) = prev {
            if !(s < ps || (s == ps && key > pk)) {
                return Err("canonical order violation".to_string());
            }
        }
        sum = sum.checked_add(s).ok_or_else(|| "u64 sum overflow".to_string())?;
        let c128 = sum as u128;
        if exp_slow.is_none() && c128 * 5 >= t128 * 3 {
            exp_slow = Some(i as u16);
        }
        if exp_super.is_none() && c128 * 3 > t128 * 2 {
            exp_super = Some(i as u16);
        }
        if exp_fast.is_none() && c128 * 5 >= t128 * 4 {
            exp_fast = Some(i as u16);
        }
        prev = Some((s, key));
    }

    if sum != total_stake {
        return Err("stake sum mismatch".to_string());
    }
    if Some(slow_idx) != exp_slow || Some(super_idx) != exp_super || Some(fast_idx) != exp_fast {
        return Err("threshold index mismatch".to_string());
    }
    Ok((epoch, total_stake, count as u16, slow_idx, super_idx, fast_idx, "valid_canonical"))
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: crust-epoch-stakes-diff <snapshot.bin> [current|previous]");
        process::exit(2);
    }
    let slot_kind = args.get(2).map(String::as_str).unwrap_or("current");
    let data = match fs::read(&args[1]) {
        Ok(d) => d,
        Err(e) => {
            eprintln!("read error: {e}");
            process::exit(2);
        }
    };
    match verify(&data, slot_kind) {
        Ok((epoch, total, count, slow, sup, fast, status)) => {
            println!(
                r#"{{"valid":true,"status":"{status}","epoch":{epoch},"total_stake":{total},"count":{count},"ag_slow_index":{slow},"supermajority_index":{sup},"ag_fast_index":{fast},"authorization":false}}"#
            );
        }
        Err(err) => {
            let clean = err.replace('"', "'");
            println!(r#"{{"valid":false,"status":"refused","error":"{clean}","authorization":false}}"#);
        }
    }
}
