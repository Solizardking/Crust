"""The steps of the ARM64 replay of M24 and M25. Each one writes its result and its raw log into the evidence folder.

    python replay.py elf --work NEW/FOLDER --evidence EVIDENCE --name elf-arm64-a      # the Percolator program from its pinned source
    python replay.py agave --work NEW/FOLDER --evidence EVIDENCE                       # the validator from its pinned source
    python replay.py difference --elf ELF --other OTHER_ELF --evidence EVIDENCE        # where two builds differ
    python replay.py sources --work FOLDER                                             # M24 and M25, before the network is cut
    python replay.py run --work FOLDER --elf ELF --validator VALIDATOR --evidence EVIDENCE --name run-1

``run`` starts only where no network but loopback exists, see runner.yml. It calls the scripts of M24 and M25 as they are in Git. With
--own-elf it first records that M24 refuses the ELF, and then calls M24's scripts through other_elf.py.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import struct
import subprocess
import sys
import time

import controls

CRUST = "https://github.com/Solizardking/Crust.git"
PINS = {"m24": (CRUST, "46bb4254517437f31db1a5b63e71b71bcbe3d624", "efa85bb1e9645a96c5697d8bfab32d47cd184416"),
        "m25": (CRUST, "44ec00f36bb37a9479d26bc5172546cb5dd97895", "8cdf5c8cd29c04bb17219b59ac25fc68cae908fe"),
        "wrapper": ("https://github.com/aeyakovenko/percolator-prog.git", "121d73ae4320e5539832b96e4b8eb1d0f6c7965d", "4bfac07e13145e5acba0a8ae79abeceb32abed12"),
        "agave": ("https://github.com/anza-xyz/agave.git", "cc3309b573fc46ea7e5beece3bcfb2b455cf3599", None)}
M24, M25 = "research/percolator-oracle/m24", "research/percolator-oracle/m25"
RUST = "1.99.1"                                                                          # what Agave's rust-toolchain.toml asks for


def sha(path):
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def text(*command, **more):
    return subprocess.run([str(part) for part in command], check=True, capture_output=True, text=True, **more).stdout.strip()


def logged(log, *command, **more):
    """Runs a command, keeps everything it prints, and stops if it fails."""
    with log.open("a") as out:
        out.write("$ " + " ".join(str(part) for part in command) + "\n")
        out.flush()
        result = subprocess.run([str(part) for part in command], stdout=out, stderr=subprocess.STDOUT, **more)
        out.write(f"exit code {result.returncode}\n")
    if result.returncode:
        raise SystemExit(f"failed, see {log}\n" + "\n".join(log.read_text().splitlines()[-40:]))


def fetch(name, folder):
    """Checks out one pin and returns what Git says about it."""
    url, commit, tree = PINS[name]
    subprocess.run(["git", "init", "-q", folder], check=True)
    subprocess.run(["git", "-C", folder, "fetch", "-q", "--depth", "1", url, commit], check=True)
    subprocess.run(["git", "-C", folder, "checkout", "-q", "--detach", "FETCH_HEAD"], check=True)
    found = {"source": url, "commit": text("git", "-C", folder, "rev-parse", "HEAD"), "tree": text("git", "-C", folder, "rev-parse", "HEAD^{tree}")}
    if found["commit"] != commit or tree not in (None, found["tree"]):
        raise SystemExit(f"{name}: not the pinned source: {found}")
    return found


def machine():
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    cpu = json.loads(text("lscpu", "-J"))["lscpu"]
    return {"machine": platform.machine(), "system": release["PRETTY_NAME"].strip('"'), "kernel": platform.release(), "processors": os.cpu_count(),
            "cpu": next((row["data"] for row in cpu if row["field"] == "Model name:"), "not reported"), "python": platform.python_version()}


def write(args, name, report):
    (args.evidence / f"{name}.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))


def elf(args):
    args.work.mkdir(parents=True)
    source, log = fetch("wrapper", args.work / "wrapper"), args.evidence / f"{args.name}.log"
    env = {**os.environ, "CARGO_HOME": str((args.work / "cargo-home").resolve())}                    # nothing downloaded for another build is used
    lock = sha(args.work / "wrapper/Cargo.lock")
    logged(log, "cargo", "build-sbf", "--tools-version", "v1.52", "--arch", "v0", "--", "--locked", cwd=args.work / "wrapper", env=env)
    built = args.work / "wrapper/target/deploy/percolator_prog.so"
    tools = Path.home() / ".cache/solana/v1.52/platform-tools"
    write(args, args.name, {"machine": machine(), "wrapper": source, "cargo_lock_sha256": lock, "cargo_lock_unchanged": sha(args.work / "wrapper/Cargo.lock") == lock,
                            "cargo_build_sbf": text("cargo-build-sbf", "--version").splitlines(), "platform_tools_rustc": text(tools / "rust/bin/rustc", "-vV").splitlines(),
                            "platform_tools_rustc_sha256": sha(tools / "rust/bin/rustc"), "elf_bytes": built.stat().st_size, "elf_sha256": sha(built)})


def agave(args):
    args.work.mkdir(parents=True)
    source, log = fetch("agave", args.work / "agave"), args.evidence / "agave.log"
    logged(log, "cargo", f"+{RUST}", "build", "--release", "--locked", "--workspace", "--bin", "solana-test-validator", cwd=args.work / "agave")
    built = args.work / "agave/target/release/solana-test-validator"
    write(args, "agave", {"machine": machine(), "agave": source, "cargo_lock_sha256": sha(args.work / "agave/Cargo.lock"), "rustc": text("rustc", f"+{RUST}", "-vV").splitlines(),
                          "validator": text(built, "--version"), "validator_bytes": built.stat().st_size, "validator_sha256": sha(built)})


def sections(elf):
    """{name: bytes} of an ELF."""
    table, (size, count, names) = struct.unpack_from("<Q", elf, 40)[0], struct.unpack_from("<HHH", elf, 58)
    rows = [struct.unpack_from("<IIQQQQIIQQ", elf, table + n * size) for n in range(count)]
    title = lambda row: elf[rows[names][4] + row[0]:].split(b"\0", 1)[0].decode()
    return {title(row): elf[row[4]:row[4] + row[5]] for row in rows if row[1]}


def difference(args):
    """Compares two builds of the same length, section by section. For the code it leaves out the targets of internal calls, which move with the functions."""
    one, other = (sections(path.read_bytes()) for path in (args.elf, args.other))
    if [(name, len(data)) for name, data in one.items()] != [(name, len(data)) for name, data in other.items()]:
        raise SystemExit("the two files have different sections")
    words = [[data[".text"][at:at + 8] for at in range(0, len(data[".text"]), 8)] for data in (one, other)]
    plain = [[word[:4] + bytes(4) if word[0] == 0x85 and word[1] >> 4 == 1 else word for word in side] for side in words]
    places, regions = [at for at, pair in enumerate(zip(*plain)) if pair[0] != pair[1]], []
    for at in places:
        if regions and at - regions[-1][1] <= 300:                                       # one region, as long as the next difference is near
            regions[-1][1] = at
        else:
            regions.append([at, at])
    count = [[Counter(side[first:last + 1]) for side in plain] for first, last in regions]
    write(args, "elf-difference", {
        "elf_sha256": sha(args.elf), "other_sha256": sha(args.other), "bytes_that_differ": {name: sum(a != b for a, b in zip(data, other[name])) for name, data in one.items() if data != other[name]},
        "sections_that_are_the_same": [name for name, data in one.items() if data == other[name]],
        "code": {"instructions": len(words[0]), "different": sum(a != b for a, b in zip(*words)), "different_besides_call_targets": len(places),
                 "regions": [{"first": first, "last": last, "instructions_without_a_twin_in_the_other_file": sum((a - b).values())} for (first, last), (a, b) in zip(regions, count)]}})


def isolated():
    """Only loopback exists, and an address outside cannot be reached."""
    names = [name for _, name in socket.if_nameindex()]
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=3).close()
        outside = "reached"
    except OSError as error:
        outside = error.strerror or str(error)
    if names != ["lo"] or outside == "reached":
        raise SystemExit(f"this machine has a network: {names}, outside: {outside}")
    return {"interfaces": names, "connection_to_the_outside": outside}


def run(args):
    network, out, work = isolated(), args.evidence / args.name, args.work.resolve()
    out.mkdir(parents=True)
    python, validator, program = [sys.executable, "-B"], args.validator.resolve(), args.elf.resolve()
    here = {**os.environ, "PYTHONPATH": str(work / "m24")}
    pins = {name: {"commit": text("git", "-C", work / name, "rev-parse", "HEAD"), "tree": text("git", "-C", work / name, "rev-parse", "HEAD^{tree}"),
                   "changed_files": text("git", "-C", work / name, "status", "--porcelain").splitlines()} for name in ("m24", "m25")}
    if any((pin["commit"], pin["tree"], pin["changed_files"]) != (*PINS[name][1:], []) for name, pin in pins.items()):
        raise SystemExit(f"not the pinned sources: {pins}")
    script = lambda name: [*python, name]
    if args.own_elf:
        refused = subprocess.run([*python, "compare.py", str(program)], cwd=work / "m24" / M24, env=here, capture_output=True, text=True)
        (out / "m24-refusal.log").write_text(f"{refused.stdout}{refused.stderr}exit code {refused.returncode}\n")
        if refused.returncode != 1 or not refused.stderr.startswith("not a Percolator build this milestone knows"):
            raise SystemExit("M24 did not refuse this ELF")
        script = lambda name: [*python, str(Path(__file__).resolve().parent / "other_elf.py"), str(program), name]
    began, m24, ledger = time.time(), work / "m24" / M24, work / f"ledger-{args.name}"
    logged(out / "validator-run.log", *script("local_run.py"), "--validator", validator, "--elf", program, "--output", ledger, cwd=m24, env=here)
    shutil.copy(ledger / "agave-receipt.json", out)

    def compare(name, receipt):
        with (out / f"{name}.json").open("w") as file:
            return subprocess.Popen([*script("compare.py"), str(program), str(receipt)], cwd=m24, env=here, stdout=file)
    both = compare("compare", out.resolve() / "agave-receipt.json"), compare("compare-original", m24 / "agave-receipt.json")
    if any(child.wait() for child in both):
        raise SystemExit("compare.py found a difference")
    logged(out / "tests.log", *python, "-m", "unittest", "discover", "-v", "-s", M24, "-p", "test_*.py", cwd=work / "m24", env=here)
    logged(out / "tests.log", *python, "-m", "unittest", "discover", "-v", "-s", M25, "-p", "test_*.py", cwd=work / "m25")
    if not args.own_elf:                                                                # they require an ELF that M24 knows
        copy = work / f"m24-with-{args.name}"                                           # M24's own tests once more, now reading the two new receipts
        shutil.copytree(work / "m24/research", copy / "research")
        shutil.copy(out / "agave-receipt.json", copy / M24 / "agave-receipt.json")
        shutil.copy(out / "compare.json", copy / M24 / "receipt.json")
        logged(out / "tests.log", *python, "-m", "unittest", "discover", "-v", "-s", M24, "-p", "test_*.py", cwd=copy, env=here)
    (out / "m25-controls.json").write_text(json.dumps(controls.run(work / "m25"), indent=1) + "\n")
    genesis = ledger / "ledger/genesis.bin"
    write(args, f"{args.name}/environment", {"machine": machine(), "network": network, "sources": pins, "solders": text(*python, "-c", "import solders; print(solders.__version__)"),
                                             "validator_sha256": sha(validator), "elf_sha256": sha(program), "genesis_bytes": genesis.stat().st_size, "genesis_sha256": sha(genesis),
                                             "elf_copies_in_genesis": genesis.read_bytes().count(program.read_bytes()), "seconds": round(time.time() - began)})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("elf", "agave", "difference", "sources", "run"))
    parser.add_argument("--work", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--name")
    parser.add_argument("--elf", type=Path)
    parser.add_argument("--other", type=Path)
    parser.add_argument("--validator", type=Path)
    parser.add_argument("--own-elf", action="store_true")
    args = parser.parse_args()
    if args.step == "sources":
        for name in ("m24", "m25"):
            print(fetch(name, args.work / name))
        return
    args.evidence.mkdir(parents=True, exist_ok=True)
    {"elf": elf, "agave": agave, "difference": difference, "run": run}[args.step](args)


if __name__ == "__main__":
    main()
