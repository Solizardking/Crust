# SPDX-License-Identifier: Apache-2.0
"""Recompute all percentiles, check coverage, and compare with CPP-METAL-02."""
import json
import math
from itertools import product
from pathlib import Path

VARIANTS = ('independent_attention', 'shared_attention', 'tiled_attention')
CASES = [(4, 4), (8, 1)]
SHAPES = list(product([1024, 4096, 16384], [1, 2, 4, 8, 16])) + [(17, 3)]


def check(ok, key):
    if not ok:
        raise ValueError(key)


def audit_heads(data):
    expected = {(p, n, v, h, i) for (p, n), v, h in product(SHAPES, VARIANTS, [1, 4, 8])
                for i in range(h)}
    for field, index in [('parity', 'head'), ('isolation', 'target')]:
        seen = set()
        for row in data[field]:
            p, n, h = row['prefix'], row['agents'], row['heads']
            key = (p, n, row['variant'], h, row[index])
            check(key not in seen, key)
            seen.add(key)
            if field == 'parity':
                check(row['identical_values'] == n * 64, key)
                check(0 < row['rotated_mismatches'] <= n * 64, key)
                check(0 <= row['max_error'] <= 1.2e-4, key)
            else:
                check(row['unchanged_heads'] == h - 1 and 0 <= row['max_shift_error'] < 2e-5, key)
        check(seen == expected, field)
        print(field, len(seen))
    print('max CPU error', max(r['max_error'] for r in data['parity']))
    print('max shift error', max(r['max_shift_error'] for r in data['isolation']))
    print('identical scalar pairs', sum(r['identical_values'] for r in data['parity']))


def timings(data, count):
    result = {}
    for row in data['rows']:
        case = row['agents'], row['heads']
        if row['prefix'] != 1024 or case not in CASES or row['first'] != 0:
            check(count == 9, case)
            continue
        key = case, row['variant']
        samples = sorted(row['ms'])
        check(key not in result and len(samples) == count, key)
        check(all(x > 0 and math.isfinite(x) for x in samples + [row['warm_ms']]), key)
        check(len(row['max_tolerance_fraction']) == case[1], key)
        check(all(0 <= x <= 1 for x in row['max_tolerance_fraction']), key)
        result[key] = (samples[count // 2], samples[math.ceil(0.9 * count) - 1])
        check(result[key] == (row['median_ms'], row['p90_ms']), key)
    check(result.keys() == set(product(CASES, VARIANTS)), 'timing coverage')
    return result


for order in ['forward', 'reverse']:
    data = json.loads(Path(order + '.json').read_text())
    check(data['reverse'] == (order == 'reverse'), order)
    if order == 'forward':
        audit_heads(data)
    else:
        check(data['parity'] == data['isolation'] == [], order)
    prior = json.loads(Path('../multihead', order + '.json').read_text())
    check(data['device'] == prior['device'] and data['os'] == prior['os'], 'host')
    old, new = timings(prior, 9), timings(data, 101)
    for case in CASES:
        for variant in VARIANTS:
            key = case, variant
            for i, metric in enumerate(['median', 'p90']):
                current = new[key][i]
                print(order, case, variant, metric, current, 'prior', old[key][i],
                      'slower' if current > old[key][i] else 'ok')
                if variant == VARIANTS[-1]:
                    for control in VARIANTS[:2]:
                        ratio = current / new[case, control][i]
                        print('  vs', control, ratio, 'slower' if ratio > 1 else 'ok')
