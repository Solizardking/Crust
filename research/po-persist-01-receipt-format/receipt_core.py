"""Schema, digest rules and offline validator for crust/localnet-persistence-receipt/v1.

Stdlib only. The validator never reads the network, never starts a process, never
reads the clock and never generates randomness, so two runs over the same bytes
produce the same verdict, byte for byte.

A receipt is a claim. Every digest it carries is recomputed from the fixture bytes
that sit next to it, and anything the fixture cannot show is a named `not_run`
entry rather than a zero, an empty string or a silent omission.
"""

from __future__ import annotations

import hashlib
import json
import pathlib

SCHEMA = "crust/localnet-persistence-receipt/v1"

CLASS_PERSISTENCE = "persistence_restart"
CLASS_SIMULATION = "simulation_transition"
CLASSES = (CLASS_PERSISTENCE, CLASS_SIMULATION)

B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

# The fixed not-run set. Every receipt must name all six, with status "not_run".
NOT_RUN_KEYS = (
    "live_rpc_finality",
    "independent_second_host_execution",
    "account_layout_decode",
    "public_network_deployment",
    "production_qualification",
    "fresh_authenticated_price_delivery",
)

ROOT_FIELDS = {
    "schema",
    "receipt_id",
    "evidence_class",
    "fixture",
    "genesis",
    "wrapper",
    "transition",
    "restart",
    "claims",
    "not_run",
    "artifacts",
}

FIELD_SETS = {
    "fixture": {"id", "cluster", "description", "synthetic"},
    "genesis": {"path", "sha256", "size_bytes", "hash_base58"},
    "wrapper": {
        "program_id",
        "account_address",
        "elf_path",
        "elf_sha256",
        "elf_size_bytes",
        "embedded",
    },
    "wrapper.embedded": {"path", "offset", "length"},
    "transition": {"commitment", "slot", "signature", "pre", "post"},
    "transition.pre": {"account", "path", "sha256", "size_bytes"},
    "transition.post": {"account", "path", "sha256", "size_bytes"},
    "restart": {
        "status",
        "method",
        "account",
        "path",
        "sha256",
        "size_bytes",
        "process_boundary",
    },
    "restart.process_boundary": {"prior_exit_code", "fresh_process"},
    "claims": {
        "persisted_across_process_restart",
        "public_network_used",
        "real_funds_used",
        "fresh_authenticated_source",
    },
    "not_run": set(NOT_RUN_KEYS),
    "not_run.entry": {"status", "reason"},
    "artifacts[]": {"path", "sha256", "size_bytes"},
}

# Field sets that describe a nested shape rather than a node that must exist once.
TEMPLATE_KEYS = {"not_run.entry", "artifacts[]"}

STR = str
INT = int
BOOL = bool
NULLABLE_STR = (str, type(None))
NULLABLE_INT = (int, type(None))

TYPES = {
    "schema": STR,
    "receipt_id": STR,
    "evidence_class": STR,
    "fixture.id": STR,
    "fixture.cluster": STR,
    "fixture.description": STR,
    "fixture.synthetic": BOOL,
    "genesis.path": STR,
    "genesis.sha256": STR,
    "genesis.size_bytes": INT,
    "genesis.hash_base58": STR,
    "wrapper.program_id": STR,
    "wrapper.account_address": STR,
    "wrapper.elf_path": STR,
    "wrapper.elf_sha256": STR,
    "wrapper.elf_size_bytes": INT,
    "wrapper.embedded.path": STR,
    "wrapper.embedded.offset": INT,
    "wrapper.embedded.length": INT,
    "transition.commitment": STR,
    "transition.slot": INT,
    "transition.signature": STR,
    "transition.pre.account": STR,
    "transition.pre.path": STR,
    "transition.pre.sha256": STR,
    "transition.pre.size_bytes": INT,
    "transition.post.account": STR,
    "transition.post.path": STR,
    "transition.post.sha256": STR,
    "transition.post.size_bytes": INT,
    "restart.status": STR,
    "restart.method": STR,
    "restart.account": NULLABLE_STR,
    "restart.path": NULLABLE_STR,
    "restart.sha256": NULLABLE_STR,
    "restart.size_bytes": NULLABLE_INT,
    "restart.process_boundary.prior_exit_code": NULLABLE_INT,
    "restart.process_boundary.fresh_process": BOOL,
    "claims.persisted_across_process_restart": BOOL,
    "claims.public_network_used": BOOL,
    "claims.real_funds_used": BOOL,
    "claims.fresh_authenticated_source": BOOL,
}

CHECK_IDS = (
    "receipt.parse",
    "receipt.schema_version",
    "receipt.required_fields",
    "receipt.unknown_fields",
    "receipt.field_types",
    "fixture.cluster_localnet",
    "fixture.synthetic_disclosed",
    "paths.relative_only",
    "paths.within_fixture_root",
    "genesis.file_digest",
    "genesis.base58_hash",
    "wrapper.elf_digest",
    "wrapper.embedded_segment",
    "wrapper.embedded_unique",
    "transition.pre_digest",
    "transition.post_digest",
    "transition.state_changed",
    "transition.commitment_for_class",
    "restart.class_requirement",
    "restart.byte_equality",
    "claims.persisted_matches_class",
    "claims.no_public_network",
    "claims.no_authentication_claim",
    "not_run.complete",
    "not_run.no_overclaim",
    "artifacts.manifest_complete",
    "artifacts.digests_match",
)


class PathError(ValueError):
    """A path in the receipt does not resolve inside the fixture root."""


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def b58encode(raw: bytes) -> str:
    number = int.from_bytes(raw, "big")
    out = ""
    while number:
        number, rem = divmod(number, 58)
        out = B58_ALPHABET[rem] + out
    zeros = len(raw) - len(raw.lstrip(b"\x00"))
    return "1" * zeros + out


def canonical_json(obj) -> str:
    """The only serialization this format accepts for hashing or comparing."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def resolve_relative(root: pathlib.Path, rel) -> pathlib.Path:
    if not isinstance(rel, str) or not rel:
        raise PathError("empty or non-string path")
    pure = pathlib.PurePosixPath(rel)
    if pure.is_absolute():
        raise PathError("absolute path: %s" % rel)
    if any(part == ".." for part in pure.parts):
        raise PathError("parent traversal: %s" % rel)
    root_resolved = root.resolve()
    target = (root_resolved / pure).resolve()
    if target != root_resolved and root_resolved not in target.parents:
        raise PathError("escapes fixture root: %s" % rel)
    return target


def _lookup(receipt, dotted):
    node = receipt
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            raise KeyError(dotted)
        node = node[part]
    return node


def _type_ok(value, expected) -> bool:
    if expected is INT:
        return isinstance(value, int) and not isinstance(value, bool)
    if expected is BOOL:
        return isinstance(value, bool)
    if isinstance(expected, tuple):
        if any(option is INT for option in expected) and isinstance(value, bool):
            return False
        return isinstance(value, expected)
    return isinstance(value, expected)


def _is_sha256(value) -> bool:
    if not isinstance(value, str) or len(value) != 64:
        return False
    return all(ch in "0123456789abcdef" for ch in value)


def _read(root, rel):
    return resolve_relative(root, rel).read_bytes()


class _Checks:
    def __init__(self, root: pathlib.Path, receipt):
        self.root = root
        self.receipt = receipt if isinstance(receipt, dict) else {}
        self.results = {}
        self.blocked = None
        self.cache = {}

    # -- helpers ---------------------------------------------------------
    def bytes_at(self, rel):
        if rel not in self.cache:
            self.cache[rel] = _read(self.root, rel)
        return self.cache[rel]

    def record(self, check_id, status, detail, applicable=True):
        self.results[check_id] = {
            "id": check_id,
            "status": status,
            "detail": detail,
            "applicable": applicable,
        }

    def guard(self, check_id, fn):
        try:
            status, detail, applicable = fn()
        except PathError as exc:
            status, detail, applicable = "fail", str(exc), True
        except KeyError as exc:
            status, detail, applicable = "fail", "missing field: %s" % exc, True
        except Exception as exc:  # fail closed on anything unexpected
            status, detail, applicable = "fail", "%s: %s" % (type(exc).__name__, exc), True
        self.record(check_id, status, detail, applicable)

    # -- structural ------------------------------------------------------
    def check_parse(self):
        if not isinstance(self.receipt, dict) or not self.receipt:
            return "fail", "receipt is not a non-empty JSON object", True
        return "pass", "receipt parsed as a JSON object", True

    def check_schema(self):
        found = self.receipt.get("schema")
        if found != SCHEMA:
            return "fail", "schema is %r, expected %r" % (found, SCHEMA), True
        return "pass", "schema string matches exactly", True

    def check_required(self):
        missing = sorted(ROOT_FIELDS - set(self.receipt))
        for key, fields in FIELD_SETS.items():
            if key in TEMPLATE_KEYS:
                continue
            try:
                node = _lookup(self.receipt, key)
            except KeyError:
                missing.append(key)
                continue
            if isinstance(node, dict):
                for field in sorted(fields - set(node)):
                    missing.append("%s.%s" % (key, field))
        if "artifacts" in self.receipt and isinstance(self.receipt["artifacts"], list):
            for index, entry in enumerate(self.receipt["artifacts"]):
                if not isinstance(entry, dict):
                    missing.append("artifacts[%d]" % index)
                    continue
                for field in sorted(FIELD_SETS["artifacts[]"] - set(entry)):
                    missing.append("artifacts[%d].%s" % (index, field))
        if missing:
            return "fail", "missing: " + ", ".join(missing), True
        return "pass", "every required field is present", True

    def check_unknown(self):
        extra = sorted(set(self.receipt) - ROOT_FIELDS)
        for key, fields in FIELD_SETS.items():
            if key in TEMPLATE_KEYS:
                continue
            try:
                node = _lookup(self.receipt, key)
            except KeyError:
                continue
            if isinstance(node, dict):
                for field in sorted(set(node) - fields):
                    extra.append("%s.%s" % (key, field))
        artifacts = self.receipt.get("artifacts")
        if isinstance(artifacts, list):
            for index, entry in enumerate(artifacts):
                if isinstance(entry, dict):
                    for field in sorted(set(entry) - FIELD_SETS["artifacts[]"]):
                        extra.append("artifacts[%d].%s" % (index, field))
        if extra:
            return "fail", "unknown: " + ", ".join(extra), True
        return "pass", "closed field set: no unknown fields at any level", True

    def check_types(self):
        wrong = []
        for dotted, expected in TYPES.items():
            try:
                value = _lookup(self.receipt, dotted)
            except KeyError:
                continue
            if not _type_ok(value, expected):
                wrong.append("%s (%s)" % (dotted, type(value).__name__))
        not_run = self.receipt.get("not_run")
        if isinstance(not_run, dict):
            for key, entry in not_run.items():
                if not isinstance(entry, dict):
                    wrong.append("not_run.%s (not an object)" % key)
                    continue
                for field in ("status", "reason"):
                    if not isinstance(entry.get(field), str):
                        wrong.append("not_run.%s.%s (not a string)" % (key, field))
        if wrong:
            return "fail", "wrong types: " + ", ".join(sorted(wrong)), True
        return "pass", "every field has the type the schema fixes", True

    def check_cluster(self):
        cluster = _lookup(self.receipt, "fixture.cluster")
        if cluster != "localnet":
            return "fail", "cluster is %r; this format only describes localnet fixtures" % (cluster,), True
        return "pass", "cluster is localnet", True

    def check_synthetic(self):
        synthetic = _lookup(self.receipt, "fixture.synthetic")
        if synthetic is not True:
            return (
                "fail",
                "fixture.synthetic is not true; this format carries synthetic fixtures only",
                True,
            )
        return "pass", "fixture declared synthetic", True

    # -- paths -----------------------------------------------------------
    def _paths(self):
        paths = [
            ("genesis.path", _lookup(self.receipt, "genesis.path")),
            ("wrapper.elf_path", _lookup(self.receipt, "wrapper.elf_path")),
            ("wrapper.embedded.path", _lookup(self.receipt, "wrapper.embedded.path")),
            ("transition.pre.path", _lookup(self.receipt, "transition.pre.path")),
            ("transition.post.path", _lookup(self.receipt, "transition.post.path")),
        ]
        restart = _lookup(self.receipt, "restart")
        if restart.get("status") == "observed":
            paths.append(("restart.path", restart.get("path")))
        for index, entry in enumerate(_lookup(self.receipt, "artifacts")):
            paths.append(("artifacts[%d].path" % index, entry.get("path")))
        return paths

    def check_relative(self):
        bad = []
        for label, rel in self._paths():
            try:
                resolve_relative(self.root, rel)
            except PathError as exc:
                bad.append("%s: %s" % (label, exc))
        if bad:
            return "fail", "; ".join(bad), True
        return "pass", "every path is relative and free of parent traversal", True

    def check_within_root(self):
        bad = []
        for label, rel in self._paths():
            try:
                resolve_relative(self.root, rel)
            except PathError as exc:
                bad.append("%s: %s" % (label, exc))
                continue
            except Exception as exc:
                bad.append("%s: %s" % (label, exc))
                continue
            if not resolve_relative(self.root, rel).exists():
                bad.append("%s: no bytes behind %s" % (label, rel))
        if bad:
            return "fail", "; ".join(bad), True
        return "pass", "every referenced path resolves to bytes inside the fixture root", True

    # -- digests ---------------------------------------------------------
    def check_genesis_digest(self):
        genesis = _lookup(self.receipt, "genesis")
        data = self.bytes_at(genesis["path"])
        if sha256_hex(data) != genesis["sha256"]:
            return "fail", "genesis sha256 does not match the bytes at %s" % genesis["path"], True
        if len(data) != genesis["size_bytes"]:
            return (
                "fail",
                "genesis size is %d bytes, receipt claims %d" % (len(data), genesis["size_bytes"]),
                True,
            )
        return "pass", "genesis bytes match the claimed sha256 and size", True

    def check_genesis_base58(self):
        genesis = _lookup(self.receipt, "genesis")
        data = self.bytes_at(genesis["path"])
        derived = b58encode(hashlib.sha256(data).digest())
        if derived != genesis["hash_base58"]:
            return (
                "fail",
                "base58 genesis hash recomputes to %s, receipt claims %s"
                % (derived, genesis["hash_base58"]),
                True,
            )
        return "pass", "base58 genesis hash recomputes from the genesis bytes", True

    def check_wrapper_digest(self):
        wrapper = _lookup(self.receipt, "wrapper")
        data = self.bytes_at(wrapper["elf_path"])
        if sha256_hex(data) != wrapper["elf_sha256"]:
            return "fail", "wrapper ELF sha256 does not match %s" % wrapper["elf_path"], True
        if len(data) != wrapper["elf_size_bytes"]:
            return (
                "fail",
                "wrapper size is %d bytes, receipt claims %d"
                % (len(data), wrapper["elf_size_bytes"]),
                True,
            )
        return "pass", "wrapper ELF bytes match the claimed sha256 and size", True

    def check_embedded_segment(self):
        wrapper = _lookup(self.receipt, "wrapper")
        embedded = wrapper["embedded"]
        genesis = self.bytes_at(embedded["path"])
        offset, length = embedded["offset"], embedded["length"]
        if offset < 0 or length <= 0 or offset + length > len(genesis):
            return "fail", "embedded segment lies outside the genesis bytes", True
        segment = genesis[offset : offset + length]
        if sha256_hex(segment) != wrapper["elf_sha256"]:
            return (
                "fail",
                "genesis segment at offset %d does not hash to the claimed wrapper ELF"
                % offset,
                True,
            )
        if length != wrapper["elf_size_bytes"]:
            return "fail", "embedded length and claimed ELF size disagree", True
        return "pass", "wrapper identity is the segment embedded in the genesis bytes", True

    def check_embedded_unique(self):
        wrapper = _lookup(self.receipt, "wrapper")
        embedded = wrapper["embedded"]
        genesis = self.bytes_at(embedded["path"])
        length = embedded["length"]
        segment = genesis[embedded["offset"] : embedded["offset"] + length]
        first = genesis.find(segment)
        second = genesis.find(segment, first + 1) if first >= 0 else -1
        if first < 0:
            return "fail", "claimed segment does not occur in the genesis bytes", True
        if second >= 0:
            return (
                "fail",
                "claimed segment occurs more than once (offsets %d and %d)" % (first, second),
                True,
            )
        if first != embedded["offset"]:
            return (
                "fail",
                "segment first occurs at offset %d, receipt claims %d" % (first, embedded["offset"]),
                True,
            )
        return "pass", "the wrapper segment occurs exactly once, at the claimed offset", True

    def _state_check(self, side):
        entry = _lookup(self.receipt, "transition.%s" % side)
        data = self.bytes_at(entry["path"])
        if sha256_hex(data) != entry["sha256"]:
            return "fail", "%s-state sha256 does not match %s" % (side, entry["path"]), True
        if len(data) != entry["size_bytes"]:
            return (
                "fail",
                "%s-state is %d bytes, receipt claims %d" % (side, len(data), entry["size_bytes"]),
                True,
            )
        return "pass", "%s-state bytes match the claimed digest" % side, True

    def check_pre_digest(self):
        return self._state_check("pre")

    def check_post_digest(self):
        return self._state_check("post")

    def check_state_changed(self):
        pre = _lookup(self.receipt, "transition.pre")
        post = _lookup(self.receipt, "transition.post")
        if pre["sha256"] == post["sha256"]:
            return "fail", "pre and post digests are equal; no transition is recorded", True
        if pre["account"] != post["account"]:
            return "fail", "pre and post describe different accounts", True
        return "pass", "one account changed across the recorded transition", True

    def check_commitment(self):
        commitment = _lookup(self.receipt, "transition.commitment")
        evidence_class = self.receipt.get("evidence_class")
        if evidence_class == CLASS_PERSISTENCE:
            if commitment != "finalized":
                return "fail", "persistence receipts must record a finalized slot", True
            return "pass", "transition recorded at finalized commitment", True
        if evidence_class == CLASS_SIMULATION:
            if commitment not in ("simulated", "finalized"):
                return (
                    "fail",
                    "simulation receipts record 'simulated' (or the finalized slot they observed)",
                    True,
                )
            return "pass", "simulation class accepts a simulated or observed commitment", True
        return "fail", "evidence_class is %r, not one of %s" % (evidence_class, list(CLASSES)), True

    # -- class semantics -------------------------------------------------
    def check_restart_class(self):
        evidence_class = self.receipt.get("evidence_class")
        restart = _lookup(self.receipt, "restart")
        status = restart["status"]
        if evidence_class == CLASS_PERSISTENCE:
            if status != "observed":
                return (
                    "fail",
                    "persistence_restart requires restart.status 'observed', found %r" % (status,),
                    True,
                )
            if restart["method"] != "clean_process_restart":
                return "fail", "restart.method must be clean_process_restart", True
            if restart["process_boundary"]["fresh_process"] is not True:
                return "fail", "restart must record a fresh process after the prior exit", True
            return "pass", "persistence receipt records a clean process restart", True
        if evidence_class == CLASS_SIMULATION:
            if status != "not_run":
                return (
                    "fail",
                    "simulation_transition must record restart.status 'not_run', found %r" % (status,),
                    True,
                )
            return "pass", "simulation receipt records no restart, as the class requires", True
        return "fail", "evidence_class is not one of %s" % (list(CLASSES),), True

    def check_restart_equality(self):
        evidence_class = self.receipt.get("evidence_class")
        restart = _lookup(self.receipt, "restart")
        post = _lookup(self.receipt, "transition.post")
        if evidence_class != CLASS_PERSISTENCE:
            return (
                "pass",
                "not applicable: simulation_transition carries no restarted state",
                False,
            )
        if restart["status"] != "observed":
            return "fail", "no restarted state to compare; persistence is claimed without it", True
        if restart["account"] != post["account"]:
            return "fail", "restarted state is a different account from the post-state", True
        data = self.bytes_at(restart["path"])
        if sha256_hex(data) != restart["sha256"]:
            return "fail", "restarted-state sha256 does not match %s" % restart["path"], True
        if restart["sha256"] != post["sha256"]:
            return (
                "fail",
                "restarted state differs from the finalized post-state (%s vs %s)"
                % (restart["sha256"][:12], post["sha256"][:12]),
                True,
            )
        if len(data) != restart["size_bytes"]:
            return "fail", "restarted-state size does not match the receipt", True
        return "pass", "restarted state is byte-identical to the finalized post-state", True

    def check_persisted_claim(self):
        evidence_class = self.receipt.get("evidence_class")
        claims = _lookup(self.receipt, "claims")
        claimed = claims["persisted_across_process_restart"]
        if evidence_class == CLASS_PERSISTENCE:
            if claimed is not True:
                return "fail", "persistence receipt does not claim persistence", True
            return "pass", "persistence claim is present and the restart check supports it", True
        if evidence_class == CLASS_SIMULATION:
            if claimed is not False:
                return (
                    "fail",
                    "a simulation_transition cannot claim persistence across a restart",
                    True,
                )
            return "pass", "simulation receipt claims no persistence", True
        return "fail", "evidence_class is not one of %s" % (list(CLASSES),), True

    def check_no_public_network(self):
        claims = _lookup(self.receipt, "claims")
        if claims["public_network_used"] is not False:
            return "fail", "receipt records a public network; this format is localnet-only", True
        if claims["real_funds_used"] is not False:
            return "fail", "receipt records real funds; this format carries no funds", True
        return "pass", "no public network and no funds are recorded", True

    def check_no_auth_claim(self):
        claims = _lookup(self.receipt, "claims")
        if claims["fresh_authenticated_source"] is not False:
            return (
                "fail",
                "fresh authenticated source delivery is outside this format; record it in not_run",
                True,
            )
        return "pass", "no authenticated-source claim is made", True

    # -- not_run ---------------------------------------------------------
    def check_not_run_complete(self):
        not_run = _lookup(self.receipt, "not_run")
        missing = [key for key in NOT_RUN_KEYS if key not in not_run]
        if missing:
            return "fail", "not_run is missing: " + ", ".join(sorted(missing)), True
        wrong = [
            key
            for key in NOT_RUN_KEYS
            if not isinstance(not_run.get(key), dict) or not_run[key].get("status") != "not_run"
        ]
        if wrong:
            return "fail", "not_run entries not marked not_run: " + ", ".join(sorted(wrong)), True
        empty = [key for key in NOT_RUN_KEYS if not str(not_run[key].get("reason", "")).strip()]
        if empty:
            return "fail", "not_run entries without a reason: " + ", ".join(sorted(empty)), True
        return "pass", "all %d not-run fields are present with a reason" % len(NOT_RUN_KEYS), True

    def check_not_run_overclaim(self):
        not_run = _lookup(self.receipt, "not_run")
        overclaimed = sorted(
            key
            for key, entry in not_run.items()
            if isinstance(entry, dict) and entry.get("status") not in (None, "not_run")
        )
        if overclaimed:
            return (
                "fail",
                "not-run fields upgraded without evidence: " + ", ".join(overclaimed),
                True,
            )
        return "pass", "no not-run field is upgraded to a verified claim", True

    # -- artifacts -------------------------------------------------------
    def check_artifacts_complete(self):
        artifacts = _lookup(self.receipt, "artifacts")
        listed = {entry["path"] for entry in artifacts}
        required = {
            _lookup(self.receipt, "genesis.path"),
            _lookup(self.receipt, "wrapper.elf_path"),
            _lookup(self.receipt, "transition.pre.path"),
            _lookup(self.receipt, "transition.post.path"),
        }
        restart = _lookup(self.receipt, "restart")
        if restart["status"] == "observed":
            required.add(restart["path"])
        missing = sorted(required - listed)
        if missing:
            return "fail", "artifacts does not list: " + ", ".join(missing), True
        duplicates = len(artifacts) - len(listed)
        if duplicates:
            return "fail", "artifacts lists %d duplicate path(s)" % duplicates, True
        return "pass", "every digest-bearing path is listed once in artifacts", True

    def check_artifacts_digests(self):
        artifacts = _lookup(self.receipt, "artifacts")
        bad = []
        for entry in artifacts:
            try:
                data = self.bytes_at(entry["path"])
            except PathError as exc:
                bad.append("%s: %s" % (entry.get("path"), exc))
                continue
            if sha256_hex(data) != entry["sha256"]:
                bad.append("%s: sha256 mismatch" % entry["path"])
            elif len(data) != entry["size_bytes"]:
                bad.append("%s: size mismatch" % entry["path"])
        if bad:
            return "fail", "; ".join(sorted(bad)), True
        return "pass", "all %d artifact digests recompute" % len(artifacts), True


def validate(fixture_root, receipt) -> dict:
    """Validate one receipt against the bytes in fixture_root. Deterministic."""
    root = pathlib.Path(fixture_root)
    checks = _Checks(root, receipt)
    order = [
        ("receipt.parse", checks.check_parse),
        ("receipt.schema_version", checks.check_schema),
        ("receipt.required_fields", checks.check_required),
        ("receipt.unknown_fields", checks.check_unknown),
        ("receipt.field_types", checks.check_types),
        ("fixture.cluster_localnet", checks.check_cluster),
        ("fixture.synthetic_disclosed", checks.check_synthetic),
        ("paths.relative_only", checks.check_relative),
        ("paths.within_fixture_root", checks.check_within_root),
        ("genesis.file_digest", checks.check_genesis_digest),
        ("genesis.base58_hash", checks.check_genesis_base58),
        ("wrapper.elf_digest", checks.check_wrapper_digest),
        ("wrapper.embedded_segment", checks.check_embedded_segment),
        ("wrapper.embedded_unique", checks.check_embedded_unique),
        ("transition.pre_digest", checks.check_pre_digest),
        ("transition.post_digest", checks.check_post_digest),
        ("transition.state_changed", checks.check_state_changed),
        ("transition.commitment_for_class", checks.check_commitment),
        ("restart.class_requirement", checks.check_restart_class),
        ("restart.byte_equality", checks.check_restart_equality),
        ("claims.persisted_matches_class", checks.check_persisted_claim),
        ("claims.no_public_network", checks.check_no_public_network),
        ("claims.no_authentication_claim", checks.check_no_auth_claim),
        ("not_run.complete", checks.check_not_run_complete),
        ("not_run.no_overclaim", checks.check_not_run_overclaim),
        ("artifacts.manifest_complete", checks.check_artifacts_complete),
        ("artifacts.digests_match", checks.check_artifacts_digests),
    ]

    structural_ok = True
    for check_id, fn in order:
        if check_id in ("receipt.parse", "receipt.schema_version"):
            checks.guard(check_id, fn)
        elif not structural_ok:
            checks.record(
                check_id,
                "not_run",
                "blocked by an earlier structural check",
                True,
            )
        else:
            checks.guard(check_id, fn)
        if check_id in ("receipt.parse", "receipt.schema_version", "receipt.required_fields",
                        "receipt.unknown_fields", "receipt.field_types"):
            if checks.results[check_id]["status"] != "pass":
                structural_ok = False

    results = [checks.results[check_id] for check_id, _ in order]
    counts = {
        "checks": len(results),
        "pass": sum(1 for r in results if r["status"] == "pass"),
        "fail": sum(1 for r in results if r["status"] == "fail"),
        "not_run": sum(1 for r in results if r["status"] == "not_run"),
        "not_applicable": sum(1 for r in results if not r["applicable"]),
    }
    verdict = "accept" if counts["fail"] == 0 and counts["not_run"] == 0 else "reject"
    receipt_id = receipt.get("receipt_id") if isinstance(receipt, dict) else None
    evidence_class = receipt.get("evidence_class") if isinstance(receipt, dict) else None
    return {
        "schema": SCHEMA,
        "receipt_id": receipt_id,
        "evidence_class": evidence_class,
        "verdict": verdict,
        "counts": counts,
        "failed_checks": [r["id"] for r in results if r["status"] == "fail"],
        "not_run_checks": [r["id"] for r in results if r["status"] == "not_run"],
        "checks": results,
    }
