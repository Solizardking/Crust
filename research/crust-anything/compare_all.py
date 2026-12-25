"""CA-06 differential comparison (combined module variant)."""
import glob, json, sys
sys.path.insert(0, '/workspace/crust')
from compiler.parser import parse_source
from compiler.typecheck import check_module
from compiler.interp import call, CrustTrap


def B(x):
    return 1 if x else 0


def load():
    # one copy per function name (regex-lite duplicates are byte-identical to
    # the regex-syntax ones for these fns; checked separately)
    import re
    seen = set()
    srcs = []
    for f in sorted(glob.glob('/workspace/ca06/out/*.crust')):
        s = open(f).read()
        nm = re.search(r'fn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(', s).group(1)
        if nm in seen:
            continue
        seen.add(nm)
        srcs.append(s)
    return "\n".join(srcs)


def main():
    m = parse_source(load())
    check_module(m)
    report = {"benign": {"rows": 0, "mismatches": []}, "edge": {"rows": 0, "mismatches": []}}
    for ln in open('/workspace/ca06/rust_out.txt').read().splitlines():
        parts = ln.split()
        report["benign"]["rows"] += 1
        kind = parts[0]
        if kind == 'byte':
            b = int(parts[1])
            want = [int(x) for x in parts[2:]]
            got = [B(call(m, 'is_hex', b)), B(call(m, 'is_meta_character', b)),
                   B(call(m, 'is_escapeable_character', b)), B(call(m, 'is_word_byte', b))]
        elif kind == 'char':
            c = int(parts[1])
            want = [int(x) for x in parts[2:]]
            got = [B(call(m, 'is_hex', c)), B(call(m, 'is_meta_character', c)),
                   B(call(m, 'is_escapeable_character', c))]
        elif kind == 'div_ceil':
            a, b, w = int(parts[1]), int(parts[2]), int(parts[3])
            got = [call(m, 'div_ceil', a, b)]
            want = [w]
        elif kind == 'cap':
            b, w = int(parts[1]), int(parts[2])
            got = [B(call(m, 'is_valid_cap_letter', b))]
            want = [w]
        else:
            report["benign"]["mismatches"].append({"line": ln, "error": "unknown kind"})
            continue
        if got != want:
            report["benign"]["mismatches"].append({"line": ln, "rust": want, "crust": got})
    for ln in open('/workspace/ca06/err_out.txt').read().splitlines():
        report["edge"]["rows"] += 1
        parts = ln.split()
        a, b = int(parts[1]), int(parts[2])
        want = parts[3]
        want_v = int(parts[4]) if want == 'ok' else None
        try:
            v = call(m, 'div_ceil', a, b)
            got, got_v = 'ok', v
        except CrustTrap:
            got, got_v = 'panic', None
        ok = (got == 'panic') if want == 'panic' else (got == 'ok' and got_v == want_v)
        if not ok:
            report["edge"]["mismatches"].append({"line": ln, "rust": [want, want_v], "crust": [got, got_v]})
    open('/workspace/ca06/compare_report.json', 'w').write(json.dumps(report, indent=1))
    print(json.dumps({"benign_rows": report["benign"]["rows"],
                      "benign_mismatches": len(report["benign"]["mismatches"]),
                      "edge_rows": report["edge"]["rows"],
                      "edge_mismatches": len(report["edge"]["mismatches"])}, indent=1))


if __name__ == '__main__':
    main()
