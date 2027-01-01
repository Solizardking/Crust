#!/usr/bin/env python3
"""Tests for bundle.py using only synthetic local fixtures (no network).

Run: python3 -m unittest test_bundle -v   (from this directory)
"""

import hashlib
import json
import os
import tempfile
import unittest

import bundle


def make_manifest(blobs):
    files = []
    for rel in sorted(blobs):
        data = blobs[rel]
        files.append({
            "path": f"svm-notes/notes/svmn-0335-evidence-taxonomy/{rel}",
            "relative_path": rel,
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob_sha": "0" * 40,
            "source_url": f"https://example.invalid/{rel}",
        })
    return {"schema": "crust-cvgp02-evidence-bundle/1", "files": files}


BLOBS = {
    "README.md": b"# fixture\n",
    "claims.json": b'{"claims": []}\n',
    "broken/missing-pin.json": b'{"broken": true}\n',
}


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.manifest = make_manifest(BLOBS)

    def write_dir(self, blobs):
        tmp = tempfile.mkdtemp()
        for rel, data in blobs.items():
            dest = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as fh:
                fh.write(data)
        return tmp

    def test_pack_is_deterministic(self):
        first = bundle.build_archive(self.manifest, dict(BLOBS))
        second = bundle.build_archive(self.manifest, dict(reversed(list(BLOBS.items()))))
        self.assertEqual(first, second)
        self.assertEqual(hashlib.sha256(first).hexdigest(),
                         hashlib.sha256(second).hexdigest())

    def test_verify_dir_round_trip(self):
        root = self.write_dir(BLOBS)
        blobs = bundle.read_bundle_dir(root, self.manifest)
        bundle.check_bytes(self.manifest, blobs)  # must not raise

    def test_verify_archive_round_trip(self):
        archive = bundle.build_archive(self.manifest, dict(BLOBS))
        with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as fh:
            fh.write(archive)
            path = fh.name
        blobs = bundle.read_archive(path, self.manifest)
        bundle.check_bytes(self.manifest, blobs)

    def test_tampered_byte_fails(self):
        tampered = dict(BLOBS)
        tampered["claims.json"] = b'{"claims": [1]}\n'
        with self.assertRaises(ValueError):
            bundle.check_bytes(self.manifest, tampered)

    def test_missing_and_extra_files_fail(self):
        missing = {k: v for k, v in BLOBS.items() if k != "README.md"}
        with self.assertRaises(ValueError):
            bundle.read_bundle_dir(self.write_dir(missing), self.manifest)
        extra = dict(BLOBS, **{"surprise.txt": b"x"})
        with self.assertRaises(ValueError):
            bundle.read_bundle_dir(self.write_dir(extra), self.manifest)

    def test_unsorted_manifest_rejected(self):
        bad = make_manifest(BLOBS)
        bad["files"] = list(reversed(bad["files"]))
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(bad, fh)
            path = fh.name
        with self.assertRaises(ValueError):
            bundle.load_manifest(path)

    def test_real_manifest_is_sorted_and_complete(self):
        here = os.path.dirname(os.path.abspath(__file__))
        manifest = bundle.load_manifest(os.path.join(here, "manifest.json"))
        self.assertEqual(len(manifest["files"]), 13)
        self.assertEqual(
            sum(e["size_bytes"] for e in manifest["files"]), 133428)


if __name__ == "__main__":
    unittest.main()
