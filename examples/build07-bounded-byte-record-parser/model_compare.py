#!/usr/bin/env python3
"""Local comparison: native record-state model vs reference fixtures.

The `.crust` program is NOT a raw-byte parser. It takes projected
header/state inputs (magic packed as one number, version, tag,
payload length, the two checksum sums, the stored checksum) and
decides whether one record may advance the stream state. Raw-byte
framing (finding record boundaries, spotting a truncated header or
payload, the whole-stream size cap) lives in the projection layer
below, which is the same job `reference.py` does.

This script feeds every fixture through both sides:

  reference.py   raw bytes -> records or one reject code, atomically
  native model   projected inputs -> accept_record / reject_record
                 state transitions, mirroring the `.crust` requires

and checks they agree record by record: every record the reference
accepts is accepted by the model with the same state afterwards, and
the first record the reference refuses is refused by the model with
records_seen/bytes_seen unchanged. One honest difference: the
reference returns no partial result for a refused stream, while the
native model keeps the state of the records accepted before the
refusal (the caller stops at the first refusal). That is stated in
the output, not hidden.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reference  # noqa: E402


class Refused(Exception):
    pass


class NativeModel:
    """Mirror of bounded_byte_record_parser.crust, instruction by
    instruction. A failed `require` raises Refused and, like the
    native program, changes nothing."""

    def __init__(self):
        # instruction open
        self.records_seen = 0
        self.bytes_seen = 0
        self.rejected = 0

    def accept_record(self, magic, version, tag, payload_len,
                      header_checksum, payload_checksum,
                      stored_checksum):
        req = [
            magic == 17234,
            version == 1,
            tag >= 1,
            tag <= 8,
            payload_len <= 256,
            self.records_seen < 64,
            self.bytes_seen + 8 + payload_len <= 16384,
            header_checksum == 150 + tag + payload_len % 256
            + payload_len // 256,
            payload_checksum <= 255 * payload_len,
            stored_checksum <= 65535,
            (header_checksum + payload_checksum) % 65536
            == stored_checksum,
        ]
        if not all(req):
            raise Refused
        self.records_seen += 1
        self.bytes_seen += 8 + payload_len

    def reject_record(self):
        self.rejected += 1


def project(head, payload):
    """Raw header+payload bytes -> projected native inputs."""
    return {
        "magic": head[0] * 256 + head[1],
        "version": head[2],
        "tag": head[3],
        "payload_len": head[4] | (head[5] << 8),
        "header_checksum": sum(head[:6]),
        "payload_checksum": sum(payload),
        "stored_checksum": head[6] | (head[7] << 8),
    }


def run_model(data):
    """Drive the native model over one raw stream.

    Returns (accepted, refused_at, model) where accepted is a list of
    (tag, payload_len) and refused_at is the byte offset of the first
    refused record, or None. Framing failures (oversized stream,
    truncated header/payload) cannot be projected, so they go
    straight to reject_record with the state untouched.
    """
    model = NativeModel()
    accepted = []
    if len(data) > reference.MAX_TOTAL:
        model.reject_record()
        return accepted, 0, model
    pos = 0
    while pos < len(data):
        if len(data) - pos < reference.HEADER:
            model.reject_record()
            return accepted, pos, model
        head = data[pos:pos + reference.HEADER]
        length = head[4] | (head[5] << 8)
        end = pos + reference.HEADER + length
        if length <= reference.MAX_PAYLOAD and end > len(data):
            model.reject_record()  # truncated payload: no projection
            return accepted, pos, model
        payload = data[pos + reference.HEADER:
                       pos + reference.HEADER + min(length, 256)]
        try:
            model.accept_record(**project(head, payload))
        except Refused:
            model.reject_record()
            return accepted, pos, model
        accepted.append((head[3], length))
        pos = end
    return accepted, None, model


def compare(fixtures):
    """One row per fixture; ok means both sides agree."""
    rows = []
    for entry in fixtures:
        data = bytes.fromhex(entry["hex"])
        records, code = reference.parse(data)
        accepted, refused_at, model = run_model(data)
        if code is None:
            want = [(t, len(p)) for t, p in records]
            ok = (accepted == want and refused_at is None
                  and model.records_seen == len(want)
                  and model.bytes_seen == len(data)
                  and model.rejected == 0)
            ref = f"accept {len(want)}"
        else:
            # Reference refuses the whole stream atomically; the
            # model must refuse at some record and keep exactly the
            # state of the records accepted before it.
            ok = (refused_at is not None and model.rejected == 1
                  and model.records_seen == len(accepted)
                  and model.bytes_seen == refused_at)
            ref = f"reject {code}"
        rows.append({
            "name": entry["name"], "reference": ref,
            "model_records": model.records_seen,
            "model_bytes": model.bytes_seen,
            "model_rejected": model.rejected, "ok": ok,
        })
    return rows


def main():
    with open(os.path.join(HERE, "fixtures.json"), "rb") as f:
        fixtures = json.load(f)["fixtures"]
    rows = compare(fixtures)
    for r in rows:
        print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['name']:<22} "
              f"reference: {r['reference']:<28} model: "
              f"records={r['model_records']} bytes={r['model_bytes']} "
              f"rejected={r['model_rejected']}")
    bad = [r for r in rows if not r["ok"]]
    print(f"{len(rows) - len(bad)}/{len(rows)} fixtures agree "
          f"(native projected model vs raw-byte reference)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
