#!/usr/bin/env python3
"""Deterministic offline evidence-bundle packer and verifier (CV-GP-02, #1122).

Stdlib only. No network access anywhere in this file: `pack` reads a local
directory, `verify` re-hashes local files or a local archive against
manifest.json and fails loudly on any mismatch, missing file, extra file,
unsorted/duplicate manifest entry, or unsafe path.

Archive format (deterministic): gzip (mtime 0, level 9) wrapping a USTAR tar
whose members are sorted by path, each with mtime 0, uid/gid 0, empty
uname/gname and mode 0o644. Two packs of the same bytes therefore produce
byte-identical archives on any machine with the same Python/zlib major
behaviour; the manifest hashes, not the archive bytes, are the portable
contract (see README limitations).
"""

import argparse
import gzip
import hashlib
import io
import json
import os
import sys
import tarfile

ARCHIVE_PREFIX = "svmn-0335-evidence-taxonomy"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_manifest(path: str) -> dict:
    with open(path, "rb") as fh:
        manifest = json.loads(fh.read().decode("utf-8"))
    if manifest.get("schema") != "crust-cvgp02-evidence-bundle/1":
        raise ValueError("unknown manifest schema")
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("manifest has no files")
    paths = [entry["path"] for entry in files]
    if paths != sorted(paths):
        raise ValueError("manifest files are not sorted by path")
    if len(set(paths)) != len(paths):
        raise ValueError("manifest contains duplicate paths")
    for entry in files:
        rel = entry["relative_path"]
        if rel.startswith("/") or ".." in rel.split("/"):
            raise ValueError(f"unsafe relative_path in manifest: {rel!r}")
        digest = entry["sha256"]
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError(f"bad sha256 for {rel}")
    return manifest


def read_bundle_dir(root: str, manifest: dict) -> dict:
    """Return {relative_path: bytes} for exactly the manifest files."""
    found = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            with open(full, "rb") as fh:
                found[rel] = fh.read()
    expected = {entry["relative_path"] for entry in manifest["files"]}
    extra = sorted(set(found) - expected)
    missing = sorted(expected - set(found))
    if extra:
        raise ValueError(f"extra files not in manifest: {extra}")
    if missing:
        raise ValueError(f"missing files from manifest: {missing}")
    return found


def check_bytes(manifest: dict, blobs: dict) -> None:
    for entry in manifest["files"]:
        rel = entry["relative_path"]
        data = blobs[rel]
        if len(data) != entry["size_bytes"]:
            raise ValueError(
                f"size mismatch for {rel}: manifest {entry['size_bytes']}, got {len(data)}"
            )
        digest = sha256_hex(data)
        if digest != entry["sha256"]:
            raise ValueError(
                f"sha256 mismatch for {rel}: manifest {entry['sha256']}, got {digest}"
            )


def build_archive(manifest: dict, blobs: dict) -> bytes:
    tar_buffer = io.BytesIO()
    with tarfile.open(fileobj=tar_buffer, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for entry in manifest["files"]:
            rel = entry["relative_path"]
            data = blobs[rel]
            info = tarfile.TarInfo(name=f"{ARCHIVE_PREFIX}/{rel}")
            info.size = len(data)
            info.mtime = 0
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(data))
    out = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=out, compresslevel=9, mtime=0) as gz:
        gz.write(tar_buffer.getvalue())
    return out.getvalue()


def read_archive(path: str, manifest: dict) -> dict:
    blobs = {}
    with tarfile.open(path, mode="r:gz") as tar:
        for member in tar.getmembers():
            if not member.isfile():
                raise ValueError(f"non-file archive member: {member.name}")
            prefix = ARCHIVE_PREFIX + "/"
            if not member.name.startswith(prefix):
                raise ValueError(f"archive member outside prefix: {member.name}")
            rel = member.name[len(prefix):]
            if rel.startswith("/") or ".." in rel.split("/"):
                raise ValueError(f"unsafe archive member path: {member.name}")
            if member.mtime != 0 or member.uid != 0 or member.gid != 0:
                raise ValueError(f"non-deterministic metadata on {member.name}")
            if rel in blobs:
                raise ValueError(f"duplicate archive member: {rel}")
            blobs[rel] = tar.extractfile(member).read()
    expected = {entry["relative_path"] for entry in manifest["files"]}
    extra = sorted(set(blobs) - expected)
    missing = sorted(expected - set(blobs))
    if extra:
        raise ValueError(f"extra files in archive: {extra}")
    if missing:
        raise ValueError(f"missing files in archive: {missing}")
    return blobs


def cmd_pack(args) -> int:
    manifest = load_manifest(args.manifest)
    blobs = read_bundle_dir(args.source_dir, manifest)
    check_bytes(manifest, blobs)
    archive = build_archive(manifest, blobs)
    with open(args.output, "wb") as fh:
        fh.write(archive)
    print(f"packed {len(blobs)} files -> {args.output}")
    print(f"archive_sha256 {sha256_hex(archive)}")
    print(f"archive_size_bytes {len(archive)}")
    return 0


def cmd_verify(args) -> int:
    manifest = load_manifest(args.manifest)
    if args.archive:
        blobs = read_archive(args.archive, manifest)
        with open(args.archive, "rb") as fh:
            print(f"archive_sha256 {sha256_hex(fh.read())}")
    else:
        blobs = read_bundle_dir(args.source_dir, manifest)
    check_bytes(manifest, blobs)
    total = sum(entry["size_bytes"] for entry in manifest["files"])
    print(f"OK {len(blobs)} files, {total} bytes, all sha256 match manifest")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    pack = sub.add_parser("pack", help="build the deterministic archive from a local directory")
    pack.add_argument("--manifest", default=os.path.join(os.path.dirname(__file__), "manifest.json"))
    pack.add_argument("--source-dir", required=True,
                      help="directory containing exactly the manifest files")
    pack.add_argument("--output", required=True)
    pack.set_defaults(func=cmd_pack)
    verify = sub.add_parser("verify", help="verify a local directory or archive offline")
    verify.add_argument("--manifest", default=os.path.join(os.path.dirname(__file__), "manifest.json"))
    group = verify.add_mutually_exclusive_group(required=True)
    group.add_argument("--source-dir")
    group.add_argument("--archive")
    verify.set_defaults(func=cmd_verify)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError, tarfile.TarError) as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
