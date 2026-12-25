// Zig module: calls native Crust through the C ABI emitted by crust_llvm.py.
extern fn crust_ledger_fee(amount: u64, bps: u64, out: *u64) u32;
extern fn crust_ledger_tier(volume: u64, out: *u64) u32;

/// Quote = qty * unit + Crust fee at the Crust volume tier (bps). 0 on trap.
export fn zig_quote(qty: u64, unit: u64) u64 {
    var bps: u64 = 0;
    if (crust_ledger_tier(qty, &bps) != 0) return 0;
    const gross = qty *% unit;
    var fee: u64 = 0;
    if (crust_ledger_fee(gross, bps, &fee) != 0) return 0;
    return gross +% fee;
}
