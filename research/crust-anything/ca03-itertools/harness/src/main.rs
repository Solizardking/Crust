//! CA-03 differential harness: deterministic synthetic inputs against the
//! pinned rust-itertools/itertools checkout (path dependency ../itertools,
//! commit 1cfc0a7e9a18dc223a61af9edcb010337df59165).
//!
//! `size_hint` is a private module upstream, so its exact pinned source is
//! included directly; Position and repeat_n go through the public API.
//! Output lines are compared against the generated Crust functions by
//! test_ca03.py. No live systems, keys, signing, or deployment.

#[path = "../../itertools/src/size_hint.rs"]
mod size_hint;

use itertools::{repeat_n, Position};
use size_hint::SizeHint;

const VALUES: &[usize] = &[
    0,
    1,
    2,
    3,
    4,
    10,
    (1usize << 32) - 1,
    1usize << 32,
    1usize << 63,
    usize::MAX - 1,
    usize::MAX,
];

fn enc(sh: SizeHint) -> (usize, u8, usize) {
    match sh {
        (low, Some(hi)) => (low, 1, hi),
        (low, None) => (low, 0, 0),
    }
}

fn hints() -> Vec<SizeHint> {
    let mut out = Vec::new();
    for &low in VALUES {
        out.push((low, None));
        for &hi in VALUES {
            out.push((low, Some(hi)));
        }
    }
    out
}

fn main() {
    let hs = hints();
    // Pairwise binary ops over a reduced hint set (boundary lows/highs,
    // present and absent) to keep output reviewable; scalars over all hints.
    let pair_values: &[usize] = &[0, 1, 3, 1usize << 32, usize::MAX - 1, usize::MAX];
    let mut pair_hints: Vec<SizeHint> = Vec::new();
    for &low in pair_values {
        pair_hints.push((low, None));
        for &hi in pair_values {
            pair_hints.push((low, Some(hi)));
        }
    }
    for &a in &pair_hints {
        for &b in &pair_hints {
            for (name, result) in [
                ("add", size_hint::add(a, b)),
                ("mul", size_hint::mul(a, b)),
                ("max", size_hint::max(a, b)),
                ("min", size_hint::min(a, b)),
            ] {
                let (al, ap, ah) = enc(a);
                let (bl, bp, bh) = enc(b);
                let (low, hp, hi) = enc(result);
                println!("{name} {al} {ap} {ah} {bl} {bp} {bh} {low} {hp} {hi}");
            }
        }
    }
    for &sh in &hs {
        for &x in VALUES {
            let (low_in, p, hi_in) = enc(sh);
            let (low, hp, hi) = enc(size_hint::add_scalar(sh, x));
            println!("add_scalar {low_in} {p} {hi_in} {x} {low} {hp} {hi}");
            let (low, hp, hi) = enc(size_hint::sub_scalar(sh, x));
            println!("sub_scalar {low_in} {p} {hi_in} {x} {low} {hp} {hi}");
        }
    }
    for is_first in [false, true] {
        for is_last in [false, true] {
            let pos = Position { is_first, is_last };
            println!(
                "position {} {} {} {}",
                is_first as u8,
                is_last as u8,
                pos.is_exactly_one() as u8,
                pos.is_middle() as u8
            );
        }
    }
    for n in [0usize, 1, 2, 3, 10, 100] {
        let it = repeat_n(7u64, n);
        let (low, hi) = it.size_hint();
        let count = repeat_n(7u64, n).count();
        println!("repeatn {n} {count} {low} {}", hi.unwrap());
    }
}
