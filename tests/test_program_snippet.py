"""Default editor program is real Crust source, not just syntax-shaped text."""
import json
from pathlib import Path
import re
import unittest
from compiler.program import parse_program
from compiler.program_sbpf import compile_program
from verify.program import prove_program

class SnippetTest(unittest.TestCase):
    def test_default_program_compiles_and_proves(self):
        root = Path(__file__).resolve().parents[1]
        snippets = json.loads((root / "editors/vscode/snippets/crust.json").read_text())
        source = "\n".join(snippets["Checked program"]["body"])
        source = re.sub(r"\$\{\d+:([^}]+)\}", r"\1", source).replace("$0", "")
        program = parse_program(source)
        self.assertEqual(len(program.accounts), 1)
        self.assertEqual(len(program.instructions), 1)
        self.assertTrue(compile_program(source).elf.startswith(b"\x7fELF"))
        self.assertEqual(prove_program(source)["status"], "proved")

if __name__ == "__main__":
    unittest.main()
