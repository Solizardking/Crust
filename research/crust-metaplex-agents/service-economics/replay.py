"""Offline deterministic arithmetic exercise, no payment or network integration."""
import hashlib
import itertools
import json
from pathlib import Path
import platform
from compiler import codegen_py
from compiler.interp import CrustTrap, call, load_module

HERE = Path(__file__).resolve().parent
LIMIT = 1_000_000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replay():
    source = (HERE / 'model.crust').read_bytes()
    module = load_module(source.decode())
    emitted = codegen_py.generate_python(module, {})
    ns = {}
    exec(compile(emitted, '<generated-crust>', 'exec'), ns)
    keys = ('gross', 'expenses', 'surplus', 'shortfall')
    fixtures = set(itertools.product(range(11), repeat=3))
    fixtures.update(itertools.product((0, 1, 999_999, LIMIT), repeat=3))
    invalid = [(LIMIT + 1, 1, 1), (1, LIMIT + 1, 1), (1, 1, LIMIT + 1)]
    results = []
    checked_calls = 0
    for jobs, price, cost in sorted(fixtures):
        revenue, outlay = jobs * price, jobs * cost
        oracle = (revenue, outlay, max(revenue - outlay, 0), max(outlay - revenue, 0))
        args = (jobs, price, cost)
        actual = tuple(call(module, name, *args) for name in keys)
        generated = tuple(ns[name](*args) for name in keys)
        assert actual == generated == oracle
        assert actual[0] + actual[3] == actual[1] + actual[2]
        assert actual[2] == 0 or actual[3] == 0
        results.append([*args, *actual])
        checked_calls += len(keys)
    rejects = 0
    for args in invalid:
        for name in keys:
            for evaluator, exception in ((lambda: call(module, name, *args), CrustTrap),
                                         (lambda: ns[name](*args), ns['CrustTrap'])):
                try:
                    evaluator()
                except exception:
                    rejects += 1
                else:
                    raise AssertionError((name, args, 'expected trap'))
    # Deliberately incorrect arithmetic oracle, independent of the model source.
    bad = sum(1 for jobs, price, cost, _, _, surplus, _ in results
              if jobs * max(price - cost - 1, 0) != surplus)
    assert bad > 0
    return {
        'schema': 'crust/fictional-service-economics/v1',
        'source_sha256': digest(source),
        'generated_python_sha256': digest(emitted.encode()),
        'fixture_sha256': digest(json.dumps(results, separators=(',', ':')).encode()),
        'unique_valid_inputs': len(fixtures), 'calls_per_backend': checked_calls,
        'mismatches': 0, 'invalid_calls_rejected_across_backends': rejects,
        'negative_control_mismatches': bad,
        'evidence_level': 'bounded synthetic differential tests, no kernel proof',
        'python': platform.python_version()
    }


if __name__ == '__main__':
    print(json.dumps(replay(), sort_keys=True, indent=2))
