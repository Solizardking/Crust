#!/usr/bin/env python3
"""Independent reference parser for BUILD-07 (issue #731).

Invented local byte-record format, fictional data only:

    offset  size  field
    0       2     magic, ASCII "CR"
    2       1     version, must be 1
    3       1     tag, 1..8
    4       2     payload length, little-endian, at most 256
    6       2     checksum, little-endian: sum of header bytes 0..5
                  plus payload bytes, modulo 65536
    8       n     payload

A stream is zero or more records back to back. Bounds: at most 64
records, at most 16384 bytes total. Anything else is rejected with a
deterministic code and no partial result is returned.
"""

MAX_PAYLOAD = 256
MAX_RECORDS = 64
MAX_TOTAL = 16384
HEADER = 8


def checksum(head6, payload):
    return (sum(head6) + sum(payload)) % 65536


def parse(data):
    """Return (records, None) or (None, reject_code)."""
    if len(data) > MAX_TOTAL:
        return None, "total_too_large"
    records = []
    pos = 0
    while pos < len(data):
        if len(records) >= MAX_RECORDS:
            return None, "too_many_records"
        if len(data) - pos < HEADER:
            return None, "truncated_header"
        head = data[pos:pos + HEADER]
        if head[0:2] != b"CR":
            return None, "bad_magic"
        if head[2] != 1:
            return None, "bad_version"
        tag = head[3]
        if tag < 1 or tag > 8:
            return None, "bad_tag"
        length = head[4] | (head[5] << 8)
        if length > MAX_PAYLOAD:
            return None, "payload_too_large"
        end = pos + HEADER + length
        if end > len(data):
            return None, "truncated_payload"
        payload = data[pos + HEADER:end]
        want = head[6] | (head[7] << 8)
        if checksum(head[:6], payload) != want:
            return None, "bad_checksum"
        records.append((tag, payload))
        pos = end
    return records, None


def make_record(tag, payload, version=1, magic=b"CR"):
    head6 = magic + bytes([version, tag, len(payload) & 0xFF,
                           (len(payload) >> 8) & 0xFF])
    c = checksum(head6, payload)
    return head6 + bytes([c & 0xFF, (c >> 8) & 0xFF]) + payload


def cases():
    """(name, data, expected) where expected is a reject code or a
    list of (tag, payload_length) pairs."""
    one = make_record(1, b"hello")
    empty_payload = make_record(8, b"")
    max_payload = make_record(3, bytes(range(256)))
    over_payload = make_record(3, b"x" * 257)
    many = make_record(2, b"") * MAX_RECORDS
    too_many = make_record(2, b"") * (MAX_RECORDS + 1)
    bad_sum = bytearray(one)
    bad_sum[-1] ^= 0xFF
    return [
        ("empty_stream", b"", []),
        ("one_record", one, [(1, 5)]),
        ("empty_payload", empty_payload, [(8, 0)]),
        ("max_payload_256", max_payload, [(3, 256)]),
        ("multi_record", one + empty_payload + max_payload,
         [(1, 5), (8, 0), (3, 256)]),
        ("max_records_64", many, [(2, 0)] * MAX_RECORDS),
        ("truncated_header_1", b"C", "truncated_header"),
        ("truncated_header_7", one[:7], "truncated_header"),
        ("trailing_garbage", one + b"XYZ", "truncated_header"),
        ("bad_magic", make_record(1, b"hi", magic=b"XX"), "bad_magic"),
        ("bad_version_0", make_record(1, b"hi", version=0), "bad_version"),
        ("bad_version_2", make_record(1, b"hi", version=2), "bad_version"),
        ("bad_tag_0", make_record(0, b"hi"), "bad_tag"),
        ("bad_tag_9", make_record(9, b"hi"), "bad_tag"),
        ("payload_257", over_payload, "payload_too_large"),
        ("payload_len_ffff", b"CR\x01\x01\xff\xff\x00\x00",
         "payload_too_large"),
        ("truncated_payload", one[:-2], "truncated_payload"),
        ("bad_checksum", bytes(bad_sum), "bad_checksum"),
        ("too_many_records_65", too_many, "too_many_records"),
        ("total_too_large", b"\x00" * (MAX_TOTAL + 1), "total_too_large"),
    ]


def main():
    failed = 0
    for name, data, expected in cases():
        records, code = parse(data)
        if isinstance(expected, str):
            ok = code == expected and records is None
            got = code
        else:
            ok = code is None and \
                [(t, len(p)) for t, p in records] == expected
            got = [(t, len(p)) for t, p in records] if records is not None \
                else code
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {got}")
        failed += 0 if ok else 1
    total = len(cases())
    print(f"{total - failed}/{total} reference cases pass")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
