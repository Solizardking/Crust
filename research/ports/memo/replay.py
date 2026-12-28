"""Ordinary text fixtures for the fixed-width ASCII-only research slice."""
import hashlib
import json
from pathlib import Path
from compiler.interp import load_module, call
from compiler.codegen_py import generate_python

HERE = Path(__file__).parent

def report():
    source = (HERE/'memo.crust').read_bytes()
    module = load_module(source.decode())
    generated = generate_python(module, {})
    namespace = {}
    exec(generated, namespace)
    # Ordinary ASCII examples only: this does not test a deployed Memo program.
    samples = ['Hi', 'OK', '42', '🦞', 'Crust', 'memo', 'code', 'test', 'work', 'team']
    values = [s.encode('utf-8') for s in samples if s.isascii() and len(s) in (2,4)]
    values += [bytes([a,b]) for a in range(32,127) for b in range(32,127)]
    for value in values:
        name = f'memo_ascii_{len(value)}'
        expected = value.isascii()
        assert call(module,name,*value) == namespace[name](*value) == expected
    scalars = [chr(v).encode('utf-8') for v in range(128,0x110000,997) if not 0xd800 <= v <= 0xdfff]
    for value in scalars:
        name = f'scalar_{len(value)}'
        assert call(module,name,*value) == namespace[name](*value) == True
    return {'unicode_scalar_cases':len(scalars),'schema':'crust/port01-ascii-model/v0','source_sha256':hashlib.sha256(source).hexdigest(),'ordinary_cases':len(values),'backend_comparisons':2*(len(values)+len(scalars)),'scope':'Fixed-width ASCII and ordinary Unicode scalar acceptance model only; not arbitrary UTF-8 payload support, ABI, logging, signature checks, native sBPF or complete SPL Memo port.'}

if __name__=='__main__': print(json.dumps(report(), sort_keys=True, indent=2))
