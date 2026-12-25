"""Build the pinned library and compare in an isolated, offline workspace."""
import argparse
from collections import Counter
import hashlib
import json
import os
import platform
import shlex
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TARGET = 'aarch64-apple-darwin'
PIN = {
    'image': 'acdd16f0c2dfe25991005bbb0557bc63b2c8510ad6e2bff3c91640f4e63ac4d0',
    'compiler': '64bb4747ec10da8336d69f51bd92ac2eaed779e79be10347bbf0d3fafe8a0273',
    'inventory': 'd6318eca5d109a11ee92a31ec86dfcace0060927047813206f5be8689283756a',
    'lock': 'c9bc6d9a09f73699a29635f01ce65192c05de9c5086b7816878eb9fcdad1d14e',
}
TOOLS = {'rustc': '48a229ceaefd4985c50990b14116b6d856af0985',
         'cargo': '797e8a9bca276c1c9f9f738d2a20f484fa4eea9d'}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(base, files):
    lines = [f'{digest(p.read_bytes())}  {p.relative_to(base)}\n' for p in sorted(files)]
    return digest(''.join(lines).encode())


def inputs(src):
    files = [src / f for f in ('Cargo.toml', 'README.md', 'LICENSE-APACHE', 'LICENSE-MIT')]
    files.extend(f for f in (src / 'src').rglob('*') if f.is_file())
    compiler = ROOT / 'compiler'
    return {'image': fingerprint(src, files),
            'compiler': fingerprint(compiler, compiler.glob('*.py')),
            'inventory': digest((HERE.parent / 'imageproc/inventory.py').read_bytes()),
            'lock': digest((HERE / 'Cargo.lock').read_bytes())}


def build(src, work, portable):
    env = {key: os.environ[key] for key in ('PATH', 'CARGO_HOME', 'TMPDIR', 'HOME') if key in os.environ}
    env.update(CARGO_TARGET_DIR=str(work / 'target'), CARGO_NET_OFFLINE='true',
               CARGO_PROFILE_DEV_DEBUG='0', CARGO_PROFILE_DEV_OVERFLOW_CHECKS='true', LC_ALL='C')

    def run(*args, dump=None):
        settings = dict(env, RUSTC_BOOTSTRAP='image') if dump else env
        print('$', shlex.join(map(str, args)), flush=True)
        return subprocess.run(args, cwd=work, env=settings, check=True,
                              stdout=dump or subprocess.PIPE, text=True).stdout

    target = None if portable else TARGET
    for tool, revision in TOOLS.items():
        version = run(tool, '-vV').splitlines()
        print(*version, sep='\n', flush=True)
        if target is None:
            target = next(line.removeprefix('host: ') for line in version if line.startswith('host: '))
        if not {'commit-hash: ' + revision, 'release: 1.98.1', 'host: ' + target}.issubset(version):
            raise ValueError(f'wrong {tool} toolchain')
    cfg = run('rustc', '--print', 'cfg', '--target', target).splitlines()
    if 'target_pointer_width="64"' not in cfg or 'target_family="unix"' not in cfg:
        raise ValueError('requires a native 64-bit Unix toolchain')
    crate = work / 'image'
    crate.mkdir()
    for name in ('src', 'examples', 'benches'):
        shutil.copytree(src / name, crate / name)
    for name in ('Cargo.toml', 'README.md', 'LICENSE-MIT', 'LICENSE-APACHE'):
        shutil.copyfile(src / name, crate / name)
    shutil.copyfile(HERE / 'Cargo.lock', crate / 'Cargo.lock')
    flags = ['--manifest-path', 'image/Cargo.toml', '--target', target,
             '--locked', '--offline', '--no-default-features']
    tree = run('cargo', 'tree', *flags, '-e', 'normal,build', '--prefix', 'none',
               '--no-dedupe', '--format', '{p}|{l}|{f}')
    dependencies = sorted(set(tree.splitlines()[1:]))
    if [line.split('|')[0] for line in dependencies] != [
            'autocfg v1.5.2', 'bytemuck v1.25.2', 'byteorder-lite v0.1.0',
            'moxcms v0.8.2', 'num-traits v0.2.19', 'pic-scale-safe v0.1.13', 'pxfm v0.2.4']:
        raise ValueError('unexpected dependency graph')
    run('cargo', 'build', *flags, '--lib')
    dumps = {}
    for filename, mode in [('hir.txt', 'hir-tree'), ('hygiene.txt', 'expanded,hygiene')]:
        with (work / filename).open('wb') as out:
            run('cargo', 'rustc', *flags, '--lib', '--', '-Zunpretty=' + mode, dump=out)
        with (work / filename).open('rb') as data:
            dumps[filename] = dict(bytes=os.fstat(data.fileno()).st_size,
                                   sha256=hashlib.file_digest(data, 'sha256').hexdigest())
        print(filename, dumps[filename], flush=True)
    lib = Path('target') / target / 'debug'
    run('rustc', '--edition=2021', '-C', 'overflow-checks=yes', '-L', f'dependency={lib}/deps',
        '--extern', f'image={lib}/libimage.rlib', HERE / 'oracle.rs', '-o', 'oracle')
    return dependencies, target, dumps


def replay(src, work, check, portable=False):
    if inputs(src) != PIN:
        raise ValueError('source, compiler, inventory reader or lock mismatch')
    work.mkdir(parents=True, exist_ok=False)
    deps, target, dumps = build(src, work, portable)
    sys.path[:0] = [str(ROOT), str(HERE.parent / 'imageproc')]
    from inventory import inventory
    from lower import METHODS, PREFIX, generate, parts
    from compare import compare

    rows = inventory(work / 'hir.txt')
    flat = (work / 'image/src/images/flat.rs').read_text()
    source = generate(rows, flat)
    results = compare(source, work / 'oracle')
    reasons = Counter()
    table = ['id\tfile\tline\tmacro\tstatus\treason\toutputs']
    for row in rows:
        name = row['name']
        outputs = '-'
        if row['id'] == PREFIX + name and name in METHODS:
            reason = 'generated'
            outputs = ','.join(name + part for part in parts(name))
        elif 'macro' in row:
            reason = 'macro_expansion'
        elif row['id'].startswith(PREFIX):
            reason = 'unsupported_layout_body'
        elif row['file'] == 'src/images/flat.rs':
            reason = 'other_flat_owner'
        else:
            reason = 'outside_flat_module'
        reasons[reason] += 1
        status = 'tested' if reason == 'generated' else 'blocked'
        table.append('\t'.join([row['id'], row['file'], str(row['line']), row.get('macro', '-'),
                                status, reason, outputs]))
    n = reasons.pop('generated')
    if n != len(METHODS) or len(rows) != 971:
        raise ValueError('inventory drift')
    artifacts = {'layout.crust': source, 'inventory.tsv': '\n'.join(table) + '\n'}
    hashes = {name: digest(text.encode()) for name, text in artifacts.items()}
    for name in ('lower.py', 'oracle.rs', 'compare.py', 'replay.py', 'test_layout.py',
                 'LICENSE-MIT', 'LICENSE-APACHE'):
        hashes[name] = digest((HERE / name).read_bytes())
    record = dict(image='e70e9fe5073f4b298a33b72993847241a8eaaca6',
                  crust='2ab44a56fe334e0df90a5f4fd11a43e3f42e4eca',
                  python=platform.python_version(), target=target, tools=TOOLS,
                  dependencies=deps, features=[], pins=PIN,
                  active=len(rows), blocked=sum(reasons.values()), blocked_reasons=dict(reasons),
                  generated=n, type_checked=n, executable=n, runtime_tested=n, proved=0,
                  results=results, artifact_sha256=hashes)
    artifacts['receipt.json'] = json.dumps(record, indent=2, sort_keys=True) + '\n'
    (work / 'dump-hashes.json').write_text(json.dumps(dumps, indent=2) + '\n')
    for name, text in artifacts.items():
        (work / name).write_text(text)
        if not check:
            continue
        if portable and name == 'receipt.json':
            expected = json.loads((HERE / name).read_text())
            expected.update(target=target, python=platform.python_version())
            if expected != record:
                raise ValueError('portable receipt differs beyond host and Python version')
        elif (HERE / name).read_bytes() != text.encode():
            raise ValueError(f'artifact differs: {name}')
    print(f'{n}/{len(rows)} methods, {results["unique_inputs"]} layouts with coordinates and limits')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--portable', action='store_true', help='use the native 64-bit Unix host')
    args = parser.parse_args()
    replay(args.source.resolve(), args.work.resolve(), args.check, args.portable)
