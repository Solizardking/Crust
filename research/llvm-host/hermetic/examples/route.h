#pragma once
#include <stdint.h>
extern "C" int32_t cpp_route(uint64_t amount, uint64_t bps, uint64_t reserve_in,
                             uint64_t reserve_out, uint64_t *out);
