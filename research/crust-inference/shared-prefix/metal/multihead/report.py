# SPDX-License-Identifier: Apache-2.0
"""Validate a single replay and print the full timing and regression tables."""
import json
import math
import sys
from itertools import product
from statistics import median

VARIANTS = ('independent_attention', 'shared_attention', 'tiled_attention')
SHAPES = list(product((1024, 4096, 16384), (1, 2, 4, 8, 16))) + [(17, 3)]
CASES = [(h, 1) for h in range(8)] + [(0, 4), (0, 8)]


def check(ok, key):
    if not ok:
        raise ValueError(f'Invalid receipt at {key}')


def validate(data):
    rows = {}
    for row in data['rows']:
        h = row['heads']
        key = ((row['prefix'], row['agents']), (row['first'], h), row['variant'])
        samples = sorted(row['ms'])
        check(key not in rows and len(samples) == 9, key)
        check(all(math.isfinite(x) and x > 0 for x in samples + [row['warm_ms']]), key)
        for field, value in [('median', samples[4]), ('p90', samples[8])]:
            check(row[field + '_ms'] == value, key)
            check(row[field + '_per_head_ms'] == value / h, key)
        for field in ('max_abs_error', 'max_tolerance_fraction'):
            errors = row[field]
            check(len(errors) == h and all(math.isfinite(e) and e >= 0 for e in errors), key)
        check(max(row['max_tolerance_fraction']) <= 1, key)
        rows[key] = row
    check(rows.keys() == set(product(SHAPES, CASES, VARIANTS)), 'timing coverage')
    seen = set()
    for test in data['isolation']:
        h = test['heads']
        key = ((test['prefix'], test['agents']), h, test['variant'])
        check(key not in seen and test['target'] == h // 2, key)
        check(test['unchanged_heads'] == h - 1 and 0 <= test['max_shift_error'] < 2e-5, key)
        seen.add(key)
    check(seen == set(product(SHAPES, (1, 4, 8), VARIANTS)), 'isolation coverage')
    return rows


def report(path):
    with open(path, encoding='utf-8') as source:
        data = json.load(source)
    rows = validate(data)
    print(path, data['device'], data['os'], 'reverse', data['reverse'])
    print('rows', len(rows), 'isolation', len(data['isolation']))
    for field in ('max_abs_error', 'max_tolerance_fraction'):
        print(field, max(max(r[field]) for r in rows.values()))
    print('max_shift_error', max(r['max_shift_error'] for r in data['isolation']))
    print('prefix agents first heads variant warm median p90 median/H p90/H max_abs_by_head')
    for (p, n), (first, h), variant in product(SHAPES, CASES, VARIANTS):
        r = rows[(p, n), (first, h), variant]
        print(p, n, first, h, variant, r['warm_ms'], r['median_ms'], r['p90_ms'],
              r['median_per_head_ms'], r['p90_per_head_ms'], r['max_abs_error'])
    print('Ratios above 1 indicate regressions. Tail probe excluded from summaries.')
    for metric in ('median_ms', 'p90_ms'):
        for h in (1, 4, 8):
            ratios = {}
            for shape in SHAPES:
                def time(variant, first=0, count=h):
                    return rows[shape, (first, count), variant][metric]

                for variant in VARIANTS:
                    aggregate = time(variant)
                    comparisons = {}
                    if h > 1:
                        comparisons['vs_sum_solo'] = sum(time(variant, i, 1) for i in range(h))
                        comparisons['vs_head0'] = time(variant, 0, 1)
                    if variant == VARIANTS[2]:
                        for baseline in VARIANTS[:2]:
                            comparisons[baseline] = time(baseline)
                    for baseline, denom in comparisons.items():
                        ratio = aggregate / denom
                        if shape != (17, 3):
                            ratios.setdefault((variant, baseline), []).append(ratio)
                        print('slower' if ratio > 1 else 'ok', metric, h, *shape, variant, baseline, ratio)
            for pair, values in ratios.items():
                print('summary', metric, h, *pair, 'slower', sum(v > 1 for v in values),
                      'of', len(values), 'median ratio', round(median(values), 4))


if __name__ == '__main__':
    for filename in sys.argv[1:] or ['forward.json', 'reverse.json']:
        report(filename)
