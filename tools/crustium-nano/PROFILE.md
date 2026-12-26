# Crustium Nano Rendering Profile (`crustium-nano-profile/v2`)

**SPDX-License-Identifier:** MIT (applies to `tools/crustium-nano/` only).

Crustium Nano is an **experimental offline bounded HTML/CSS/JS renderer** built in C11 on pinned QuickJS-NG v0.19.0 (`1be9d97`, archive SHA-256 `255855fc8253b6db19f7e2155d0e2b0282a60a1005202c9974c57b66619d33c9`) and zlib. It is **not** a general web browser, **not** an OS security sandbox, **not** a live wallet, and **not** a production browser service.

Machine-readable equivalent: [`profile.json`](profile.json).

## Backward Compatibility (PR #657)

Pure v1 fixtures (no `<style>`, `<meta>`, text nodes, borders, padding, nested boxes, or `crustPolicy` calls) emit the **exact legacy JSON snapshot format** and identical pixels:

- `fixture.html` PNG SHA-256: `c6bc744ca6593034c2ae8863da0cb72e1cf67db558bc1c6ce8fa86b39243ad3b`
- `fixture.html` snapshot SHA-256: `63dda4c2ae2bb31ed849187b8cf3ca64b23f02f2f241504e26a8c8a6bb4b6bf9`

## Compatibility Matrix

| Surface | Supported Subset | Refusal Behavior |
|---|---|---|
| Viewport & PNG | Fixed `320×200`, 24-bit RGB PNG (filter 0, zlib level 6), deterministic CRC32 | Out-of-bounds / overflow → `E_BOUNDS` |
| Input Bounds | UTF-8, ≤ 32,768 bytes, no NUL bytes, ≤ 64 nodes, ≤ 16 nesting depth, ≤ 64 CSS rules, ≤ 8 inline scripts | Exceeded → `E_INPUT_LIMIT`, `E_NODE_LIMIT`, `E_DEPTH` |
| HTML Tags | `<!doctype html>`, `html`, `head`, `style`, `meta`, `body`, `div`, `section`, `p`, `span`, `h1`, `h2`, `button`, `script` | Any other tag (`img`, `iframe`, `link`, `a`, `svg`, `form`, …) → `E_TAG` |
| HTML Attributes | `lang`, `name`, `content`, `id`, `class`, `style` | Any other attribute (`src`, `href`, `onclick`, …) → `E_ATTR` |
| HTML Entities | `&amp;`, `&lt;`, `&gt;`, `&quot;` | Any other entity → `E_GRAMMAR` |
| CSS Selectors | `tag`, `.class`, `#id`, comma-separated lists, inline `style` (specificity: inline > `#id` > `.class` > `tag`, then source order) | Combinators, pseudo-classes, `@import`, `@media` → `E_CSS` |
| CSS Properties | `position` (`static`/`absolute`), `left`, `top`, `width`, `height`, `margin[-top/right/bottom/left]`, `padding[-top/right/bottom/left]`, `background[-color]` (`#rrggbb`/`transparent`), `color` (`#rrggbb`), `border` (`<n>px solid #rrggbb`), `border-width`, `border-color`, `display` (`block`/`none`), `font-size` (`8px`/`16px`) | Any unknown property or `url()`, `calc()`, `var()`, `expression()` → `E_CSS` / `E_COLOR` |
| Font & UTF-8 | Embedded 8×8 monospace bitmap font (`font8x8.h`, ASCII `0x20..0x7E`, 1×/2× integer scale). Valid non-ASCII UTF-8 → deterministic 8×8 hollow-box replacement glyph (counted in `snapshot.utf8_replacements`). | Invalid UTF-8 sequences, overlong encodings, surrogates, or ASCII control bytes → `E_UTF8` |
| Box Layout | `position: absolute` (checked viewport rect) and `position: static` vertical block flow with margin, border, padding, and character-boundary text wrapping | Overflow or outside `320×200` (checked `uint64_t`) → `E_BOUNDS` |
| DOM APIs | `document.getElementById`, `document.querySelector`, `document.querySelectorAll`; live element `id`, `tagName`, `className`, `textContent`, `style.{backgroundColor,color,borderColor,display,left,top,width,height}`, `addEventListener`/`dispatchEvent` (`click`, `input` only, recursion ≤ 8) | Missing `getElementById` or invalid event/style → `E_JS_API` |
| JS Sandbox Limits | QuickJS-NG v0.19.0: 8 MiB heap, 256 KiB stack, 200 ms interrupt, pending async jobs refused, `eval`/`Function` disabled, no `fetch`/`XHR`/`WebSocket`/storage/timers/modules/FS | Violation → `E_JS` / `E_JS_API` (not an OS sandbox!) |
| Wallet Policy (P3) | Host-enforced `wallet_policy.crust` rules via `globalThis.crustPolicy.{checkPreview,requestPreview}`, `<meta name="crustium-network" content="devnet|edgenet">`, and CLI `--check-policy` / `--check-viewport` | Mainnet, unknown network, non-public, non-local, signed, write, unknown domain/method → `E_POLICY` |

## Explicit Non-Claims

- No silent partial rendering: unsupported markup, CSS, entities, or attributes fail before PNG output (exit code `2`).
- No external font files, Chromium, network sockets, environment-variable reads (`getenv` absent), or real wallet signing.
- JS API lockdowns (`eval`/`Function` removal, memory/interrupt limits) are defense-in-depth, **not** an OS-level sandbox for hostile public web content.
- Wallet previews return strictly synthetic local data with explicit `DEVNET (SYNTHETIC)` or `EDGENET (SYNTHETIC)` labels.
