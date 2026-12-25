// C++ main: calls Zig (zig_quote) and native Crust (crust_ledger_*).
// Host binary = executable evidence only; no proof claim attaches to it.
#include <cinttypes>
#include <cstdio>

#include "ledger.h"

extern "C" uint64_t zig_quote(uint64_t qty, uint64_t unit);

int main() {
  uint64_t q = zig_quote(1200, 7);  // tier 25 bps: 8400 + 21
  uint64_t after = 0;
  uint32_t st = crust_ledger_settle(10000, q, 25, &after);
  bool ok = false;
  crust_ledger_admissible(10000, q, 25, &ok);
  uint64_t bad = 0;
  uint32_t trap = crust_ledger_settle(10, 100, 0, &bad);  // underflow -> status 1
  std::printf("quote=%" PRIu64 " settle_status=%u after=%" PRIu64 " admissible=%d underflow_status=%u\n",
              q, st, after, ok ? 1 : 0, trap);
  return (q == 8421 && st == 0 && after == 1558 && ok && trap == 1) ? 0 : 1;
}
