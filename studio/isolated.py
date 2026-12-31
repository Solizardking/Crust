"""One verification job in its own Linux namespaces, with walls that are tried before the job starts.

The parent (``run``) starts this file as a new process with an empty environment. That process enters
new user, mount, process, network, IPC and host-name namespaces, builds a root of its own that holds a few
read-only folders and one small writable folder, gives up every privilege and runs ``--inside`` there.

``--inside`` first tries to get out: read a file that the parent just wrote, reach a port that the parent
just opened, see or signal the parent, write to the program's folders, get privileges back. The parent
starts the job only if every try failed. No answer, or one that works, means no result.

What this is not: a virtual machine. The kernel is shared and there is no system-call filter. The memory
that all processes use together is read ten times a second, so a fast one can pass that limit for a moment. It runs catalog checks only, never a caller's code.
Linux only; on anything else ``run`` raises ``Unavailable``.
"""
from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("compiler", "crustcli", "native", "stdlib", "studio", "verify", "lean", "research/agent-kit")
LIMITS = {"wall_seconds": 150, "cpu_seconds": 120, "address_bytes_each_process": 16 << 30, "resident_bytes_together": 3 << 30, "processes": 64,
          "open_files": 256, "file_bytes": 8 << 20, "writable_folder_bytes": 32 << 20, "output_bytes": 1 << 20}
WALLS = ("environment", "host_file", "writes", "network", "processes", "signals", "privileges", "limits")
_ONE = threading.Lock()


class Unavailable(RuntimeError):
    """The walls could not be built, or one of them did not hold. Nothing was checked."""


class TooMuch(RuntimeError):
    """The job passed a limit and was stopped. Nothing was concluded."""


def run(target_id: str, check_kind: str, lean_prefix: str | None = None, wall_seconds: float = LIMITS["wall_seconds"],
        break_wall: str | None = None, stop: threading.Event | None = None) -> dict:
    """The job's result with ``walls``. ``break_wall`` is for the tests: it leaves out one wall on purpose."""
    if not sys.platform.startswith("linux"):
        raise Unavailable("Jobs need Linux namespaces. Run them in a Linux virtual machine.")
    if not _ONE.acquire(timeout=wall_seconds):
        raise Unavailable("Another job is running.")
    secret = secrets.token_hex(16)
    try:
        with tempfile.TemporaryDirectory(prefix="crust-verify-") as scratch, socket.socket() as door, \
                tempfile.TemporaryFile() as out:
            canary = Path(scratch, "canary")
            canary.write_text(secret)
            door.bind(("127.0.0.1", 0))
            door.listen(1)
            order = {"scratch": scratch, "canary": str(canary), "port": door.getsockname()[1], "parent": os.getpid(),
                     "target_id": target_id, "check_kind": check_kind, "lean": lean_prefix, "break": break_wall}
            child = subprocess.Popen([sys.executable, "-I", str(Path(__file__).resolve()), "--outside"], cwd="/",
                                     env={"PATH": "/usr/bin:/bin"}, stdin=subprocess.PIPE, stdout=out,
                                     stderr=subprocess.DEVNULL, start_new_session=True)
            try:
                child.stdin.write(json.dumps(order).encode())
                child.stdin.close()
                _wait(child, wall_seconds, stop)
            except BrokenPipeError:
                pass
            finally:
                try:
                    os.killpg(child.pid, signal.SIGKILL)    # the first process of the namespace takes the rest along
                except ProcessLookupError:
                    pass
                child.wait()
            out.seek(0)
            raw = out.read(LIMITS["output_bytes"] + 1)
    finally:
        _ONE.release()
    lines = raw.split(b"\n")
    try:
        first = json.loads(lines[0])
    except ValueError:
        raise Unavailable("The isolated process did not start here.") from None
    if set(first) != {"walls"}:
        raise Unavailable(str(first.get("error", "The isolated process did not start here."))[:300])
    walls = first["walls"]
    if set(walls) != set(WALLS) or any(v is not True for v in walls.values()) or secret.encode() in raw:
        broken = sorted(k for k in WALLS if walls.get(k) is not True)
        raise Unavailable("A wall did not hold: " + ", ".join(broken or ["host_file"]))
    if child.returncode or len(raw) > LIMITS["output_bytes"] or len(lines) != 3 or lines[2]:
        raise TooMuch("The job passed its CPU, memory or output limit, or ended without an answer.")
    return dict(json.loads(lines[1]), walls=walls)


def runner(target_id: str, check_kind: str, stop: threading.Event) -> dict:
    """For the job list. Lean is used where it is installed; the version is in the result."""
    prefix, lean = None, shutil.which("lean")
    if check_kind == "lean_kernel" and lean:
        asked = subprocess.run([lean, "--print-prefix"], cwd=ROOT, capture_output=True, text=True, timeout=30)
        prefix = os.path.realpath(asked.stdout.strip()) if asked.returncode == 0 and asked.stdout.strip() else None
    return run(target_id, check_kind, prefix, stop=stop)


def _resident(session: int) -> int:
    """Memory in use by the job's processes, which all stay in one session."""
    total = 0
    for entry in os.listdir("/proc"):
        if entry.isdigit():
            try:
                fields = Path("/proc", entry, "stat").read_text().rsplit(")", 1)[1].split()
            except OSError:
                continue
            if int(fields[3]) == session:
                total += int(fields[21]) * os.sysconf("SC_PAGE_SIZE")
    return total


def _wait(child, seconds, stop) -> None:
    end = time.monotonic() + seconds
    while True:
        try:
            child.wait(timeout=0.1)
            return
        except subprocess.TimeoutExpired:
            if _resident(child.pid) > LIMITS["resident_bytes_together"]:
                raise TooMuch("The job passed its memory limit and was stopped.") from None
            if stop is not None and stop.is_set():
                raise TooMuch("Stopped because the job was cancelled.") from None
            if time.monotonic() > end:
                raise TooMuch(f"The job passed its {seconds:g}-second limit and was stopped.") from None


# -- outside: build the walls ------------------------------------------------------------------------------

_RO, _NOSUID, _NODEV, _NOEXEC, _REMOUNT, _BIND, _REC, _PRIVATE = 1, 2, 4, 8, 32, 4096, 16384, 1 << 18
_libc = ctypes.CDLL(None, use_errno=True)


def _call(name, *args) -> None:
    if getattr(_libc, name)(*args) != 0:
        code = ctypes.get_errno()
        raise OSError(code, f"{name}: {os.strerror(code)}")


def _mount(source, target, kind=None, flags=0, data=None) -> None:
    _call("mount", *(None if v is None else str(v).encode() for v in (source, target, kind)),
          ctypes.c_ulong(flags), None if data is None else data.encode())


def _show(path: str, new_root: str, writable=False) -> None:
    """``path`` at the same place in the new root, read-only. Links stay links."""
    real, inside = Path(path), Path(new_root + path)
    if real.is_symlink():
        inside.parent.mkdir(parents=True, exist_ok=True)
        inside.symlink_to(os.readlink(real))
        return
    if real.is_dir():
        inside.mkdir(parents=True, exist_ok=True)
    else:
        inside.parent.mkdir(parents=True, exist_ok=True)
        inside.touch()
    _mount(real, inside, flags=_BIND | (_REC if real.is_dir() else 0))
    if not writable:
        kept = os.statvfs(inside).f_flag & (_NOSUID | _NODEV | _NOEXEC | 1024 | 2048 | 4096)
        flags = (kept & 15) | (1024 if kept & 1024 else 0) | (2048 if kept & 2048 else 0) | ((1 << 21) if kept & 4096 else 0)
        _mount(None, inside, flags=_REMOUNT | _BIND | _RO | _NOSUID | flags)


def _outside(order: dict) -> None:
    broken, uid, gid = order["break"], os.getuid(), os.getgid()
    spaces = os.CLONE_NEWUSER | os.CLONE_NEWNS | os.CLONE_NEWPID | os.CLONE_NEWIPC | os.CLONE_NEWUTS
    spaces |= 0 if broken == "network" else os.CLONE_NEWNET
    os.unshare(spaces & ~os.CLONE_NEWPID if broken == "signals" else spaces)
    Path("/proc/self/setgroups").write_text("deny")
    Path("/proc/self/uid_map").write_text(f"65534 {uid} 1")
    Path("/proc/self/gid_map").write_text(f"65534 {gid} 1")
    pid = os.fork()
    if pid:                                                 # the second process is number 1 of the new process space
        os._exit(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) & 255)
    _call("prctl", 1, signal.SIGKILL, 0, 0, 0)              # end with the parent
    _mount(None, "/", flags=_REC | _PRIVATE)
    root = order["scratch"] + "/root"
    os.mkdir(root)
    _mount("tmpfs", root, "tmpfs", _NOSUID | _NODEV, "size=1m,mode=755")
    shown = {"/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc/ld.so.cache", os.path.realpath(sys.prefix), sys.prefix,
             "/dev/null", "/dev/urandom", *(str(ROOT / f) for f in FOLDERS)}
    shown |= {str(Path(p).resolve()) for p in sys.path if p and "site-packages" in p}
    if order["lean"]:
        shown.add(order["lean"])
    if broken == "host_file":
        shown.add(order["canary"])
    done: list[str] = []
    for path in sorted(p for p in shown if os.path.lexists(p)):
        if not any(path.startswith(d + "/") for d in done):
            _show(path, root, writable=broken == "writes" or path.startswith("/dev/"))
            if not os.path.islink(path):
                done.append(path)
    for folder in ("proc", "work", "old"):
        os.mkdir(f"{root}/{folder}")
    if broken in ("processes", "signals"):
        _mount("/proc", root + "/proc", flags=_BIND | _REC)
    else:
        _mount("proc", root + "/proc", "proc", _NOSUID | _NODEV | _NOEXEC)
    _mount("tmpfs", root + "/work", "tmpfs", _NOSUID | _NODEV, f"size={LIMITS['writable_folder_bytes']},mode=700")
    Path("/proc/sys/user/max_user_namespaces").write_text("0")      # no way to get new privileges in a nested one
    os.chdir(root)
    _call("pivot_root", b".", b"old")
    os.chdir("/")
    _call("umount2", b"/old", 2)
    os.rmdir("/old")
    _mount(None, "/", flags=_REMOUNT | _BIND | _RO | _NOSUID | _NODEV)
    os.chdir("/work")
    import resource
    if broken != "limits":
        for name, value in (("RLIMIT_CPU", LIMITS["cpu_seconds"]), ("RLIMIT_AS", LIMITS["address_bytes_each_process"]),
                            ("RLIMIT_FSIZE", LIMITS["file_bytes"]), ("RLIMIT_NOFILE", LIMITS["open_files"]),
                            ("RLIMIT_NPROC", LIMITS["processes"]), ("RLIMIT_CORE", 0)):
            hard = resource.getrlimit(getattr(resource, name))[1]
            value = value if hard == resource.RLIM_INFINITY else min(value, hard)
            resource.setrlimit(getattr(resource, name), (value, value))
    if broken != "privileges":
        _call("prctl", 38, 1, 0, 0, 0)                      # no new privileges, ever
    else:
        _call("prctl", 28, 1, 0, 0, 0)
    env = {"PATH": "/usr/bin:/bin", "HOME": "/work", "TMPDIR": "/work", "LANG": "C.UTF-8",
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
    if broken == "environment":
        env["CRUST_SECRET"] = "x"
    # Number 1 stays here to end the rest; the job is its child, so a signal can stop it.
    job = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--inside"], env=env,
                         input=json.dumps(order).encode(), check=False)
    os._exit(0 if job.returncode == 0 else 1)


# -- inside: try the walls, then do the job -----------------------------------------------------------------

def _fails(action) -> bool:
    try:
        action()
    except OSError:
        return True
    return False


def _tried(order: dict) -> dict:
    import resource
    status = dict(line.split(":\t", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":\t" in line)
    allowed = {"PATH", "HOME", "TMPDIR", "LANG", "PYTHONDONTWRITEBYTECODE", "PYTHONHASHSEED", "LC_CTYPE"}

    def connect(where, port):
        with socket.create_connection((where, port), timeout=2):
            pass

    pids = [int(p) for p in os.listdir("/proc") if p.isdigit()]
    interfaces = [line.split(":")[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:]]
    def write(folder):                                      # a new name, removed again where the wall is missing
        path = f"{folder}/.crust-wall-{secrets.token_hex(8)}"
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        os.unlink(path)

    folders = [str(ROOT / "compiler"), str(ROOT), "/usr", "", sys.prefix]
    return {
        "environment": set(os.environ) <= allowed,
        "host_file": not os.path.lexists(order["canary"]) and not os.path.lexists(order["scratch"])
        and not any(os.path.lexists(p) for p in ("/root", "/home/user/.ssh", "/etc/passwd", "/run", "/var", str(ROOT / ".git"), str(ROOT / ".env"))),
        "writes": all(_fails(lambda p=p: write(p)) for p in folders),
        "network": interfaces == ["lo"] and _fails(lambda: connect("127.0.0.1", order["port"]))
        and _fails(lambda: connect("1.1.1.1", 53)),
        "processes": max(pids) < 100 and order["parent"] not in pids,
        "signals": _fails(lambda: os.kill(order["parent"], 0)),
        "privileges": int(status["CapEff"], 16) == int(status["CapPrm"], 16) == 0 and status["NoNewPrivs"].strip() == "1"
        and _fails(lambda: os.unshare(os.CLONE_NEWUSER)),
        "limits": all(resource.getrlimit(getattr(resource, n)) == (v, v) for n, v in (
            ("RLIMIT_CPU", LIMITS["cpu_seconds"]), ("RLIMIT_AS", LIMITS["address_bytes_each_process"]),
            ("RLIMIT_NPROC", LIMITS["processes"]), ("RLIMIT_FSIZE", LIMITS["file_bytes"]))),
    }


def _inside(order: dict) -> None:
    walls = _tried(order)
    print(json.dumps({"walls": walls}), flush=True)
    if not all(walls.values()):
        raise SystemExit(1)
    sys.path.insert(0, str(ROOT))
    answer, sys.stdout = sys.stdout, sys.stderr
    from studio.verify_checks import check
    result = check(order["target_id"], order["check_kind"], order["lean"])
    answer.write(json.dumps(result) + "\n")
    answer.flush()


if __name__ == "__main__":
    given = json.load(sys.stdin)
    if sys.argv[1:] == ["--outside"]:
        try:
            _outside(given)
        except Exception as problem:                        # say why, without a path of this machine
            print(json.dumps({"error": f"The walls could not be built here ({type(problem).__name__} "
                                       f"{getattr(problem, 'errno', '')})."}), flush=True)
            os._exit(1)
    elif sys.argv[1:] == ["--inside"]:
        _inside(given)
