// C++ glue: charge the Crust fee, then ask the Crust quote.
#include "fee.h"
#include "quote.h"
#include "route.h"

int32_t cpp_route(uint64_t amount, uint64_t bps, uint64_t reserve_in,
                  uint64_t reserve_out, uint64_t *out) {
    uint64_t charged;
    if (crust_fee(amount, bps, &charged)) return 1;
    if (charged > amount) return 1;
    return crust_quote(amount - charged, reserve_in, reserve_out, out);
}
