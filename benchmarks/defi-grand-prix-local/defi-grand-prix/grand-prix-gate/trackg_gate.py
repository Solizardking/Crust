#!/usr/bin/env python3
"""Compare offline, matched Track G benchmark receipts; never runs a program.

Input schema is documented in README.md. Unmatched or incomplete evidence is
rejected rather than silently scored. This is a receipt checker, not a proof.
"""
import argparse
import json
import hashlib
import re
from fractions import Fraction
from pathlib import Path

SHA = re.compile(r'^[0-9a-f]{64}$')
PINS = ('workload_sha256', 'oracle_sha256', 'runtime', 'runtime_features_sha256', 'abi_sha256', 'logging_policy', 'validation_policy')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_receipt(path):
    path = Path(path)
    obj = json.loads(path.read_text())
    require(obj.get('schema') == 'crust/track-g/v1', 'unsupported schema')
    require(obj.get('offline') is True, 'offline receipts only')
    require(obj.get('lane') in ('spl-cpi', 'vesting', 'staking', 'lp', 'escrow', 'amm'), 'unrecognized lane')
    for k in ('compiler_revision', 'runtime', 'logging_policy', 'validation_policy'):
        require(isinstance(obj.get(k), str) and bool(obj[k]), f'missing {k}')
    for k in ('workload_sha256', 'oracle_sha256', 'runtime_features_sha256', 'abi_sha256', 'elf_sha256'):
        require(isinstance(obj.get(k), str) and SHA.fullmatch(obj[k]), f'invalid {k}')
    binary = path.parent / obj['elf_file']
    require(binary.is_file() and binary.resolve().is_relative_to(path.parent.resolve()), 'ELF must be provided inside receipt directory')
    raw = binary.read_bytes()
    require(raw.startswith(b'\x7fELF'), 'expected ELF file')
    require(hashlib.sha256(raw).hexdigest() == obj['elf_sha256'], 'ELF hash mismatch')
    require(len(raw) == obj['elf_bytes'], 'ELF byte count mismatch')
    rows = obj['cases']
    require(isinstance(rows, list) and rows, 'missing cases')
    ids = set()
    for row in rows:
        require(isinstance(row.get('id'), str) and row['id'] and row['id'] not in ids, 'duplicate or invalid case ID')
        ids.add(row['id'])
        for k in ('accepted', 'expected_accepted'):
            require(type(row.get(k)) is bool, f'invalid {k}')
        require(row['accepted'] == row['expected_accepted'], f'outcome mismatch: {row["id"]}')
        for k in ('state_before_sha256','state_after_sha256','expected_state_after_sha256'):
            require(isinstance(row.get(k), str) and SHA.fullmatch(row[k]), f'invalid {k}')
        require(row['state_after_sha256']==row['expected_state_after_sha256'], f'wrong output: {row["id"]}')
        require(type(row.get('total_cu')) is int and row['total_cu'] >= 0, 'invalid CU')
        require(type(row.get('error_code')) is int and type(row.get('expected_error_code')) is int, 'missing error code')
        require(row['error_code']==row['expected_error_code'], f'error code mismatch: {row["id"]}')
        require(row['accepted'] or row['state_after_sha256']==row['state_before_sha256'], f'refusal changed state: {row["id"]}')
        if obj['lane']=='spl-cpi' and row['accepted']:
            require(row.get('observed_token_cpi') is True, 'successful SPL lane must use genuine token CPI')
    require(any(r['accepted'] for r in rows) and any(not r['accepted'] for r in rows), 'need successes and refusals')
    return obj


def compare(base, new):
    require(base['lane']==new['lane'], 'lane mismatch')
    for key in PINS:
        require(base[key]==new[key], f'unmatched {key}')
    a={r['id']:r for r in base['cases']}; b={r['id']:r for r in new['cases']}
    require(a.keys()==b.keys(), 'case set mismatch')
    for key in a:
        for field in ('expected_accepted','state_before_sha256','expected_state_after_sha256','expected_error_code'):
            require(a[key][field]==b[key][field], f'unmatched {field}: {key}')
    metrics={}
    for name, predicate in [('accepted',True),('refused',False)]:
        keys=[k for k in a if a[k]['accepted']==predicate]
        old=sum(a[k]['total_cu'] for k in keys); cur=sum(b[k]['total_cu'] for k in keys)
        metrics[name]={'cases':len(keys),'baseline_total_cu':old,'candidate_total_cu':cur,'delta_total_cu':cur-old,'baseline_mean_cu':float(Fraction(old,len(keys))),'candidate_mean_cu':float(Fraction(cur,len(keys))),'wins':sum(b[k]['total_cu']<a[k]['total_cu'] for k in keys),'ties':sum(b[k]['total_cu']==a[k]['total_cu'] for k in keys),'losses':sum(b[k]['total_cu']>a[k]['total_cu'] for k in keys)}
    return {'lane':base['lane'],'baseline_compiler':base['compiler_revision'],'candidate_compiler':new['compiler_revision'],'baseline_elf_sha256':base['elf_sha256'],'candidate_elf_sha256':new['elf_sha256'],'baseline_elf_bytes':base['elf_bytes'],'candidate_elf_bytes':new['elf_bytes'],'elf_delta_bytes':new['elf_bytes']-base['elf_bytes'],'metrics':metrics,'proof_status':'not verified by this receipt checker','deployment':'not run'}


def main():
    p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('candidate');args=p.parse_args()
    try:
        print(json.dumps(compare(read_receipt(args.baseline),read_receipt(args.candidate)),indent=2,sort_keys=True))
    except (OSError,ValueError,KeyError,TypeError) as exc:
        p.exit(1,f'UNRANKED: {exc}\n')

if __name__=='__main__':main()
