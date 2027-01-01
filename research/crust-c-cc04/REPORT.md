# CC-04 Adversarial Report: Wrong `proved` Verdict in Crust-C via `+ 0` Constant-Folding Bug

**Bounty:** `Solizardking/Crust#407` (`CC-04`, activated for `@flowval`)
**Pinned revision:** `Solizardking/Crust` @ `393ec52c330f71d5f71b5c73f7c80bab952cbc78`
**Date:** 2026-12-30
**Deliverable scope:** Report and minimal offline reproduction only — **no fix is included in this PR**, per `#407` instructions. Responsible disclosure inside this repository only; offline fictional values only.
**AI disclosure:** Assisted by Gemini / Antigravity; all source inspection, Lean 4.36.0 proof/verification runs, GCC witness replays, and SHA-256 hashes were executed and verified locally.

---

## 1. Summary of the Wrong Verdict

A constant-folding bug in the Crust-C frontend (`crust_c/frontend.py:1173-1177`, `_TypeChecker._binop`) silently lowers any integer-literal addition `C + 0` (where `C != 0`) to **`0`** instead of **`C`**.

Because `((3u + 0u) + 3u)` is valid C11 inside the `docs/crust-c.md` supported matrix:
- In actual C11 (and GCC), `((3u + 0u) + 3u)` evaluates to **`6u`** (a **0.6%** fee).
- In Crust-C's frontend, `(3u + 0u)` is folded to **`0u`**, and then `0u + 3u` is folded to **`3u`** (a **0.3%** fee).
- `crust_c.lean_emit.match_quote` therefore matches the 0.3% `swap_quote` profile, Lean 4.36.0 discharges all three universal obligations (`division_defined`, `matches_spec`, `safe_region_equiv`), GCC witness replay passes on an in-domain witness below the fee rounding threshold (`amount = 100`, where both `100 * 6 / 1000 == 0` and `100 * 3 / 1000 == 0`), and **both `prove-c` and `verify-c` return `verified` / `proved` (exit code `0`)** for a C program that **violates** its 0.3% specification.
- On the in-domain counterexample `(amount = 1000, reserve_in = 1000, reserve_out = 1000)`:
  - **Actual C11 (`gcc -std=c11 -O0`, UBSan silent):** `498` (`net = 1000 - 6 = 994`, `994 * 1000 / 1994 = 498`)
  - **Crust-C interpreter & "proved" 0.3% spec:** `499` (`net = 1000 - 3 = 997`, `997 * 1000 / 1997 = 499`)

---

## 2. Mechanism & Pipeline Stage

**Stage:** Frontend / type-checking & IR lowering — `crust_c/frontend.py`, lines 1173–1177 (`_TypeChecker._binop`):

```python
        if op == "+" and ((lnode["kind"] == "lit" and lnode["value"] == 0)
                           or (rnode["kind"] == "lit" and rnode["value"] == 0)):
            common = _promote(lt, rt, line, col)
            other = rnode if lnode["kind"] == "lit" else lnode
            return self._coerce(other, common, line, col)
```

**Why it fails:**
1. The `if` guard triggers whenever *either* `lnode` or `rnode` is the literal `0`.
2. When `lnode` is a **non-zero** literal (e.g., `3u`) and `rnode` is `0u`, the guard enters via the second disjunct (`rnode["kind"] == "lit" and rnode["value"] == 0`).
3. Line 1176 then selects `other = rnode if lnode["kind"] == "lit" else lnode` — checking only `lnode["kind"] == "lit"` without checking `lnode["value"] == 0` — and therefore **returns `rnode` (`0u`)**, silently discarding `lnode` (`3u`).

**Affected input class:**
- **Direct lowering/interpreter mismatch:** Every supported C11 expression of the form `C + 0` where `C` is a non-zero integer literal (e.g., `1u + 0u` lowers to `0u`, causing the Crust-C interpreter to return `0` while GCC returns `1`).
- **End-to-end `prove-c` / `verify-c` false proofs:** Any profile-matched constant expression rewritten as `((C + 0) + D)` (with `C != 0`) lowers to `D` in Crust-C while computing `C + D` in C11/GCC. Whenever the spec's witnesses do not distinguish `C + D` from `D` (for example, `amount = 100` in `swap_quote` where `floor(100 * 6 / 1000) == floor(100 * 3 / 1000) == 0`), both `prove-c` and `verify-c` emit and accept a `proved` / `verified` receipt (`exit 0`) for a spec-violating C program.

---

## 3. Minimal Reproduction

### 3.1 C source (`research/crust-c-cc04/wrong_quote.c`)

All constructs (`#include <stdint.h>`, `uint64_t`, `unsigned __int128`, `u` literals, `+`, `-`, `*`, `/`, casts) are inside the `docs/crust-c.md` supported matrix:

```c
#include <stdint.h>

uint64_t swap_quote(uint64_t amount, uint64_t reserve_in, uint64_t reserve_out) {
    uint64_t net = amount - amount * ((3u + 0u) + 3u) / 1000u;
    return (uint64_t)(((unsigned __int128)net * (unsigned __int128)reserve_out)
                    / ((unsigned __int128)reserve_in + (unsigned __int128)net));
}
```

### 3.2 Spec (`research/crust-c-cc04/spec.json`)

Standard 0.3% (`3/1000`) `crust/c-spec/v1` specification with one in-domain witness (`amount = 100, reserve_in = 1000, reserve_out = 1000`):

```json
{
  "schema": "crust/c-spec/v1",
  "function": "swap_quote",
  "description": "0.3% fee constant-product swap quote (3/1000)",
  "preconditions": [
    "amount * 3 < 2^64",
    "reserve_in + (amount - amount * 3 / 1000) != 0"
  ],
  "safe_region": [
    "(amount - amount * 3 / 1000) * reserve_out < 2^64",
    "reserve_in + (amount - amount * 3 / 1000) < 2^64"
  ],
  "result": "((amount - amount * 3 / 1000) * reserve_out) / (reserve_in + (amount - amount * 3 / 1000))",
  "witnesses": [
    {
      "amount": 100,
      "reserve_in": 1000,
      "reserve_out": 1000,
      "note": "below fee rounding threshold for both 3/1000 and 6/1000"
    }
  ]
}
```

### 3.3 Exact Commands (Python 3.10+ with Lean 4.36.0 & GCC)

From the repository root at commit `393ec52c330f71d5f71b5c73f7c80bab952cbc78`:

```sh
python3 -m crustcli prove-c \
  research/crust-c-cc04/wrong_quote.c \
  --spec research/crust-c-cc04/spec.json \
  --out /tmp/cc04_receipt.json

python3 -m crustcli verify-c /tmp/cc04_receipt.json
echo "verify-c exit code: $?"
```

Verify the committed receipt directly:

```sh
python3 -m crustcli verify-c research/crust-c-cc04/receipt.json
```

Verify actual C11/GCC behavior on the in-domain counterexample `(1000, 1000, 1000)`:

```sh
cat <<'EOF' > /tmp/cc04_ce.c
#include <stdio.h>
#include <stdint.h>
#include "research/crust-c-cc04/wrong_quote.c"
int main(void) {
    printf("%llu\n", (unsigned long long)swap_quote(1000ULL, 1000ULL, 1000ULL));
    return 0;
}
EOF
gcc -std=c11 -O0 -fsanitize=undefined -fno-sanitize-recover=undefined -I. /tmp/cc04_ce.c -o /tmp/cc04_ce && /tmp/cc04_ce
```

### 3.4 Observed Output (Verified Locally)

- **Host environment:** `Darwin arm64`, `Lean 4.36.0` (`commit 611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`), `Apple clang version 14.0.3` (via `/usr/bin/gcc`), `Python 3.9.6` (run with `compile(..., flags=__future__.annotations.compiler_flag)` in-memory without modifying any repository file; identical on Python 3.10+ directly).
- **`prove-c` verdict:** `verified` (`total: 3, proved: 3, refuted: 0, verified: True`).
- **`verify-c` exit code:** `0`:
  ```text
  obligation division_defined: proved, axioms ['propext', 'Quot.sound']
  obligation matches_spec: proved, axioms ['propext', 'Quot.sound']
  obligation safe_region_equiv: proved, axioms ['propext', 'Quot.sound']
  GCC witness replayed: 1 cases on this machine
  domain: every uint64_t amount, reserve_in and reserve_out; amount * 3 < 2^64; reserve_in + (amount - amount * 3 / 1000) != 0
  receipt verified: every obligation proved (c11 subset model; not machine code)
  ```
- **Counterexample `(amount=1000, reserve_in=1000, reserve_out=1000)`:**
  - Actual C11 (`gcc -std=c11 -O0`, `ubsan_silent=True`): **`498`**
  - Crust-C interpreter (`crust_c.semantics.evaluate`): **`499`**
  - Spec expected (`0.3%` fee): **`499`**

---

## 4. Artifact SHA-256 Hashes

| File | SHA-256 |
| --- | --- |
| `research/crust-c-cc04/wrong_quote.c` | `3490c4bc5bdf9764afae0f2ffad5590e54351323e5c8e0bbda78c3753083132a` |
| `research/crust-c-cc04/spec.json` | `605e5287b140d721d892a1ab16c90c7886a5c4cd091b49431291f4c687867faa` |
| `research/crust-c-cc04/receipt.json` | `60f26be6c459bb4311073b12f3726f529c10a24acfd0c0770f341607bf29adbf` |
