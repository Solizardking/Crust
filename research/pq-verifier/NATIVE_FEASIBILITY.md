# Native `.crust` & sBPF PQ Verifier Feasibility Profile

**Status:** Research profile (2026-12-30). Off-chain reference only; not a production Solana program or FIPS validation.

## 1. Current Verified Boundary (Stages B & C)
- **Native `.crust` (`stdlib/pq_registry.crust`, interpreted + compiled to x86_64 ELF via `compiler/codegen_rust.py`):**
  - Registrable scheme table & exact lengths (`0x0001`, `0x0010`, `0x0011`, `0x0020`; ML-DSA-65 `0x0021` rejected).
  - Canonical 120-byte registry account decoder (`validate_record_120`, 41 ns p50 native x86_64).
  - Odd-carry Merkle proof shape validator (depth ≤ 3 for `MAX_KEYS = 8`).
  - 32-byte field binding & 208-byte canonical intent payload serialization (48 ns p50 native x86_64).
  - Verdict ordering, numeric verdict codes, checked nonce transition (30 ns p50 native x86_64).
- **Explicit Bounded Host Cryptographic Providers:**
  - `PythonMlDsaProvider`: ML-DSA-44 via `cryptography==50.0.0`; other 3 schemes fail closed (`"Unsupported"`).
  - `RustHostProvider` (`rust-reference-host-v1`, verifier-only, `#![forbid(unsafe_code)]`): all 4 registrable schemes via pinned `fn-dsa =0.4.0`, `slh-dsa =0.2.0`, `ml-dsa =0.1.3`. Achieves 11/11 shared-vector parity with `clawd-pq-verifier 0.2.0`.

## 2. Per-Scheme Native & Solana Transport Feasibility

| Scheme ID | Profile | PK (B) | Sig (B) | Host Rust Verify p50 | Fits Legacy Tx (1,232 B)? | Fits TxV1 (4,096 B)? | Native `.crust` / sBPF Priority & Blockers |
|---|---|---:|---:|---:|---|---|---|
| `0x0020` | ML-DSA-44 (FIPS 204) | 1,312 | 2,420 | 84 µs | No (account buffer) | Yes (sig only) | **#1 candidate** (finalized FIPS 204; historical local sBPF verifier ~1.35M CU, ~96% of 1.4M CU cap; needs NTT/SHAKE optimization or syscall) |
| `0x0010` | SLH-DSA-SHA2-128s (FIPS 205) | 32 | 7,856 | 184 µs | No | No | **#2 candidate** (finalized FIPS 205, hash-only security, 32 B pk, reuses Solana `sol_sha256` syscall; requires chunked verified account-buffer transport for 7,856 B sig) |
| `0x0011` | SLH-DSA-SHAKE-128s (FIPS 205) | 32 | 7,856 | 669 µs | No | No | Same transport requirement as `0x0010`; higher CU cost without native SHAKE256 syscall |
| `0x0001` | FN-DSA-512 (`fn-dsa` 0.4.0 draft) | 897 | 666 | 19 µs | Tight (with buffer) | Yes | **Wait on FIPS 206 finalization** (draft encoding differs from Falcon round-3; do not freeze native on-chain verifier until NIST finalizes FIPS 206) |

## 3. Bounded Chunked Account-Buffer Transport Sketch (Synthetic Local Design)
For schemes exceeding single-transaction payload limits (e.g., SLH-DSA-128s 7,856 B signature + 1,312 B ML-DSA pk):
- **Buffer header**: `discriminator[8] || version:u8 || status:u8 (0=Open, 1=Sealed) || authority[32] || expected_sha256[32] || total_len:u32 || written_bitmap:u64`.
- **Write chunk**: checks `authority` signer, `status == Open`, exact bounds `offset + chunk.len <= total_len`, non-overlapping chunk alignment.
- **Seal**: recomputes `SHA256(payload[0..total_len]) == expected_sha256`, flips `status = Sealed` atomically; verification reads ONLY `Sealed` buffers.
- **Cleanup / rollback**: only `authority` may close an unsealed or consumed buffer to reclaim rent; failed verification never mutates the authority nonce.
