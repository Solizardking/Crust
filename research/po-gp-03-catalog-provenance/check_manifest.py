#!/usr/bin/env python3
"""Verify manifest.json against the pinned M8 receipts.

Every check recomputes from bytes. A check that cannot recompute says so: it is
reported as unverified, never as a pass. Exit status is 1 when any check fails,
and with --strict also when anything stays unverified.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from collections import Counter
import sys

import provenance_core as core

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MANIFEST = os.path.join(HERE, "manifest.json")

PASS = "pass"
FAIL = "fail"
UNVERIFIED = "unverified"
CLAIM_ONLY = "claim_only"


def result(name, status, expected=None, actual=None, detail=""):
    return {"id": name, "status": status, "expected": expected, "actual": actual, "detail": detail}


def compare(name, expected, actual, detail=""):
    status = PASS if expected == actual else FAIL
    return result(name, status, expected, actual, detail)


def check_inputs(manifest, inputs):
    checks = []
    for entry in manifest["inputs"]:
        key = entry["key"]
        if key not in inputs:
            checks.append(result("input.present." + key, UNVERIFIED, entry["sha256"], None,
                                 "input not found under --root"))
            continue
        found = inputs[key]
        checks.append(compare("input.sha256." + key, entry["sha256"], found.sha256))
        checks.append(compare("input.bytes." + key, entry["bytes"], found.bytes))
        checks.append(compare("input.blob_sha1." + key, entry["git_blob_sha1"], found.git_blob_sha1))
    return checks


def check_counts(manifest, inputs):
    checks = []
    derived = core.recomputed(inputs) if "backpack_index" in inputs else {}
    declared = {}
    if all(key in inputs for key in ("receipt", "backpack_index", "capture_review", "mint_observation")):
        declared = core.claims(inputs)
    for entry in manifest["counts"]:
        name = entry["name"]
        recorded = entry.get("recomputed")
        if recorded is None:
            checks.append(result("count.recomputed." + name, CLAIM_ONLY, None,
                                 entry["declared"]["value"], entry.get("note", "")))
        elif name in derived:
            checks.append(compare("count.recomputed." + name, recorded["value"], derived[name][0],
                                  derived[name][1]))
            agreed = entry["declared"]["value"] == recorded["value"]
            checks.append(result("count.consistency." + name, PASS if agreed else FAIL,
                                 "declared equals recomputed",
                                 "%s vs %s" % (entry["declared"]["value"], recorded["value"]),
                                 entry["declared"]["source"]))
        else:
            checks.append(result("count.recomputed." + name, UNVERIFIED, recorded["value"], None,
                                 "input needed for this count is unavailable"))
        if not declared:
            checks.append(result("count.declared." + name, UNVERIFIED, entry["declared"]["value"], None,
                                 "receipts unavailable"))
        elif name in declared:
            checks.append(compare("count.declared." + name, entry["declared"]["value"],
                                  declared[name]["value"], declared[name]["source"]))
        else:
            checks.append(result("count.declared." + name, FAIL, entry["declared"]["value"], None,
                                 "the manifest declares a number the receipts no longer carry"))
    return checks


def check_invariants(manifest, inputs):
    checks = []
    for entry in manifest["invariants"]:
        name = entry["id"]
        registered = core.INVARIANT_BY_ID.get(name)
        if registered is None:
            checks.append(result("invariant." + name, FAIL, None, None,
                                 "the manifest carries an invariant this checker does not know"))
            continue
        function = registered[2]
        try:
            left, right, detail = function(inputs)
        except KeyError as exc:
            checks.append(result("invariant." + name, UNVERIFIED, entry["lhs"], None,
                                 "input unavailable: %s" % exc))
            continue
        checks.append(compare("invariant." + name + ".lhs", entry["lhs"], left, detail))
        checks.append(compare("invariant." + name + ".rhs", entry["rhs"], right, detail))
        checks.append(result("invariant." + name + ".holds", PASS if left == right else FAIL,
                             "lhs equals rhs", "%s vs %s" % (left, right), detail))
    return checks


def check_digests(manifest, inputs, capture_dir):
    checks = []
    fresh = {entry["id"] for entry in core.build_digests(inputs)} if "receipt" in inputs else None
    for entry in manifest["digests"]:
        name = entry["id"]
        if fresh is not None and name not in fresh:
            checks.append(result("digest.coverage." + name, FAIL, entry["sha256"], None,
                                 "the manifest carries a digest the receipts no longer declare"))
        supplied = None
        if capture_dir:
            for suffix in (".bin", ".json"):
                candidate = os.path.join(capture_dir, name + suffix)
                if os.path.isfile(candidate):
                    supplied = candidate
                    break
        if supplied:
            with open(supplied, "rb") as handle:
                digest = core.sha256_hex(handle.read())
            checks.append(compare("digest.sha256." + name, entry["sha256"], digest, supplied))
        else:
            checks.append(result("digest.sha256." + name, UNVERIFIED, entry["sha256"], None,
                                 "byte stream absent; %d declaration(s) recorded" % len(entry["declared_in"])))
    if fresh is not None:
        recorded = sorted(entry["id"] for entry in manifest["digests"])
        checks.append(compare("digest.coverage.complete", recorded, sorted(fresh),
                              "digest identifiers in the manifest equal the ones the receipts declare"))
    return checks


def check_scope(manifest, inputs):
    checks = []
    try:
        fresh = core.build_scope(inputs)
    except KeyError as exc:
        return [result("scope.inventory", UNVERIFIED, None, None, "input unavailable: %s" % exc)]
    recorded_keys = {(entry["source"], entry["key"]) for entry in manifest["scope"]["inventory"]}
    fresh_keys = {(entry["source"], entry["key"]) for entry in fresh["inventory"]}
    checks.append(compare("scope.inventory.complete", sorted(recorded_keys), sorted(fresh_keys),
                          "every boolean in the receipts is labelled in the manifest"))
    recorded_values = {(entry["source"], entry["key"]): entry["value"]
                       for entry in manifest["scope"]["inventory"]}
    drifted = sorted(source + "#" + key for (source, key), value in
                     {(entry["source"], entry["key"]): entry["value"] for entry in fresh["inventory"]}.items()
                     if recorded_values.get((source, key)) != value)
    checks.append(compare("scope.inventory.values", [], drifted,
                          "no scope label changed value since the manifest was built"))
    money = [entry for entry in fresh["money_facing"]]
    raised = sorted(entry["source"] for entry in money if entry["value"] is not False)
    checks.append(compare("scope.money_facing.all_false", [], raised,
                          "%d money facing flags checked" % len(money)))
    recorded_money = {(entry["source"], entry["key"]) for entry in manifest["scope"]["money_facing"]}
    fresh_money = {(entry["source"], entry["key"]) for entry in money}
    checks.append(compare("scope.money_facing.complete", sorted(recorded_money), sorted(fresh_money),
                          "the manifest labels every money facing flag"))
    for entry in manifest["scope"]["disagreements"]:
        if entry["id"] != "seed_rpc_flag_superseded":
            continue
        try:
            seed_flags = [item.get("rpc_corroborated")
                          for item in inputs["issuer_seed"].json["entries"]]
            observed = inputs["mint_observation"].json.get("owner_rpc_observed")
        except KeyError as exc:
            checks.append(result("scope.disagreement." + entry["id"], UNVERIFIED,
                                 None, None, "input unavailable: %s" % exc))
            continue
        still = all(flag is False for flag in seed_flags) and observed is True
        checks.append(result("scope.disagreement." + entry["id"], PASS if still else FAIL,
                             "seed flags false and observation reports RPC observation",
                             "seed=%s observation=%s" % (seed_flags, observed),
                             "the recorded disagreement still describes the receipts"))
    return checks


def git(repo, *args):
    completed = subprocess.run(["git", "-C", repo] + list(args),
                               capture_output=True, text=True)
    return completed.returncode, (completed.stdout or completed.stderr).strip()


SIGNOFF_RE = re.compile(
    r"^Signed-off-by:\s+(?P<name>.+?)\s+<(?P<email>[^<>]+)>\s*$", re.MULTILINE)


def _dco_id(position, total):
    return "dco.author_signoff" if total == 1 else "dco.author_signoff.%d" % position


def check_dco(repo, commits):
    """Author identity must appear as its own Signed-off-by trailer.

    The commit id is deliberately absent from the check output: the results file
    must stay byte identical across a replay from a different path and across an
    amend that keeps the same author identity.
    """
    checks = []
    for position, sha in enumerate(commits):
        code, out = git(repo, "log", "-1", "--format=%an%x00%ae%x00%B", sha)
        if code != 0:
            checks.append(result(_dco_id(position, len(commits)), FAIL, None, None, out))
            continue
        name, email, body = out.split("\x00", 2)
        trailers = [match.groupdict() for match in SIGNOFF_RE.finditer(body)]
        agreed = any(trailer["name"] == name and trailer["email"] == email
                     for trailer in trailers)
        checks.append(result(
            _dco_id(position, len(commits)), PASS if agreed else FAIL,
            "%s <%s>" % (name, email),
            ", ".join("%s <%s>" % (t["name"], t["email"]) for t in trailers) or "no trailer",
            "the author identity must appear in a Signed-off-by trailer"))
    return checks


def coverage(manifest, inputs):
    """Rebuild the expected manifest and compare every record it must carry."""
    fresh = core.build_manifest(inputs, manifest["pin"]["commit"], manifest["pin"]["ref"])
    checks = []

    def section(name, recorded, expected):
        # Multiplicity matters: a record present twice is a different manifest
        # from one present once, so the comparison counts occurrences rather
        # than testing membership.
        keyed = lambda entry: json.dumps(entry, sort_keys=True)
        recorded_counts = Counter(keyed(entry) for entry in recorded)
        expected_counts = Counter(keyed(entry) for entry in expected)
        omitted = list((expected_counts - recorded_counts).elements())
        added = list((recorded_counts - expected_counts).elements())
        duplicated = sorted(key for key, count in recorded_counts.items() if count > 1)
        detail = "%d expected, %d recorded, %d omitted, %d added or duplicated" % (
            sum(expected_counts.values()), sum(recorded_counts.values()),
            len(omitted), len(added))
        if duplicated:
            detail += "; %d record(s) appear more than once" % len(duplicated)
        if omitted or added:
            detail += "; first difference: " + (omitted or added)[0][:160]
        checks.append(result("coverage." + name, PASS if not omitted and not added else FAIL,
                             sum(expected_counts.values()), sum(recorded_counts.values()), detail))

    section("inputs", manifest["inputs"], fresh["inputs"])
    section("counts", manifest["counts"], fresh["counts"])
    section("invariants", manifest["invariants"], fresh["invariants"])
    section("digests", manifest["digests"], fresh["digests"])
    section("missing_pages", manifest["missing_pages"], fresh["missing_pages"])
    section("scope.inventory", manifest["scope"]["inventory"], fresh["scope"]["inventory"])
    section("scope.money_facing", manifest["scope"]["money_facing"],
            fresh["scope"]["money_facing"])
    section("scope.disagreements", manifest["scope"]["disagreements"],
            fresh["scope"]["disagreements"])
    section("subject", [manifest["subject"]], [fresh["subject"]])
    section("limitations", manifest["limitations"], fresh["limitations"])
    return checks


def normalize(value, replacements):
    """Replace absolute paths so a replay from another directory is byte identical."""
    if isinstance(value, str):
        for path, token in replacements:
            if path and path in value:
                value = value.replace(path, token)
        return value
    if isinstance(value, list):
        return [normalize(item, replacements) for item in value]
    if isinstance(value, dict):
        return {key: normalize(item, replacements) for key, item in value.items()}
    return value


def check_pin(manifest, repo):
    """Prove the recorded pin exists and that its blobs are the recorded ones."""
    checks = []
    pin = manifest["pin"]["commit"]
    code, out = git(repo, "cat-file", "-e", pin + "^{commit}")
    checks.append(result("pin.commit.reachable", PASS if code == 0 else FAIL, pin,
                         out or "present", repo))
    for entry in manifest["inputs"]:
        code, out = git(repo, "rev-parse", "%s:%s" % (pin, entry["path"]))
        if code != 0:
            checks.append(result("pin.blob." + entry["key"], FAIL, entry["git_blob_sha1"],
                                 None, out))
        else:
            checks.append(compare("pin.blob." + entry["key"], entry["git_blob_sha1"], out,
                                  "%s at %s" % (entry["path"], pin[:12])))
    return checks


def run(root, manifest_path, capture_dir=None, git_repo=None, dco_commits=None):
    with open(manifest_path, "r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    inputs, missing = core.load(root)

    checks = []
    checks.extend(check_inputs(manifest, inputs))
    if missing:
        checks.append(result("inputs.all_present", UNVERIFIED, [], missing,
                             "%d of %d pinned inputs missing" % (len(missing), len(core.INPUTS))))
    else:
        checks.append(result("inputs.all_present", PASS, [], []))
    checks.extend(check_counts(manifest, inputs))
    checks.extend(check_invariants(manifest, inputs))
    checks.extend(check_digests(manifest, inputs, capture_dir))
    checks.extend(check_scope(manifest, inputs))
    if missing:
        checks.append(result("coverage.all_sections", UNVERIFIED, None, missing,
                             "the expected manifest cannot be rebuilt without every input"))
    else:
        checks.extend(coverage(manifest, inputs))
    if git_repo:
        checks.extend(check_pin(manifest, git_repo))
    if git_repo and dco_commits:
        checks.extend(check_dco(git_repo, dco_commits))

    summary = {PASS: 0, FAIL: 0, UNVERIFIED: 0, CLAIM_ONLY: 0}
    for entry in checks:
        summary[entry["status"]] += 1
    replacements = [
        (os.path.abspath(root) if root else None, "<root>"),
        (os.path.abspath(capture_dir) if capture_dir else None, "<capture-dir>"),
        (os.path.abspath(git_repo) if git_repo else None, "<git-repo>"),
    ]
    checks = normalize(checks, replacements)
    results = {
        "schema": core.RESULTS_SCHEMA,
        "pin": manifest["pin"],
        "manifest_sha256": core.sha256_hex(core.dump(manifest).encode("utf-8")),
        "checks": checks,
        "summary": {
            "total": len(checks),
            "pass": summary[PASS],
            "fail": summary[FAIL],
            "unverified": summary[UNVERIFIED],
            "claim_only": summary[CLAIM_ONLY],
        },
    }
    return results


GROUPS = (
    ("inputs", "input."),
    ("counts", "count."),
    ("invariants", "invariant."),
    ("digests", "digest."),
    ("scope", "scope."),
    ("pin", "pin."),
)


def group_of(identifier):
    for name, prefix in GROUPS:
        if identifier.startswith(prefix):
            return name
    return "other"


def markdown(manifest, results):
    """Render the evidence table. Every number comes from the manifest and the run."""
    lines = ["# Check results", "",
             "Generated by check_manifest.py. Do not edit by hand.", "",
             "Pin: `%s` on `%s`" % (manifest["pin"]["commit"], manifest["pin"]["ref"]), "",
             "Manifest digest: `%s`" % results["manifest_sha256"], ""]

    summary = results["summary"]
    lines.append("Run: %d checks, %d pass, %d fail, %d unverified, %d claim only." % (
        summary["total"], summary["pass"], summary["fail"],
        summary["unverified"], summary["claim_only"]))
    lines.append("")

    tallies = {}
    for entry in results["checks"]:
        tally = tallies.setdefault(group_of(entry["id"]),
                                   {PASS: 0, FAIL: 0, UNVERIFIED: 0, CLAIM_ONLY: 0})
        tally[entry["status"]] += 1
    lines.append("| group | checks | pass | fail | unverified | claim only |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for name, _ in GROUPS + (("other", ""),):
        if name not in tallies:
            continue
        tally = tallies[name]
        total = sum(tally.values())
        lines.append("| %s | %d | %d | %d | %d | %d |" % (
            name, total, tally[PASS], tally[FAIL], tally[UNVERIFIED], tally[CLAIM_ONLY]))
    lines.append("")

    lines.append("## Counts reconciled")
    lines.append("")
    lines.append("| count | declared | recomputed | status | source |")
    lines.append("| --- | --- | --- | --- | --- |")
    for entry in manifest["counts"]:
        recomputed = entry.get("recomputed")
        lines.append("| %s | %s | %s | %s | `%s` |" % (
            entry["name"], entry["declared"]["value"],
            recomputed["value"] if recomputed else "not recomputable",
            entry["status"], entry["declared"]["source"]))
    lines.append("")

    lines.append("## Invariants")
    lines.append("")
    lines.append("| invariant | lhs | rhs | status |")
    lines.append("| --- | --- | --- | --- |")
    for entry in manifest["invariants"]:
        lines.append("| %s | %s | %s | %s |" % (
            entry["id"], entry["lhs"], entry["rhs"], entry["status"]))
    lines.append("")

    lines.append("## Recorded digests")
    lines.append("")
    lines.append("| digest | sha256 | declarations | verified here |")
    lines.append("| --- | --- | --- | --- |")
    statuses = {entry["id"]: entry["status"] for entry in results["checks"]}
    for entry in manifest["digests"]:
        lines.append("| %s | `%s` | %d | %s |" % (
            entry["id"], entry["sha256"], len(entry["declared_in"]),
            statuses.get("digest.sha256." + entry["id"], "not checked")))
    lines.append("")

    lines.append("## Missing pages")
    lines.append("")
    lines.append("| record | kind | artifact | why |")
    lines.append("| --- | --- | --- | --- |")
    for entry in manifest["missing_pages"]:
        lines.append("| %s | %s | %s | %s |" % (
            entry["id"], entry["kind"], entry["artifact"], entry["why"]))
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True,
                        help="directory holding research/percolator-oracle/m8")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST)
    parser.add_argument("--capture-dir", default=None,
                        help="optional directory of <digest-id>.bin byte streams to verify recorded digests")
    parser.add_argument("--write-results", default=None)
    parser.add_argument("--write-markdown", default=None)
    parser.add_argument("--git-repo", default=None,
                        help="optional Crust checkout: prove the pin commit and its blobs exist")
    parser.add_argument("--dco-commit", action="append", default=None,
                        help="commit whose author and Signed-off-by identity must correspond; repeatable")
    parser.add_argument("--strict", action="store_true",
                        help="treat unverified checks as failures")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    results = run(args.root, args.manifest, args.capture_dir, args.git_repo,
                  args.dco_commit)
    if args.write_markdown:
        with open(args.manifest, "r", encoding="utf-8") as handle:
            manifest = json.load(handle)
        with open(args.write_markdown, "w", encoding="utf-8") as handle:
            handle.write(markdown(manifest, results))
    if args.write_results:
        with open(args.write_results, "w", encoding="utf-8") as handle:
            handle.write(core.dump(results))
    if not args.quiet:
        for entry in results["checks"]:
            if entry["status"] in (FAIL, UNVERIFIED, CLAIM_ONLY):
                sys.stdout.write("%-10s %s  %s\n" % (entry["status"].upper(), entry["id"], entry["detail"]))
        summary = results["summary"]
        sys.stdout.write("%d checks: %d pass, %d fail, %d unverified, %d claim only\n" % (
            summary["total"], summary["pass"], summary["fail"],
            summary["unverified"], summary["claim_only"]))
        sys.stdout.write("manifest sha256 %s\n" % results["manifest_sha256"])
    if results["summary"]["fail"]:
        return 1
    if args.strict and results["summary"]["unverified"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
