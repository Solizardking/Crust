"""devnet.py on a private cluster of this computer, with Devnet's features and Chainlink's live Devnet bytes.

    python local.py --tools FOLDER/WITH/solana-test-validator --elf PATCHED-V3.so --writer writer.so --output NEW/FOLDER [--minutes 1.5]

Nobody writes Chainlink's account on a private cluster, so ``standin/lib.rs`` stands at the address of Chainlink's program there and a thread
copies the account from Devnet every three seconds. That tests our program and our script, not Chainlink's program. The keys are deleted at the end.
"""
import argparse
import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import capture                                                                                                      # noqa: E402
import devnet                                                                                                       # noqa: E402
import soak                                                                                                         # noqa: E402
from solders.instruction import AccountMeta, Instruction                                                            # noqa: E402

PORT = 19299


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("tools", "elf", "writer", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--minutes", type=float, default=1.5)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    folder, url = args.output.resolve(), f"http://127.0.0.1:{PORT}"
    keys = folder / "keys"
    keys.mkdir(mode=0o700)
    for name in ("payer", "program"):
        (keys / f"{name}.json").touch(mode=0o600)
        (keys / f"{name}.json").write_text(json.dumps(list(bytes(devnet.Keypair()))))
    payer, copier = devnet.Keypair.from_bytes(bytes(json.loads((keys / "payer.json").read_text()))), devnet.Keypair()
    cluster, stop, broken, copies = soak.m26.Cluster(PORT), threading.Event(), [], []

    def copy():
        try:
            while not stop.is_set():
                try:
                    held = capture.ask(devnet.DEVNET, "getAccountInfo", str(devnet.FEED), {"encoding": "base64", "commitment": "confirmed"})["value"]
                except OSError:
                    stop.wait(10)
                    continue
                store = devnet.Pubkey.from_string(devnet.STORE)
                cluster.send([Instruction(store, base64.b64decode(held["data"][0]), [AccountMeta(devnet.FEED, False, True)])], [copier])
                copies.append(time.time())
                stop.wait(3)
        except Exception as error:                                           # told below
            broken.append(repr(error))
    thread = threading.Thread(target=copy)
    try:
        cluster.start([str(args.tools.resolve() / "solana-test-validator"), "--ledger", str(folder / "ledger"), "--bind-address", "127.0.0.1", "--rpc-port", str(PORT), "--faucet-port", str(PORT + 2),
                       "--dynamic-port-range", "21300-21400", "--mint", str(payer.pubkey()), "--url", devnet.DEVNET, "--clone-feature-set", "--clone", str(devnet.FEED),
                       "--bpf-program", devnet.STORE, str(args.writer.resolve())], folder / "validator.log")
        subprocess.run([str(args.tools / "solana"), "--url", url, "--keypair", str(keys / "payer.json"), "transfer", str(copier.pubkey()), "10", "--allow-unfunded-recipient"], check=True, capture_output=True)
        thread.start()
        common = [sys.executable, str(HERE / "devnet.py")]
        for what in (["deploy", "--tools", str(args.tools.resolve()), "--elf", str(args.elf.resolve())], ["market"], ["market"], *[["watch", "--ask", "0.5", "--every", str(every), "--minutes", str(args.minutes)] for every in (5, 15)]):
            subprocess.run([*common, what[0], "--url", url, "--keys", str(keys), *what[1:]], check=True)
        state = json.loads((keys / "state.json").read_text())
    except subprocess.CalledProcessError:
        print((keys / "state.json").read_text()[-600:], file=sys.stderr)
        raise SystemExit("the rehearsal failed")
    finally:
        stop.set()
        if thread.is_alive():
            thread.join()
        cluster.stop()
        shutil.rmtree(keys)
    devnet.check(not broken, f"the copying thread stopped: {broken}")
    state.pop("sent")
    names = [step["name"] for step in state["steps"] if not step["name"].endswith(" cranks")]
    devnet.check(len(names) == len(set(names)), "a step was sent twice")
    report = {"schema": "crust/percolator-oracle-m28-local/v1", "scope": "private loopback cluster; live Chainlink bytes copied from Devnet by a stand-in program; test tokens; no public transaction",
              "validator": subprocess.check_output([str(args.tools / "solana-test-validator"), "--version"], text=True).strip(), "price_copies": len(copies), **state}
    (folder / "local.json").write_text(json.dumps(report, indent=1) + "\n")
    print(folder / "local.json")


if __name__ == "__main__":
    main()
