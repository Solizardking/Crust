// CQ Full host adapter: CLI args, file/stdin loading, lazy mmap arenas, stdout flush, exit codes.
// Dispatches fast streaming queries to unchanged stream/stream.crust and all other queries
// to cq_full.crust (both genuine host Crust compiled via host.py -> emit_c.py -> gcc).
#define _POSIX_C_SOURCE 200809L
#define _DEFAULT_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#include "stream.h"
#include "cq_full.h"

static uint8_t s_open_brackets[253];
static uint8_t s_out[1 << 20];
static uint64_t s_code[1024], s_slots[4 * 17], s_values[4 * 256], s_owners[256], s_seen[3 * 1024];
static const char s_type_names[] = "nullbooleannumberstringarrayobject";

static int fail(const char *what) {
    fprintf(stderr, "cq: %s: %s\n", what, strerror(errno));
    return 74;
}

static bool write_all(const uint8_t *buf, uint64_t size) {
    for (uint64_t done = 0; done < size;) {
        ssize_t wrote = write(1, buf + done, size - done);
        if (wrote < 0 && errno == EINTR) continue;
        if (wrote < 0) return false;
        done += (uint64_t)wrote;
    }
    return true;
}

static bool read_all_fd(int fd, uint8_t **data, uint64_t *size) {
    size_t room = 1 << 16, used = 0;
    uint8_t *buf = (uint8_t *)malloc(room);
    if (!buf) return false;
    for (;;) {
        ssize_t got = read(fd, buf + used, room - used);
        if (got < 0 && errno == EINTR) continue;
        if (got < 0) { free(buf); return false; }
        if (got == 0) { *data = buf; *size = (uint64_t)used; return true; }
        used += (size_t)got;
        if (used == room) {
            uint8_t *nb = (uint8_t *)realloc(buf, room *= 2);
            if (!nb) { free(buf); return false; }
            buf = nb;
        }
    }
}

static bool load_input_fd(int fd, const uint8_t **data, uint64_t *size, bool *mapped) {
    struct stat st;
    if (fstat(fd, &st) == 0 && S_ISREG(st.st_mode) && st.st_size > 0 && lseek(fd, 0, SEEK_CUR) == 0) {
        void *m = mmap(NULL, (size_t)st.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
        if (m != MAP_FAILED) { *data = (const uint8_t *)m; *size = (uint64_t)st.st_size; *mapped = true; return true; }
    }
    *mapped = false;
    uint8_t *buf = NULL;
    if (!read_all_fd(fd, &buf, size)) return false;
    *data = buf;
    return true;
}

static void *map_anon(size_t bytes) {
    void *p = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    return p == MAP_FAILED ? NULL : p;
}

static int usage(void) {
    fputs("usage: cq [-c] [-r] [-R] [-s] [-n] [-f FILE | FILTER] [FILE]\n", stderr);
    return 64;
}

static int try_stream(const char *filter, const char *path, uint64_t raw, uint64_t compact) {
    uint64_t names = sizeof s_type_names - 1;
    uint64_t flen = strlen(filter);
    uint64_t length = names + flen;
    uint8_t *text = (uint8_t *)malloc(length);
    if (!text) return -1;
    memcpy(text, s_type_names, names);
    memcpy(text + names, filter, flen);
    uint64_t ignored = 0;
    if (crust_prepare(text, length, s_code, 1024, s_slots, 4 * 17, s_open_brackets, sizeof s_open_brackets, &ignored) != 0) {
        free(text);
        return -1; // not in stream subset -> fall through to full VM
    }
    int fd = path ? open(path, O_RDONLY | O_CLOEXEC) : 0;
    const uint8_t *data = NULL;
    uint64_t size = 0;
    bool mapped = false;
    if (fd < 0 || !load_input_fd(fd, &data, &size, &mapped)) {
        free(text);
        if (fd >= 0 && path) close(fd);
        return fail(path ? path : "stdin");
    }
    uint64_t state[3] = {0, 0, 0}, more = 1;
    uint64_t depth = sizeof s_open_brackets - s_code[0];
    while (more) {
        int32_t refused = crust_filter(data, size, text, length, s_code, 1024, s_slots, 4 * 17, raw, compact,
                                       s_open_brackets, depth, s_out, sizeof s_out, s_values, 4 * 256,
                                       s_owners, 256, s_seen, 3 * 1024, state, 3, &more);
        if (!write_all(s_out, state[1])) { free(text); return fail("stdout"); }
        if (refused) {
            fprintf(stderr, "cq: malformed or unsupported input in the value at byte %llu\n", (unsigned long long)state[0]);
            free(text);
            return 2;
        }
    }
    free(text);
    if (fd >= 0 && path) close(fd);
    return 0;
}

int main(int argc, char **argv) {
    uint64_t raw_out = 0, compact = 0, raw_in = 0, slurp = 0, null_in = 0;
    const char *filter_file = NULL;
    int at = 1;
    for (; at < argc && argv[at][0] == '-' && argv[at][1]; ++at) {
        if (strcmp(argv[at], "--") == 0) { ++at; break; }
        for (const char *flag = argv[at] + 1; *flag; ++flag) {
            if (*flag == 'r') raw_out = 1;
            else if (*flag == 'c') compact = 1;
            else if (*flag == 'R') raw_in = 1;
            else if (*flag == 's') slurp = 1;
            else if (*flag == 'n') null_in = 1;
            else if (*flag == 'f') {
                if (flag[1] != '\0') { filter_file = flag + 1; break; }
                if (at + 1 >= argc) return usage();
                filter_file = argv[++at];
                break;
            } else return usage();
        }
    }

    uint8_t *filter_buf = NULL;
    uint64_t filter_len = 0;
    if (filter_file) {
        int ffd = open(filter_file, O_RDONLY | O_CLOEXEC);
        if (ffd < 0) return fail(filter_file);
        if (!read_all_fd(ffd, &filter_buf, &filter_len)) { close(ffd); return fail(filter_file); }
        close(ffd);
    } else {
        if (at >= argc) return usage();
        filter_len = strlen(argv[at]);
        filter_buf = (uint8_t *)malloc(filter_len + 1);
        if (!filter_buf) return fail("memory");
        memcpy(filter_buf, argv[at], filter_len);
        filter_buf[filter_len] = '\0';
        ++at;
    }
    const char *path = at < argc ? argv[at] : NULL;
    if (argc - at > 1) return usage();

    // Fast path: -n empty
    if (null_in && !filter_file && strcmp((const char *)filter_buf, "empty") == 0 && !path) {
        free(filter_buf);
        return 0;
    }

    // Fast path: unchanged zero-tree stream.crust for streaming JSON queries
    if (!filter_file && !null_in && !raw_in && !slurp) {
        int sr = try_stream((const char *)filter_buf, path, raw_out, compact);
        if (sr >= 0) { free(filter_buf); return sr; }
    }

    // Full host-Crust bytecode VM path
    const uint64_t HEAP_WORDS = 128ULL * 1024 * 1024;
    const uint64_t SBUF_BYTES = 128ULL * 1024 * 1024;
    const uint64_t PROG_WORDS = 32ULL * 1024 * 1024;
    const uint64_t STK_WORDS  = 64ULL * 1024 * 1024;
    const uint64_t OUT_BYTES  = 64ULL * 1024 * 1024;

    uint64_t hdr[64];
    memset(hdr, 0, sizeof hdr);
    // heap layout
    hdr[32] = 0;                          // str_meta base (8M * 2 = 16M)
    hdr[33] = 16ULL * 1024 * 1024;        // arr_meta base (4M * 4 = 16M)
    hdr[34] = 32ULL * 1024 * 1024;        // obj_meta base (2M * 6 = 12M)
    hdr[35] = 44ULL * 1024 * 1024;        // num_meta base (2M * 3 = 6M)
    hdr[36] = 50ULL * 1024 * 1024;        // arr_data base (56M)
    hdr[37] = 106ULL * 1024 * 1024;       // obj_data base (22M)
    hdr[38] = 56ULL * 1024 * 1024;        // arr_data cap
    hdr[39] = 22ULL * 1024 * 1024;        // obj_data cap
    // prog layout
    hdr[48] = 0;                          // toks base (4M)
    hdr[49] = 4ULL * 1024 * 1024;         // ast base (8M)
    hdr[50] = 12ULL * 1024 * 1024;        // code base (12M)
    hdr[51] = 24ULL * 1024 * 1024;        // defs base (6M)
    hdr[52] = 30ULL * 1024 * 1024;        // def_ht base (2M)
    hdr[53] = 2ULL * 1024 * 1024;         // def_ht size
    // stk layout
    hdr[56] = 0;                          // vs base (4M)
    hdr[57] = 4ULL * 1024 * 1024;         // cs base (12M)
    hdr[58] = 16ULL * 1024 * 1024;        // fs base (16M)
    hdr[59] = 32ULL * 1024 * 1024;        // undo base (12M)
    hdr[60] = 44ULL * 1024 * 1024;        // aux base (16M: 0..500k parse/sym, 500k..3M sort/tstk/vout, 3M..3.5M coll, 3.5M.. aux_meta)
    hdr[61] = 60ULL * 1024 * 1024;        // slot_tab base (4M -> 2M slots!)
    hdr[62] = 0;                          // undo sp

    hdr[16] = compact;
    hdr[17] = raw_out;
    hdr[18] = raw_in;
    hdr[19] = slurp;
    hdr[20] = null_in;

    uint64_t *heap = (uint64_t *)map_anon(HEAP_WORDS * 8);
    uint8_t  *sbuf = (uint8_t  *)map_anon(SBUF_BYTES);
    uint64_t *prog = (uint64_t *)map_anon(PROG_WORDS * 8);
    uint64_t *stk  = (uint64_t *)map_anon(STK_WORDS * 8);
    uint8_t  *out  = (uint8_t  *)map_anon(OUT_BYTES);
    if (!heap || !sbuf || !prog || !stk || !out) return fail("mmap");

    // Load filter at sbuf[0..filter_len]
    if (filter_len > SBUF_BYTES / 2) return fail("filter too large");
    memcpy(sbuf, filter_buf, filter_len);
    hdr[1] = filter_len;
    free(filter_buf);

    uint64_t ignored = 0;
    if (crust_cq_full_prepare(hdr, 64, heap, HEAP_WORDS, sbuf, SBUF_BYTES, prog, PROG_WORDS, stk, STK_WORDS,
                              0, filter_len, &ignored) != 0) {
        fputs("cq: this filter is not supported\n", stderr);
        return 3;
    }

    // Load input right after filter in sbuf
    uint64_t inp_off = hdr[1], inp_len = 0;
    if (!null_in) {
        int fd = path ? open(path, O_RDONLY | O_CLOEXEC) : 0;
        const uint8_t *idata = NULL;
        bool mapped = false;
        if (fd < 0 || !load_input_fd(fd, &idata, &inp_len, &mapped)) return fail(path ? path : "stdin");
        if (inp_off + inp_len > SBUF_BYTES) return fail("input too large");
        if (inp_len > 0) memcpy(sbuf + inp_off, idata, inp_len);
        hdr[1] = inp_off + inp_len;
        if (fd >= 0 && path) close(fd);
    }

    int32_t rc = crust_cq_full_run(hdr, 64, heap, HEAP_WORDS, sbuf, SBUF_BYTES, prog, PROG_WORDS, stk, STK_WORDS,
                                   out, OUT_BYTES, inp_off, inp_len, &ignored);
    if (hdr[7] > 0 && !write_all(out, hdr[7])) return fail("stdout");
    if (rc != 0 || hdr[13] != 0) {
        fprintf(stderr, "cq: runtime error\n");
        return 5;
    }
    return 0;
}
