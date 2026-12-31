"""The command line must start without loading the code of commands that do not run."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
SLOW = ["asyncio", "compiler.ast_nodes", "compiler.parser", "concurrent.futures", "crustcli.effects", "crustcli.pq", "crustcli.rootbit_ops",
        "cryptography", "http.client", "native", "prover", "solders", "studio", "urllib.request", "verify", "z3"]


class Start(unittest.TestCase):
    def loaded(self, *arguments):
        code = ("import contextlib, io, json, sys\nfrom crustcli.main import main\n"
                "with contextlib.redirect_stdout(io.StringIO()):\n    try:\n        main(sys.argv[1:])\n    except SystemExit as end:\n        assert not end.code\n"
                "print(json.dumps(sorted(sys.modules)))")
        found = subprocess.run([sys.executable, "-c", code, *arguments], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(found.returncode, 0, found.stderr)
        return set(json.loads(found.stdout))

    def test_nothing_slow_is_loaded(self):
        for arguments in (["--version"], ["--help"], ["build", "--list-targets"]):
            with self.subTest(arguments):
                self.assertEqual(sorted(self.loaded(*arguments) & set(SLOW)), [])

    def test_the_listed_values_are_the_real_ones(self):
        from crustcli import choices, effects, pq
        self.assertEqual(tuple(pq.NETWORKS), choices.PQ_NETWORKS)
        self.assertIs(effects.EFFECTS, choices.EFFECTS)

    def test_each_late_command_exists(self):
        import importlib
        import re
        source = (ROOT / "crustcli" / "main.py").read_text(encoding="utf-8")
        late = re.findall(r'_late\("(\w+)", "(\w+)"\)', source)
        self.assertEqual(len(late), 9)
        for module, name in late:
            self.assertTrue(callable(getattr(importlib.import_module(f"crustcli.{module}"), name)))


if __name__ == "__main__":
    unittest.main()
