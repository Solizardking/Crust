"""PO-EVID-02. Read only local Git objects and optional release archives."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
PIN = "28456e01fe3a3532253e2c4de7ed8dba7476768a"
ROOT = "research/percolator-oracle/"
FILES = [
    ".github/workflows/agave-canary.yml", ".github/workflows/agave-lifecycle.yml",
    "native/AGAVE.md", "native/AGAVE-4.5.2.md", "native/agave_replay.py",
    "native/requirements-replay.txt",
] + [ROOT + path for path in (
    "m12/README.md", "m12/wrapper_receipt.json", "m12/replay_wrapper.py",
    "m12/receipt.json", "m12/pyth_protocol_vector.hex", "m12/qualification.py",
    "m12/sol_receiver_snapshot.json", "m13/README.md", "m13/receipt.json",
    "m13/replay_market.py", "m13/sol_receiver_update.json",
    "m14/README.md", "m14/market.json", "m14/local_market.py",
)]
MAC = "aarch64-apple-darwin"
LINUX = "x86_64-unknown-linux-gnu"


def require(condition, label):
    if not condition:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_pin():
    # Forbid replacement objects and transports even in partial clones.
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
               GIT_NO_REPLACE_OBJECTS="1")
    queries = "".join(f"{PIN}:{path}\n" for path in FILES)
    output = io.BytesIO(subprocess.check_output(
        ["git", "cat-file", "--batch"], input=queries.encode(), cwd=HERE, env=env))
    files = {}
    for path in FILES:
        header = output.readline().split()
        require(len(header) == 3 and header[1] == b"blob", f"missing {PIN}:{path}")
        files[path] = output.read(int(header[2]))
        require(output.read(1) == b"\n", path)
    return files


def archive_info(path, target, expected):
    """Hash before parsing. Read regular members in memory, never extract or run."""
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        require(digest.hexdigest() == expected, f"{target} archive SHA-256")
        stream.seek(0)
        names = {"version.yml", "bin/solana-test-validator", "bin/agave-ledger-tool"}
        members = {}
        with tarfile.open(fileobj=stream, mode="r|bz2") as archive:
            for entry in archive:
                name = entry.name.removeprefix("solana-release/")
                if name not in names:
                    continue
                require(entry.isfile() and name not in members, name)
                data = archive.extractfile(entry).read()
                members[name] = {"bytes": len(data), "sha256": sha(data)}
                if name == "version.yml":
                    version = dict(row.split(": ", 1) for row in data.decode().splitlines())
                    require(version["target"] == target, "target")
                    members[name].update(version)
                else:
                    if target == MAC:
                        valid = data[:8] == bytes.fromhex("cffaedfe0c000001")
                    else:
                        valid = data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\x3e\x00"
                    require(valid, f"{target} machine header: {name}")
        require(set(members) == names, "incomplete archive")
        return {"bytes": os.fstat(stream.fileno()).st_size, "sha256": digest.hexdigest(), "members": members}


def address(byte):
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    value = int.from_bytes(bytes([byte]) * 32, "big")
    result = ""
    while value:
        value, index = divmod(value, 58)
        result = alphabet[index] + result
    return result


def review(files):
    def load(path):
        return json.loads(files[ROOT + path])

    wrapper = load("m12/wrapper_receipt.json")
    protocol = load("m12/receipt.json")
    replay = load("m13/receipt.json")
    market = load("m14/market.json")
    wire = bytes.fromhex(files[ROOT + "m12/pyth_protocol_vector.hex"].decode())
    require(len(wire) == 102 + int.from_bytes(wire[100:102], "little")
            and sha(wire) == protocol["upstream_fixture_sha256"]
            and sha(wire[102:]) == protocol["verified_payload_sha256"], "vector hashes")
    runtime = "Solders LiteSVM 0.29.0"
    require(all(r["runtime"] == runtime for r in (protocol, wrapper, replay))
            and b"solders==0.29.0" in files["native/requirements-replay.txt"], "runtime")
    require(wrapper["elf_sha256"] == replay["wrapper_elf_sha256"]
            == market["wrapper_elf_sha256"] and wrapper["elf_bytes"] == 1456680,
            "wrapper identity")
    require(market["genesis_market_profile"] == replay["configured_profile"], "profile")
    require(market["status"] == "agave_genesis_verified"
            and market["rpc_verified"] is False and "io_uring" in market["rpc_blocker"]
            and market["validator_version"] == "4.5.2"
            and market["cluster"] == "localnet", "M14 status")
    program, group, mint, portfolio = map(address, range(71, 75))
    feed = market["sol_usd_fixture_address"]
    seeded = market["genesis_data_sha256"]
    require([market["percolator_program_id"], market["market_group_address"],
             market["portfolio_address"], market["asset_index"], market["market_generation"]]
            == [program, group, portfolio, 0, 1], "fixture identifiers")
    require(market["genesis_account_files"] == [k + ".json" for k in (group, portfolio, mint)]
            and set(seeded) == {group, portfolio, mint, feed}, "account inventory")
    mint_data = bytes(44) + b"\x06\x01" + bytes(36)
    require(sha(mint_data) == seeded[mint], "mint data")
    evidence = []
    for i, (path, field) in enumerate([
        ("m12/sol_receiver_snapshot.json", "configured_profile"),
        ("m13/sol_receiver_update.json", "updated_profile"),
    ]):
        capture = load(path)
        data = bytes.fromhex(capture["data_hex"])
        digest = sha(data)
        require(digest == capture["data_sha256"] == replay["source_data_sha256"][i]
                and capture["context"]["slot"] == replay["source_slots"][i]
                and capture["owner"] == "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ"
                and capture["address"] == feed, f"capture {i}")
        if i == 0:
            require(digest == wrapper["rpc_snapshot_sha256"], "wrapper capture")
        price, _, exponent, published = struct.unpack_from("<qQiq", data, 73)
        profile = replay[field]
        require(exponent == -8 and price // 100 == profile["target_e6"] == profile["price_e6"]
                and published == profile["publish_time"] == profile["target_publish_time"]
                and data[41:73].hex() == profile["feed_id"]
                and profile["last_good_slot"] == i + 1, field)
        require(digest != seeded[feed], "rebased fixture is distinct")
        evidence.append(dict(slot=capture["context"]["slot"], data_sha256=digest,
                             profile=profile))
    return {
        "runtime_reported": runtime, "captures": evidence,
        "wrapper_reported": {"bytes": wrapper["elf_bytes"], "sha256": wrapper["elf_sha256"]},
        "m14_record": market, "mint_verified": mint,
        "m13_reported": {k: replay[k] for k in ("mode", "cu", "duplicate_update", "negative_controls")},
    }


def verify(files, manifest, directory=None):
    require(manifest["pin"] == PIN, "source revision")
    require(set(manifest["sources"]) == set(FILES), "source inventory")
    for path in FILES:
        require(sha(files[path]) == manifest["sources"][path], path)
    require(review(files) == manifest["receipts"], "receipt mismatch")
    require(set(manifest["archives"]) == {
        f"solana-release-{t}.tar.bz2" for t in (MAC, LINUX)}, "archive inventory")
    for target, source in [(MAC, ".github/workflows/agave-canary.yml"),
                           (LINUX, "native/AGAVE-4.5.2.md")]:
        name = f"solana-release-{target}.tar.bz2"
        record = manifest["archives"][name]
        version = record["members"]["version.yml"]
        require(version["target"] == target and version["channel"] ==
                ("v4.3.2" if target == MAC else "v4.5.2"), "release identity")
        for value in (name, record["sha256"]):
            require(value.encode() in files[source], source)
        if target == MAC:
            lifecycle = files[".github/workflows/agave-lifecycle.yml"]
            require(record["sha256"].encode() in lifecycle and name.encode() in lifecycle,
                    "Mac lifecycle pin")
        if target == LINUX:
            validator = record["members"]["bin/solana-test-validator"]
            require(validator["sha256"].encode() in files[source], "Linux validator")
        if directory is not None:
            actual = archive_info(directory / name, target, record["sha256"])
            require(actual == record, name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="local folder containing both .tar.bz2 files")
    args = parser.parse_args()
    try:
        verify(read_pin(), json.loads((HERE / "manifest.json").read_bytes()), args.archives)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, tarfile.TarError) as exc:
        parser.exit(1, f"Evidence check failed: {exc}\n")
    print(f"{len(FILES)} pinned files and receipt comparisons OK")
    print("Both archives and members verified" if args.archives else "Archive bytes NOT checked")
    print("No runtime replay. Mac M14 missing. Linux startup failed, RPC unverified.")
