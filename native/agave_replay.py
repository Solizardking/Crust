"""Replay the exact ELF on a newly launched, loopback-only Agave validator."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import random
import re
import socket
import struct
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

PIN = "584fc5e5b9f58f9c58af1e13a44e0c3601194346b172a7ac8377ceb351fcd147"


def rpc(port, method, *params):
    if method not in {"getHealth", "getVersion", "getGenesisHash", "getAccountInfo",
                      "getLatestBlockhash", "simulateTransaction"}:
        raise ValueError("unexpected RPC method")
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}", json.dumps({"jsonrpc": "2.0", "id": 1,
            "method": method, "params": params}).encode(),
        {"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=8) as response:
        reply = json.load(response)
    if "error" in reply:
        raise RuntimeError(f"{method}: {reply['error']}")
    return reply["result"]


def fixtures():
    top = (1 << 64) - 1
    values = [(100, 30, 70), (100, 101, 0), (100, 30, 71), (0, 0, 0),
              (0, 1, 0), (top, top, 0), (top, 0, top), (top, 1, top - 1)]
    rng = random.Random(316)
    for _ in range(64):
        b = rng.getrandbits(64)
        a = rng.randrange(b + 1)
        values.extend([(b, a, b - a), (b, a, (b - a + 1) & top)])
    return [(struct.pack("<QQQ", b, a, z), a <= b and b - a == z)
            for b, a, z in values] + [(bytes(n), False) for n in (0, 8, 23, 25, 32)]


def ready_blockhash(port, deployment_slot, timeout=90):
    """A healthy RPC can still serve the genesis bank before program visibility."""
    deadline = time.monotonic() + timeout
    while True:
        reply = rpc(port, "getLatestBlockhash", {"commitment": "finalized"})
        slot = reply["context"]["slot"]
        if slot > deployment_slot:
            return slot, reply["value"]["blockhash"]
        if time.monotonic() >= deadline:
            raise RuntimeError(f"finalized slot {slot} did not advance past "
                               f"ProgramData slot {deployment_slot}")
        time.sleep(0.5)


def simulate(port, encoded, min_slot, idx, expected, logname, addresses=None):
    options = ({"accounts": {"addresses": addresses, "encoding": "base64"}} if addresses else {})
    reply = rpc(port, "simulateTransaction", encoded,
                {"encoding": "base64", "sigVerify": False,
                 "commitment": "finalized", "minContextSlot": min_slot, **options})
    slot = reply["context"]["slot"]
    result = reply["value"]
    if slot < min_slot or result["err"] != expected:
        details = {"case": idx, "expected": expected, "error": result["err"],
                   "min_slot": min_slot, "simulation_slot": slot,
                   "logs": result.get("logs"), "units": result.get("unitsConsumed")}
        path = logname.with_suffix(".failure.json")
        path.write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")
        raise RuntimeError(f"simulation mismatch: {details}; see {path} and {logname}")
    return result


def verify_image(port, program, image):
    from solders.pubkey import Pubkey
    loader = Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")
    programdata, _ = Pubkey.find_program_address([bytes(program)], loader)
    acc = rpc(port, "getAccountInfo", str(program), {"encoding": "base64"})["value"]
    if (not acc or not acc["executable"] or acc["owner"] != str(loader)
            or base64.b64decode(acc["data"][0], validate=True)
            != struct.pack("<I", 2) + bytes(programdata)):
        raise RuntimeError("unexpected genesis Program account")
    payload = rpc(port, "getAccountInfo", str(programdata), {"encoding": "base64"})["value"]
    if not payload or payload["executable"] or payload["owner"] != str(loader):
        raise RuntimeError("unexpected genesis ProgramData account")
    raw = base64.b64decode(payload["data"][0], validate=True)
    if len(raw) < 45 or raw[:4] != struct.pack("<I", 3) or raw[45:] != image:
        raise RuntimeError("genesis ProgramData does not contain the exact ELF")
    deployment_slot = struct.unpack_from("<Q", raw, 4)[0]
    return deployment_slot


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cv08-db", type=Path)
    p.add_argument("--cv07", action="store_true")
    p.add_argument("--suite", action="store_true")
    p.add_argument("--agave-version", choices=("4.3.2", "4.4.2", "4.5.2"), default="4.3.2")
    p.add_argument("--validator", required=True)
    p.add_argument("--elf", type=Path, required=True)
    p.add_argument("--rpc-port", type=int, default=18899)
    p.add_argument("--log-dir", type=Path, required=True)
    a = p.parse_args()
    if a.cv07 or a.cv08_db:
        a.suite = True
    if not a.validator.strip():
        p.error("--validator is empty: install the selected official Agave version on a supported host and pass its executable path")
    validator = Path(a.validator).expanduser().resolve()
    if not validator.is_file() or not os.access(validator, os.X_OK):
        p.error(f"--validator is not an executable file: {validator}")
    elf, logs = a.elf.resolve(), a.log_dir.resolve()
    image = elf.read_bytes()
    if hashlib.sha256(image).hexdigest() != PIN:
        raise SystemExit("Wrong reference ELF; nothing started")
    try:
        version = subprocess.check_output([str(validator), "--version"], text=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as exc:
        p.error(f"could not run --validator: {exc}")
    if not re.match(r"solana-test-validator " + re.escape(a.agave_version) + r"\s", version):
        raise SystemExit("Expected the selected official Agave test validator")
    from solders.hash import Hash
    from solders.instruction import Instruction
    from solders.message import Message
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    port = a.rpc_port
    if not 1024 <= port <= 65534:
        raise SystemExit("Choose an unprivileged RPC port with an adjacent websocket port")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))
    # Public keys suffice to seed local genesis and simulate unsigned messages.
    payer, program = Pubkey.new_unique(), Pubkey.new_unique()
    logs.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="crust-agave-", dir=logs) as tmp:
        root = Path(tmp)
        logname = logs / ("validator-" + root.name + ".log")
        extra = []
        if a.suite:
            from native import agave_suite
            suite = agave_suite.build()
            if a.cv07:
                from native import cv07
                suite[1][cv07.POOL] = (suite[0]["amm"][0], agave_suite.pack(*cv07.STATE))
            if a.cv08_db:
                from native import cv08_agave
                selected = cv08_agave.samples(a.cv08_db)
                for _, address, data, *_ in selected:
                    suite[1][address] = (suite[0]["amm"][0], data)
            extra = agave_suite.genesis(root, suite[0], suite[1])
        with logname.open("w", encoding="utf-8") as log:
            child = subprocess.Popen([str(validator), "--ledger", str(root / "ledger"),
                "--bind-address", "127.0.0.1", "--rpc-port", str(port),
                "--faucet-port", "19900", "--dynamic-port-range", "20000-20100",
                "--mint", str(payer), "--bpf-program", str(program), str(elf), *extra],
                cwd=root, stdout=log, stderr=subprocess.STDOUT)
            try:
                for _ in range(60):
                    if child.poll() is not None:
                        raise RuntimeError(f"validator exited; see {logname}")
                    try:
                        if rpc(port, "getHealth") == "ok":
                            break
                    except (OSError, RuntimeError):
                        pass
                    time.sleep(1)
                else:
                    raise RuntimeError(f"health timed out; see {logname}")
                version_rpc = rpc(port, "getVersion")
                if version_rpc.get("solana-core") != a.agave_version:
                    raise RuntimeError("unexpected local RPC version")
                genesis = rpc(port, "getGenesisHash")
                deployment_slot = verify_image(port, program, image)
                first_slot, first_hash = ready_blockhash(port, deployment_slot)
                cases = fixtures()
                max_units = 0
                for idx, (data, accept) in enumerate(cases):
                    slot, blockhash = (first_slot, first_hash) if idx == 0 else ready_blockhash(port, deployment_slot)
                    bh = Hash.from_string(blockhash)
                    message = Message.new_with_blockhash([Instruction(program, data, [])], payer, bh)
                    tx = Transaction.new_unsigned(message)
                    expected = None if accept else {"InstructionError": [0, {"Custom": 1}]}
                    result = simulate(port, base64.b64encode(bytes(tx)).decode(),
                                      slot, idx, expected, logname)
                    max_units = max(max_units, result.get("unitsConsumed") or 0)
                extended = {}
                if a.suite:
                    extended["programs"] = agave_suite.run(port, payer, suite, logname)
                if a.cv07:
                    extended["cv07"] = cv07.agave(port, payer, suite,
                        extended["programs"]["amm"]["deployment_slot"], logname)
                if a.cv08_db:
                    extended["cv08"] = cv08_agave.compare(port, payer, suite,
                        extended["programs"]["amm"]["deployment_slot"], logname, selected)
                print(json.dumps({**extended, "schema": "crust/agave-suite/v1" if a.suite else "crust/agave-replay/v1", "agave": version_rpc,
                    "programdata_slot": deployment_slot, "first_blockhash_slot": first_slot,
                    "genesis": genesis, "elf_sha256": PIN, "cases": len(cases),
                    "matched": len(cases), "max_units_consumed": max_units,
                    "mode": "unsigned-loopback-simulation"}, indent=2))
            finally:
                # Keep the validator's diagnostics without retaining its entire ledger.
                validator_log = root / "ledger" / "validator.log"
                child.terminate()
                try:
                    child.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
                if validator_log.is_file():
                    with logname.open("ab") as dest, validator_log.open("rb") as src:
                        src.seek(max(0, validator_log.stat().st_size - 128 * 1024))
                        dest.write(src.read())


if __name__ == "__main__":
    main()
