import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from compiler.errors import CompileError
from crustcli.incremental import build
from tests.test_crustcli import run_cli

SRC = "fn add(x: u64) -> u64 { x+1 }"

class IncrementalPreview(unittest.TestCase):
    def test_hit_and_source_change(self):
        with TemporaryDirectory() as tmp:
            first, hit = build(SRC, tmp)
            self.assertFalse(hit)
            self.assertEqual(build(SRC, tmp), (first, True))
            other, hit = build(SRC.replace("+1", "+2"), tmp)
            self.assertFalse(hit)
            self.assertNotEqual(first, other)

    def test_cold_on_compiler_change(self):
        with TemporaryDirectory() as tmp:
            with patch("crustcli.incremental.compiler_sha256", return_value="one"):
                self.assertFalse(build(SRC, tmp)[1])
            with patch("crustcli.incremental.compiler_sha256", return_value="two"):
                self.assertFalse(build(SRC, tmp)[1])

    def test_corrupt_cache_rebuilds(self):
        with TemporaryDirectory() as tmp:
            first, _ = build(SRC, tmp)
            entry = next(Path(tmp).glob("*.json"))
            data = json.loads(entry.read_text())
            data["artifact"] += " "
            entry.write_text(json.dumps(data))
            self.assertEqual(build(SRC, tmp), (first, False))

    def test_invalid_source(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(CompileError):
                build("fn x(a: bool) -> u64 { a }", tmp)

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp); source = p/"a.crust"; source.write_text(SRC)
            args = ["incremental", str(source), "--cache-dir", str(p/"cache")]
            a = p/"a.py"; b = p/"b.py"
            code, text, _ = run_cli(args+["--out",str(a)])
            self.assertEqual(code,0)
            self.assertFalse(json.loads(text)["cache_hit"])
            code, text, _ = run_cli(args+["--out",str(b)])
            self.assertEqual(code,0)
            self.assertTrue(json.loads(text)["cache_hit"])
            self.assertEqual(a.read_bytes(),b.read_bytes())
            self.assertEqual(run_cli(args+["--out",str(a)])[0],2)
