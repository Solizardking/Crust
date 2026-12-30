"""The faster AMM Arena lowering: its bytes, the path theorems, and the VM comparison."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "benchmarks" / "amm-arena"), str(ROOT / "benchmarks" / "amm-arena" / "fast")]

from compiler.errors import CompileError  # noqa: E402
from compiler.sbpf_arena_amm import compile_arena_amm  # noqa: E402
from compiler.sbpf_arena_fast import compile_arena_amm_fast  # noqa: E402
from verify import arena_fast_paths as paths  # noqa: E402

SOURCE = (ROOT / "native" / "examples" / "arena_amm.crust").read_text(encoding="utf-8")
FAST = ROOT / "benchmarks" / "amm-arena" / "fast"


class BytesTest(unittest.TestCase):
    def test_the_artifact_is_rebuilt_from_source(self):
        self.assertEqual(compile_arena_amm_fast(SOURCE), (FAST / "crust_fast_amm.so").read_bytes())

    def test_the_published_program_did_not_change(self):
        old = ROOT / "benchmarks" / "amm-arena" / "artifacts" / "crust_optimized_amm.so"
        self.assertEqual(compile_arena_amm(SOURCE), old.read_bytes())

    def test_other_source_is_refused(self):
        for a, b in (("muldiv(amount, 3, 1000)", "muldiv(amount, 4, 1000)"), ("q >= reserve_out", "q > reserve_out"),
                     ("fn quote_error", "fn quote_err0r")):
            self.assertIn(a, SOURCE)
            with self.assertRaises(CompileError):
                compile_arena_amm_fast(SOURCE.replace(a, b))


class PathsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.elf = compile_arena_amm_fast(SOURCE)
        cls.paths = paths.walk(cls.elf)

    def test_the_theorems_are_about_these_bytes(self):
        self.assertEqual(paths.lean(self.elf), (ROOT / "native" / "ArenaFastPaths.lean").read_text(encoding="utf-8"))

    def test_what_has_no_theorem(self):
        left = [p[2] for p in self.paths if isinstance(p[2], str)]
        self.assertEqual((len(self.paths), left.count("the 128-bit division"), left.count("a pool of another length")), (96, 16, 1))
        self.assertEqual(len(left), 17)

    def test_instructions_of_the_two_hot_paths(self):
        swaps = [p for p in self.paths if isinstance(p[2], dict) and p[2]["code"] == 0 and "x" in p[2]["pool"]
                 and "flag" not in p[2]["pool"]]
        self.assertEqual(sorted(p[3] for p in swaps)[:2], [67, 68])

    def test_the_walker_stops_at_what_it_does_not_know(self):
        code = bytearray(self.elf)
        at = self.elf.index(bytes([0x95]) + bytes(7))      # an exit becomes a byte swap
        code[at] = 0xDC
        with self.assertRaises(paths.Refused):
            paths.walk(bytes(code))

    def test_no_proof_is_left_out(self):
        for name in ("ArenaFast.lean", "ArenaFastPaths.lean"):
            text = (ROOT / "native" / name).read_text(encoding="utf-8")
            for word in ("sorry\n", "axiom ", "native_decide", "bv_decide", "ofReduceBool", "admit"):
                self.assertNotIn(word, text)


@unittest.skipUnless(importlib.util.find_spec("solders"), "solders (LiteSVM) not installed")
class VmTest(unittest.TestCase):
    def test_the_command(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "amm.so"
            subprocess.run([sys.executable, "-m", "crustcli", "compile", "native/examples/arena_amm.crust", "--target",
                            "sbpf-arena-amm-fast", "--out", str(out)], cwd=ROOT, check=True, capture_output=True)
            self.assertEqual(out.read_bytes(), (FAST / "crust_fast_amm.so").read_bytes())

    def test_frozen_calls_and_random_calls(self):
        import oracle
        import replay as frozen
        spec = importlib.util.spec_from_file_location("arena_fast_replay", FAST / "replay.py")
        fast = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fast)
        images = [compile_arena_amm(SOURCE), compile_arena_amm_fast(SOURCE)]
        keep, frozen.compile_arena_amm = frozen.compile_arena_amm, lambda _source: images[1]
        try:
            receipt = frozen.run()
        finally:
            frozen.compile_arena_amm = keep
        self.assertEqual((receipt["failures"], receipt["corpus"]["passed"], receipt["fixtures"]["passed"]), ([], 105, 19))
        self.assertEqual(receipt["measurements"]["swap_cu_without_log_syscalls"]["mean"], 67.5)
        programs = [frozen.Harness(image) for image in images]
        self.assertEqual(fast.random_calls(programs, 3000, 99)["differences"], [])
        # An amount of 0 with an empty output reserve: once error 7 on the way for large pools.
        for state in ((9, 1512511641159972504, 0), (1, 5, 0), (1, 0, 0), (1, 0, 7), (1, 2**63, 2**63)):
            for tail in (b"", b"\0" * 8):
                got = [fast.one(vm, state, 1, 0, 0, tail)[0] for vm in programs]
                self.assertEqual(got[0], got[1])
                self.assertEqual(got[0][1], oracle.ZERO_AMOUNT)


if __name__ == "__main__":
    unittest.main()
