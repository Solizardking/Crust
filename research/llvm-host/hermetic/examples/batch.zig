// Zig entry point: route a batch through C++ and total it with Crust's checked add.
const add = @import("checked_add");

extern fn cpp_route(u64, u64, u64, u64, *u64) callconv(.c) i32;

/// 0 = success, 1 = some order trapped (out is untouched).
export fn zig_batch(amounts: [*]const u64, len: usize, bps: u64, reserve_in: u64, reserve_out: u64, out: *u64) callconv(.c) i32 {
    var total: u64 = 0;
    for (amounts[0..len]) |amount| {
        var one: u64 = undefined;
        if (cpp_route(amount, bps, reserve_in, reserve_out, &one) != 0) return 1;
        if (add.crust_checked_add(total, one, &total) != 0) return 1;
    }
    out.* = total;
    return 0;
}
