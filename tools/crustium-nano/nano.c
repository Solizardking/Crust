// SPDX-License-Identifier: MIT
// Crustium Nano (crustium-nano-profile/v2)
// Experimental offline bounded HTML/CSS/JS renderer with embedded 8x8 bitmap font
// and host-enforced wallet_policy.crust rules. NOT a general browser or OS sandbox.
#include "font8x8.h"
#include <quickjs.h>
#include <zlib.h>
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <math.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define W 320u
#define H 200u
#define MAX_NODES 64
#define MAX_DEPTH 16
#define MAX_RULES 64
#define MAX_DECLS 16
#define MAX_SCRIPTS 8
#define MAX_ID 32
#define MAX_CLASS 64
#define MAX_TAG 16
#define MAX_TEXT 256
#define MAX_BORDER 32
#define MAX_LISTENERS 32
#define MAX_LISTENERS_PER_NODE 4
#define MAX_DISPATCH_DEPTH 8
#define NANO_MAX_INPUT 32768

typedef enum {
    POS_STATIC = 0,
    POS_ABSOLUTE = 1
} PosMode;

typedef enum {
    DISP_BLOCK = 0,
    DISP_NONE = 1
} DispMode;

typedef struct {
    char prop[24];
    char val[64];
} Decl;

typedef struct {
    int spec;           // 1=tag, 2=.class, 3=#id
    int order;
    char sel[34];       // without '#' or '.'
    Decl decls[MAX_DECLS];
    int ndecls;
} CssRule;

typedef struct {
    PosMode position;
    DispMode display;
    int has_x, has_y, has_w, has_h;
    uint32_t x, y, w, h;
    uint32_t mt, mr, mb, ml;
    uint32_t pt, pr, pb, pl;
    int has_bg;
    uint32_t bg;
    uint32_t color;
    uint32_t border_w;
    uint32_t border_c;
    uint32_t font_size; // 8 or 16
} Style;

typedef struct {
    char tag[MAX_TAG + 1];
    char id[MAX_ID + 1];
    char cls[MAX_CLASS + 1];
    char text[MAX_TEXT + 1];
    int parent; // -1 for direct children of <body>
    int depth;
    Decl inline_decls[MAX_DECLS];
    int ninline;
    Style style;
    // Computed layout rectangle
    uint32_t rx, ry, rw, rh;
    int visible;
    // JS overrides (applied on top of cascaded style)
    int ov_bg, ov_color, ov_border_c, ov_display, ov_x, ov_y, ov_w, ov_h;
    uint32_t ov_bg_v, ov_color_v, ov_border_c_v, ov_x_v, ov_y_v, ov_w_v, ov_h_v;
    DispMode ov_display_v;
} Node;

typedef struct {
    const char *src;
    size_t len;
} ScriptSpan;

typedef struct {
    int node_idx;
    char type[16];
    JSValue fn;
} Listener;

static Node nodes[MAX_NODES];
static int node_count = 0;
static CssRule rules[MAX_RULES];
static int rule_count = 0;
static ScriptSpan scripts[MAX_SCRIPTS];
static int script_count = 0;
static Listener listeners[MAX_LISTENERS];
static int listener_count = 0;
static int dispatch_depth = 0;

static Style body_style;
static int is_v2 = 0;
static int has_meta_network = 0;
static char meta_network[32] = {0};
static int utf8_replacements = 0;
static int policy_checks = 0;
static int policy_refusals = 0;

static unsigned char pixels[H][W * 3 + 1];
static double js_deadline = 0.0;
static int err_reported = 0;

static int fail(const char *code, const char *fmt, ...) {
    if (!err_reported) {
        fprintf(stderr, "%s: ", code);
        va_list ap;
        va_start(ap, fmt);
        vfprintf(stderr, fmt, ap);
        va_end(ap);
        fputc('\n', stderr);
        err_reported = 1;
    }
    return 0;
}

static double now_sec(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)t.tv_sec + (double)t.tv_nsec / 1e9;
}

static int js_interrupt(JSContext *rt, void *opaque) {
    (void)rt; (void)opaque;
    return now_sec() > js_deadline;
}

// ============================================================================
// P3: Exact host equivalents of tools/crustium-nano/wallet_policy.crust
// ============================================================================
static int policy_allow_preview(uint64_t network, int is_public, int local_fixture,
                                int signed_request, int writes) {
    return (network == 1 || network == 2) && is_public && local_fixture &&
           !signed_request && !writes;
}

static int policy_fits_viewport(uint64_t x, uint64_t y, uint64_t w, uint64_t h) {
    if (x >= W || y >= H || w == 0 || h == 0) return 0;
    return w <= (uint64_t)W - x && h <= (uint64_t)H - y;
}

static int parse_u64_strict(const char *s, uint64_t *out) {
    if (!s || !*s) return 0;
    uint64_t v = 0;
    for (const char *p = s; *p; p++) {
        if (*p < '0' || *p > '9') return 0;
        uint64_t d = (uint64_t)(*p - '0');
        if (v > (UINT64_MAX - d) / 10u) return 0;
        v = v * 10u + d;
    }
    *out = v;
    return 1;
}

static int parse_bool_cli(const char *s, int *out) {
    if (!strcmp(s, "true") || !strcmp(s, "1")) { *out = 1; return 1; }
    if (!strcmp(s, "false") || !strcmp(s, "0")) { *out = 0; return 1; }
    return 0;
}

// ============================================================================
// Validation helpers
// ============================================================================
static int is_ident_char(unsigned char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
           (c >= '0' && c <= '9') || c == '_' || c == '-';
}

static int valid_id(const char *s) {
    size_t n = strlen(s);
    if (!n || n > MAX_ID) return 0;
    for (size_t i = 0; i < n; i++) if (!is_ident_char((unsigned char)s[i])) return 0;
    return 1;
}

static int valid_class_list(const char *s) {
    size_t n = strlen(s);
    if (n > MAX_CLASS) return 0;
    if (!n) return 1;
    size_t tok = 0;
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c == ' ') { tok = 0; continue; }
        if (!is_ident_char(c)) return 0;
        if (++tok > MAX_ID) return 0;
    }
    return 1;
}

static int has_class(const char *cls, const char *target) {
    size_t tlen = strlen(target);
    if (!tlen) return 0;
    const char *p = cls;
    while (*p) {
        while (*p == ' ') p++;
        if (!*p) break;
        const char *end = p;
        while (*end && *end != ' ') end++;
        if ((size_t)(end - p) == tlen && !memcmp(p, target, tlen)) return 1;
        p = end;
    }
    return 0;
}

static int parse_color(const char *s, uint32_t *out) {
    if (strlen(s) != 7 || s[0] != '#') return 0;
    uint32_t c = 0;
    for (int i = 1; i < 7; i++) {
        unsigned char a = (unsigned char)s[i];
        uint32_t v;
        if (a >= '0' && a <= '9') v = (uint32_t)(a - '0');
        else if (a >= 'a' && a <= 'f') v = (uint32_t)(a - 'a' + 10);
        else if (a >= 'A' && a <= 'F') v = (uint32_t)(a - 'A' + 10);
        else return 0;
        c = (c << 4) | v;
    }
    *out = c;
    return 1;
}

static int parse_px(const char *s, uint32_t *out) {
    size_t n = strlen(s);
    if (n < 3 || strcmp(s + n - 2, "px") != 0) return 0;
    uint64_t v = 0;
    for (size_t i = 0; i < n - 2; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        uint64_t d = (uint64_t)(s[i] - '0');
        if (v > (UINT32_MAX - d) / 10u) return 0;
        v = v * 10u + d;
    }
    *out = (uint32_t)v;
    return 1;
}

// Strict UTF-8 decoder: returns bytes consumed (1..4) and codepoint, or 0 on invalid UTF-8.
static size_t utf8_next(const unsigned char *s, size_t len, uint32_t *cp) {
    if (!len) return 0;
    unsigned char b0 = s[0];
    if (b0 < 0x80) {
        if (b0 < 0x20 || b0 == 0x7F) return 0; // disallow ASCII control chars
        *cp = b0;
        return 1;
    }
    if ((b0 & 0xE0) == 0xC0) {
        if (len < 2 || (s[1] & 0xC0) != 0x80) return 0;
        uint32_t c = ((uint32_t)(b0 & 0x1F) << 6) | (uint32_t)(s[1] & 0x3F);
        if (c < 0x80) return 0; // overlong
        *cp = c;
        return 2;
    }
    if ((b0 & 0xF0) == 0xE0) {
        if (len < 3 || (s[1] & 0xC0) != 0x80 || (s[2] & 0xC0) != 0x80) return 0;
        uint32_t c = ((uint32_t)(b0 & 0x0F) << 12) | ((uint32_t)(s[1] & 0x3F) << 6) |
                     (uint32_t)(s[2] & 0x3F);
        if (c < 0x800 || (c >= 0xD800 && c <= 0xDFFF)) return 0; // overlong or surrogate
        *cp = c;
        return 3;
    }
    if ((b0 & 0xF8) == 0xF0) {
        if (len < 4 || (s[1] & 0xC0) != 0x80 || (s[2] & 0xC0) != 0x80 || (s[3] & 0xC0) != 0x80) return 0;
        uint32_t c = ((uint32_t)(b0 & 0x07) << 18) | ((uint32_t)(s[1] & 0x3F) << 12) |
                     ((uint32_t)(s[2] & 0x3F) << 6) | (uint32_t)(s[3] & 0x3F);
        if (c < 0x10000 || c > 0x10FFFF) return 0;
        *cp = c;
        return 4;
    }
    return 0;
}

static int validate_text_utf8(const char *s, size_t n) {
    size_t i = 0;
    while (i < n) {
        uint32_t cp = 0;
        size_t adv = utf8_next((const unsigned char *)s + i, n - i, &cp);
        if (!adv) return 0;
        i += adv;
    }
    return 1;
}

static int is_supported_tag(const char *t) {
    static const char *const allowed[] = {
        "div", "section", "p", "span", "h1", "h2", "button", NULL
    };
    for (int i = 0; allowed[i]; i++) if (!strcmp(t, allowed[i])) return 1;
    return 0;
}

static int find_by_id(const char *id) {
    for (int i = 0; i < node_count; i++) {
        if (nodes[i].id[0] && !strcmp(nodes[i].id, id)) return i;
    }
    return -1;
}

static int node_matches_selector(int idx, const char *sel) {
    if (!sel || !*sel) return 0;
    if (sel[0] == '#') return nodes[idx].id[0] && !strcmp(nodes[idx].id, sel + 1);
    if (sel[0] == '.') return has_class(nodes[idx].cls, sel + 1);
    return !strcmp(nodes[idx].tag, sel);
}

static void trim_inplace(char *s) {
    size_t len = strlen(s);
    while (len && (s[len - 1] == ' ' || s[len - 1] == '\t' || s[len - 1] == '\r' || s[len - 1] == '\n')) {
        s[--len] = 0;
    }
    size_t start = 0;
    while (s[start] == ' ' || s[start] == '\t' || s[start] == '\r' || s[start] == '\n') start++;
    if (start) memmove(s, s + start, len - start + 1);
}

static void to_lower_inplace(char *s) {
    for (; *s; s++) if (*s >= 'A' && *s <= 'Z') *s = (char)(*s - 'A' + 'a');
}

// ============================================================================
// CSS parser & cascade
// ============================================================================
static int contains_ci(const char *hay, const char *needle) {
    size_t nlen = strlen(needle);
    for (const char *p = hay; *p; p++) {
        size_t i = 0;
        while (i < nlen && p[i] && tolower((unsigned char)p[i]) == tolower((unsigned char)needle[i])) i++;
        if (i == nlen) return 1;
    }
    return 0;
}

static int parse_decl_list(const char *text, Decl *out, int *count, int max_decls) {
    char buf[1024];
    size_t tlen = strlen(text);
    if (tlen >= sizeof(buf)) return fail("E_CSS", "style block too long");
    memcpy(buf, text, tlen + 1);
    if (contains_ci(buf, "url(") || contains_ci(buf, "var(") ||
        contains_ci(buf, "calc(") || contains_ci(buf, "expression(")) {
        return fail("E_CSS", "unsupported CSS function");
    }
    char *p = buf;
    while (*p) {
        char *semi = strchr(p, ';');
        if (semi) *semi = 0;
        trim_inplace(p);
        if (*p) {
            char *colon = strchr(p, ':');
            if (!colon) return fail("E_CSS", "missing ':' in declaration '%s'", p);
            *colon = 0;
            char *prop = p;
            char *val = colon + 1;
            trim_inplace(prop);
            trim_inplace(val);
            to_lower_inplace(prop);
            if (!*prop || !*val) return fail("E_CSS", "empty CSS property or value");
            if (strlen(prop) >= 24 || strlen(val) >= 64) return fail("E_CSS", "CSS token too long");
            if (*count >= max_decls) return fail("E_CSS", "too many CSS declarations");
            strcpy(out[*count].prop, prop);
            strcpy(out[*count].val, val);
            (*count)++;
        }
        if (!semi) break;
        p = semi + 1;
    }
    return 1;
}

static int parse_selector_token(const char *raw, int *spec, char *out) {
    char s[40];
    size_t n = strlen(raw);
    if (!n || n >= sizeof(s)) return fail("E_CSS", "invalid CSS selector length");
    memcpy(s, raw, n + 1);
    trim_inplace(s);
    if (!*s) return fail("E_CSS", "empty CSS selector");
    if (strpbrk(s, " >+~[]:*()@")) return fail("E_CSS", "unsupported CSS selector '%s'", s);
    if (s[0] == '#') {
        if (!valid_id(s + 1)) return fail("E_CSS", "invalid id selector '%s'", s);
        *spec = 3; strcpy(out, s + 1); return 1;
    }
    if (s[0] == '.') {
        if (!valid_id(s + 1)) return fail("E_CSS", "invalid class selector '%s'", s);
        *spec = 2; strcpy(out, s + 1); return 1;
    }
    to_lower_inplace(s);
    if (strcmp(s, "body") != 0 && !is_supported_tag(s)) {
        return fail("E_CSS", "unsupported tag selector '%s'", s);
    }
    *spec = 1; strcpy(out, s); return 1;
}

static int parse_stylesheet(const char *src, size_t len) {
    is_v2 = 1;
    char *buf = malloc(len + 1);
    if (!buf) return fail("E_IO", "oom");
    memcpy(buf, src, len);
    buf[len] = 0;
    if (strchr(buf, '@')) { free(buf); return fail("E_CSS", "CSS at-rules are unsupported"); }
    if (strstr(buf, "/*")) { free(buf); return fail("E_CSS", "CSS comments are unsupported"); }
    char *p = buf;
    while (*p) {
        while (*p && isspace((unsigned char)*p)) p++;
        if (!*p) break;
        char *lbrace = strchr(p, '{');
        if (!lbrace) { free(buf); return fail("E_CSS", "expected '{' in stylesheet"); }
        *lbrace = 0;
        char *rbrace = strchr(lbrace + 1, '}');
        if (!rbrace) { free(buf); return fail("E_CSS", "expected '}' in stylesheet"); }
        *rbrace = 0;
        Decl decls[MAX_DECLS];
        int ndecls = 0;
        if (!parse_decl_list(lbrace + 1, decls, &ndecls, MAX_DECLS)) { free(buf); return 0; }
        // Split comma-separated selector list
        char *sel = p;
        while (*sel) {
            char *comma = strchr(sel, ',');
            if (comma) *comma = 0;
            int spec = 0; char name[34] = {0};
            if (!parse_selector_token(sel, &spec, name)) { free(buf); return 0; }
            if (rule_count >= MAX_RULES) { free(buf); return fail("E_NODE_LIMIT", "CSS rule limit exceeded"); }
            CssRule *r = &rules[rule_count];
            r->spec = spec;
            r->order = rule_count;
            strcpy(r->sel, name);
            r->ndecls = ndecls;
            memcpy(r->decls, decls, (size_t)ndecls * sizeof(Decl));
            rule_count++;
            if (!comma) break;
            sel = comma + 1;
        }
        p = rbrace + 1;
    }
    free(buf);
    return 1;
}

static void init_style(Style *st) {
    memset(st, 0, sizeof(*st));
    st->position = POS_STATIC;
    st->display = DISP_BLOCK;
    st->color = 0x000000;
    st->font_size = 8;
}

static int apply_decl(Style *st, const char *prop, const char *val, int is_body) {
    uint32_t v = 0;
    if (!strcmp(prop, "position")) {
        if (!strcmp(val, "static")) { st->position = POS_STATIC; is_v2 = 1; }
        else if (!strcmp(val, "absolute")) st->position = POS_ABSOLUTE;
        else return fail("E_CSS", "unsupported position '%s'", val);
        return 1;
    }
    if (!strcmp(prop, "display")) {
        is_v2 = 1;
        if (!strcmp(val, "block")) st->display = DISP_BLOCK;
        else if (!strcmp(val, "none")) st->display = DISP_NONE;
        else return fail("E_CSS", "unsupported display '%s'", val);
        return 1;
    }
    if (!strcmp(prop, "left")) {
        if (!parse_px(val, &v)) return fail("E_CSS", "invalid left '%s'", val);
        st->has_x = 1; st->x = v; return 1;
    }
    if (!strcmp(prop, "top")) {
        if (!parse_px(val, &v)) return fail("E_CSS", "invalid top '%s'", val);
        st->has_y = 1; st->y = v; return 1;
    }
    if (!strcmp(prop, "width")) {
        if (!parse_px(val, &v)) return fail("E_CSS", "invalid width '%s'", val);
        if (v == 0) return fail("E_BOUNDS", "explicit width must be > 0");
        st->has_w = 1; st->w = v; return 1;
    }
    if (!strcmp(prop, "height")) {
        if (!parse_px(val, &v)) return fail("E_CSS", "invalid height '%s'", val);
        if (v == 0) return fail("E_BOUNDS", "explicit height must be > 0");
        st->has_h = 1; st->h = v; return 1;
    }
    if (!strcmp(prop, "margin")) {
        if (is_body && !strcmp(val, "0")) { st->mt = st->mr = st->mb = st->ml = 0; return 1; }
        is_v2 = 1;
        if (!strcmp(val, "0")) { st->mt = st->mr = st->mb = st->ml = 0; return 1; }
        if (!parse_px(val, &v) || v > W) return fail("E_CSS", "invalid margin '%s'", val);
        st->mt = st->mr = st->mb = st->ml = v; return 1;
    }
    if (!strcmp(prop, "margin-top")) { is_v2 = 1; if (!parse_px(val, &v) || v > H) return fail("E_CSS", "invalid margin-top '%s'", val); st->mt = v; return 1; }
    if (!strcmp(prop, "margin-right")) { is_v2 = 1; if (!parse_px(val, &v) || v > W) return fail("E_CSS", "invalid margin-right '%s'", val); st->mr = v; return 1; }
    if (!strcmp(prop, "margin-bottom")) { is_v2 = 1; if (!parse_px(val, &v) || v > H) return fail("E_CSS", "invalid margin-bottom '%s'", val); st->mb = v; return 1; }
    if (!strcmp(prop, "margin-left")) { is_v2 = 1; if (!parse_px(val, &v) || v > W) return fail("E_CSS", "invalid margin-left '%s'", val); st->ml = v; return 1; }
    if (!strcmp(prop, "padding")) {
        is_v2 = 1;
        if (!strcmp(val, "0")) { st->pt = st->pr = st->pb = st->pl = 0; return 1; }
        if (!parse_px(val, &v) || v > W) return fail("E_CSS", "invalid padding '%s'", val);
        st->pt = st->pr = st->pb = st->pl = v; return 1;
    }
    if (!strcmp(prop, "padding-top")) { is_v2 = 1; if (!parse_px(val, &v) || v > H) return fail("E_CSS", "invalid padding-top '%s'", val); st->pt = v; return 1; }
    if (!strcmp(prop, "padding-right")) { is_v2 = 1; if (!parse_px(val, &v) || v > W) return fail("E_CSS", "invalid padding-right '%s'", val); st->pr = v; return 1; }
    if (!strcmp(prop, "padding-bottom")) { is_v2 = 1; if (!parse_px(val, &v) || v > H) return fail("E_CSS", "invalid padding-bottom '%s'", val); st->pb = v; return 1; }
    if (!strcmp(prop, "padding-left")) { is_v2 = 1; if (!parse_px(val, &v) || v > W) return fail("E_CSS", "invalid padding-left '%s'", val); st->pl = v; return 1; }
    if (!strcmp(prop, "background") || !strcmp(prop, "background-color")) {
        if (!strcmp(val, "transparent")) { is_v2 = 1; st->has_bg = 0; return 1; }
        if (!parse_color(val, &v)) return fail("E_COLOR", "invalid background color '%s'", val);
        st->has_bg = 1; st->bg = v; return 1;
    }
    if (!strcmp(prop, "color")) {
        is_v2 = 1;
        if (!parse_color(val, &v)) return fail("E_COLOR", "invalid text color '%s'", val);
        st->color = v; return 1;
    }
    if (!strcmp(prop, "border-width")) {
        is_v2 = 1;
        if (!parse_px(val, &v) || v > MAX_BORDER) return fail("E_CSS", "invalid border-width '%s'", val);
        st->border_w = v; return 1;
    }
    if (!strcmp(prop, "border-color")) {
        is_v2 = 1;
        if (!parse_color(val, &v)) return fail("E_COLOR", "invalid border-color '%s'", val);
        st->border_c = v; return 1;
    }
    if (!strcmp(prop, "border")) {
        is_v2 = 1;
        char wtok[16] = {0}, stok[16] = {0}, ctok[16] = {0};
        int consumed = 0;
        if (sscanf(val, "%15s %15s %15s%n", wtok, stok, ctok, &consumed) != 3 || val[consumed]) {
            return fail("E_CSS", "invalid border shorthand '%s'", val);
        }
        uint32_t bw = 0, bc = 0;
        if (strcmp(stok, "solid") != 0 || !parse_px(wtok, &bw) || bw > MAX_BORDER || !parse_color(ctok, &bc)) {
            return fail("E_CSS", "invalid border shorthand '%s'", val);
        }
        st->border_w = bw; st->border_c = bc; return 1;
    }
    if (!strcmp(prop, "font-size")) {
        is_v2 = 1;
        if (!parse_px(val, &v) || (v != 8 && v != 16)) {
            return fail("E_CSS", "unsupported font-size '%s' (only 8px or 16px)", val);
        }
        st->font_size = v; return 1;
    }
    return fail("E_CSS", "unsupported CSS property '%s'", prop);
}

static int apply_cascade_for_body(Decl *inline_decls, int ninline) {
    init_style(&body_style);
    body_style.has_bg = 1;
    body_style.bg = 0xffffff;
    // Match tag rules for "body" in source order
    for (int r = 0; r < rule_count; r++) {
        if (rules[r].spec == 1 && !strcmp(rules[r].sel, "body")) {
            for (int d = 0; d < rules[r].ndecls; d++) {
                if (!apply_decl(&body_style, rules[r].decls[d].prop, rules[r].decls[d].val, 1)) return 0;
            }
        }
    }
    for (int d = 0; d < ninline; d++) {
        if (!apply_decl(&body_style, inline_decls[d].prop, inline_decls[d].val, 1)) return 0;
    }
    return 1;
}

static int rule_matches_node(const CssRule *r, const Node *n) {
    if (r->spec == 1) return !strcmp(n->tag, r->sel);
    if (r->spec == 2) return has_class(n->cls, r->sel);
    if (r->spec == 3) return n->id[0] && !strcmp(n->id, r->sel);
    return 0;
}

static int apply_cascade_node(int idx) {
    Node *n = &nodes[idx];
    init_style(&n->style);
    // Apply matching stylesheet rules ordered by (spec, order)
    for (int spec = 1; spec <= 3; spec++) {
        for (int r = 0; r < rule_count; r++) {
            if (rules[r].spec == spec && rule_matches_node(&rules[r], n)) {
                for (int d = 0; d < rules[r].ndecls; d++) {
                    if (!apply_decl(&n->style, rules[r].decls[d].prop, rules[r].decls[d].val, 0)) return 0;
                }
            }
        }
    }
    // Inline style has highest specificity (1,0,0,0)
    for (int d = 0; d < n->ninline; d++) {
        if (!apply_decl(&n->style, n->inline_decls[d].prop, n->inline_decls[d].val, 0)) return 0;
    }
    // Apply JS runtime overrides on top
    if (n->ov_bg) { n->style.has_bg = 1; n->style.bg = n->ov_bg_v; }
    if (n->ov_color) n->style.color = n->ov_color_v;
    if (n->ov_border_c) n->style.border_c = n->ov_border_c_v;
    if (n->ov_display) n->style.display = n->ov_display_v;
    if (n->ov_x) { n->style.has_x = 1; n->style.x = n->ov_x_v; }
    if (n->ov_y) { n->style.has_y = 1; n->style.y = n->ov_y_v; }
    if (n->ov_w) { n->style.has_w = 1; n->style.w = n->ov_w_v; }
    if (n->ov_h) { n->style.has_h = 1; n->style.h = n->ov_h_v; }
    return 1;
}

// ============================================================================
// Layout engine (checked uint64_t arithmetic matching wallet_policy.crust)
// ============================================================================
static uint32_t count_utf8_glyphs(const char *s) {
    uint32_t cnt = 0;
    size_t len = strlen(s), i = 0;
    while (i < len) {
        uint32_t cp = 0;
        size_t adv = utf8_next((const unsigned char *)s + i, len - i, &cp);
        if (!adv) break;
        i += adv;
        cnt++;
    }
    return cnt;
}

static int layout_children(int parent_idx, uint64_t cx, uint64_t cy, uint64_t cw, uint64_t max_y, uint64_t *out_end_y) {
    uint64_t cursor_y = cy;
    for (int i = 0; i < node_count; i++) {
        if (nodes[i].parent != parent_idx) continue;
        Node *n = &nodes[i];
        Style *s = &n->style;
        if (s->display == DISP_NONE) {
            n->visible = 0;
            continue;
        }
        n->visible = 1;
        uint64_t x, y, w, h;
        uint64_t pad_x = (uint64_t)s->pl + (uint64_t)s->pr + 2ull * (uint64_t)s->border_w;
        uint64_t pad_y = (uint64_t)s->pt + (uint64_t)s->pb + 2ull * (uint64_t)s->border_w;
        uint64_t glyph = (s->font_size == 16) ? 16ull : 8ull;

        if (s->position == POS_ABSOLUTE) {
            if (!s->has_x || !s->has_y || !s->has_w || !s->has_h) {
                return fail("E_BOUNDS", "absolute box '%s' requires left, top, width, height", n->id);
            }
            x = s->x; y = s->y; w = s->w; h = s->h;
            if (!policy_fits_viewport(x, y, w, h)) {
                return fail("E_BOUNDS", "box '%s' (%llu,%llu,%llu,%llu) outside 320x200 viewport",
                            n->id, (unsigned long long)x, (unsigned long long)y,
                            (unsigned long long)w, (unsigned long long)h);
            }
            uint64_t icx = x + s->border_w + s->pl;
            uint64_t icy = y + s->border_w + s->pt;
            uint64_t icw = (w > pad_x) ? (w - pad_x) : 0;
            if (n->text[0]) {
                uint64_t cols = icw / glyph;
                if (cols == 0) cols = 1;
                uint64_t ng = count_utf8_glyphs(n->text);
                uint64_t lines = (ng + cols - 1) / cols;
                icy += lines * glyph;
            }
            uint64_t child_end = icy;
            if (!layout_children(i, icx, icy, icw, y + h, &child_end)) return 0;
            n->rx = (uint32_t)x; n->ry = (uint32_t)y; n->rw = (uint32_t)w; n->rh = (uint32_t)h;
        } else {
            // Static vertical block flow inside parent content box
            x = cx + s->ml;
            y = cursor_y + s->mt;
            if (s->has_w) {
                w = s->w;
            } else {
                uint64_t margins = (uint64_t)s->ml + (uint64_t)s->mr;
                w = (cw > margins) ? (cw - margins) : 0;
            }
            if (w == 0 || x >= W || w > (uint64_t)W - x) {
                return fail("E_BOUNDS", "flow box width out of viewport");
            }
            uint64_t icx = x + s->border_w + s->pl;
            uint64_t icy = y + s->border_w + s->pt;
            uint64_t icw = (w > pad_x) ? (w - pad_x) : 0;
            uint64_t text_h = 0;
            if (n->text[0]) {
                uint64_t cols = (icw >= glyph) ? (icw / glyph) : 1;
                uint64_t ng = count_utf8_glyphs(n->text);
                uint64_t lines = (ng + cols - 1) / cols;
                text_h = lines * glyph;
            }
            uint64_t child_start = icy + text_h;
            uint64_t child_end = child_start;
            uint64_t lim_y = s->has_h ? (y + s->h) : max_y;
            if (!layout_children(i, icx, child_start, icw, lim_y, &child_end)) return 0;
            if (s->has_h) {
                h = s->h;
            } else {
                uint64_t inner_h = (child_end > icy) ? (child_end - icy) : glyph;
                h = inner_h + pad_y;
            }
            if (!policy_fits_viewport(x, y, w, h)) {
                return fail("E_BOUNDS", "flow box (%llu,%llu,%llu,%llu) outside 320x200 viewport",
                            (unsigned long long)x, (unsigned long long)y,
                            (unsigned long long)w, (unsigned long long)h);
            }
            n->rx = (uint32_t)x; n->ry = (uint32_t)y; n->rw = (uint32_t)w; n->rh = (uint32_t)h;
            cursor_y = y + h + s->mb;
        }
    }
    *out_end_y = cursor_y;
    return 1;
}

static int recompute_layout(void) {
    for (int i = 0; i < node_count; i++) {
        if (!apply_cascade_node(i)) return 0;
    }
    uint64_t cx = (uint64_t)body_style.pl + body_style.ml + body_style.border_w;
    uint64_t cy = (uint64_t)body_style.pt + body_style.mt + body_style.border_w;
    uint64_t pad_x = cx + (uint64_t)body_style.pr + body_style.mr + body_style.border_w;
    uint64_t cw = (W > pad_x) ? ((uint64_t)W - pad_x) : 0;
    uint64_t end_y = cy;
    return layout_children(-1, cx, cy, cw, H, &end_y);
}

// ============================================================================
// HTML parser (strict subset; refuses unknown tags/attrs/entities/comments)
// ============================================================================
static void skip_ws(const char **p) {
    while (**p == ' ' || **p == '\t' || **p == '\r' || **p == '\n') (*p)++;
}

static int decode_append_text(char *dst, size_t *dlen, const char *src, size_t slen) {
    size_t i = 0;
    while (i < slen) {
        char c = src[i];
        if (c == '\r' || c == '\n' || c == '\t') {
            c = ' ';
            i++;
        } else if (c == '&') {
            if (slen - i >= 5 && !memcmp(src + i, "&amp;", 5)) { c = '&'; i += 5; }
            else if (slen - i >= 4 && !memcmp(src + i, "&lt;", 4)) { c = '<'; i += 4; }
            else if (slen - i >= 4 && !memcmp(src + i, "&gt;", 4)) { c = '>'; i += 4; }
            else if (slen - i >= 6 && !memcmp(src + i, "&quot;", 6)) { c = '"'; i += 6; }
            else return fail("E_GRAMMAR", "unsupported HTML entity");
        } else {
            uint32_t cp = 0;
            size_t adv = utf8_next((const unsigned char *)src + i, slen - i, &cp);
            if (!adv) return fail("E_UTF8", "invalid UTF-8 or control byte in text");
            if (*dlen + adv >= MAX_TEXT) return fail("E_INPUT_LIMIT", "node text exceeds MAX_TEXT");
            memcpy(dst + *dlen, src + i, adv);
            *dlen += adv;
            dst[*dlen] = 0;
            i += adv;
            continue;
        }
        if (*dlen + 1 >= MAX_TEXT) return fail("E_INPUT_LIMIT", "node text exceeds MAX_TEXT");
        dst[(*dlen)++] = c;
        dst[*dlen] = 0;
    }
    return 1;
}

static int read_attr_value(const char **p, char *out, size_t out_cap) {
    if (**p != '=') return fail("E_ATTR", "expected '=' after attribute name");
    (*p)++;
    char q = **p;
    if (q != '"' && q != '\'') return fail("E_ATTR", "attribute value must be quoted");
    (*p)++;
    size_t n = 0;
    while (**p && **p != q) {
        if (n + 1 >= out_cap) return fail("E_ATTR", "attribute value too long");
        out[n++] = *(*p)++;
    }
    if (**p != q) return fail("E_ATTR", "unterminated attribute value");
    (*p)++;
    out[n] = 0;
    return 1;
}

static int read_ident(const char **p, char *out, size_t cap) {
    size_t n = 0;
    while (isalnum((unsigned char)**p) || **p == '-' || **p == '_') {
        if (n + 1 >= cap) return 0;
        out[n++] = *(*p)++;
    }
    out[n] = 0;
    return n > 0;
}

static int check_meta_policy(const char *name, const char *content) {
    is_v2 = 1;
    if (!strcmp(name, "crustium-network")) {
        has_meta_network = 1;
        if (!strcmp(content, "devnet") || !strcmp(content, "edgenet")) {
            snprintf(meta_network, sizeof(meta_network), "%s", content);
            return 1;
        }
        policy_refusals++;
        return fail("E_POLICY", "meta crustium-network '%s' refused (only devnet or edgenet allowed)", content);
    }
    return fail("E_ATTR", "unsupported meta name '%s'", name);
}

static int parse_head(const char **p) {
    while (**p) {
        skip_ws(p);
        if (!strncmp(*p, "</head>", 7)) { *p += 7; return 1; }
        if (!strncmp(*p, "<!--", 4)) return fail("E_GRAMMAR", "HTML comments are unsupported");
        if (**p != '<') return fail("E_GRAMMAR", "unexpected text in <head>");
        (*p)++;
        char tag[32] = {0};
        if (!read_ident(p, tag, sizeof(tag))) return fail("E_GRAMMAR", "invalid tag in <head>");
        to_lower_inplace(tag);
        if (!strcmp(tag, "style")) {
            skip_ws(p);
            if (**p != '>') return fail("E_ATTR", "<style> does not accept attributes");
            (*p)++;
            const char *end = strstr(*p, "</style>");
            if (!end) return fail("E_GRAMMAR", "unclosed <style>");
            if (!parse_stylesheet(*p, (size_t)(end - *p))) return 0;
            *p = end + 8;
            continue;
        }
        if (!strcmp(tag, "meta")) {
            char mname[64] = {0}, mcontent[64] = {0};
            while (**p) {
                skip_ws(p);
                if (**p == '>') { (*p)++; break; }
                if (!strncmp(*p, "/>", 2)) { *p += 2; break; }
                char attr[32] = {0}, val[64] = {0};
                if (!read_ident(p, attr, sizeof(attr))) return fail("E_ATTR", "invalid attribute in <meta>");
                to_lower_inplace(attr);
                if (!read_attr_value(p, val, sizeof(val))) return 0;
                if (!strcmp(attr, "name")) snprintf(mname, sizeof(mname), "%s", val);
                else if (!strcmp(attr, "content")) snprintf(mcontent, sizeof(mcontent), "%s", val);
                else return fail("E_ATTR", "unsupported <meta> attribute '%s'", attr);
            }
            if (!mname[0] || !mcontent[0]) return fail("E_ATTR", "<meta> requires name and content");
            if (!check_meta_policy(mname, mcontent)) return 0;
            continue;
        }
        return fail("E_TAG", "unsupported tag '<%s>' in <head>", tag);
    }
    return fail("E_GRAMMAR", "unclosed <head>");
}

static int parse_children(const char **p, int parent_idx, int depth) {
    while (**p) {
        if (!strncmp(*p, "<!--", 4)) return fail("E_GRAMMAR", "HTML comments are unsupported");
        if (**p == '<') {
            if ((*p)[1] == '/') {
                // Closing tag belongs to caller
                return 1;
            }
            (*p)++;
            char tag[32] = {0};
            if (!read_ident(p, tag, sizeof(tag))) return fail("E_GRAMMAR", "invalid tag name");
            to_lower_inplace(tag);
            if (!strcmp(tag, "script")) {
                skip_ws(p);
                if (**p != '>') return fail("E_ATTR", "<script> does not accept attributes (e.g. src)");
                (*p)++;
                const char *end = strstr(*p, "</script>");
                if (!end) return fail("E_GRAMMAR", "unclosed <script>");
                if (script_count >= MAX_SCRIPTS) return fail("E_NODE_LIMIT", "too many <script> blocks");
                size_t slen = (size_t)(end - *p);
                if (memchr(*p, '\n', slen) || script_count > 0) is_v2 = 1;
                scripts[script_count].src = *p;
                scripts[script_count].len = slen;
                script_count++;
                *p = end + 9;
                continue;
            }
            if (!is_supported_tag(tag)) {
                return fail("E_TAG", "unsupported HTML tag '<%s>'", tag);
            }
            if (strcmp(tag, "div") != 0 || parent_idx != -1) is_v2 = 1;
            if (depth >= MAX_DEPTH) return fail("E_DEPTH", "nesting depth exceeds MAX_DEPTH (%d)", MAX_DEPTH);
            if (node_count >= MAX_NODES) return fail("E_NODE_LIMIT", "node count exceeds MAX_NODES (%d)", MAX_NODES);
            int idx = node_count++;
            Node *n = &nodes[idx];
            memset(n, 0, sizeof(*n));
            snprintf(n->tag, sizeof(n->tag), "%s", tag);
            n->parent = parent_idx;
            n->depth = depth;
            while (**p) {
                skip_ws(p);
                if (**p == '>') { (*p)++; break; }
                char attr[32] = {0}, val[512] = {0};
                if (!read_ident(p, attr, sizeof(attr))) return fail("E_ATTR", "invalid attribute name");
                to_lower_inplace(attr);
                if (!read_attr_value(p, val, sizeof(val))) return 0;
                if (!strcmp(attr, "id")) {
                    if (!valid_id(val)) return fail("E_ATTR", "invalid id '%s'", val);
                    if (find_by_id(val) >= 0) return fail("E_DUPLICATE_ID", "duplicate id '%s'", val);
                    snprintf(n->id, sizeof(n->id), "%s", val);
                } else if (!strcmp(attr, "class")) {
                    is_v2 = 1;
                    if (!valid_class_list(val)) return fail("E_ATTR", "invalid class '%s'", val);
                    snprintf(n->cls, sizeof(n->cls), "%s", val);
                } else if (!strcmp(attr, "style")) {
                    if (!parse_decl_list(val, n->inline_decls, &n->ninline, MAX_DECLS)) return 0;
                } else {
                    return fail("E_ATTR", "unsupported attribute '%s' on <%s>", attr, tag);
                }
            }
            if (!parse_children(p, idx, depth + 1)) return 0;
            // Expect matching closing tag
            if (strncmp(*p, "</", 2) != 0) return fail("E_GRAMMAR", "unclosed <%s>", tag);
            *p += 2;
            char ctag[32] = {0};
            if (!read_ident(p, ctag, sizeof(ctag))) return fail("E_GRAMMAR", "invalid closing tag");
            to_lower_inplace(ctag);
            skip_ws(p);
            if (**p != '>' || strcmp(ctag, tag) != 0) {
                return fail("E_GRAMMAR", "expected '</%s>' got '</%s>'", tag, ctag);
            }
            (*p)++;
            // Check trailing whitespace trim on node text
            trim_inplace(n->text);
            if (n->text[0]) is_v2 = 1;
            continue;
        }
        // Text segment up to next '<'
        const char *start = *p;
        while (**p && **p != '<') (*p)++;
        size_t slen = (size_t)(*p - start);
        if (parent_idx == -1) {
            // Only whitespace allowed directly inside <body> between elements
            for (size_t i = 0; i < slen; i++) {
                if (start[i] != ' ' && start[i] != '\t' && start[i] != '\r' && start[i] != '\n') {
                    return fail("E_GRAMMAR", "bare text directly inside <body> is unsupported");
                }
            }
        } else {
            // Ignore pure whitespace newlines between block children
            int all_ws = 1;
            for (size_t i = 0; i < slen; i++) {
                if (start[i] != ' ' && start[i] != '\t' && start[i] != '\r' && start[i] != '\n') {
                    all_ws = 0; break;
                }
            }
            if (!all_ws) {
                size_t dlen = strlen(nodes[parent_idx].text);
                if (!decode_append_text(nodes[parent_idx].text, &dlen, start, slen)) return 0;
            }
        }
    }
    return 1;
}

static int parse_document(const char *buf) {
    const char *p = buf;
    skip_ws(&p);
    if (strncasecmp(p, "<!doctype html>", 15) != 0) {
        return fail("E_GRAMMAR", "expected <!doctype html>");
    }
    p += 15;
    skip_ws(&p);
    int saw_html = 0;
    if (!strncmp(p, "<html", 5) && (p[5] == '>' || isspace((unsigned char)p[5]))) {
        is_v2 = 1;
        saw_html = 1;
        p += 5;
        while (*p) {
            skip_ws(&p);
            if (*p == '>') { p++; break; }
            char attr[32] = {0}, val[32] = {0};
            if (!read_ident(&p, attr, sizeof(attr))) return fail("E_ATTR", "invalid attribute on <html>");
            to_lower_inplace(attr);
            if (!read_attr_value(&p, val, sizeof(val))) return 0;
            if (strcmp(attr, "lang") != 0) return fail("E_ATTR", "unsupported <html> attribute '%s'", attr);
        }
        skip_ws(&p);
    }
    if (!strncmp(p, "<head>", 6)) {
        is_v2 = 1;
        p += 6;
        if (!parse_head(&p)) return 0;
        skip_ws(&p);
    }
    if (strncmp(p, "<body", 5) != 0 || (p[5] != '>' && !isspace((unsigned char)p[5]))) {
        return fail("E_GRAMMAR", "expected <body>");
    }
    p += 5;
    Decl body_decls[MAX_DECLS];
    int nbody_decls = 0;
    while (*p) {
        skip_ws(&p);
        if (*p == '>') { p++; break; }
        char attr[32] = {0}, val[256] = {0};
        if (!read_ident(&p, attr, sizeof(attr))) return fail("E_ATTR", "invalid attribute on <body>");
        to_lower_inplace(attr);
        if (!read_attr_value(&p, val, sizeof(val))) return 0;
        if (strcmp(attr, "style") != 0) return fail("E_ATTR", "unsupported <body> attribute '%s'", attr);
        if (!parse_decl_list(val, body_decls, &nbody_decls, MAX_DECLS)) return 0;
    }
    if (!apply_cascade_for_body(body_decls, nbody_decls)) return 0;
    if (!parse_children(&p, -1, 0)) return 0;
    if (strncmp(p, "</body>", 7) != 0) return fail("E_GRAMMAR", "expected </body>");
    p += 7;
    skip_ws(&p);
    if (saw_html) {
        if (strncmp(p, "</html>", 7) != 0) return fail("E_GRAMMAR", "expected </html>");
        p += 7;
        skip_ws(&p);
    }
    if (*p != 0) return fail("E_GRAMMAR", "trailing content after closing tag");
    return 1;
}

// ============================================================================
// JS host bindings (DOM + P3 host-enforced wallet policy)
// ============================================================================
static int js_get_node_idx(JSContext *ctx, JSValueConst v, int *out) {
    int32_t i = -1;
    if (JS_ToInt32(ctx, &i, v) < 0 || i < 0 || i >= node_count) return 0;
    *out = (int)i;
    return 1;
}

static JSValue js_find_by_id(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    if (argc != 1 || !JS_IsString(argv[0])) return JS_ThrowTypeError(ctx, "E_JS_API: expected string id");
    size_t len = 0;
    const char *id = JS_ToCStringLen(ctx, &len, argv[0]);
    if (!id) return JS_EXCEPTION;
    int idx = (strlen(id) == len) ? find_by_id(id) : -1;
    JS_FreeCString(ctx, id);
    if (idx < 0) return JS_ThrowTypeError(ctx, "E_JS_API: unknown element id");
    return JS_NewInt32(ctx, idx);
}

static JSValue js_query_all(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    if (argc != 1 || !JS_IsString(argv[0])) return JS_ThrowTypeError(ctx, "E_JS_API: expected selector string");
    size_t len = 0;
    const char *sel = JS_ToCStringLen(ctx, &len, argv[0]);
    if (!sel) return JS_EXCEPTION;
    if (strlen(sel) != len || strpbrk(sel, " >+~[]:*()@,")) {
        JS_FreeCString(ctx, sel);
        return JS_ThrowTypeError(ctx, "E_CSS: unsupported selector");
    }
    JSValue arr = JS_NewArray(ctx);
    uint32_t k = 0;
    for (int i = 0; i < node_count; i++) {
        if (node_matches_selector(i, sel)) {
            JS_SetPropertyUint32(ctx, arr, k++, JS_NewInt32(ctx, i));
        }
    }
    JS_FreeCString(ctx, sel);
    return arr;
}

static JSValue js_node_meta(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    int idx = -1;
    if (argc != 1 || !js_get_node_idx(ctx, argv[0], &idx)) return JS_ThrowTypeError(ctx, "E_JS_API: invalid node");
    Node *n = &nodes[idx];
    JSValue obj = JS_NewObject(ctx);
    JS_SetPropertyStr(ctx, obj, "id", JS_NewString(ctx, n->id));
    JS_SetPropertyStr(ctx, obj, "tagName", JS_NewString(ctx, n->tag));
    JS_SetPropertyStr(ctx, obj, "className", JS_NewString(ctx, n->cls));
    return obj;
}

static JSValue js_get_text(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    int idx = -1;
    if (argc != 1 || !js_get_node_idx(ctx, argv[0], &idx)) return JS_ThrowTypeError(ctx, "E_JS_API: invalid node");
    return JS_NewString(ctx, nodes[idx].text);
}

static JSValue js_set_text(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    int idx = -1;
    if (argc != 2 || !js_get_node_idx(ctx, argv[0], &idx) || !JS_IsString(argv[1])) {
        return JS_ThrowTypeError(ctx, "E_JS_API: expected node and string text");
    }
    size_t len = 0;
    const char *s = JS_ToCStringLen(ctx, &len, argv[1]);
    if (!s) return JS_EXCEPTION;
    if (len >= MAX_TEXT || strlen(s) != len || !validate_text_utf8(s, len)) {
        JS_FreeCString(ctx, s);
        return JS_ThrowTypeError(ctx, "E_UTF8: invalid or overlong textContent");
    }
    memcpy(nodes[idx].text, s, len + 1);
    is_v2 = 1;
    JS_FreeCString(ctx, s);
    return JS_UNDEFINED;
}

static JSValue js_get_style(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    int idx = -1;
    if (argc != 2 || !js_get_node_idx(ctx, argv[0], &idx) || !JS_IsString(argv[1])) {
        return JS_ThrowTypeError(ctx, "E_JS_API: expected node and style prop");
    }
    const char *prop = JS_ToCString(ctx, argv[1]);
    if (!prop) return JS_EXCEPTION;
    Style *s = &nodes[idx].style;
    char buf[32] = {0};
    if (!strcmp(prop, "backgroundColor")) {
        if (s->has_bg) snprintf(buf, sizeof(buf), "#%06x", s->bg);
        else strcpy(buf, "transparent");
    } else if (!strcmp(prop, "color")) snprintf(buf, sizeof(buf), "#%06x", s->color);
    else if (!strcmp(prop, "borderColor")) snprintf(buf, sizeof(buf), "#%06x", s->border_c);
    else if (!strcmp(prop, "display")) strcpy(buf, s->display == DISP_NONE ? "none" : "block");
    else if (!strcmp(prop, "left")) snprintf(buf, sizeof(buf), "%upx", nodes[idx].rx);
    else if (!strcmp(prop, "top")) snprintf(buf, sizeof(buf), "%upx", nodes[idx].ry);
    else if (!strcmp(prop, "width")) snprintf(buf, sizeof(buf), "%upx", nodes[idx].rw);
    else if (!strcmp(prop, "height")) snprintf(buf, sizeof(buf), "%upx", nodes[idx].rh);
    else { JS_FreeCString(ctx, prop); return JS_ThrowTypeError(ctx, "E_CSS: unsupported style prop"); }
    JS_FreeCString(ctx, prop);
    return JS_NewString(ctx, buf);
}

static JSValue js_set_style(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    int idx = -1;
    if (argc != 3 || !js_get_node_idx(ctx, argv[0], &idx) || !JS_IsString(argv[1]) || !JS_IsString(argv[2])) {
        return JS_ThrowTypeError(ctx, "E_JS_API: expected node, style prop, and string value");
    }
    size_t vlen = 0;
    const char *prop = JS_ToCString(ctx, argv[1]);
    const char *val = JS_ToCStringLen(ctx, &vlen, argv[2]);
    if (!prop || !val || strlen(val) != vlen) {
        if (prop) JS_FreeCString(ctx, prop);
        if (val) JS_FreeCString(ctx, val);
        return JS_ThrowTypeError(ctx, "E_JS_API: invalid style string");
    }
    Node *n = &nodes[idx];
    uint32_t c = 0;
    int ok = 0;
    if (!strcmp(prop, "backgroundColor")) {
        ok = parse_color(val, &c);
        if (ok) { n->ov_bg = 1; n->ov_bg_v = c; n->style.has_bg = 1; n->style.bg = c; }
    } else if (!strcmp(prop, "color")) {
        is_v2 = 1; ok = parse_color(val, &c);
        if (ok) { n->ov_color = 1; n->ov_color_v = c; n->style.color = c; }
    } else if (!strcmp(prop, "borderColor")) {
        is_v2 = 1; ok = parse_color(val, &c);
        if (ok) { n->ov_border_c = 1; n->ov_border_c_v = c; n->style.border_c = c; }
    } else if (!strcmp(prop, "display")) {
        is_v2 = 1;
        if (!strcmp(val, "block")) { ok = 1; n->ov_display = 1; n->ov_display_v = DISP_BLOCK; n->style.display = DISP_BLOCK; }
        else if (!strcmp(val, "none")) { ok = 1; n->ov_display = 1; n->ov_display_v = DISP_NONE; n->style.display = DISP_NONE; }
    } else if (!strcmp(prop, "left")) {
        is_v2 = 1; ok = parse_px(val, &c) && c < W;
        if (ok) { n->ov_x = 1; n->ov_x_v = c; n->style.has_x = 1; n->style.x = c; }
    } else if (!strcmp(prop, "top")) {
        is_v2 = 1; ok = parse_px(val, &c) && c < H;
        if (ok) { n->ov_y = 1; n->ov_y_v = c; n->style.has_y = 1; n->style.y = c; }
    } else if (!strcmp(prop, "width")) {
        is_v2 = 1; ok = parse_px(val, &c) && c > 0 && c <= W;
        if (ok) { n->ov_w = 1; n->ov_w_v = c; n->style.has_w = 1; n->style.w = c; }
    } else if (!strcmp(prop, "height")) {
        is_v2 = 1; ok = parse_px(val, &c) && c > 0 && c <= H;
        if (ok) { n->ov_h = 1; n->ov_h_v = c; n->style.has_h = 1; n->style.h = c; }
    }
    JS_FreeCString(ctx, prop);
    JS_FreeCString(ctx, val);
    return ok ? JS_UNDEFINED : JS_ThrowTypeError(ctx, "E_CSS: unsupported style property or value");
}

static int valid_event_type(const char *t) {
    return !strcmp(t, "click") || !strcmp(t, "input");
}

static JSValue js_add_listener(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    int idx = -1;
    if (argc != 3 || !js_get_node_idx(ctx, argv[0], &idx) || !JS_IsString(argv[1]) || !JS_IsFunction(ctx, argv[2])) {
        return JS_ThrowTypeError(ctx, "E_JS_API: invalid addEventListener args");
    }
    const char *type = JS_ToCString(ctx, argv[1]);
    if (!type || !valid_event_type(type)) {
        if (type) JS_FreeCString(ctx, type);
        return JS_ThrowTypeError(ctx, "E_JS_API: unsupported event type (click|input only)");
    }
    int per_node = 0;
    for (int i = 0; i < listener_count; i++) if (listeners[i].node_idx == idx) per_node++;
    if (listener_count >= MAX_LISTENERS || per_node >= MAX_LISTENERS_PER_NODE) {
        JS_FreeCString(ctx, type);
        return JS_ThrowRangeError(ctx, "E_JS_API: listener limit exceeded");
    }
    is_v2 = 1;
    Listener *l = &listeners[listener_count++];
    l->node_idx = idx;
    snprintf(l->type, sizeof(l->type), "%s", type);
    l->fn = JS_DupValue(ctx, argv[2]);
    JS_FreeCString(ctx, type);
    return JS_UNDEFINED;
}

static JSValue js_dispatch_event(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    int idx = -1;
    if (argc != 2 || !js_get_node_idx(ctx, argv[0], &idx) || !JS_IsString(argv[1])) {
        return JS_ThrowTypeError(ctx, "E_JS_API: invalid dispatchEvent args");
    }
    const char *type = JS_ToCString(ctx, argv[1]);
    if (!type || !valid_event_type(type)) {
        if (type) JS_FreeCString(ctx, type);
        return JS_ThrowTypeError(ctx, "E_JS_API: unsupported event type");
    }
    if (dispatch_depth >= MAX_DISPATCH_DEPTH) {
        JS_FreeCString(ctx, type);
        return JS_ThrowRangeError(ctx, "E_JS_API: event dispatch recursion limit exceeded");
    }
    is_v2 = 1;
    dispatch_depth++;
    int count_at_start = listener_count;
    for (int i = 0; i < count_at_start; i++) {
        if (listeners[i].node_idx == idx && !strcmp(listeners[i].type, type)) {
            JSValue ev = JS_NewObject(ctx);
            JS_SetPropertyStr(ctx, ev, "type", JS_NewString(ctx, type));
            JS_SetPropertyStr(ctx, ev, "trusted", JS_NewBool(ctx, 0));
            JSValue ret = JS_Call(ctx, listeners[i].fn, JS_UNDEFINED, 1, &ev);
            JS_FreeValue(ctx, ev);
            if (JS_IsException(ret)) {
                dispatch_depth--;
                JS_FreeCString(ctx, type);
                return ret;
            }
            JS_FreeValue(ctx, ret);
        }
    }
    dispatch_depth--;
    JS_FreeCString(ctx, type);
    return JS_NewBool(ctx, 1);
}

// Extract strict u64 from JS Number (exact integer <= 2^53-1) or BigInt.
static int js_to_u64_strict(JSContext *ctx, JSValueConst v, uint64_t *out) {
    if (JS_IsBigInt(v)) {
        const char *s = JS_ToCString(ctx, v);
        if (!s) return 0;
        int ok = parse_u64_strict(s, out);
        JS_FreeCString(ctx, s);
        return ok;
    }
    if (JS_IsNumber(v)) {
        double d = 0.0;
        if (JS_ToFloat64(ctx, &d, v) < 0) return 0;
        if (!isfinite(d) || d < 0.0 || d > 9007199254740991.0 || floor(d) != d) return 0;
        *out = (uint64_t)d;
        return 1;
    }
    return 0;
}

static int read_policy_args(JSContext *ctx, JSValueConst obj, uint64_t *net,
                            int *is_pub, int *is_loc, int *is_sig, int *is_wr) {
    if (!JS_IsObject(obj)) return 0;
    JSValue v_net = JS_GetPropertyStr(ctx, obj, "network");
    JSValue v_pub = JS_GetPropertyStr(ctx, obj, "isPublic");
    JSValue v_loc = JS_GetPropertyStr(ctx, obj, "localFixture");
    JSValue v_sig = JS_GetPropertyStr(ctx, obj, "signedRequest");
    JSValue v_wr  = JS_GetPropertyStr(ctx, obj, "writes");
    int ok = js_to_u64_strict(ctx, v_net, net) &&
             JS_IsBool(v_pub) && JS_IsBool(v_loc) && JS_IsBool(v_sig) && JS_IsBool(v_wr);
    if (ok) {
        *is_pub = JS_ToBool(ctx, v_pub);
        *is_loc = JS_ToBool(ctx, v_loc);
        *is_sig = JS_ToBool(ctx, v_sig);
        *is_wr  = JS_ToBool(ctx, v_wr);
    }
    JS_FreeValue(ctx, v_net);
    JS_FreeValue(ctx, v_pub);
    JS_FreeValue(ctx, v_loc);
    JS_FreeValue(ctx, v_sig);
    JS_FreeValue(ctx, v_wr);
    return ok;
}

static const char *policy_deny_reason(uint64_t net, int is_pub, int is_loc, int is_sig, int is_wr) {
    if (net != 1 && net != 2) return "network denied (only 1=devnet, 2=edgenet allowed)";
    if (!is_pub) return "non-public input denied";
    if (!is_loc) return "non-local input denied";
    if (is_sig) return "signed requests denied";
    if (is_wr) return "writes denied";
    return "ok";
}

static JSValue js_policy_check(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    uint64_t net = 0; int is_pub = 0, is_loc = 0, is_sig = 0, is_wr = 0;
    if (argc != 1 || !read_policy_args(ctx, argv[0], &net, &is_pub, &is_loc, &is_sig, &is_wr)) {
        policy_refusals++;
        return JS_ThrowTypeError(ctx, "E_POLICY: invalid policy predicate arguments");
    }
    is_v2 = 1;
    policy_checks++;
    int allowed = policy_allow_preview(net, is_pub, is_loc, is_sig, is_wr);
    if (!allowed) policy_refusals++;
    const char *cluster = allowed ? (net == 1 ? "devnet" : "edgenet") : "denied";
    JSValue res = JS_NewObject(ctx);
    JS_SetPropertyStr(ctx, res, "allowed", JS_NewBool(ctx, allowed));
    JS_SetPropertyStr(ctx, res, "cluster", JS_NewString(ctx, cluster));
    JS_SetPropertyStr(ctx, res, "reason", JS_NewString(ctx, policy_deny_reason(net, is_pub, is_loc, is_sig, is_wr)));
    return res;
}

static JSValue js_policy_request(JSContext *ctx, JSValueConst self, int argc, JSValueConst *argv) {
    (void)self;
    uint64_t net = 0; int is_pub = 0, is_loc = 0, is_sig = 0, is_wr = 0;
    if (argc != 1 || !read_policy_args(ctx, argv[0], &net, &is_pub, &is_loc, &is_sig, &is_wr)) {
        policy_refusals++;
        return JS_ThrowTypeError(ctx, "E_POLICY: invalid policy request arguments");
    }
    is_v2 = 1;
    policy_checks++;
    if (!policy_allow_preview(net, is_pub, is_loc, is_sig, is_wr)) {
        policy_refusals++;
        return JS_ThrowTypeError(ctx, "E_POLICY: %s", policy_deny_reason(net, is_pub, is_loc, is_sig, is_wr));
    }
    JSValue v_dom = JS_GetPropertyStr(ctx, argv[0], "domain");
    JSValue v_meth = JS_GetPropertyStr(ctx, argv[0], "method");
    if (!JS_IsString(v_dom) || !JS_IsString(v_meth)) {
        JS_FreeValue(ctx, v_dom); JS_FreeValue(ctx, v_meth);
        policy_refusals++;
        return JS_ThrowTypeError(ctx, "E_POLICY: domain and method strings required");
    }
    const char *dom = JS_ToCString(ctx, v_dom);
    const char *meth = JS_ToCString(ctx, v_meth);
    JS_FreeValue(ctx, v_dom); JS_FreeValue(ctx, v_meth);
    int dom_ok = dom && !strcmp(dom, "local.fixture");
    int meth_ok = meth && (!strcmp(meth, "previewAccount") || !strcmp(meth, "getClusterLabel"));
    int is_cluster = meth && !strcmp(meth, "getClusterLabel");
    if (dom) JS_FreeCString(ctx, dom);
    if (meth) JS_FreeCString(ctx, meth);
    if (!dom_ok) {
        policy_refusals++;
        return JS_ThrowTypeError(ctx, "E_POLICY: domain denied (only local.fixture allowed)");
    }
    if (!meth_ok) {
        policy_refusals++;
        return JS_ThrowTypeError(ctx, "E_POLICY: method denied (only previewAccount or getClusterLabel allowed)");
    }
    // Enforce consistency with <meta name="crustium-network"> if declared
    if (has_meta_network) {
        const char *expected_meta = (net == 1) ? "devnet" : "edgenet";
        if (strcmp(meta_network, expected_meta) != 0) {
            policy_refusals++;
            return JS_ThrowTypeError(ctx, "E_POLICY: network does not match <meta crustium-network>");
        }
    }
    JSValue out = JS_NewObject(ctx);
    JS_SetPropertyStr(ctx, out, "cluster", JS_NewString(ctx, net == 1 ? "DEVNET (SYNTHETIC)" : "EDGENET (SYNTHETIC)"));
    JS_SetPropertyStr(ctx, out, "readOnly", JS_NewBool(ctx, 1));
    JS_SetPropertyStr(ctx, out, "realWallet", JS_NewBool(ctx, 0));
    JS_SetPropertyStr(ctx, out, "secretsExposed", JS_NewBool(ctx, 0));
    if (!is_cluster) {
        JS_SetPropertyStr(ctx, out, "pubkey", JS_NewString(ctx, "11111111111111111111111111111111"));
        JS_SetPropertyStr(ctx, out, "lamports", JS_NewInt64(ctx, 1000000000));
    }
    return out;
}

static int eval_js(JSContext *ctx, const char *s, size_t n, const char *name) {
    char *copy = malloc(n + 1);
    if (!copy) return fail("E_IO", "oom");
    memcpy(copy, s, n);
    copy[n] = 0;
    JSValue v = JS_Eval(ctx, copy, n, name, JS_EVAL_TYPE_GLOBAL);
    free(copy);
    if (JS_IsException(v)) {
        JSValue exc = JS_GetException(ctx);
        const char *msg = JS_ToCString(ctx, exc);
        if (msg && (!strncmp(msg, "TypeError: E_", 13) || !strncmp(msg, "RangeError: E_", 14))) {
            fail("E_JS_API", "%s", msg);
        } else {
            fail("E_JS", "%s", msg ? msg : "JS exception");
        }
        if (msg) JS_FreeCString(ctx, msg);
        JS_FreeValue(ctx, exc);
        JS_FreeValue(ctx, v);
        return 0;
    }
    JS_FreeValue(ctx, v);
    return 1;
}

static int run_scripts(void) {
    if (!script_count) return 1;
    JSRuntime *r = JS_NewRuntime();
    if (!r) return fail("E_JS", "cannot create JS runtime");
    JS_SetMemoryLimit(r, 8 * 1024 * 1024);
    JS_SetMaxStackSize(r, 256 * 1024);
    JS_SetInterruptHandler(r, js_interrupt, NULL);
    JSContext *c = JS_NewContext(r);
    if (!c) { JS_FreeRuntime(r); return fail("E_JS", "cannot create JS context"); }

    JSValue global = JS_GetGlobalObject(c);
    int ok = 1;
    ok = ok && JS_SetPropertyStr(c, global, "__findById", JS_NewCFunction(c, js_find_by_id, "findById", 1)) >= 0;
    ok = ok && JS_SetPropertyStr(c, global, "__queryAll", JS_NewCFunction(c, js_query_all, "queryAll", 1)) >= 0;
    ok = ok && JS_SetPropertyStr(c, global, "__nodeMeta", JS_NewCFunction(c, js_node_meta, "nodeMeta", 1)) >= 0;
    ok = ok && JS_SetPropertyStr(c, global, "__getText", JS_NewCFunction(c, js_get_text, "getText", 1)) >= 0;
    ok = ok && JS_SetPropertyStr(c, global, "__setText", JS_NewCFunction(c, js_set_text, "setText", 2)) >= 0;
    ok = ok && JS_SetPropertyStr(c, global, "__getStyle", JS_NewCFunction(c, js_get_style, "getStyle", 2)) >= 0;
    ok = ok && JS_SetPropertyStr(c, global, "__setStyle", JS_NewCFunction(c, js_set_style, "setStyle", 3)) >= 0;
    ok = ok && JS_SetPropertyStr(c, global, "__addListener", JS_NewCFunction(c, js_add_listener, "addListener", 3)) >= 0;
    ok = ok && JS_SetPropertyStr(c, global, "__dispatchEvent", JS_NewCFunction(c, js_dispatch_event, "dispatchEvent", 2)) >= 0;

    JSValue policy_obj = JS_NewObject(c);
    ok = ok && JS_SetPropertyStr(c, policy_obj, "checkPreview", JS_NewCFunction(c, js_policy_check, "checkPreview", 1)) >= 0;
    ok = ok && JS_SetPropertyStr(c, policy_obj, "requestPreview", JS_NewCFunction(c, js_policy_request, "requestPreview", 1)) >= 0;
    ok = ok && JS_SetPropertyStr(c, global, "crustPolicy", policy_obj) >= 0;
    JS_FreeValue(c, global);

    const char *shim =
        "(()=>{"
        "const _f=__findById,_qa=__queryAll,_nm=__nodeMeta,_gt=__getText,_st=__setText,"
        "_gs=__getStyle,_ss=__setStyle,_al=__addListener,_de=__dispatchEvent;"
        "const _wrap=(idx)=>{"
        "  const m=_nm(idx);"
        "  const style=Object.freeze({"
        "    get backgroundColor(){return _gs(idx,'backgroundColor');},"
        "    set backgroundColor(v){_ss(idx,'backgroundColor',v);},"
        "    get color(){return _gs(idx,'color');},"
        "    set color(v){_ss(idx,'color',v);},"
        "    get borderColor(){return _gs(idx,'borderColor');},"
        "    set borderColor(v){_ss(idx,'borderColor',v);},"
        "    get display(){return _gs(idx,'display');},"
        "    set display(v){_ss(idx,'display',v);},"
        "    get left(){return _gs(idx,'left');},"
        "    set left(v){_ss(idx,'left',v);},"
        "    get top(){return _gs(idx,'top');},"
        "    set top(v){_ss(idx,'top',v);},"
        "    get width(){return _gs(idx,'width');},"
        "    set width(v){_ss(idx,'width',v);},"
        "    get height(){return _gs(idx,'height');},"
        "    set height(v){_ss(idx,'height',v);}"
        "  });"
        "  return Object.freeze({"
        "    id:m.id,tagName:m.tagName,className:m.className,style,"
        "    get textContent(){return _gt(idx);},"
        "    set textContent(v){_st(idx,v);},"
        "    addEventListener:(t,fn)=>_al(idx,t,fn),"
        "    dispatchEvent:(e)=>_de(idx,typeof e==='string'?e:(e&&e.type))"
        "  });"
        "};"
        "Object.defineProperty(globalThis,'document',{value:Object.freeze({"
        "  getElementById:(id)=>_wrap(_f(id)),"
        "  querySelector:(sel)=>{const a=_qa(sel);return a.length?_wrap(a[0]):null;},"
        "  querySelectorAll:(sel)=>Object.freeze(_qa(sel).map(_wrap))"
        "}),writable:false,configurable:false});"
        "Object.freeze(globalThis.crustPolicy);"
        "['__findById','__queryAll','__nodeMeta','__getText','__setText','__getStyle','__setStyle','__addListener','__dispatchEvent']"
        ".forEach(k=>{delete globalThis[k];});"
        "function _deny(){throw new TypeError('E_JS_API: dynamic code evaluation disabled');}"
        "Object.defineProperty(globalThis,'eval',{value:_deny,writable:false,configurable:false});"
        "Object.defineProperty(globalThis,'Function',{value:_deny,writable:false,configurable:false});"
        "Object.defineProperty(Object.getPrototypeOf(()=>{}),'constructor',{value:_deny,writable:false,configurable:false});"
        "})();";

    js_deadline = now_sec() + 0.20;
    ok = ok && eval_js(c, shim, strlen(shim), "nano-shim");
    for (int i = 0; ok && i < script_count; i++) {
        ok = eval_js(c, scripts[i].src, scripts[i].len, "offline-fixture");
    }
    if (ok && JS_IsJobPending(r)) {
        ok = fail("E_JS", "async jobs are disallowed");
    }
    for (int i = 0; i < listener_count; i++) {
        JS_FreeValue(c, listeners[i].fn);
    }
    listener_count = 0;
    JS_FreeContext(c);
    JS_FreeRuntime(r);
    return ok;
}

// ============================================================================
// Software rasterizer (rects, borders, embedded 8x8 bitmap font) + PNG writer
// ============================================================================
static void set_px(uint32_t x, uint32_t y, uint32_t rgb) {
    if (x >= W || y >= H) return;
    unsigned char *p = pixels[y] + 1 + 3 * x;
    p[0] = (unsigned char)((rgb >> 16) & 0xFF);
    p[1] = (unsigned char)((rgb >> 8) & 0xFF);
    p[2] = (unsigned char)(rgb & 0xFF);
}

static void fill_rect(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint32_t rgb) {
    if (x >= W || y >= H || w == 0 || h == 0) return;
    uint32_t x2 = (w > W - x) ? W : x + w;
    uint32_t y2 = (h > H - y) ? H : y + h;
    for (uint32_t yy = y; yy < y2; yy++) {
        for (uint32_t xx = x; xx < x2; xx++) set_px(xx, yy, rgb);
    }
}

static void draw_glyph(uint32_t x, uint32_t y, uint32_t scale, uint32_t cp,
                       uint32_t rgb, uint32_t clip_x2, uint32_t clip_y2) {
    const uint8_t *bmp;
    if (cp >= 0x20 && cp <= 0x7E) bmp = FONT8X8_ASCII[cp - 0x20];
    else { bmp = FONT8X8_REPLACEMENT; utf8_replacements++; }
    for (uint32_t row = 0; row < 8; row++) {
        uint8_t bits = bmp[row];
        for (uint32_t col = 0; col < 8; col++) {
            if (bits & (0x80u >> col)) {
                for (uint32_t dy = 0; dy < scale; dy++) {
                    uint32_t py = y + row * scale + dy;
                    if (py >= clip_y2) continue;
                    for (uint32_t dx = 0; dx < scale; dx++) {
                        uint32_t px = x + col * scale + dx;
                        if (px < clip_x2) set_px(px, py, rgb);
                    }
                }
            }
        }
    }
}

static void draw_node_text(const Node *n) {
    if (!n->text[0]) return;
    const Style *s = &n->style;
    uint32_t scale = (s->font_size == 16) ? 2 : 1;
    uint32_t glyph = 8 * scale;
    uint32_t pad_l = s->border_w + s->pl;
    uint32_t pad_r = s->border_w + s->pr;
    uint32_t pad_t = s->border_w + s->pt;
    uint32_t pad_b = s->border_w + s->pb;
    if (pad_l + pad_r >= n->rw || pad_t + pad_b >= n->rh) return;
    uint32_t cx = n->rx + pad_l;
    uint32_t cy = n->ry + pad_t;
    uint32_t clip_x2 = n->rx + n->rw - pad_r;
    uint32_t clip_y2 = n->ry + n->rh - pad_b;
    uint32_t x = cx, y = cy;
    size_t len = strlen(n->text), i = 0;
    while (i < len) {
        uint32_t cp = 0;
        size_t adv = utf8_next((const unsigned char *)n->text + i, len - i, &cp);
        if (!adv) break;
        i += adv;
        if (x + glyph > clip_x2 && x > cx) {
            x = cx;
            y += glyph;
        }
        if (y >= clip_y2) break;
        draw_glyph(x, y, scale, cp, s->color, clip_x2, clip_y2);
        x += glyph;
    }
}

static void be32(unsigned char *b, uint32_t n) {
    b[0] = (unsigned char)(n >> 24);
    b[1] = (unsigned char)(n >> 16);
    b[2] = (unsigned char)(n >> 8);
    b[3] = (unsigned char)n;
}

static int write_chunk(FILE *f, const char *type, const unsigned char *bytes, uint32_t n) {
    unsigned char hdr[8], crc[4];
    be32(hdr, n);
    memcpy(hdr + 4, type, 4);
    uLong c = crc32(0, (const Bytef *)type, 4);
    if (n) c = crc32(c, bytes, n);
    be32(crc, (uint32_t)c);
    return fwrite(hdr, 1, 8, f) == 8 && (!n || fwrite(bytes, 1, n, f) == n) && fwrite(crc, 1, 4, f) == 4;
}

static int write_screenshot(const char *filename) {
    uint32_t bg = body_style.has_bg ? body_style.bg : 0xffffff;
    for (uint32_t y = 0; y < H; y++) {
        pixels[y][0] = 0; // PNG filter 0 (None)
        for (uint32_t x = 0; x < W; x++) set_px(x, y, bg);
    }
    utf8_replacements = 0;
    for (int i = 0; i < node_count; i++) {
        Node *n = &nodes[i];
        if (!n->visible) continue;
        Style *s = &n->style;
        if (s->border_w > 0) {
            fill_rect(n->rx, n->ry, n->rw, n->rh, s->border_c);
            uint32_t d = s->border_w * 2;
            if (s->has_bg && n->rw > d && n->rh > d) {
                fill_rect(n->rx + s->border_w, n->ry + s->border_w, n->rw - d, n->rh - d, s->bg);
            }
        } else if (s->has_bg) {
            fill_rect(n->rx, n->ry, n->rw, n->rh, s->bg);
        }
        draw_node_text(n);
    }
    uLongf ncomp = compressBound(sizeof(pixels));
    unsigned char *compressed = malloc(ncomp);
    if (!compressed) return fail("E_IO", "oom compressing PNG");
    if (compress2(compressed, &ncomp, (const Bytef *)pixels, sizeof(pixels), 6) != Z_OK) {
        free(compressed);
        return fail("E_IO", "zlib compress2 failed");
    }
    FILE *f = fopen(filename, "wb");
    if (!f) { free(compressed); return fail("E_IO", "cannot open output PNG"); }
    unsigned char ihdr[13] = {0};
    be32(ihdr, W); be32(ihdr + 4, H); ihdr[8] = 8; ihdr[9] = 2;
    const unsigned char magic[] = {137, 80, 78, 71, 13, 10, 26, 10};
    int ok = fwrite(magic, 1, 8, f) == 8 &&
             write_chunk(f, "IHDR", ihdr, 13) &&
             write_chunk(f, "IDAT", compressed, (uint32_t)ncomp) &&
             write_chunk(f, "IEND", NULL, 0);
    if (fclose(f) != 0) ok = 0;
    free(compressed);
    return ok ? 1 : fail("E_IO", "failed writing PNG");
}

static void print_json_str(const char *s) {
    putchar('"');
    for (const unsigned char *p = (const unsigned char *)s; *p; p++) {
        if (*p == '"' || *p == '\\') { putchar('\\'); putchar((char)*p); }
        else putchar((char)*p);
    }
    putchar('"');
}

static void print_snapshot_clean(void) {
    if (!is_v2) {
        printf("{\"width\":%u,\"height\":%u,\"boxes\":[", W, H);
        for (int i = 0; i < node_count; i++) {
            Node *n = &nodes[i];
            printf("%s{\"id\":\"%s\",\"x\":%u,\"y\":%u,\"w\":%u,\"h\":%u,\"rgb\":\"#%06x\"}",
                   i ? "," : "", n->id, n->rx, n->ry, n->rw, n->rh, n->style.bg);
        }
        puts("]}");
        return;
    }
    printf("{\"profile\":\"crustium-nano-profile/v2\",\"width\":%u,\"height\":%u,"
           "\"utf8_replacements\":%d,\"policy_checks\":%d,\"policy_refusals\":%d,"
           "\"meta_network\":%s,\"boxes\":[",
           W, H, utf8_replacements, policy_checks, policy_refusals,
           has_meta_network ? (strcmp(meta_network, "devnet") == 0 ? "\"devnet\"" : "\"edgenet\"") : "null");
    for (int i = 0; i < node_count; i++) {
        Node *n = &nodes[i];
        char rgb_buf[16];
        if (n->style.has_bg) snprintf(rgb_buf, sizeof(rgb_buf), "#%06x", n->style.bg);
        else strcpy(rgb_buf, "transparent");
        printf("%s{\"id\":", i ? "," : "");
        print_json_str(n->id);
        printf(",\"tag\":"); print_json_str(n->tag);
        printf(",\"class\":"); print_json_str(n->cls);
        printf(",\"x\":%u,\"y\":%u,\"w\":%u,\"h\":%u,"
               "\"rgb\":\"%s\",\"color\":\"#%06x\","
               "\"border_width\":%u,\"border_color\":\"#%06x\","
               "\"font_size\":%u,\"display\":\"%s\",\"text\":",
               n->rx, n->ry, n->rw, n->rh, rgb_buf,
               n->style.color, n->style.border_w, n->style.border_c,
               n->style.font_size, n->visible ? "block" : "none");
        print_json_str(n->text);
        putchar('}');
    }
    puts("]}");
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--info")) {
        puts("{\"profile\":\"crustium-nano-profile/v2\",\"width\":320,\"height\":200,"
             "\"max_input\":32768,\"max_nodes\":64,\"max_depth\":16,\"max_rules\":64,"
             "\"max_scripts\":8,\"font\":\"embedded-8x8-ascii-replacement\","
             "\"policy_enforced_in_host\":true,\"chromium\":false}");
        return 0;
    }
    if (argc == 7 && !strcmp(argv[1], "--check-policy")) {
        uint64_t net = 0; int a = 0, b = 0, c = 0, d = 0;
        if (!parse_u64_strict(argv[2], &net) || !parse_bool_cli(argv[3], &a) ||
            !parse_bool_cli(argv[4], &b) || !parse_bool_cli(argv[5], &c) ||
            !parse_bool_cli(argv[6], &d)) {
            fail("E_POLICY", "invalid --check-policy arguments");
            return 2;
        }
        puts(policy_allow_preview(net, a, b, c, d) ? "true" : "false");
        return 0;
    }
    if (argc == 6 && !strcmp(argv[1], "--check-viewport")) {
        uint64_t x = 0, y = 0, w = 0, h = 0;
        if (!parse_u64_strict(argv[2], &x) || !parse_u64_strict(argv[3], &y) ||
            !parse_u64_strict(argv[4], &w) || !parse_u64_strict(argv[5], &h)) {
            fail("E_BOUNDS", "invalid --check-viewport arguments");
            return 2;
        }
        puts(policy_fits_viewport(x, y, w, h) ? "true" : "false");
        return 0;
    }
    if (argc != 3) {
        fprintf(stderr, "usage: nano fixture.html output.png | --info | --check-policy ... | --check-viewport ...\n");
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { fail("E_IO", "cannot open input file"); return 2; }
    static char buf[NANO_MAX_INPUT + 1];
    size_t n = fread(buf, 1, sizeof(buf), f);
    int f_err = ferror(f);
    fclose(f);
    if (f_err || n > NANO_MAX_INPUT || memchr(buf, 0, n)) {
        fail("E_INPUT_LIMIT", "input exceeds %d bytes or contains NUL", NANO_MAX_INPUT);
        return 2;
    }
    buf[n] = 0;

    if (!parse_document(buf)) return 2;
    if (!recompute_layout()) return 2;
    if (!run_scripts()) return 2;
    // Re-run layout & checked viewport bounds after JS mutations
    if (!recompute_layout()) return 2;
    if (!write_screenshot(argv[2])) return 2;
    print_snapshot_clean();
    return 0;
}
