"""Replay fictional observation summaries on the Crust host backends only."""
from pathlib import Path
import hashlib
import itertools
import json
from compiler.interp import call, load_module
from compiler.codegen_py import generate_python

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'observation.crust'
BASE = '51cc5d198bd567d684ab4f23488f94421ef79a0d'
COMPILER_TREE = '4467c37ea2eedf34245cd89f1fc4f0cf65f2201b'

def report():
    source = SOURCE.read_text(encoding='utf-8')
    module = load_module(source)
    generated = generate_python(module, {})
    ns = {}
    exec(generated, ns)
    counts = {}
    outputs = hashlib.sha256()
    def compare(name, args, expected):
        actual = call(module, name, *args)
        second = ns[name](*args)
        if actual != expected or second != expected:
            raise AssertionError(f'{name}: ordinary fixture mismatch')
        counts[name] = counts.get(name, 0) + 1
        outputs.update((json.dumps([name,args,expected], separators=(',', ':'))+'\n').encode())
    for a,b,c in itertools.product(range(1,17), repeat=3):
        compare('median_three',(a,b,c),sorted((a,b,c))[1])
    for a,b in itertools.product(range(1,33), repeat=2):
        compare('display_spread',(a,b),abs(a-b))
    for observed,current,age in itertools.product(range(16),range(16),(0,1,4,8)):
        compare('observation_fresh',(observed,current,age), observed <= current <= observed+age)
    return {'schema':'crust/percolator-oracle-observation/v1','compiler_base':BASE,
        'compiler_tree':COMPILER_TREE,'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'fixture_counts':counts,'ordinary_fictional_cases':sum(counts.values()),
        'backend_comparisons':sum(counts.values())*2,'result_sha256':outputs.hexdigest(),
        'scope':'offline fictional observation summaries; not a price oracle or Percolator execution',
        'live_data':False,'compiled_sbpf_proved':False,'voting':False}

if __name__ == '__main__':
    print(json.dumps(report(),sort_keys=True,indent=2))
