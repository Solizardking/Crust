# SPDX-License-Identifier: Apache-2.0
"""Validate saved or fresh receipts and print all matched comparisons."""
import json
import math
import sys
from itertools import product
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('receipts/cpp-metal-01')
SHAPES = list(product([1024, 4096, 16384], [1, 2, 4, 8, 16]))
SHAPES += list(product([0, 1, 15, 16, 17, 31, 32, 33, 1025], [1, 3, 16]))
NAMES = ['independent_attention', 'shared_attention', 'tiled_attention']


def load(label, order):
    receipt = json.loads((ROOT / f'{label}-{order}.json').read_text())
    rows = receipt['rows']
    assert receipt['reverse'] is bool(order)
    assert len(rows) == len(SHAPES) * 3
    for index, row in enumerate(rows):
        assert (row['prefix'], row['agents']) == SHAPES[index // 3]
        assert row['variant'] == NAMES[index % 3]
        samples = sorted(row['ms'])
        assert len(samples) == 9
        assert all(math.isfinite(t) and t > 0 for t in samples + [row['warm_ms']])
        assert (row['median_ms'], row['p90_ms']) == (samples[4], samples[8])
        assert 0 <= row['max_tolerance_fraction'] <= 1
        assert 0 <= row['max_abs_error'] <= 0.00012
    print(label, order, receipt['device'], receipt['os'], 'max errors',
          [max(r['max_abs_error'] for r in rows[i::3]) for i in range(3)])
    return rows


for order in range(2):
    primary = load('run', order)
    ablation = load('single', order)
    print('prefix agents | independent shared tile16 tile1 (median/p90 ms) | I/T S/T T1/T')
    for index, (prefix, agents) in enumerate(SHAPES):
        start = index * 3
        group = primary[start:start + 3] + [ablation[start + 2]]
        times = ' '.join(f"{r['median_ms']:.4f}/{r['p90_ms']:.4f}" for r in group)
        ratios = ' '.join(f"{group[i]['median_ms']/group[2]['median_ms']:.2f}" for i in (0, 1, 3))
        print(prefix, agents, '|', times, '|', ratios)
