# CQ-04 (`#884`): Native CQ Pipeline Optimization

**Slot:** `CQ-04` (`#884`)  
**Base Reference:** PR `#879` (`1d289ec4f919b83da589923a32f5b953329995dc`, stacked on PR `#680`)  
**Scope:** Strictly offline, read-only, deterministic synthetic JSON corpus. Zero live network/validator/wallet/funds interaction. No hardcoded benchmark cases.

---

## 1. Pipeline Optimizations Implemented

1. **Per-document arena watermark reclamation in JSON stream execution (`research/crust-query/full/src/06_vm.crust`, `cq_full_run`):**
   - Previously, `cq_full_run` allocated `str_meta`, `arr_meta`, `arr_data`, `obj_meta`, `obj_data`, `num_meta` (`hdr[0..6]`), and unescaped string bytes in `sbuf` across every top-level JSON document in a non-slurp stream without reclaiming them until process exit.
   - Now `cq_full_run` snapshots `hdr[0..6]` before parsing each top-level document and restores them after `cq_vm_exec` finishes writing output for that document. This keeps heap usage `O(1)` across large JSONL streams and improves CPU cache locality.
2. **Inline small-object fast path (`research/crust-query/full/src/01_value.crust`, `cq_obj_new` / `cq_obj_find` / `cq_obj_set_inplace`):**
   - Uses the existing `ht_mask == 0` representation for objects with `cap <= 8` instead of eagerly allocating/zeroing an 8-slot hash table and running `cq_str_hash_fast` + `h % htsz` (`divq`) on every small-object lookup/insert.
   - Scans `0..olen` comparing string length first, falling back to `cq_obj_rehash` (allocating the open-addressing hash table) only when an object grows past `cap`.
3. **Whitespace fast-path (`research/crust-query/full/src/02_json.crust`, `cq_skip_ws`) & glibc C11 build portability (`research/crust-query/full/main.c`):**
   - Short-circuits `cq_skip_ws` when `sbuf[at] > 32` (true for all non-whitespace JSON tokens).
   - Adds `#define _DEFAULT_SOURCE` in `main.c` so `MAP_ANONYMOUS` compiles cleanly under `gcc -std=c11 -D_POSIX_C_SOURCE=200809L` on glibc hosts.

---

## 2. Reproduce & Verify (`--check`)

```bash
python3 research/crust-query/full/build.py --out /tmp/cq-full-opt
python3 research/crust-query/full/cq04_bench.py \
  --cq /tmp/cq-full-opt \
  --jq /usr/bin/jq \
  --repeats 3 \
  --check \
  --out research/crust-query/full/cq04_receipt.json
```

---

## 3. Measured Before / After Results (Matched Local Host, `repeats=3`, `gcc 11.4.0 -O3`, `jq-1.6`)

- **Overall Peak RSS across all 10 cases:** `247,832 KB` → **`80,024 KB`** (**3.10× reduction**)
- **Full-VM 500k JSONL (`jsonl-full-cond-500k`):**
  - CPU: `581.17 ms` → **`386.75 ms`** (**1.50× faster**)
  - Peak RSS: `247,832 KB` → **`80,024 KB`** (**3.10× lower**)
- **Full-VM 100k NDJSON (`jsonl-full-cond-100k`):**
  - CPU: `266.87 ms` → **`189.09 ms`** (**1.41× faster**)
  - Peak RSS: `164,084 KB` → **`48,116 KB`** (**3.41× lower**)
- **Array/Object Aggregation (`group-by-10k`, `nested-add-10k`):**
  - `group-by-10k`: `24.81 ms` → **`22.38 ms`** (**1.11× faster**), RSS `24,084 KB` → `22,932 KB`
  - `nested-add-10k`: `23.16 ms` → **`21.34 ms`** (**1.09× faster**), RSS `23,892 KB` → `22,548 KB`
- **Parity & Negative Controls:** `10/10` byte-identical SHA-256 outputs matching both `pr879` baseline and `jq-1.6`; `4/4` fail-closed negative controls passed (`refuse-malformed-json`, `refuse-unsupported-filter`, `refuse-missing-file`, `detect-tampered-digest`).

---

## 4. Scope, Limitations, Regressions & AI Disclosure

- **Smaller-workload regressions recorded explicitly:** On independent GCC 14.2 / `jq 1.7` replay, the large full-VM JSONL workloads improved (`jsonl-full-cond-500k`: CPU `407.211 -> 233.995 ms`, Peak RSS `247,108 -> 79,176 KiB`; `jsonl-full-cond-100k`: CPU `214.451 -> 145.096 ms`, Peak RSS `163,156 -> 47,128 KiB`), whereas **two smaller workloads (`select/projection` and `reduce sum`) were slower** on that host. On our local `gcc 11.4.0` host, `sort-100k` (`34.09 -> 34.43 ms`) and `reduce-sum-100k` (`29.55 -> 29.68 ms`) also showed slight variance/overhead, and `stream/stream.crust` was left unmodified (`try_stream()` queries share identical codegen).
- **Toolchain & race scope:** Built and measured locally with `emit_c.py` + `gcc 11.4.0 -O3 -std=c11` and `jq-1.6` (pinned Zig `0.15.2` / `jq 1.8.2` were not installed on this host). Baseline compilation on glibc hosts only required adding `_DEFAULT_SOURCE` for `MAP_ANONYMOUS`. The newer pinned jq/Kova 38-case race and remaining controls are not independently verified here.
- **AI / Crust Bot Disclosure:** Drafted and verified with Crust Bot / AI assistance (`deliremzi80`), with all builds, parity hashes, and negative controls reproduced locally.
