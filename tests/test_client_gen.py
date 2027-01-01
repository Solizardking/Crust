"""Generated Rust, no_std CPI, and TypeScript clients from abi.json."""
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

    def test_integers_outside_their_type_are_rejected(self):
        types = ["u8", "i8", "u16", "i16", "u32", "i32", "u64", "i64"]
        idl = {"name": "ranges", "instructions": [
            {"name": f"set_{t}", "accounts": [], "args": [{"name": "value", "type": t}]}
            for t in types]}
        out = self._run(idl, """import * as client from "./client.ts";
for (const type of ["u8", "i8", "u16", "i16", "u32", "i32", "u64", "i64"]) {
  const bits = Number(type.slice(1));
  const signed = type[0] === "i";
  const min = signed ? -(1n << BigInt(bits - 1)) : 0n;
  const max = (1n << BigInt(signed ? bits - 1 : bits)) - 1n;
  const build = (client as any)[`set${type[0].toUpperCase()}${bits}Instruction`];
  const cast = (n: bigint) => (bits === 64 ? n : Number(n));
  for (const value of [min, max]) {
    const data = build("prog", { value: cast(value) }).data.slice(8);
    let got = 0n;
    data.forEach((b: number, i: number) => { got |= BigInt(b) << BigInt(8 * i); });
    if ((signed ? BigInt.asIntN(bits, got) : got) !== value) throw new Error(`${type} ${value} -> ${got}`);
  }
  const bad: unknown[] = [cast(min - 1n), cast(max + 1n)];
  if (bits < 64) bad.push(1.5, NaN);
  for (const value of bad) {
    let message = "";
    try { build("prog", { value }); } catch (error) { message = (error as Error).message; }
    if (message !== `${type} out of range`) console.log(`${type}:${value}`);
  }
}
""")
        self.assertEqual(out, [])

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
