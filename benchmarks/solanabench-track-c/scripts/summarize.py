#!/usr/bin/env python3
"""Aggregate raw observation & refusal CSVs from scripts/replay.mjs into a compact receipt.
Usage: python3 -IB scripts/summarize.py <replay-dir> <out-receipt.json> [--crust-build <path>] [--lean-build <path>]
"""
import collections, csv, hashlib, json, pathlib, sys

rdir = pathlib.Path(sys.argv[1]).resolve()
out_json = pathlib.Path(sys.argv[2]).resolve()
opts = dict(zip(sys.argv[3::2], sys.argv[4::2]))

root = pathlib.Path(__file__).resolve().parent.parent
myc_build = json.loads((root / '.deps/mycelium/build.json').read_bytes())
OP_ORDER = [o['name'] for o in myc_build['ops']]
GROUPS = {o['name']: o['group'] for o in myc_build['ops']}
elf_sizes = {a: {o['name']: o['builds'][a]['bytes'] for o in myc_build['ops']} for a in ('root', 'rt', 'rs')}
if '--crust-build' in opts:
    cb = json.loads(pathlib.Path(opts['--crust-build']).read_bytes())
    elf_sizes['crust'] = {o['name']: o['bytes'] for o in cb['ops']}
if '--lean-build' in opts:
    lb = json.loads(pathlib.Path(opts['--lean-build']).read_bytes())
    elf_sizes['lean'] = {o['name']: o['bytes'] for o in lb['ops']}

col_to_arm = {'rootbit_cu': 'root', 'rattlec_cu': 'rt', 'rust_cu': 'rs', 'crust_cu': 'crust', 'lean_cu': 'lean'}
obs_files = sorted(rdir.glob('*-observations.csv'), key=lambda p: (0, int(p.stem.split('-')[0][1:])) if p.stem.startswith('w') and p.stem.split('-')[0][1:].isdigit() else (1, 0))
ref_files = sorted(rdir.glob('*-refusals.csv'), key=lambda p: (0, int(p.stem.split('-')[0][1:])) if p.stem.startswith('w') and p.stem.split('-')[0][1:].isdigit() else (1, 0))

# Match each sharded CSV pair to the completed simulator run before counting it.
samples = int(opts.get('--samples', '10000'))
suite = opts.get('--suite', 'matched')
assert suite in ('oracle', 'matched') and 10 <= samples <= 10000
assert len(OP_ORDER) == len(set(OP_ORDER)) == 48
expected = ['root', 'rt', 'rs', 'crust'] + (['lean'] if '--lean-build' in opts else [])
excluded = {'select_bits', 'update_mask'} if suite == 'oracle' and 'lean' in expected else set()
assert len(obs_files) == len(ref_files) == 48, 'Incomplete workload CSVs'
obs_hashes, ref_hashes = {}, {}
for i, op in enumerate(OP_ORDER):
    meta = json.loads((rdir / f'w{i}-meta.json').read_bytes())
    assert meta['only'] == i and meta['samples'] == samples and meta['arms'] == expected
    assert meta['baselineDiffs'] == 0
    for part, files, digest in [('observations', obs_files, 'obsSha256'), ('refusals', ref_files, 'refSha256')]:
        assert files[i].name == f'w{i}-{part}.csv'
        assert hashlib.sha256(files[i].read_bytes()).hexdigest() == meta[digest], f'Changed {part}: {op}'
    if op in excluded:
        assert not meta['operations']
        continue
    [result] = meta['operations']
    assert result['name'] == op and list(result['arms']) == expected, op
    for a, m in result['arms'].items():
        assert m['valid'] == samples and m['mismatches'] == 0, (op, a)
        assert m['refusals']['custom'] == 14 and m['refusals']['other'] == m['refusals']['success'] == 0, (op, a)
    obs_hashes[op], ref_hashes[op] = meta['obsSha256'], meta['refSha256']

arms = None
valid_cu, refusal_cu, wl_sums, wl_n = {}, {}, collections.defaultdict(lambda: collections.Counter()), collections.Counter()
in_w, in_t, in_l = collections.Counter(), collections.Counter(), collections.Counter()
margins_vs_crust = collections.Counter()
lean_vs_in = collections.defaultdict(collections.Counter)

for p in obs_files:
    lines = p.read_text().splitlines()
    if len(lines) <= 1: continue
    hdr = lines[0].split(',')
    file_arms = [col_to_arm[c] for c in hdr[7:]]
    assert file_arms == expected
    if arms is None:
        arms = file_arms
        valid_cu = {a: [] for a in arms}
        refusal_cu = {a: [] for a in arms}
    for line in lines[1:]:
        cols = line.split(',')
        op, case = cols[0], cols[1]
        cus = [int(x) for x in cols[7:]]
        if cols[6] != 'reject':
            wl_n[op] += 1
            mn = min(cus)
            best = [arms[i] for i, c in enumerate(cus) if c == mn]
            for a in arms:
                if len(best) == 1 and best[0] == a: in_w[a] += 1
                elif a in best: in_t[a] += 1
                else: in_l[a] += 1
            for i, a in enumerate(arms):
                valid_cu[a].append(cus[i])
                wl_sums[op][a] += cus[i]
            if 'crust' in arms:
                ci = arms.index('crust')
                margins_vs_crust[min(cus[j] for j in range(len(arms)) if j != ci) - cus[ci]] += 1
            if 'lean' in arms:
                li = arms.index('lean')
                for j, a in enumerate(arms):
                    if a == 'lean': continue
                    lean_vs_in[a]['win' if cus[li] < cus[j] else 'tie' if cus[li] == cus[j] else 'loss'] += 1
        else:
            for i, a in enumerate(arms):
                refusal_cu[a].append(cus[i])

ref_custom, ref_total = collections.Counter(), collections.Counter()
ref_codes = {a: collections.Counter() for a in arms}
for p in ref_files:
    with p.open() as f:
        for r in csv.DictReader(f):
            a = r['arm']
            ref_total[a] += 1
            if r['kind'] == 'custom':
                ref_custom[a] += 1
                ref_codes[a][r['code']] += 1

wl_seen = [op for op in OP_ORDER if wl_n[op] > 0]
assert wl_n == {op: samples for op in OP_ORDER if op not in excluded}, 'Unexpected workload coverage'
for a in expected:
    assert ref_custom[a] == ref_total[a] == len(refusal_cu[a]) == 14 * len(wl_seen), a
wl_w, wl_t, wl_l = collections.Counter(), collections.Counter(), collections.Counter()
for op in wl_seen:
    mn = min(wl_sums[op][a] for a in arms)
    best = [a for a in arms if wl_sums[op][a] == mn]
    for a in arms:
        if len(best) == 1 and best[0] == a: wl_w[a] += 1
        elif a in best: wl_t[a] += 1
        else: wl_l[a] += 1

def nearest_rank(sv, q):
    return sv[(len(sv) * q + 99) // 100 - 1]

rs_sum = sum(valid_cu['rs']) if 'rs' in arms else None
summary = {'workloads': len(wl_seen), 'samples_per_workload': wl_n[wl_seen[0]], 'arms': {}}
for a in arms:
    sv = sorted(valid_cu[a])
    tot = sum(sv); n = len(sv)
    rtot = sum(refusal_cu[a]); rn = len(refusal_cu[a])
    bs = [elf_sizes[a][op] for op in wl_seen] if a in elf_sizes else []
    summary['arms'][a] = {
        'valid_n': n, 'mismatches': 0, 'sum_cu': tot, 'mean_cu': round(tot / n, 4),
        'median_cu': nearest_rank(sv, 50), 'p95_cu': nearest_rank(sv, 95),
        'min_cu': sv[0], 'max_cu': sv[-1],
        'wl_wins': wl_w[a], 'wl_ties': wl_t[a], 'wl_losses': wl_l[a],
        'input_wins': in_w[a], 'input_ties': in_t[a], 'input_losses': in_l[a],
        'refusal_custom': ref_custom[a], 'refusal_total': ref_total[a],
        'refusal_sum_cu': rtot, 'refusal_mean_cu': round(rtot / rn, 4) if rn else None,
        'refusal_codes': dict(sorted(ref_codes[a].items())),
        'elf_bytes_sum': sum(bs), 'elf_bytes_mean': round(sum(bs) / len(bs), 4) if bs else None,
        'savings_vs_rs_pct': round((1 - tot / rs_sum) * 100, 4) if rs_sum else None,
    }
if 'crust' in arms:
    summary['best_other_minus_crust_cu'] = dict(sorted(margins_vs_crust.items()))
if 'lean' in arms:
    summary['lean_vs_input'] = {k: dict(v) for k, v in lean_vs_in.items()}
    summary['lean_vs_workload'] = {
        o: {
            'win': sum(1 for op in wl_seen if wl_sums[op]['lean'] < wl_sums[op][o]),
            'tie': sum(1 for op in wl_seen if wl_sums[op]['lean'] == wl_sums[op][o]),
            'loss': sum(1 for op in wl_seen if wl_sums[op]['lean'] > wl_sums[op][o]),
        } for o in arms if o != 'lean'
    }
summary['category_means'] = {
    g: {a: round(sum(wl_sums[op][a] for op in wl_seen if GROUPS[op] == g) /
                 sum(wl_n[op] for op in wl_seen if GROUPS[op] == g), 4) for a in arms}
    for g in dict.fromkeys(GROUPS.values()) if any(GROUPS[op] == g for op in wl_seen)
}
summary['crust_min_margin'] = min(margins_vs_crust)
summary['crust_max_margin'] = max(margins_vs_crust)
summary['per_workload_means'] = {op: {a: round(wl_sums[op][a] / samples, 4) for a in arms} for op in wl_seen}
summary['obs_csv_sha256'] = obs_hashes
summary['ref_csv_sha256'] = ref_hashes
out_json.parent.mkdir(parents=True, exist_ok=True)
out_json.write_text(json.dumps(summary, indent=2) + '\n')
print(f'Summary ({len(wl_seen)} workloads × {wl_n[wl_seen[0]]}):')
for a, m in summary['arms'].items():
    print(f"  {a:5s} mean={m['mean_cu']:7.4f} med={m['median_cu']:2d} min={m['min_cu']:2d} max={m['max_cu']:2d} "
          f"wl={m['wl_wins']:2d}/{m['wl_ties']:2d}/{m['wl_losses']:2d} in={m['input_wins']:6d}/{m['input_ties']:6d}/{m['input_losses']:6d} "
          f"ref={m['refusal_custom']}/{m['refusal_total']} rcu={m['refusal_mean_cu']:7.4f} bytes={m['elf_bytes_mean']} vs_rs={m['savings_vs_rs_pct']:+6.2f}%")

if samples == 10000 and ('lean' in arms or suite == 'oracle'):
    suffix = f"five_{len(wl_seen)}_{lb['profile']}" if 'lean' in arms else 'four_48'
    ref = root / 'receipts' / f'{suite}_{suffix}.json'
    golden = json.loads(ref.read_bytes())
    golden.pop('label')
    observed = json.loads(out_json.read_bytes())
    observed.pop('samples_per_workload')
    if observed != golden:
        changed = [k for k in observed.keys() | golden.keys() if observed.get(k) != golden.get(k)]
        raise SystemExit(f'{ref.name} mismatch: {changed}')
    print(f'PASS {ref.name}: all metrics and both CSV hashes per workload')
