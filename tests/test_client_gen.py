"""Generated Rust, no_std CPI, and TypeScript clients from abi.json."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from compiler.anchor_idl import load_idl, parse_idl
from compiler.client_gen import write_clients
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


class TypeScriptEncodingTests(unittest.TestCase):
    def _run(self, idl, script):
        with tempfile.TemporaryDirectory() as tmp:
            written = write_clients(parse_idl(idl).to_manifest(), Path(tmp) / "clients")
            check = written["ts_client"].with_name("check.ts")
            check.write_text(script, encoding="utf-8")
            for path in (written["ts_test"], check):
                ran = subprocess.run(
                    ["node", "--experimental-strip-types", str(path)],
                    capture_output=True, text=True)
                self.assertEqual(ran.returncode, 0, ran.stderr)
            return ran.stdout.split()

    def test_nested_accounts_are_usable_identifiers(self):
        idl = {"name": "nested", "instructions": [{
            "name": "deposit",
            "accounts": [
                {"name": "owner", "isMut": False, "isSigner": True},
                {"name": "pool", "accounts": [{"name": "vault", "isMut": True, "isSigner": False}]},
            ],
            "args": [],
        }]}
        out = self._run(idl, """import { depositInstruction } from "./client.ts";
const ix = depositInstruction("prog", { owner: "o", poolVault: "v" });
console.log(ix.accounts.map((a) => a.address).join(","));
""")
        self.assertEqual(out, ["o,v"])


@unittest.skipUnless(shutil.which("rustc"), "rustc is not installed")
class RustNameTests(unittest.TestCase):
    def test_names_that_clash_with_rust_or_generated_code(self):
        account = lambda name: {"name": name, "isMut": True, "isSigner": False}
        arg = lambda name: {"name": name, "type": "u64"}
        accounts = ["data", "args", "program_id", "move", "self", "pool.vault", "pool_vault"]
        manifest = parse_idl({"name": "names", "version": "0.1.0", "instructions": [{
            "name": "swap",
            "accounts": [account(name) for name in accounts],
            "args": [arg("type"), arg("out"), arg("crate")],
        }]}).to_manifest()
        with tempfile.TemporaryDirectory() as tmp:
            write_clients(manifest, Path(tmp))
            src = Path(tmp) / "rust" / "src"
            (src / "main.rs").write_text("""mod lib;
use lib::*;
fn main() {
    let args = SwapArgs { r#type: 1, out: 2, crate_: 3 };
    let ix = swap_instruction([0; 32], [1; 32], [2; 32], [3; 32], [4; 32], [5; 32], [6; 32], [7; 32], &args).unwrap();
    for account in &ix.accounts { println!("{:?}", account.pubkey == [account.pubkey[0]; 32]); }
    println!("{:?}", ix.accounts.iter().map(|a| a.pubkey[0]).collect::<Vec<_>>());
    println!("{:?}", &ix.data[8..]);
}
""", encoding="utf-8")
            # lib.rs is a crate root, so its `pub mod cpi;` needs a path from main.rs.
            lib = (src / "lib.rs").read_text(encoding="utf-8")
            (src / "lib.rs").write_text(lib.replace("pub mod cpi;", '#[path = "cpi.rs"] pub mod cpi;'),
                                        encoding="utf-8")
            exe = Path(tmp) / "names.exe"
            built = subprocess.run(["rustc", "--edition", "2021", str(src / "main.rs"), "-o", str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(out[:7], ["true"] * 7)
        self.assertEqual(out[7], "[1, 2, 3, 4, 5, 6, 7]")
        data = b"".join(n.to_bytes(8, "little") for n in (1, 2, 3))
        self.assertEqual(out[8], str(list(data)))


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
