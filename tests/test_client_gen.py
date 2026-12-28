"""Generated Rust, no_std CPI, and TypeScript clients from abi.json."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from compiler.anchor_idl import AnchorIdlError, load_idl, parse_idl
from compiler.client_gen import emit_sdk_ts, write_clients, write_sdk_client
from compiler.program import idl, parse_program
from native.anchor_client import encode_instruction
from native.schedule_b_reference import schedule_b_idl

ROOT = Path(__file__).resolve().parents[1]
MODERN = ROOT / "fixtures/anchor/draft_amm.idl.json"


def _cargo_available():
    try:
        subprocess.run(["cargo", "--version"], check=True, capture_output=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


class ClientGenTests(unittest.TestCase):
    def test_generated_clients_compile_and_encode(self):
        manifest = load_idl(MODERN).to_manifest()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "clients"
            written = write_clients(manifest, out)
            rust = written["rust_lib"].read_text(encoding="utf-8")
            cpi = written["cpi_lib"].read_text(encoding="utf-8")
            ts = written["ts_client"].read_text(encoding="utf-8")
            self.assertIn("pack_swap_x_for_y", rust)
            self.assertIn("#![no_std]", cpi)
            self.assertIn("swapXForYInstruction", ts)
            self.assertIn("bigint", ts)
            expected = encode_instruction(
                manifest, "swap_x_for_y", {"amount_in": 1000, "min_out": 995})  # pragma: allowlist secret
            self.assertEqual(len(expected), 24)
            if _cargo_available():
                tested = subprocess.run(
                    ["cargo", "test"], cwd=written["rust_manifest"].parent,
                    capture_output=True, text=True)
                self.assertEqual(tested.returncode, 0, tested.stderr)
                checked = subprocess.run(
                    ["cargo", "check"], cwd=written["cpi_manifest"].parent,
                    capture_output=True, text=True)
                self.assertEqual(checked.returncode, 0, checked.stderr)
            node = subprocess.run(
                ["node", "--experimental-strip-types", str(written["ts_test"])],
                capture_output=True, text=True)
            self.assertEqual(node.returncode, 0, node.stderr)
            self.assertIn("client ok", node.stdout)

    def test_schedule_b_client_gen(self):
        manifest = parse_idl(schedule_b_idl()).to_manifest()
        with tempfile.TemporaryDirectory() as tmp:
            written = write_clients(manifest, Path(tmp) / "sb")
            self.assertIn("pack_quote_fees", written["cpi_lib"].read_text(encoding="utf-8"))
            if _cargo_available():
                tested = subprocess.run(
                    ["cargo", "test"], cwd=written["rust_manifest"].parent,
                    capture_output=True, text=True)
                self.assertEqual(tested.returncode, 0, tested.stderr)


class SdkClientTests(unittest.TestCase):
    """``client-gen --sdk``. What the client does is tested in sdk/typescript/test/typed.test.ts."""

    def test_the_example_client_is_up_to_date(self):
        made = idl(parse_program((ROOT / "examples/programs/pay_once.crust").read_text(encoding="utf-8")))
        self.assertEqual(emit_sdk_ts(made, "../../src/index.ts"),
                         (ROOT / "sdk/typescript/examples/clients/pay_once.ts").read_text(encoding="utf-8"))

    def test_every_example_program_gets_a_client(self):
        from compiler.program import is_program
        for path in sorted((ROOT / "examples").rglob("*.crust")):
            source = path.read_text(encoding="utf-8")
            if is_program(source) and "standalone program" not in source:
                with self.subTest(path.name):
                    self.assertIn("TypedApp<", emit_sdk_ts(idl(parse_program(source))))

    def test_what_the_sdk_cannot_do_is_refused(self):
        made = idl(parse_program((ROOT / "examples/programs/escrow.crust").read_text(encoding="utf-8")))
        wrong_type = {**made, "types": [{**made["types"][0], "type": {"kind": "struct", "fields": [{"name": "x", "type": "u8"}]}}]}
        for bad, message in ((parse_idl(made).to_manifest(), "needs the .idl.json"), ([], "needs the .idl.json"),
                             (wrong_type, "supports u64 and pubkey"),
                             ({**made, "metadata": {**made["metadata"], "abi": "crust-standalone-raw"}}, "standalone")):
            with self.subTest(message), self.assertRaisesRegex(AnchorIdlError, message):
                emit_sdk_ts(bad)
        with tempfile.TemporaryDirectory() as tmp:
            write_sdk_client(made, Path(tmp))
            with self.assertRaisesRegex(AnchorIdlError, "refusing to overwrite"):
                write_sdk_client(made, Path(tmp))


class CliClientGenTests(unittest.TestCase):
    def test_client_gen_cli(self):
        from crustcli.main import main
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(["client-gen", str(MODERN), "--out-dir", tmp])
            self.assertEqual(code, 0, err.getvalue())
            self.assertTrue((Path(tmp) / "rust" / "src" / "lib.rs").is_file())
            self.assertTrue((Path(tmp) / "cpi" / "src" / "lib.rs").is_file())
            self.assertTrue((Path(tmp) / "ts" / "client.ts").is_file())


if __name__ == "__main__":
    unittest.main()
