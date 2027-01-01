#include <stdint.h>

uint64_t swap_quote(uint64_t amount, uint64_t reserve_in, uint64_t reserve_out) {
    uint64_t net = amount - amount * ((3u + 0u) + 3u) / 1000u;
    return (uint64_t)(((unsigned __int128)net * (unsigned __int128)reserve_out)
                    / ((unsigned __int128)reserve_in + (unsigned __int128)net));
}
