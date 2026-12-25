// CQ host adapter: arguments, input, output and exit codes. All JSON work is in stream.crust.
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#include "stream.h"

static uint8_t open_brackets[253];  // with the outer object and an empty innermost pair, the 255 levels jq 1.7 allows
static uint8_t out[1 << 20];
static uint64_t code[1024], slots[4 * 17], values[4 * 256], owners[256], seen[3 * 1024];
static const char type_names[] = "nullbooleannumberstringarrayobject";

static int fail(const char *what) {
    fprintf(stderr, "cq: %s: %s\n", what, strerror(errno));
    return 74;
}

static bool flush(uint64_t size) {
    for (uint64_t done = 0; done < size;) {
        const ssize_t wrote = write(1, out + done, size - done);
        if (wrote < 0 && errno == EINTR) continue;
        if (wrote < 0) return false;
        done += static_cast<uint64_t>(wrote);
    }
    return true;
}

// Map a regular file, or read a pipe to its end.
static bool load(int file, const uint8_t **data, uint64_t *size) {
    struct stat info;
    if (fstat(file, &info) == 0 && S_ISREG(info.st_mode) && info.st_size > 0 && lseek(file, 0, SEEK_CUR) == 0) {
        void *map = mmap(nullptr, static_cast<size_t>(info.st_size), PROT_READ, MAP_PRIVATE, file, 0);
        if (map != MAP_FAILED) {
            *data = static_cast<uint8_t *>(map);
            *size = static_cast<uint64_t>(info.st_size);
            return true;
        }
    }
    size_t room = 1 << 16, used = 0;
    uint8_t *buffer = static_cast<uint8_t *>(malloc(room));
    while (buffer) {
        const ssize_t got = read(file, buffer + used, room - used);
        if (got < 0 && errno == EINTR) continue;
        if (got < 0) return false;
        if (got == 0) {
            *data = buffer;
            *size = used;
            return true;
        }
        used += static_cast<size_t>(got);
        if (used == room) buffer = static_cast<uint8_t *>(realloc(buffer, room *= 2));
    }
    return false;
}

static int usage() {
    fputs("usage: cq [-c] [-r] FILTER [FILE]\n       cq -n empty\n", stderr);
    return 64;
}

int main(int argc, char **argv) {
    uint64_t raw = 0, compact = 0, ignored;
    bool null_input = false;
    int at = 1;
    for (; at < argc && argv[at][0] == '-' && argv[at][1]; ++at) {
        for (const char *flag = argv[at] + 1; *flag; ++flag) {
            if (*flag == 'r') raw = 1;
            else if (*flag == 'n') null_input = true;
            else if (*flag == 'c') compact = 1;
            else return usage();
        }
    }
    if (at >= argc || argc - at > 2) return usage();
    const char *filter = argv[at], *path = at + 1 < argc ? argv[at + 1] : nullptr;
    if (null_input) return strcmp(filter, "empty") == 0 && !path ? 0 : usage();
    // The Crust side reads the type names and the filter from one text.
    const uint64_t names = sizeof type_names - 1, length = names + strlen(filter);
    uint8_t *text = static_cast<uint8_t *>(malloc(length));
    if (!text) return fail("memory");
    memcpy(text, type_names, names);
    memcpy(text + names, filter, length - names);
    if (crust_prepare(text, length, code, 1024, slots, 4 * 17, open_brackets, sizeof open_brackets, &ignored)) {
        fputs("cq: this filter is not supported\n", stderr);
        return 3;
    }

    const int file = path ? open(path, O_RDONLY | O_CLOEXEC) : 0;
    const uint8_t *data;
    uint64_t size;
    if (file < 0 || !load(file, &data, &size)) return fail(path ? path : "stdin");
    uint64_t state[3] = {0, 0, 0}, more = 1;
    // Under `.[]` the array around each object uses up one level of nesting.
    const uint64_t depth = sizeof open_brackets - code[0];
    while (more) {
        const int32_t refused = crust_filter(data, size, text, length, code, 1024, slots, 4 * 17, raw, compact, open_brackets,
                                             depth, out, sizeof out, values, 4 * 256, owners, 256, seen, 3 * 1024, state, 3,
                                             &more);
        if (!flush(state[1])) return fail("stdout");
        if (refused) {
            fprintf(stderr, "cq: malformed or unsupported input in the value at byte %llu\n",
                    static_cast<unsigned long long>(state[0]));
            return 2;
        }
    }
    return 0;
}
