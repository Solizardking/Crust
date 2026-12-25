"""Offline module/package/linker interoperability checks using toy arithmetic."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from compiler.errors import CompileError
from compiler.program import parse_program
from compiler.program_sbpf import compile_program
from compiler.packages import load_manifest, write_lockfile, verify_lockfile
from verify.program import prove_program, check_receipt

ROOT = Path(__file__).resolve().parents[1]
SOURCE = '''program demo;
use std::amounts::saturating_add;
account Box { n: u64 }
instruction bump(b: mut Box, x: u64) { b.n = saturating_add(b.n, x); ensure b.n >= old(b.n); }
'''

class PackageIntegration(unittest.TestCase):
    def test_std_import_receipt(self):
        program = parse_program(SOURCE)
        self.assertEqual(len(program.functions), 2)
        self.assertEqual(program.modules[0]['sha256'], hashlib.sha256((ROOT/'stdlib/amounts.crust').read_bytes()).hexdigest())
        a, b = compile_program(SOURCE), compile_program(SOURCE)
        self.assertEqual(a.elf, b.elf)
        receipt = prove_program(SOURCE, a)
        self.assertEqual(receipt['status'], 'proved')
        self.assertEqual(check_receipt(SOURCE, receipt), [])
        self.assertEqual(receipt['modules'], list(program.modules))

    def test_explicit_crate_and_lock(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/'src').mkdir()
            (root/'Crust.toml').write_text('[package]\nname = "demo"\nversion = "0.1.0"\nentry = "src/main.crust"\n')
            entry = root/'src/main.crust'
            src = SOURCE.replace('std::amounts::saturating_add', 'crate::arithmetic::saturating_add')
            entry.write_text(src)
            (root/'src/arithmetic.crust').write_text('fn saturating_add(a: u64, b: u64) -> u64 { if a <= U64_MAX - b { a + b } else { U64_MAX } }\n')
            manifest = load_manifest(root/'Crust.toml')
            p = parse_program(src, source_path=entry)
            first = write_lockfile(manifest, list(p.modules))[1]
            self.assertEqual(first, write_lockfile(manifest, list(p.modules))[1])
            self.assertEqual(first, verify_lockfile(manifest, list(p.modules), require_present=True, check_entry_sha=True))
            proof = prove_program(src, source_path=entry)
            self.assertEqual(proof['status'], 'proved')
            self.assertEqual(proof['package']['lock_sha256'], first)
            self.assertEqual(check_receipt(src, proof, source_path=entry), [])

    def test_no_implicit_wildcards(self):
        with self.assertRaises(CompileError):
            parse_program(SOURCE.replace('std::amounts::saturating_add','std::amounts::*'))

    def test_example_locks(self):
        from crustcli.main import _resolve_package_modules
        for folder in sorted((ROOT/'examples/apps').iterdir()):
            if not folder.is_dir():
                continue
            with self.subTest(folder=folder.name):
                manifest, modules = _resolve_package_modules(folder)
                verify_lockfile(manifest, modules, require_present=True, check_entry_sha=True)
