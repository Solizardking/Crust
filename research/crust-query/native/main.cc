// Host adapter for native CQ. It opens the file, feeds bytes to Crust in order and
// prints the result. Grammar, number limits and arithmetic live in scan.crust.
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

extern "C" {
int32_t crust_step(uint64_t state, uint64_t byte, uint64_t *out);
int32_t crust_digit(uint64_t value, uint64_t byte, uint64_t *out);
int32_t crust_accumulate(uint64_t sum, uint64_t value, uint64_t *out);
}

static unsigned char buffer[1 << 16];

static int refuse(uint64_t offset) {
    fprintf(stderr, "cq: malformed or unsupported input at byte %llu\n", (unsigned long long)offset);
    return 2;
}

int main(int argc, char **argv) {
    if (argc != 3 || strcmp(argv[1], "add") != 0) {
        fprintf(stderr, "usage: cq add FILE\nsupported: one array of integers from 0 to 2^53-1\n");
        return 64;
    }
    const int file = open(argv[2], O_RDONLY | O_CLOEXEC);
    if (file < 0) {
        perror("cq");
        return 66;
    }
    uint64_t state = 0, value = 0, sum = 0, offset = 0;
    bool any = false;
    for (;;) {
        const ssize_t got = read(file, buffer, sizeof buffer);
        if (got < 0) {
            perror("cq");
            return 74;
        }
        if (got == 0) break;
        for (ssize_t i = 0; i < got; ++i, ++offset) {
            const uint64_t byte = buffer[i];
            uint64_t next;
            if (crust_step(state, byte, &next)) return refuse(offset);
            if (next == 2 || next == 3) {
                any = true;
                if (crust_digit(value, byte, &value)) return refuse(offset);
            } else if (state == 2 || state == 3) {
                if (crust_accumulate(sum, value, &sum)) return refuse(offset);
                value = 0;
            }
            state = next;
        }
    }
    if (state != 6) return refuse(offset);
    // jq defines `[] | add` as null.
    const int wrote = any ? printf("%llu\n", (unsigned long long)sum) : printf("null\n");
    return wrote < 0 || fflush(stdout) ? 74 : 0;
}
