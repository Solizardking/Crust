#!/usr/bin/env python3
"""Compile a frozen Lean SolanaBench suite with lean-svm (both --certify and default profiles).
Usage: python3 -IB scripts/compile_lean.py <lean-suite-dir> <module-name> <out-root> [--proofs] [--kernel-proofs]
"""
import hashlib, json, pathlib, subprocess, sys

suite_dir = pathlib.Path(sys.argv[1]).resolve()
module = sys.argv[2]
out_root = pathlib.Path(sys.argv[3]).resolve()
out_root.mkdir(parents=True, exist_ok=True)
historical = module == 'SolanaBench'
do_proofs = '--proofs' in sys.argv
do_kernel = '--kernel-proofs' in sys.argv
sha = lambda b: hashlib.sha256(b).hexdigest()

# Verify SOURCES.sha256
for line in (suite_dir / 'SOURCES.sha256').read_text().splitlines():
    digest, rel = line.split()
    got = sha((suite_dir / rel).read_bytes())
    assert got == digest, f'Source hash mismatch for {rel}: {got} != {digest}'

myc_build = json.loads((pathlib.Path(__file__).resolve().parent.parent / '.deps/mycelium/build.json').read_bytes())
names = [op['name'] for op in myc_build['ops']]
camel = lambda n: (lambda c: c[0].lower() + c[1:])(n.replace('_', ' ').title().replace(' ', ''))

# Build Lean module (and proofs if requested)
targets = [module, '@lean-svm/lean-svm']
if do_kernel:
    # Generated certificates import this module. The compiler executable does not.
    targets.append('+LeanSVM.Compiler.MeaningTcb')
subprocess.run(['lake', 'build', *targets], cwd=suite_dir, check=True)
if do_proofs:
    proof_mod = f'{module}Proofs'
    print(f'Checking {proof_mod}.lean (48 mathematical formula proofs)...')
    if (suite_dir / f'{proof_mod}.lean').read_text().count('_eq_oracle (') != 48:
        raise SystemExit('Expected 48 formula theorems')
    with (out_root / 'formulas.log').open('w') as log:
        subprocess.run(['lake', 'env', 'lean', '-DwarningAsError=true', f'{proof_mod}.lean'],
                       cwd=suite_dir, stdout=log, stderr=subprocess.STDOUT, check=True)
        print('PASS', proof_mod, '48 formulas', file=log)
    print(f'  PASS: {proof_mod}.lean')

lean_ver = subprocess.check_output(['lean', '--version'], cwd=suite_dir, text=True).strip()
lean_rev = subprocess.check_output(['git', '-C', str(suite_dir / '../../.deps/lean-svm'), 'rev-parse', 'HEAD'], text=True).strip()

for prof, flags in [('certify', ['--certify']), ('default', [])]:
    odir = out_root / prof
    odir.mkdir(parents=True, exist_ok=True)
    ops, unsupported = [], []
    for n in names:
        decl = f'{module}.{camel(n)}Entry'
        so = odir / f'{n}.so'
        so.unlink(missing_ok=True)
        r = subprocess.run(['lake', 'exe', 'lean-svm', 'build', module, decl, '-o', str(so), *flags],
                           cwd=suite_dir, capture_output=True, text=True)
        if r.returncode != 0 or not so.exists():
            if not (historical and n in {'select_bits', 'update_mask'} and 'UInt64.complement' in r.stdout + r.stderr):
                raise SystemExit(f'{decl} compilation failed: {r.stdout}{r.stderr}')
            err_lines = [l for l in (r.stdout + r.stderr).splitlines() if 'error' in l.lower()]
            unsupported.append({'name': n, 'entry': decl, 'error': ' | '.join(err_lines[-2:]) or (r.stdout + r.stderr)[-240:]})
            continue
        blob = so.read_bytes()
        assert blob.startswith(b'\x7fELF')
        ops.append({'name': n, 'entry': decl, 'sha256': sha(blob), 'bytes': len(blob)})
    if len(ops) != (46 if historical else 48):
        raise SystemExit(f'Unexpected compiler coverage: {len(ops)}')
    m = {
        'suite': suite_dir.name, 'module': module, 'profile': prof,
        'lean_svm_commit': lean_rev, 'lean': lean_ver,
        'source_sha256': sha((suite_dir / f'{module}.lean').read_bytes()),
        'ops': ops, 'unsupported': unsupported,
    }
    (odir / 'lean-build.json').write_text(json.dumps(m, indent=2) + '\n')
    print(f'Lean {suite_dir.name} [{prof}]: {len(ops)}/48 compiled, {len(unsupported)} unsupported, mean_bytes={sum(o["bytes"] for o in ops)/max(len(ops),1):.4f}')
    for u in unsupported:
        print(f'  UNSUPPORTED {u["name"]}: {u["error"]}')

if do_kernel:
    kdir = out_root / 'kernel-proofs'; kdir.mkdir(parents=True, exist_ok=True)
    cert_ops = json.loads((out_root / 'certify/lean-build.json').read_bytes())['ops']
    def prove(o):
        r = subprocess.run(['lake', 'exe', 'lean-svm', 'certify', module, o['entry'],
                            '--so', str(out_root / 'certify' / f'{o["name"]}.so'), '--kernel-proof', '--jobs', '2'],
                           cwd=suite_dir, capture_output=True, text=True)
        log = r.stdout + r.stderr
        (kdir / f'{o["name"]}.log').write_text(log)
        if historical and o['name'] == 'low12' and 'kernel-proof FAIL (SolanaBench.low12Entry): Lean rejected' in log:
            return 'expected failure'
        marker = f"for .so SHA-256 {o['sha256']}"
        if r.returncode or not any('kernel-proof PASS:' in l and marker in l for l in log.splitlines()):
            raise SystemExit(f"{o['entry']} kernel proof failed, see {kdir}/{o['name']}.log")
        return 'PASS'

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i, (op, status) in enumerate(zip(cert_ops, pool.map(prove, cert_ops)), 1):
            print(f"kernel-proof {i}/{len(cert_ops)} {op['name']} {status}", flush=True)
