"""One row for each product: what it rests on, and what is missing.

    python3 matrix.py check      recompute every sha256 from git, and compare the page with the data
    python3 matrix.py write      write README.md from matrix.json
    python3 matrix.py heads      has a receipt changed in its draft since then? Asks GitHub for the drafts as they are now
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
GATES = ("local", "test", "real")
WORDS = {"GO", "HOLD", "NO-GO"}
KEYS = {"track", "pins", "proof", "run", "live", "outside", "blocker", "next", *GATES}
URL = "https://github.com/Solizardking/Crust"


def git(*words):
    return subprocess.run(["git", "-C", HERE, *words], capture_output=True)


def read(commit, file):
    """The file at that commit, fetched first if this clone does not have it."""
    if git("cat-file", "-e", commit + "^{commit}").returncode:
        git("fetch", "-q", "--depth=1", "origin", commit)
    got = git("show", f"{commit}:{file}")
    return got.stdout if got.returncode == 0 else None


def faults(matrix, read=read):
    """Everything that is wrong with the data, in words."""
    bad = []
    for row in matrix["tracks"]:
        name = row.get("track")
        if set(row) != KEYS or not all(row.values()):
            bad.append(f"{name}: a field is missing, empty or unknown")
            continue
        if not {row[g] for g in GATES} <= WORDS:
            bad.append(f"{name}: a gate must be one of {sorted(WORDS)}")
        if row["real"] == "GO":
            bad.append(f"{name}: real use needs an outside review of the whole product, and this page knows none")
        for pin in row["pins"]:
            data = read(pin["commit"], pin["file"])
            if data is None:
                bad.append(f"{name}: {pin['file']} is not in {pin['commit'][:12]}")
            elif hashlib.sha256(data).hexdigest() != pin["sha256"]:
                bad.append(f"{name}: {pin['file']} has another sha256")
            else:
                bad += [f"{name}: {pin['file']} says {found} for {path}, not {right}" for path, right in matrix["numbers"].get(pin["file"], {}).items() if (found := value(json.loads(data), path)) != right]
    return bad


def value(data, path):
    """`a.b.0` in a receipt, or None."""
    for key in path.split("."):
        data = data.get(key) if isinstance(data, dict) else data[int(key)] if isinstance(data, list) and int(key) < len(data) else None
    return data


def page(matrix):
    def links(text):
        words = [f"[{w.rstrip('.,;)')}]({URL}/pull/{w.lstrip('#(').rstrip('.,;)')}){w[len(w.rstrip('.,;)')):]}" if w.startswith("#") and w[1:5].isdigit() else w for w in text.split(" ")]
        return " ".join(words)
    lines = ["| | Try it locally | Test network | Real money or votes | What is missing |", "|---|---|---|---|---|"]
    lines += [f"| {r['track']} | {r['local']} | {r['test']} | **{r['real']}** | {links(r['blocker'])} |" for r in matrix["tracks"]]
    for r in matrix["tracks"]:
        lines += ["", f"### {r['track']}", "", "| | |", "|---|---|", f"| Proved | {links(r['proof'])} |", f"| Run here | {links(r['run'])} |", f"| On a network | {links(r['live'])} |", f"| Checked by somebody else | {links(r['outside'])} |", f"| Next | {links(r['next'])} |"]
        for pin in r["pins"]:
            where = f"[#{pin['pull_request']}]({URL}/pull/{pin['pull_request']})" if pin["pull_request"] else "main"
            lines.append(f"| Receipt, {where} | [`{pin['file']}`]({URL}/blob/{pin['commit']}/{pin['file']}) at `{pin['commit'][:12]}`, sha256 `{pin['sha256'][:16]}…` |")
    return (HERE / "top.md").read_text().replace("DAY", matrix["day"]) + "\n" + "\n".join(lines) + "\n"


def heads(matrix, head=lambda ref: git("ls-remote", "origin", ref).stdout.decode().split("\t")[0], read=read):
    """Each receipt beside the newest commit of its draft, or of main. A changed file is not taken over, only named."""
    now, lines, old = {}, [], False
    for row in matrix["tracks"]:
        for pin in row["pins"]:
            ref = f"refs/pull/{pin['pull_request']}/head" if pin["pull_request"] else "refs/heads/main"
            now[ref] = now[ref] if ref in now else head(ref)
            data = read(now[ref], pin["file"]) if now[ref] else None
            state = "no answer" if not now[ref] else "gone" if data is None else "changed" if hashlib.sha256(data).hexdigest() != pin["sha256"] else "same commit" if now[ref] == pin["commit"] else "newer commits, same file"
            old |= state in ("no answer", "gone", "changed")
            lines.append(f"{state:25} {'#' + str(pin['pull_request']) if pin['pull_request'] else 'main':6} {now[ref][:12]:13} {pin['file']}")
    return lines, old


def main(word):
    matrix = json.loads((HERE / "matrix.json").read_text())
    if word == "heads":
        lines, old = heads(matrix)
        print("\n".join(lines))
        return int(old)
    if word == "write":
        (HERE / "README.md").write_text(page(matrix))
        return 0
    bad = faults(matrix) + ([] if (HERE / "README.md").read_text() == page(matrix) else ["README.md is older than matrix.json: run write"])
    print("\n".join(bad) or f"{sum(len(r['pins']) for r in matrix['tracks'])} receipts are what the page says")
    return bool(bad)


if __name__ == "__main__":
    if sys.argv[1:] not in (["check"], ["write"], ["heads"]):
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1]))
