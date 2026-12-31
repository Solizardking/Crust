"""Offline, deterministic AMM hook policy model; no networking or CPI."""
from dataclasses import dataclass

U64_MAX = (1 << 64) - 1
BPS = 10_000
MAX_FEE_BPS = 100

def u64(value):
    return type(value) is int and 0 <= value <= U64_MAX

@dataclass(frozen=True)
class Pool:
    reserve_in: int
    reserve_out: int
    hook_id: str
    base_fee_bps: int
    fee_cap_bps: int

@dataclass(frozen=True)
class Quote:
    accepted: bool
    reason: str
    pool: Pool
    fee: int = 0
    output: int = 0

def preview(pool, amount, minimum_out, hook_id, context):
    """Context is a trusted *local fixture*, not a caller-authenticated runtime.
    No arbitrary callback; only the built-in, fixed pure fee policy.
    """
    def refuse(reason):
        return Quote(False, reason, pool)
    if not isinstance(pool, Pool):
        raise TypeError("Pool required")
    numbers = (pool.reserve_in, pool.reserve_out, pool.base_fee_bps,
               pool.fee_cap_bps, amount, minimum_out)
    if not all(u64(n) for n in numbers):
        return refuse("u64")
    if not (0 < pool.reserve_in and 0 < pool.reserve_out and 0 < amount):
        return refuse("zero")
    if hook_id != pool.hook_id or pool.hook_id != "fixed-fee-v1":
        return refuse("hook")
    # An untrusted user is not allowed to supply policy settings or price observations.
    # This context exists purely to test admission; it is not a runtime authenticator.
    if context != "isolated-model":
        return refuse("context")
    if not 0 <= pool.base_fee_bps <= pool.fee_cap_bps <= MAX_FEE_BPS:
        return refuse("fee_cap")
    if pool.reserve_in + amount > U64_MAX:
        return refuse("overflow")
    fee = amount * pool.base_fee_bps // BPS
    net = amount - fee
    output = net * pool.reserve_out // (pool.reserve_in + net)
    if not 0 < output < pool.reserve_out or output < minimum_out:
        return refuse("slippage")
    after = Pool(pool.reserve_in + amount, pool.reserve_out - output,
                 pool.hook_id, pool.base_fee_bps, pool.fee_cap_bps)
    if after.reserve_in * after.reserve_out < pool.reserve_in * pool.reserve_out:
        return refuse("invariant")
    return Quote(True, "ok", after, fee, output)
