#!/usr/bin/env python3
"""Compile a frozen 48-workload Crust source directory with the pinned Crust compiler.
Usage: python3 -IB scripts/compile_crust.py <crust-suite-dir> <crust-compiler-dir> <out-dir> <commit-sha>
"""
import hashlib, json, pathlib, sys

suite_dir, compiler_dir, out_dir = map(pathlib.Path, sys.argv[1:4])
commit = sys.argv[4]
sys.path.insert(0, str(compiler_dir.resolve()))
from compiler.program_sbpf import compile_program

sha = lambda b: hashlib.sha256(b).hexdigest()
# Verify SOURCES.sha256 before compiling
expected = {}
for line in (suite_dir / 'SOURCES.sha256').read_text().splitlines():
    digest, rel = line.split()
    expected[rel] = digest
for rel, digest in expected.items():
    got = sha((suite_dir / rel).read_bytes())
    assert got == digest, f'Source hash mismatch for {rel}: {got} != {digest}'

# Workload order from Mycelium's build.json
myc_build = json.loads((pathlib.Path(__file__).resolve().parent.parent / '.deps/mycelium/build.json').read_bytes())
names = [op['name'] for op in myc_build['ops']]

out_dir.mkdir(parents=True, exist_ok=True)
ops = []
for n in names:
    src = (suite_dir / 'src' / f'{n}.crust').read_bytes()
    elf = compile_program(src.decode()).elf
    assert elf.startswith(b'\x7fELF'), f'{n}: invalid ELF'
    (out_dir / f'{n}.so').write_bytes(elf)
    ops.append({'name': n, 'source': sha(src), 'sha256': sha(elf), 'bytes': len(elf)})

manifest = {
    'suite': suite_dir.name,
    'compiler_repo': 'https://github.com/Solizardking/Crust',
    'compiler_commit': commit,
    'python': sys.version.split()[0],
    'entry': 'compiler.program_sbpf.compile_program',
    'ops': ops,
}
(out_dir / 'crust-build.json').write_text(json.dumps(manifest, indent=2) + '\n')
print(f'Compiled {len(ops)}/48 Crust ELFs ({suite_dir.name} @ {commit[:7]}), mean_bytes={sum(o["bytes"] for o in ops)/len(ops):.4f}')
