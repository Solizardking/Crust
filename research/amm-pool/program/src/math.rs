//! The numbers of the pool. No accounts here. `None` means: refuse.
//!
//! Every division rounds in favour of the pool. `swap` is the same function as in examples/programs/swap_pool.crust and
//! benchmarks/amm-arena/oracle.py; tests compare them.

/// Shares that belong to nobody. They make it useless to push the value of one share up before others deposit.
pub const LOCKED: u64 = 1_000;

fn down(a: u64, b: u64, d: u64) -> Option<u64> {
    (a as u128 * b as u128).checked_div(d as u128)?.try_into().ok()
}

fn up(a: u64, b: u64, d: u64) -> Option<u64> {
    let product = a as u128 * b as u128;
    let quotient = product.checked_div(d as u128)?;
    quotient.checked_add((product % d as u128 != 0) as u128)?.try_into().ok()
}

fn root(n: u128) -> u64 {
    let (mut low, mut high) = (0u128, 1u128 << 64);
    while high - low > 1 {
        let middle = (low + high) / 2;
        if middle * middle <= n { low = middle } else { high = middle }
    }
    low as u64
}

/// What the trader gets for `amount`, after the fee of 0.3%, which stays in the pool.
pub fn swap(amount: u64, reserve_in: u64, reserve_out: u64) -> Option<u64> {
    let net = amount.checked_sub(down(amount, 3, 1_000)?)?;
    let out = down(net, reserve_out, reserve_in.checked_add(net)?)?;
    reserve_in.checked_add(amount)?;
    (amount > 0 && out > 0 && out < reserve_out).then_some(out)
}

/// `(x, y, shares)`: what a deposit of at most `max_x` and `max_y` takes and gives. `supply` is without `LOCKED`.
pub fn add(max_x: u64, max_y: u64, x: u64, y: u64, supply: u64) -> Option<(u64, u64, u64)> {
    if x == 0 && y == 0 {
        let shares = root(max_x as u128 * max_y as u128).checked_sub(LOCKED)?;
        return (shares > 0).then_some((max_x, max_y, shares));
    }
    let all = supply.checked_add(LOCKED)?;
    // An unbounded limit may give more shares than fit; the other token then decides.
    let fits = |max: u64, reserve: u64| down(max, all, reserve).unwrap_or(u64::MAX);
    let shares = fits(max_x, x).min(fits(max_y, y));
    let (dx, dy) = (up(shares, x, all)?, up(shares, y, all)?);
    all.checked_add(shares)?;
    x.checked_add(dx)?;
    y.checked_add(dy)?;
    (shares > 0 && dx <= max_x && dy <= max_y).then_some((dx, dy, shares))
}

/// `(x, y)`: what `shares` are worth now.
pub fn remove(shares: u64, x: u64, y: u64, supply: u64) -> Option<(u64, u64)> {
    let all = supply.checked_add(LOCKED)?;
    let (dx, dy) = (down(shares, x, all)?, down(shares, y, all)?);
    (shares <= supply && dx > 0 && dy > 0).then_some((dx, dy))
}
