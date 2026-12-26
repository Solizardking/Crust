#!/usr/bin/env python3
"""R17-02 checksum and version provenance extractor.

Offline, standard library only. Reads the pinned published documents copied
under sources/ (see README.md for the exact fetch commands and revisions)
and emits one CSV row per pin or manifest entry:

    repository, revision, revision_label, file, line, kind, name, value

Modes:
    python3 extract.py            print the CSV to stdout
    python3 extract.py --write    write provenance.csv next to this script
    python3 extract.py --check    exit 0 iff provenance.csv matches a fresh
                                  extraction from sources/
    python3 extract.py --self-test
                                  negative control: corrupt one extracted
                                  value in memory and show the comparison
                                  against provenance.csv fails (exit 0 iff
                                  the corruption is detected)

Nothing here queries a cluster, an RPC endpoint, or any live deployment.
Published size/hash values are transcribed from the documents; the only
hashes computed here are SHA-256 of the pinned source documents themselves
(kind=source-document), kept separate from published artifact hashes.
"""

import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = HERE / "sources"
CSV_PATH = HERE / "provenance.csv"

LEAN = "aeyakovenko/percolator-lean"
CLI = "aeyakovenko/percolator-cli"

REVISIONS = [
    # (source dir, repository, full revision, label)
    ("percolator-lean-54c7ebe", LEAN,
     "54c7ebe641d4ea6b3f3f0e343fb0c023d74c83cd", "round-17-pin"),
    ("percolator-lean-8504f03c", LEAN,
     "8504f03c9fceba94c1f2bf6dcb0d2b74b3236329", "later-published-head"),
    ("percolator-cli-9aa6ff63", CLI,
     "9aa6ff63b80e403426ba4390a1e23ddefb0c7159", "cli-pin"),
]

FIELDS = ["repository", "revision", "revision_label", "file", "line",
          "kind", "name", "value"]


def rows_for_source_documents(dirname, repo, rev, label):
    """One row per pinned source document: byte size and computed SHA-256."""
    out = []
    base = SOURCES / dirname
    for path in sorted(p for p in base.rglob("*") if p.is_file()):
        rel = path.relative_to(base).as_posix()
        data = path.read_bytes()
        out.append([repo, rev, label, rel, "", "source-document-bytes",
                    rel, str(len(data))])
        out.append([repo, rev, label, rel, "", "source-document-sha256",
                    rel, hashlib.sha256(data).hexdigest()])
    return out


def line_of(text, needle):
    for i, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return str(i)
    return ""


def rows_for_lean(dirname, rev, label):
    base = SOURCES / dirname
    out = []

    toolchain = (base / "lean-toolchain").read_text().strip()
    out.append([LEAN, rev, label, "lean-toolchain", "1", "toolchain",
                "lean-toolchain", toolchain])

    lakefile = (base / "lakefile.toml").read_text()
    for key in ("name", "version"):
        m = re.search(rf'^{key} = "([^"]+)"', lakefile, re.M)
        out.append([LEAN, rev, label, "lakefile.toml",
                    line_of(lakefile, f'{key} ='), "package", key, m.group(1)])
    m = re.search(r'^defaultTargets = \[([^\]]+)\]', lakefile, re.M)
    out.append([LEAN, rev, label, "lakefile.toml",
                line_of(lakefile, "defaultTargets"), "package",
                "defaultTargets", m.group(1).replace('"', "")])
    m = re.search(r'\[\[require\]\]\nname = "([^"]+)"\ngit = "([^"]+)"\n'
                  r'rev = "([0-9a-f]{40})"', lakefile)
    out.append([LEAN, rev, label, "lakefile.toml",
                line_of(lakefile, "git ="), "dependency-git-url",
                m.group(1), m.group(2)])
    out.append([LEAN, rev, label, "lakefile.toml",
                line_of(lakefile, "rev ="), "dependency-pin",
                m.group(1), m.group(3)])

    manifest_text = (base / "lake-manifest.json").read_text()
    manifest = json.loads(manifest_text)
    for key in ("version", "packagesDir", "lakeDir", "fixedToolchain", "name"):
        out.append([LEAN, rev, label, "lake-manifest.json",
                    line_of(manifest_text, f'"{key}"'), "manifest", key,
                    str(manifest[key]).lower()
                    if isinstance(manifest[key], bool) else str(manifest[key])])
    for pkg in manifest["packages"]:
        for key in ("url", "type", "rev", "inputRev", "manifestFile",
                    "configFile", "inherited"):
            out.append([LEAN, rev, label, "lake-manifest.json",
                        line_of(manifest_text, f'"{key}"'),
                        "manifest-package", f"{pkg['name']}:{key}",
                        str(pkg[key]).lower()
                        if isinstance(pkg[key], bool) else str(pkg[key])])

    readme = (base / "README.md").read_text()
    m = re.search(r"\(pinned at `([0-9a-f]{40})`\)", readme)
    out.append([LEAN, rev, label, "README.md", line_of(readme, "pinned at"),
                "dependency-pin-readme", "lean-svm", m.group(1)])

    index = base / "Percolator" / "Verify" / "TypedCertifiedIndex.lean"
    if index.exists():
        text = index.read_text()
        entries = dict(re.findall(
            r'\| \.(\w+) => "(Percolator\.[^"]+)"', text))
        sizes = dict(re.findall(r"\| \.(\w+) => (\d+)", text))
        digests = dict(re.findall(r'\| \.(\w+) => "([0-9a-f]{64})"', text))
        files = dict(re.findall(r'\| \.(\w+) => "([\w.]+\.so)"', text))
        order = ["core", "insuranceModule", "rewardModule",
                 "governanceModule", "incentivesModule", "oracleAdapter",
                 "ewmaOracle", "propAmm", "limitBook"]
        for target in order:
            name = f"{entries[target]} ({files[target]})"
            out.append([LEAN, rev, label,
                        "Percolator/Verify/TypedCertifiedIndex.lean",
                        line_of(text, f"| .{target} => {sizes[target]}"),
                        "published-artifact-size", name, sizes[target]])
            out.append([LEAN, rev, label,
                        "Percolator/Verify/TypedCertifiedIndex.lean",
                        line_of(text, digests[target]),
                        "published-artifact-sha256", name, digests[target]])
    else:
        out.append([LEAN, rev, label,
                    "Percolator/Verify/TypedCertifiedIndex.lean", "",
                    "published-manifest-absent",
                    "TypedCertifiedIndex.lean",
                    "not present at this revision"])

    programs = base / "programs.json"
    if programs.exists():
        text = programs.read_text()
        for entry in json.loads(text):
            name = f"{entry['entry']} ({entry['file']})"
            out.append([LEAN, rev, label, "programs.json",
                        line_of(text, entry["file"]),
                        "published-artifact-size", name, str(entry["size"])])
            out.append([LEAN, rev, label, "programs.json",
                        line_of(text, entry["sha256"]),
                        "published-artifact-sha256", name, entry["sha256"]])
    else:
        out.append([LEAN, rev, label, "programs.json", "",
                    "published-manifest-absent", "programs.json",
                    "not present at this revision"])
    return out


def rows_for_cli(dirname, rev, label):
    base = SOURCES / dirname
    readme = (base / "README.md").read_text()
    out = []
    m = re.search(r"The programs are percolator-lean `([0-9a-f]{7,40})`",
                  readme)
    out.append([CLI, rev, label, "README.md",
                line_of(readme, "The programs are percolator-lean"),
                "document-pin-reference", "percolator-lean", m.group(1)])
    for name, digest in re.findall(
            r"\| ([^|]+?) \| \[[^\]]+\]\([^)]+\) \| `([0-9a-f]{64})` \|",
            readme):
        out.append([CLI, rev, label, "README.md", line_of(readme, digest),
                    "published-artifact-sha256", name.strip(), digest])
    return out


def extract():
    rows = []
    for dirname, repo, rev, label in REVISIONS:
        rows += rows_for_source_documents(dirname, repo, rev, label)
        if repo == LEAN:
            rows += rows_for_lean(dirname, rev, label)
        else:
            rows += rows_for_cli(dirname, rev, label)
    return rows


def render(rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(rows)
    return buf.getvalue()


def main(argv):
    rows = extract()
    if "--write" in argv:
        CSV_PATH.write_text(render(rows))
        print(f"wrote {CSV_PATH.name}: {len(rows)} rows")
        return 0
    if "--check" in argv:
        saved = CSV_PATH.read_text()
        if saved == render(rows):
            print(f"check passed: provenance.csv matches sources/ "
                  f"({len(rows)} rows)")
            return 0
        print("check FAILED: provenance.csv does not match sources/",
              file=sys.stderr)
        return 1
    if "--self-test" in argv:
        saved = CSV_PATH.read_text()
        corrupted = [row[:] for row in rows]
        for row in corrupted:
            if row[5] == "published-artifact-sha256":
                row[7] = "0" * 64
                break
        if render(corrupted) == saved:
            print("self-test FAILED: corrupted value went undetected",
                  file=sys.stderr)
            return 1
        print("self-test passed: corrupting one published SHA-256 value "
              "makes the comparison fail, as required")
        return 0
    sys.stdout.write(render(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
