# BUILD-07: Bounded byte-record parser

Original native `.crust` program for issue #731 (BUILD-07, 0.25 SOL
on documented acceptance, deadline January 6, 2027). Activated for
`0xaasis` by the maintainer on 2026-12-26 (comment 8103312080); this
is that account's one active slot. Activation is not acceptance or
a payout.

## What it does

An invented local byte-record format with hard bounds everywhere:

    offset  size  field
    0       2     magic, ASCII "CR"
    2       1     version, must be 1
    3       1     tag, 1..8
    4       2     payload length, little-endian, at most 256
    6       2     checksum, little-endian: sum of header bytes 0..5
                  plus payload bytes, modulo 65536
    8       n     payload

A stream is zero or more records back to back, at most 64 records
and at most 16384 bytes in total. Malformed, truncated, and
oversized inputs are refused with a deterministic reject code
(`bad_magic`, `bad_version`, `bad_tag`, `payload_too_large`,
`truncated_header`, `truncated_payload`, `bad_checksum`,
`too_many_records`, `total_too_large`) and no partial result.

The `.crust` program models the parser state: `records_seen <= 64`
and `bytes_seen <= 16384` hold always, a record is accepted only
when every header field is in bounds and the checksum matches, and
a refused record moves nothing.

It is not a raw-byte parser. Its inputs are projected header/state
values (magic packed as one number, version, tag, payload length,
the two checksum sums, the stored checksum); finding record
boundaries in raw bytes is the framing layer's job, done here by
`reference.py` / `model_compare.py`. The checksum sums are bound to
values real bytes can produce: the header sum must equal exactly
`150 + tag + low + high` (the six header bytes are 67, 82, 1, tag
and the two length bytes), the payload sum is at most
`255 * payload_len`, and the stored checksum is at most 65535, so
an impossible sum like 65536 cannot satisfy the modulo check.

Strictly local and fictional: no funds, wallets, signing,
broadcasts, live APIs, or deployment.

## Files

- `bounded_byte_record_parser.crust` — the native program and rules.
- `reference.py` — an independent Python reference parser written
  separately from the `.crust` source, from the same plan.
- `fixtures.json` — 20 synthetic fixtures (hex) with expected
  results, including empty stream, empty payload, 256-byte payload,
  64 records, and the nasty boundaries: 1- and 7-byte truncated
  headers, trailing garbage, bad magic/version/tag, 257-byte and
  `0xffff` payload lengths, truncated payload, bad checksum,
  65 records, and an oversized stream.
- `expected-results.txt` — the same expectations stated separately
  from observed output.
- `model_compare.py` — local comparison of the native projected
  model against the raw-byte reference on all 20 fixtures.
- `prove.py` — Z3 proof of the model's rules (below).
- `proof-receipt.json` — pinned proof receipt: Z3 version, source
  SHA-256, and the SHA-256 of every SMT-LIB query.
- `check.py` — one-command checker (below), including negative
  controls: a flipped payload byte, a truncated record, a
  tampered hash, and an impossible checksum sum must all be caught.
- `receipt.json` — SHA-256 of every other file in this directory.

## Reproduce

Python 3.10+, no dependencies, from the repository root:

```bash
python3 examples/build07-bounded-byte-record-parser/check.py
python3 examples/build07-bounded-byte-record-parser/reference.py
python3 examples/build07-bounded-byte-record-parser/model_compare.py
pip install z3-solver==4.13.0.0
python3 examples/build07-bounded-byte-record-parser/prove.py
```

Observed output (2026-12-27, Python 3.12.3):

```text
$ python3 examples/build07-bounded-byte-record-parser/check.py
ok   20 fixtures match expected results
ok   native projected model agrees on 20 fixtures
ok   proof receipt pinned to source, 10 rules proved (z3 4.13.0)
ok   expected-results.txt covers every fixture
ok   9 receipt hashes match files
ok   4 negative controls caught (flip, truncate, hash tamper, impossible checksum)
BUILD-07 check: PASS

$ python3 examples/build07-bounded-byte-record-parser/reference.py
...
20/20 reference cases pass

$ python3 examples/build07-bounded-byte-record-parser/model_compare.py
...
20/20 fixtures agree (native projected model vs raw-byte reference)

$ python3 examples/build07-bounded-byte-record-parser/prove.py
...
proof receipt: 10 rules proved, 1 control caught, z3 4.13.0
```

Crust compiler, from the repository root:

```bash
./crust check examples/build07-bounded-byte-record-parser/bounded_byte_record_parser.crust
./crust program examples/build07-bounded-byte-record-parser/bounded_byte_record_parser.crust --out-dir /tmp/build07
```

## What was not run or proved

- The Z3 receipt proves an integer transcription of the `.crust`
  requires/ensures/invariants (values inside the stated bounds stay
  far below 2^64, so u64 wraparound is out of scope). It is not the
  Crust compiler's own proof over compiled bytes; the maintainer
  reproduced `crust check` and the compile-only build on the first
  submission, and the compiler commands above remain the exact
  ones to re-run on this revision.
- The model comparison covers the 20 synthetic fixtures only. The
  reference refuses a bad stream atomically (no partial result);
  the native model keeps the state of records accepted before the
  refusal, with the caller stopping at the first refusal. Both
  behaviours are shown per fixture by `model_compare.py`.
- Nothing was deployed and no cluster, validator, wallet, or live
  API was touched.

## Disclosures

- AI assistance: Muse (a Meta AI agent) helped draft and implement
  this; the contributor reviews and checks everything before
  submitting.
- License: Apache 2.0, same as the repository; no third-party code.
- Commits carry a DCO `Signed-off-by` line.
- No payout details in public; claims only via
  https://crust.trade/claim under the published terms.
