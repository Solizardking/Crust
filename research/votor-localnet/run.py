#!/usr/bin/env python3
"""Starts the test validators on a loopback device and nothing else.

    unshare -rn python3 run.py NODE_PROGRAM NEW_FOLDER [ARGUMENTS OF THE PROGRAM]

It refuses to start if there is any other device. The folder gets the log, the ledgers and run.json.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import socket
import struct
import subprocess
import sys
import time

program, folder = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
devices = [line.split(":")[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:]]
if devices != ["lo"]:
    raise SystemExit(f"refused: this process can see {devices}. Start it with unshare -rn")
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:         # the loopback device is down at first
    fcntl.ioctl(s, 0x8914, struct.pack("16sH14s", b"lo", 0x1 | 0x40, b""))
folder.mkdir(parents=True)
for name in ("farf", "home", "tmp"):
    (folder / name).mkdir()
hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]
resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
env = {"FARF_DIR": str((folder / "farf").resolve()), "HOME": str((folder / "home").resolve()), "TMPDIR": str((folder / "tmp").resolve()), "PATH": os.environ["PATH"]}
start = time.monotonic()
with (folder / "log.txt").open("w") as log:
    code = subprocess.run([program, *sys.argv[3:]], stdout=log, stderr=subprocess.STDOUT, env=env, cwd=folder, timeout=1200).returncode
seconds = time.monotonic() - start
if others := sorted(folder.glob("node-*.log")):             # one log per process: put them in the order of time
    text = (folder / "log.txt").read_text() + "".join(f.read_text(errors="replace") + "\n" for f in others)
    (folder / "log.txt").write_text("".join(x + "\n" for x in sorted((x for x in text.splitlines() if re.match(r"\[20[\d:TZ.-]+ ", x)), key=lambda x: x.split(" ", 1)[0])))
raw = (folder / "log.txt").read_bytes()
# Agave names a test ledger after its own source file, so the ledgers land next to that file. They move here.
for m in re.finditer(r"CRUST node (\d+) \w+ ledger (\S+)", raw.decode()):
    shutil.move(m[2], folder / f"ledger-{m[1]}")
(folder / "run.json").write_text(json.dumps({
    "exit_code": code, "devices": devices, "seconds": round(seconds, 1), "peak_mib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024,
    "program_sha256": hashlib.sha256(program.read_bytes()).hexdigest(), "whole_log_sha256": hashlib.sha256(raw).hexdigest(), "whole_log_lines": raw.count(b"\n")}, indent=1) + "\n")
raise SystemExit(code)
