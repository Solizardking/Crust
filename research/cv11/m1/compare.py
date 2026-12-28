"""Bounded ordinary compiled-program and Lean comparison; no network."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
from research.cv10.replay import corpus, reference, sha
from research.cv11.replay import amounts, make_vm, relocate, snapshot, HERE as PROGRAM
from crust_sdk.programs import prove

HERE = Path(__file__).resolve().parent


def compare():
    build = prove(PROGRAM / 'bin.crust')
    pin = json.loads((PROGRAM / 'receipt.json').read_text())
    assert build.sha256 == pin['elf_sha256']
    init, blocks = corpus()
    expected, commits = reference(init, blocks)
    vm, keys = make_vm(build)
    rows, observed, samples = [], [], []
    for height, records in blocks:
        for index, a, b, count in records:
            before = amounts(vm, keys)
            if index == 0:
                old = snapshot(vm, keys)
            rows.append((len(rows), before[a], before[b], count))
            result = vm.send(relocate(vm, keys, a, b, count))
            assert result.ok
            after = amounts(vm, keys)
            observed.append((len(observed), after[a], after[b]))
            assert all(after[k] == before[k] for k in before if k not in (a, b))
            if index == 0:
                samples.append((count, old[a], old[b], vm.data(keys[a]), vm.data(keys[b])))
        assert sha(amounts(vm, keys)) == commits[height-1][1]
    assert amounts(vm, keys) == expected
    lean = os.environ.get('LEAN_BIN', 'lean')
    version = subprocess.check_output([lean, '--version'], text=True)
    assert 'version 4.36.0,' in version
    lines = lambda values: ''.join(' '.join(map(str, r))+'\n' for r in values).encode()
    input_bytes = lines(rows)
    out = subprocess.check_output([lean, '-DwarningAsError=true', '--run', str(HERE/'Stock.lean')], input=input_bytes)
    assert out == lines(observed)
    receipt = {'schema':'crust/cv11-m1-ordinary-lean/v1', 'elf_sha256':build.sha256,
      'lean_source_sha256':hashlib.sha256((HERE/'Stock.lean').read_bytes()).hexdigest(),
      'input_sha256':hashlib.sha256(input_bytes).hexdigest(), 'matched_transitions':len(observed),
      'matched_blocks':len(commits), 'output_sha256':hashlib.sha256(out).hexdigest(),
      'state_sha256':sha(expected), 'lean_version':'4.36.0', 'lean_conservation_theorem_checked':True,
      'scope':'Independent arithmetic model, ordinary bounded fictional corpus; not full executable refinement, Agave, signatures, network or validator proof.'}
    return receipt, build, samples

if __name__ == '__main__':
    print(json.dumps(compare()[0],indent=2,sort_keys=True))
