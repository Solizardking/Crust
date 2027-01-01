/*
 * PL-04 isolated toy arithmetic kernels (C11, uint64_t / unsigned __int128).
 *
 * Semantics (checked, refuse-with-flag):
 *   - On valid inputs: ok = 1, output fields hold exact uint64_t results.
 *   - On refused inputs (overflow, d == 0, lo > hi, bps > 10000, n > 64):
 *     ok = 0, all output value fields set to 0.
 *
 * Isolation & inlining policy:
 *   - Each of the 6 kernels is an external-linkage function marked
 *     __attribute__((noinline)) so that:
 *       1. Its standalone symbol size and static instruction count can be
 *          measured cleanly in both -O2 and -Os builds.
 *       2. Bench mode calls each kernel without inlining or constant-folding
 *          away fixture inputs (so bench ns/op includes call/return overhead;
 *          documented in REPORT.md).
 *   - Compiling with -DKERNELS_ONLY -c emits an object file containing ONLY
 *     the 6 isolated kernels (no main/parser/benchmark harness).
 */

#ifndef KERNELS_ONLY
#define _POSIX_C_SOURCE 200809L
#endif

#include <stdint.h>

#define BPS_DENOM 10000ULL
#define SUM_ROWS_CAP 64ULL

#if defined(__GNUC__)
#define KERNEL_NOINLINE __attribute__((noinline))
#else
#define KERNEL_NOINLINE
#endif

typedef struct {
    uint64_t value;
    uint8_t ok;
} U64Result;

typedef struct {
    uint64_t fee;
    uint64_t net;
    uint8_t ok;
} FeeSplitResult;

/*
 * checked_add(a, b):
 *   Returns (ok=1, value=a+b) if a + b <= UINT64_MAX;
 *   otherwise refuses with (ok=0, value=0).
 */
KERNEL_NOINLINE U64Result checked_add(uint64_t a, uint64_t b) {
    U64Result r = {0, 0};
    if (a > UINT64_MAX - b) {
        return r;
    }
    r.value = a + b;
    r.ok = 1;
    return r;
}

/*
 * mul_div_floor(a, b, d):
 *   Returns (ok=1, value=floor((a * b) / d)) using 128-bit intermediate product.
 *   Refuses with (ok=0, value=0) if d == 0 or quotient > UINT64_MAX.
 */
KERNEL_NOINLINE U64Result mul_div_floor(uint64_t a, uint64_t b, uint64_t d) {
    U64Result r = {0, 0};
    if (d == 0) {
        return r;
    }
    unsigned __int128 prod = (unsigned __int128)a * (unsigned __int128)b;
    unsigned __int128 q = prod / (unsigned __int128)d;
    if (q > (unsigned __int128)UINT64_MAX) {
        return r;
    }
    r.value = (uint64_t)q;
    r.ok = 1;
    return r;
}

/*
 * mul_div_ceil(a, b, d):
 *   Returns (ok=1, value=ceil((a * b) / d)) using 128-bit intermediate product.
 *   Refuses with (ok=0, value=0) if d == 0 or ceil quotient > UINT64_MAX.
 */
KERNEL_NOINLINE U64Result mul_div_ceil(uint64_t a, uint64_t b, uint64_t d) {
    U64Result r = {0, 0};
    if (d == 0) {
        return r;
    }
    unsigned __int128 prod = (unsigned __int128)a * (unsigned __int128)b;
    unsigned __int128 q = prod / (unsigned __int128)d;
    unsigned __int128 rem = prod % (unsigned __int128)d;
    if (rem != 0) {
        q += 1;
    }
    if (q > (unsigned __int128)UINT64_MAX) {
        return r;
    }
    r.value = (uint64_t)q;
    r.ok = 1;
    return r;
}

/*
 * clamp(x, lo, hi):
 *   Clamps x to inclusive interval [lo, hi].
 *   Refuses with (ok=0, value=0) if lo > hi.
 */
KERNEL_NOINLINE U64Result clamp(uint64_t x, uint64_t lo, uint64_t hi) {
    U64Result r = {0, 0};
    if (lo > hi) {
        return r;
    }
    uint64_t v = x;
    if (v < lo) {
        v = lo;
    } else if (v > hi) {
        v = hi;
    }
    r.value = v;
    r.ok = 1;
    return r;
}

/*
 * fee_split_bps(amount, bps):
 *   Computes fee = floor(amount * bps / 10000), net = amount - fee.
 *   Refuses with (ok=0, fee=0, net=0) if bps > 10000.
 */
KERNEL_NOINLINE FeeSplitResult fee_split_bps(uint64_t amount, uint64_t bps) {
    FeeSplitResult r = {0, 0, 0};
    if (bps > BPS_DENOM) {
        return r;
    }
    unsigned __int128 prod = (unsigned __int128)amount * (unsigned __int128)bps;
    uint64_t fee = (uint64_t)(prod / (unsigned __int128)BPS_DENOM);
    r.fee = fee;
    r.net = amount - fee;
    r.ok = 1;
    return r;
}

/*
 * sum_rows(n):
 *   Bounded loop summing synthetic row formula:
 *     row(i) = ((i + 1) * 37) ^ ((i * i) + 11)   for i in [0, n)
 *   Refuses with (ok=0, value=0) if n > SUM_ROWS_CAP (64).
 */
KERNEL_NOINLINE U64Result sum_rows(uint64_t n) {
    U64Result r = {0, 0};
    if (n > SUM_ROWS_CAP) {
        return r;
    }
    uint64_t acc = 0;
    for (uint64_t i = 0; i < n; ++i) {
        uint64_t row = ((i + 1ULL) * 37ULL) ^ ((i * i) + 11ULL);
        acc += row;
    }
    r.value = acc;
    r.ok = 1;
    return r;
}

#ifndef KERNELS_ONLY

#include <ctype.h>
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef enum {
    K_CHECKED_ADD = 0,
    K_MUL_DIV_FLOOR = 1,
    K_MUL_DIV_CEIL = 2,
    K_CLAMP = 3,
    K_FEE_SPLIT_BPS = 4,
    K_SUM_ROWS = 5,
    K_COUNT = 6
} KernelId;

static const char *const KERNEL_NAMES[K_COUNT] = {
    "checked_add",
    "mul_div_floor",
    "mul_div_ceil",
    "clamp",
    "fee_split_bps",
    "sum_rows"
};

static const int KERNEL_ARITY[K_COUNT] = {2, 3, 3, 3, 2, 1};

typedef struct {
    KernelId kernel;
    uint64_t inputs[3];
    int n_inputs;
} FixtureVec;

typedef struct {
    FixtureVec *items;
    size_t count;
    size_t cap;
} FixtureList;

static char *read_entire_file(const char *path) {
    FILE *fp = fopen(path, "rb");
    if (!fp) {
        fprintf(stderr, "error: cannot open %s: %s\n", path, strerror(errno));
        return NULL;
    }
    if (fseek(fp, 0, SEEK_END) != 0) {
        fclose(fp);
        return NULL;
    }
    long sz = ftell(fp);
    if (sz < 0) {
        fclose(fp);
        return NULL;
    }
    rewind(fp);
    char *buf = (char *)malloc((size_t)sz + 1);
    if (!buf) {
        fclose(fp);
        return NULL;
    }
    size_t nread = fread(buf, 1, (size_t)sz, fp);
    fclose(fp);
    if (nread != (size_t)sz) {
        free(buf);
        return NULL;
    }
    buf[sz] = '\0';
    return buf;
}

static void skip_ws(const char **p) {
    while (**p && isspace((unsigned char)**p)) {
        (*p)++;
    }
}

static int parse_u64_strict(const char **p, uint64_t *out) {
    skip_ws(p);
    if (!isdigit((unsigned char)**p)) {
        return 0;
    }
    uint64_t val = 0;
    while (isdigit((unsigned char)**p)) {
        uint64_t d = (uint64_t)(**p - '0');
        if (val > (UINT64_MAX - d) / 10ULL) {
            return 0; /* overflow */
        }
        val = val * 10ULL + d;
        (*p)++;
    }
    *out = val;
    return 1;
}

static int parse_json_string(const char **p, char *buf, size_t bufsz) {
    skip_ws(p);
    if (**p != '"') {
        return 0;
    }
    (*p)++;
    size_t i = 0;
    while (**p && **p != '"') {
        if (**p == '\\') {
            (*p)++;
            if (!**p) {
                return 0;
            }
        }
        if (i + 1 < bufsz) {
            buf[i++] = **p;
        }
        (*p)++;
    }
    if (**p != '"') {
        return 0;
    }
    (*p)++;
    buf[i] = '\0';
    return 1;
}

static int parse_kernel_name(const char *name, KernelId *out) {
    for (int i = 0; i < K_COUNT; ++i) {
        if (strcmp(name, KERNEL_NAMES[i]) == 0) {
            *out = (KernelId)i;
            return 1;
        }
    }
    return 0;
}

/*
 * Minimal strict reader for fixtures.json vectors array.
 * Reads ONLY "kernel" and "inputs" from each vector object so the C harness
 * never relies on or cheats from "expected".
 */
static int load_fixtures(const char *path, FixtureList *out) {
    memset(out, 0, sizeof(*out));
    char *text = read_entire_file(path);
    if (!text) {
        return 0;
    }
    const char *p = strstr(text, "\"vectors\"");
    if (!p) {
        fprintf(stderr, "error: missing \"vectors\" key in %s\n", path);
        free(text);
        return 0;
    }
    p = strchr(p, '[');
    if (!p) {
        fprintf(stderr, "error: malformed \"vectors\" array in %s\n", path);
        free(text);
        return 0;
    }
    p++; /* past '[' */

    while (*p) {
        skip_ws(&p);
        if (*p == ']') {
            break;
        }
        if (*p == ',') {
            p++;
            continue;
        }
        if (*p != '{') {
            fprintf(stderr, "error: expected '{' in vectors array\n");
            free(text);
            free(out->items);
            return 0;
        }
        /* Find matching '}' of this vector object (respecting nested objects/strings). */
        const char *obj_start = p;
        int depth = 0;
        int in_str = 0;
        while (*p) {
            if (*p == '"' && (p == obj_start || *(p - 1) != '\\')) {
                in_str = !in_str;
            } else if (!in_str) {
                if (*p == '{') {
                    depth++;
                } else if (*p == '}') {
                    depth--;
                    if (depth == 0) {
                        p++;
                        break;
                    }
                }
            }
            p++;
        }
        if (depth != 0) {
            fprintf(stderr, "error: unterminated vector object\n");
            free(text);
            free(out->items);
            return 0;
        }
        const char *obj_end = p;

        /* Extract "kernel" inside [obj_start, obj_end). */
        const char *kpos = strstr(obj_start, "\"kernel\"");
        if (!kpos || kpos >= obj_end) {
            fprintf(stderr, "error: vector missing \"kernel\"\n");
            free(text);
            free(out->items);
            return 0;
        }
        kpos = strchr(kpos + 8, ':');
        if (!kpos || kpos >= obj_end) {
            free(text);
            free(out->items);
            return 0;
        }
        kpos++;
        char kname[64];
        if (!parse_json_string(&kpos, kname, sizeof(kname))) {
            fprintf(stderr, "error: bad kernel string\n");
            free(text);
            free(out->items);
            return 0;
        }
        KernelId kid;
        if (!parse_kernel_name(kname, &kid)) {
            fprintf(stderr, "error: unknown kernel '%s'\n", kname);
            free(text);
            free(out->items);
            return 0;
        }

        /* Extract "inputs" inside [obj_start, obj_end). */
        const char *ipos = strstr(obj_start, "\"inputs\"");
        if (!ipos || ipos >= obj_end) {
            fprintf(stderr, "error: vector missing \"inputs\"\n");
            free(text);
            free(out->items);
            return 0;
        }
        ipos = strchr(ipos + 8, '[');
        if (!ipos || ipos >= obj_end) {
            free(text);
            free(out->items);
            return 0;
        }
        ipos++;
        FixtureVec fv;
        memset(&fv, 0, sizeof(fv));
        fv.kernel = kid;
        while (ipos < obj_end) {
            skip_ws(&ipos);
            if (*ipos == ']') {
                break;
            }
            if (*ipos == ',') {
                ipos++;
                continue;
            }
            if (fv.n_inputs >= 3) {
                fprintf(stderr, "error: too many inputs for %s\n", kname);
                free(text);
                free(out->items);
                return 0;
            }
            if (!parse_u64_strict(&ipos, &fv.inputs[fv.n_inputs])) {
                fprintf(stderr, "error: invalid uint64 input for %s\n", kname);
                free(text);
                free(out->items);
                return 0;
            }
            fv.n_inputs++;
        }
        if (fv.n_inputs != KERNEL_ARITY[kid]) {
            fprintf(stderr, "error: arity mismatch for %s (got %d, expected %d)\n",
                    kname, fv.n_inputs, KERNEL_ARITY[kid]);
            free(text);
            free(out->items);
            return 0;
        }

        if (out->count == out->cap) {
            size_t new_cap = out->cap ? out->cap * 2 : 128;
            FixtureVec *ni = (FixtureVec *)realloc(out->items, new_cap * sizeof(FixtureVec));
            if (!ni) {
                free(text);
                free(out->items);
                return 0;
            }
            out->items = ni;
            out->cap = new_cap;
        }
        out->items[out->count++] = fv;
    }

    free(text);
    if (out->count == 0) {
        fprintf(stderr, "error: zero vectors loaded from %s\n", path);
        return 0;
    }
    return 1;
}

static int run_vectors(const FixtureList *fl) {
    for (size_t i = 0; i < fl->count; ++i) {
        const FixtureVec *v = &fl->items[i];
        switch (v->kernel) {
        case K_CHECKED_ADD: {
            uint64_t a = v->inputs[0], b = v->inputs[1];
            U64Result r = checked_add(a, b);
            if (r.ok) {
                if (r.value < a || r.value < b || (r.value - a) != b) {
                    fprintf(stderr, "inconsistency in checked_add\n");
                    return 1;
                }
            } else {
                if (r.value != 0 || a <= UINT64_MAX - b) {
                    fprintf(stderr, "inconsistency in checked_add refuse\n");
                    return 1;
                }
            }
            printf("checked_add %" PRIu64 " %" PRIu64 " -> ok=%u value=%" PRIu64 "\n",
                   a, b, (unsigned)r.ok, r.value);
            break;
        }
        case K_MUL_DIV_FLOOR: {
            uint64_t a = v->inputs[0], b = v->inputs[1], d = v->inputs[2];
            U64Result r = mul_div_floor(a, b, d);
            if (r.ok) {
                if (d == 0) {
                    fprintf(stderr, "inconsistency in mul_div_floor d==0\n");
                    return 1;
                }
                unsigned __int128 prod = (unsigned __int128)a * (unsigned __int128)b;
                unsigned __int128 qd = (unsigned __int128)r.value * (unsigned __int128)d;
                if (qd > prod || (prod - qd) >= (unsigned __int128)d) {
                    fprintf(stderr, "inconsistency in mul_div_floor bounds\n");
                    return 1;
                }
            } else if (r.value != 0) {
                fprintf(stderr, "inconsistency in mul_div_floor refuse\n");
                return 1;
            }
            printf("mul_div_floor %" PRIu64 " %" PRIu64 " %" PRIu64 " -> ok=%u value=%" PRIu64 "\n",
                   a, b, d, (unsigned)r.ok, r.value);
            break;
        }
        case K_MUL_DIV_CEIL: {
            uint64_t a = v->inputs[0], b = v->inputs[1], d = v->inputs[2];
            U64Result r = mul_div_ceil(a, b, d);
            if (r.ok) {
                if (d == 0) {
                    fprintf(stderr, "inconsistency in mul_div_ceil d==0\n");
                    return 1;
                }
                unsigned __int128 prod = (unsigned __int128)a * (unsigned __int128)b;
                unsigned __int128 qd = (unsigned __int128)r.value * (unsigned __int128)d;
                if (qd < prod || (qd - prod) >= (unsigned __int128)d) {
                    fprintf(stderr, "inconsistency in mul_div_ceil bounds\n");
                    return 1;
                }
            } else if (r.value != 0) {
                fprintf(stderr, "inconsistency in mul_div_ceil refuse\n");
                return 1;
            }
            printf("mul_div_ceil %" PRIu64 " %" PRIu64 " %" PRIu64 " -> ok=%u value=%" PRIu64 "\n",
                   a, b, d, (unsigned)r.ok, r.value);
            break;
        }
        case K_CLAMP: {
            uint64_t x = v->inputs[0], lo = v->inputs[1], hi = v->inputs[2];
            U64Result r = clamp(x, lo, hi);
            if (r.ok) {
                if (lo > hi || r.value < lo || r.value > hi) {
                    fprintf(stderr, "inconsistency in clamp\n");
                    return 1;
                }
            } else if (r.value != 0 || lo <= hi) {
                fprintf(stderr, "inconsistency in clamp refuse\n");
                return 1;
            }
            printf("clamp %" PRIu64 " %" PRIu64 " %" PRIu64 " -> ok=%u value=%" PRIu64 "\n",
                   x, lo, hi, (unsigned)r.ok, r.value);
            break;
        }
        case K_FEE_SPLIT_BPS: {
            uint64_t amount = v->inputs[0], bps = v->inputs[1];
            FeeSplitResult r = fee_split_bps(amount, bps);
            if (r.ok) {
                if (bps > BPS_DENOM || r.fee > amount || (r.fee + r.net) != amount) {
                    fprintf(stderr, "inconsistency in fee_split_bps\n");
                    return 1;
                }
            } else if (r.fee != 0 || r.net != 0 || bps <= BPS_DENOM) {
                fprintf(stderr, "inconsistency in fee_split_bps refuse\n");
                return 1;
            }
            printf("fee_split_bps %" PRIu64 " %" PRIu64 " -> ok=%u fee=%" PRIu64 " net=%" PRIu64 "\n",
                   amount, bps, (unsigned)r.ok, r.fee, r.net);
            break;
        }
        case K_SUM_ROWS: {
            uint64_t n = v->inputs[0];
            U64Result r = sum_rows(n);
            if (r.ok) {
                if (n > SUM_ROWS_CAP) {
                    fprintf(stderr, "inconsistency in sum_rows\n");
                    return 1;
                }
            } else if (r.value != 0 || n <= SUM_ROWS_CAP) {
                fprintf(stderr, "inconsistency in sum_rows refuse\n");
                return 1;
            }
            printf("sum_rows %" PRIu64 " -> ok=%u value=%" PRIu64 "\n",
                   n, (unsigned)r.ok, r.value);
            break;
        }
        default:
            fprintf(stderr, "internal error: unknown kernel id\n");
            return 1;
        }
    }
    return 0;
}

static uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static inline uint64_t mix_u64(uint64_t acc, uint64_t v) {
    return (acc * 1315423911ULL) ^ (v + 0x9e3779b97f4a7c15ULL);
}

static int run_bench(const FixtureList *fl, uint64_t iters) {
    if (iters == 0) {
        fprintf(stderr, "error: iters must be > 0\n");
        return 1;
    }

    /* Partition fixtures by kernel so inner loops execute one kernel cleanly. */
    FixtureVec *by_k[K_COUNT];
    size_t count_k[K_COUNT];
    for (int k = 0; k < K_COUNT; ++k) {
        by_k[k] = (FixtureVec *)malloc(fl->count * sizeof(FixtureVec));
        count_k[k] = 0;
        if (!by_k[k]) {
            return 1;
        }
    }
    for (size_t i = 0; i < fl->count; ++i) {
        KernelId kid = fl->items[i].kernel;
        by_k[kid][count_k[kid]++] = fl->items[i];
    }

    for (int k = 0; k < K_COUNT; ++k) {
        size_t nvec = count_k[k];
        if (nvec == 0) {
            fprintf(stderr, "error: no fixtures for %s\n", KERNEL_NAMES[k]);
            return 1;
        }
        const FixtureVec *vecs = by_k[k];
        uint64_t checksum = 0;
        uint64_t t0 = now_ns();
        for (uint64_t it = 0; it < iters; ++it) {
            for (size_t j = 0; j < nvec; ++j) {
                const uint64_t *in = vecs[j].inputs;
                switch ((KernelId)k) {
                case K_CHECKED_ADD: {
                    U64Result r = checked_add(in[0], in[1]);
                    checksum = mix_u64(checksum, r.value ^ (uint64_t)r.ok);
                    break;
                }
                case K_MUL_DIV_FLOOR: {
                    U64Result r = mul_div_floor(in[0], in[1], in[2]);
                    checksum = mix_u64(checksum, r.value ^ (uint64_t)r.ok);
                    break;
                }
                case K_MUL_DIV_CEIL: {
                    U64Result r = mul_div_ceil(in[0], in[1], in[2]);
                    checksum = mix_u64(checksum, r.value ^ (uint64_t)r.ok);
                    break;
                }
                case K_CLAMP: {
                    U64Result r = clamp(in[0], in[1], in[2]);
                    checksum = mix_u64(checksum, r.value ^ (uint64_t)r.ok);
                    break;
                }
                case K_FEE_SPLIT_BPS: {
                    FeeSplitResult r = fee_split_bps(in[0], in[1]);
                    checksum = mix_u64(checksum, r.fee ^ (r.net << 1) ^ (uint64_t)r.ok);
                    break;
                }
                case K_SUM_ROWS: {
                    U64Result r = sum_rows(in[0]);
                    checksum = mix_u64(checksum, r.value ^ (uint64_t)r.ok);
                    break;
                }
                default:
                    break;
                }
            }
        }
        uint64_t t1 = now_ns();
        uint64_t total_ops = iters * (uint64_t)nvec;
        uint64_t elapsed_ns = t1 - t0;
        double ns_per_op = (double)elapsed_ns / (double)total_ops;
        printf("bench %s ops=%" PRIu64 " checksum=0x%016" PRIx64 " elapsed_ns=%" PRIu64 " ns_per_op=%.4f\n",
               KERNEL_NAMES[k], total_ops, checksum, elapsed_ns, ns_per_op);
    }

    /* Also benchmark sum_rows scaling at fixed n in {1, 4, 8, 16}. */
    static const uint64_t row_ns[4] = {1, 4, 8, 16};
    for (int idx = 0; idx < 4; ++idx) {
        volatile uint64_t n_arg = row_ns[idx];
        uint64_t n_val = n_arg;
        uint64_t ops = iters * 8ULL;
        uint64_t checksum = 0;
        uint64_t t0 = now_ns();
        for (uint64_t it = 0; it < ops; ++it) {
            U64Result r = sum_rows(n_val);
            checksum = mix_u64(checksum, r.value ^ (uint64_t)r.ok);
        }
        uint64_t t1 = now_ns();
        uint64_t elapsed_ns = t1 - t0;
        double ns_per_op = (double)elapsed_ns / (double)ops;
        printf("bench_sum_rows n=%" PRIu64 " ops=%" PRIu64 " checksum=0x%016" PRIx64 " elapsed_ns=%" PRIu64 " ns_per_op=%.4f\n",
               n_val, ops, checksum, elapsed_ns, ns_per_op);
    }

    for (int k = 0; k < K_COUNT; ++k) {
        free(by_k[k]);
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage:\n  %s run <fixtures.json>\n  %s <fixtures.json>\n  %s bench <iters> [fixtures.json]\n",
                argv[0], argv[0], argv[0]);
        return 2;
    }

    if (strcmp(argv[1], "bench") == 0) {
        if (argc < 3) {
            fprintf(stderr, "error: bench requires <iters>\n");
            return 2;
        }
        char *endp = NULL;
        errno = 0;
        unsigned long long iters = strtoull(argv[2], &endp, 10);
        if (errno != 0 || !endp || *endp != '\0' || iters == 0) {
            fprintf(stderr, "error: invalid iters '%s'\n", argv[2]);
            return 2;
        }
        const char *fpath = (argc >= 4) ? argv[3] : "fixtures.json";
        FixtureList fl;
        if (!load_fixtures(fpath, &fl)) {
            return 1;
        }
        int rc = run_bench(&fl, (uint64_t)iters);
        free(fl.items);
        return rc;
    }

    const char *fpath = NULL;
    if (strcmp(argv[1], "run") == 0) {
        if (argc < 3) {
            fprintf(stderr, "error: run requires <fixtures.json>\n");
            return 2;
        }
        fpath = argv[2];
    } else {
        fpath = argv[1];
    }

    FixtureList fl;
    if (!load_fixtures(fpath, &fl)) {
        return 1;
    }
    int rc = run_vectors(&fl);
    free(fl.items);
    return rc;
}

#endif /* KERNELS_ONLY */
