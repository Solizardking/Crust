"""aristotle-agent integration: Crust prover intake over Aristotle.

`Solizardking/aristotle-agent` (the "Son of Anton" operator agent for
Harmonic's Aristotle platform) is Crust's prover-intake backend. This
module is the adapter between the two repos' native record shapes:

- OUT: a Crust proof request (``crust/proof-request/v1``) plus the
  Lean model source becomes an aristotle-agent *bundle*: a directory with
  the model file, a ``SPEC.md`` whose properties use aristotle-agent's
  canonical parseable shape (``- **R-n `name`**: statement``), a
  ``PROMPT.txt``, and a ``manifest.json`` carrying the bundle content hash
  computed exactly the way ``aristotle_api/bundles.py`` computes it
  (sha256 over ``path NUL sha256(file bytes)`` per file, in sorted order).
- IN: an aristotle-agent run result (task status + the properties table,
  in the shape ``aristotle_solana.agent.properties`` returns) becomes a
  Crust kernel-check evidence record
  (``crust/kernel-check-evidence/v1``) wrapped in an intake-result
  record that carries the backend attribution, the verbatim backend
  result, and the claim caveats.

Verdict law (inherited from aristotle-agent's ``aristotle_api/verdicts.py``
and enforced here): only a property whose status is PROVED on a task whose
final status is COMPLETE counts as checked. A task that ended
OUT_OF_BUDGET or COMPLETE_WITH_ERRORS has NO verdict, whatever any single
property row says; an UNRESOLVED or missing property is no verdict either.
In those cases this adapter raises :class:`NoVerdictError` instead of
minting evidence. A supplied status flag is never accepted as evidence:
evidence is built only from a backend result obtained through a backend
object, and its ``log_sha256`` binds the canonical bytes of that verbatim
result.

Backends: :class:`StubAristotleBackend` is deterministic and offline (the
only backend used in tests; it never contacts Harmonic and spends no
credits). :class:`CliAristotleBackend` shells out to aristotle-agent's
``clawd-aristotle`` CLI, but submission is hard-gated: it raises unless
``CRUST_ARISTOTLE_LIVE=1`` is set in the environment, which an operator
sets only under aristotle-agent's own per-project disclosure approval.
This module never answers Aristotle's clarifying questions, never buys
credits, and never continues a run.

Caveat carried in every intake result: an Aristotle verdict is a
HOST-BUILD verdict. Aristotle compiles the submitted source into a Lean
model under Harmonic's toolchain and checks that model; it has no
Solana/SBF target, and its verdict is not independently replayable from
the record alone. It establishes nothing about deployed bytecode.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from conformance.proof_request import (
    ProofRequestError, record_kernel_check, validate_proof_request)

ARISTOTLE_AGENT_REPO = "Solizardking/aristotle-agent"
ARISTOTLE_AGENT_COMMIT = "17a9db35aed7b212ccf55c51a8b5f1bb0914bf31"
INTAKE_RESULT_SCHEMA = "crust/aristotle-intake-result/v1"
BUNDLE_MANIFEST_SCHEMA = "crust/aristotle-bundle/v1"
CHECKER_NAME = "lean"
CHECKER_VERSION = "4.36.0"  # pinned by lean-toolchain: leanprover/lean4:v4.36.0

PARTIAL_TASK_STATUSES = {"COMPLETE_WITH_ERRORS", "OUT_OF_BUDGET"}
_PROPERTY_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_\-]*")
_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"PRIVATE KEY"),
    re.compile(r"\bmnemonic\b", re.IGNORECASE),
    re.compile(r"\bseed phrase\b", re.IGNORECASE),
    re.compile(r"api_key\s*=\s*['\"][^'\"]+['\"]", re.IGNORECASE),
)

HOST_ONLY_CAVEAT = ("Aristotle verdict - host-only - not independently "
                    "replayable: the verdict covers the submitted source "
                    "under Harmonic's compiler semantics, checked on "
                    "Harmonic's hosted Lean model")
NO_SBF_CAVEAT = ("Aristotle has no Solana/SBF target: this verdict says "
                 "nothing about deployed bytecode or on-chain execution")
CORRESPONDENCE_CAVEAT = ("Correspondence between the Crust Python "
                         "interpreter and the Lean model is not proved; "
                         "the verdict is about the Lean model only")
AXIOM_CAVEAT = ("The backend result carries no Crust-side axiom audit; "
                "run the pinned local Lean check (docs/receipt-conformance.md) "
                "for the axiom list")


class NoVerdictError(Exception):
    """The backend run produced no verdict; no evidence may be minted."""

    def __init__(self, task_status, property_status, detail):
        self.task_status = task_status
        self.property_status = property_status
        super().__init__(detail)


def build_proof_request(request_id, theorem, model_module, source_bytes,
                        artifact_bytes):
    """Build (and validate) a proof-request record for a Lean model."""
    request = {
        "schema": "crust/proof-request/v1",
        "request_id": request_id,
        "theorem": theorem,
        "model_module": model_module,
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "artifact_sha256": hashlib.sha256(artifact_bytes).hexdigest(),
        "checker": CHECKER_NAME,
        "checker_version": CHECKER_VERSION,
    }
    return validate_proof_request(request)


def property_name(theorem):
    """The aristotle-agent SPEC property name for a Crust theorem.

    aristotle-agent's spec parser accepts names matching
    [A-Za-z][A-Za-z0-9_-]*, so the property name is the theorem's last
    dotted segment; the full theorem name stays in the statement text and
    in the bundle manifest.
    """
    name = theorem.rsplit(".", 1)[-1]
    if not _PROPERTY_NAME.fullmatch(name):
        raise ProofRequestError(
            f"theorem {theorem!r}: last segment {name!r} is not a valid "
            "aristotle-agent property name")
    return name


def bundle_content_hash(files):
    """sha256 over the bundle, computed as aristotle_api/bundles.py does."""
    h = hashlib.sha256()
    for path in sorted(files):
        h.update(path.encode() + b"\0")
        h.update(hashlib.sha256(files[path]).digest())
    return h.hexdigest()


def _secret_scan(files):
    for path, data in files.items():
        text = data.decode("utf-8", errors="ignore")
        for pattern in _SECRET_PATTERNS:
            if pattern.search(text):
                raise ProofRequestError(
                    f"bundle file {path}: secret scan hit "
                    f"({pattern.pattern!r}); refusing to stage the bundle")


def write_bundle(request, source_text, dest):
    """Stage an aristotle-agent bundle for a proof request; return manifest.

    ``dest`` is created if needed. The bundle is staged locally only;
    nothing is uploaded by this function.
    """
    validate_proof_request(request)
    prop = property_name(request["theorem"])
    module_file = Path(request["model_module"]).name
    if not module_file.endswith(".lean"):
        raise ProofRequestError("model_module must name a .lean source file")
    spec = (
        f"# Crust proof request {request['request_id']}\n\n"
        f"- **R-1 `{prop}`**: Prove the theorem `{request['theorem']}` in "
        f"`{request['model_module']}` exactly as stated. Do not change any "
        f"statement. Source sha256 {request['source_sha256']}; artifact "
        f"sha256 {request['artifact_sha256']}; checker "
        f"{request['checker']} {request['checker_version']}.\n")
    prompt = (
        f"Verify the property listed in SPEC.md against the Lean model "
        f"source in this bundle ({module_file}). Do not change any theorem "
        f"statement. The result is read back as the final task status plus "
        f"the per-property status of `{prop}`; only a PROVED property on a "
        f"COMPLETE task counts as a verdict.\n")
    files = {
        module_file: source_text.encode(),
        "SPEC.md": spec.encode(),
        "PROMPT.txt": prompt.encode(),
    }
    _secret_scan(files)
    manifest = {
        "schema": BUNDLE_MANIFEST_SCHEMA,
        "request_id": request["request_id"],
        "theorem": request["theorem"],
        "property_name": prop,
        "model_module": request["model_module"],
        "source_sha256": request["source_sha256"],
        "artifact_sha256": request["artifact_sha256"],
        "checker": request["checker"],
        "checker_version": request["checker_version"],
        "backend": {"repo": ARISTOTLE_AGENT_REPO, "commit": ARISTOTLE_AGENT_COMMIT},
        "files": sorted(files),
        "content_hash": bundle_content_hash(files),
    }
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for path, data in files.items():
        (dest / path).write_bytes(data)
    (dest / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def _canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("ascii")


def evidence_from_result(request, result):
    """Convert an aristotle-agent run result into Crust evidence.

    ``result`` is the verbatim backend result: {"project_id", "task_status",
    "properties": [{"name", "status", ...}, ...]}. Returns the intake-result
    wrapper whose ``kernel_check_evidence`` validates against
    ``crust/kernel-check-evidence/v1``. Raises NoVerdictError when the
    run has no verdict (partial/running/failed task, or the property is
    not PROVED/REFUTED on a COMPLETE task).
    """
    validate_proof_request(request)
    prop = property_name(request["theorem"])
    task_status = str(result.get("task_status") or "UNKNOWN").upper()
    match = None
    for entry in result.get("properties") or []:
        if entry.get("name") == prop:
            match = entry
            break
    prop_status = str(match.get("status") or "UNKNOWN").upper() if match else None
    if task_status in PARTIAL_TASK_STATUSES:
        raise NoVerdictError(
            task_status, prop_status,
            f"task ended {task_status}: aristotle-agent records this as "
            "'no verdict / partial', whatever the property rows say")
    if task_status != "COMPLETE":
        raise NoVerdictError(
            task_status, prop_status,
            f"task status {task_status!r} is not a final verdict")
    if prop_status not in ("PROVED", "REFUTED"):
        raise NoVerdictError(
            task_status, prop_status,
            f"property {prop!r} status {prop_status!r} is not a verdict; "
            "only PROVED or REFUTED on a COMPLETE task counts")
    # The evidence outcome is derived from the backend's final verdict by
    # the same exit-code derivation as a local checker run: 0 when the
    # checker accepted the statement (PROVED), 1 when it rejected it with
    # a counterexample (REFUTED). The verbatim result is bound into the
    # evidence as the checker log.
    exit_code = 0 if prop_status == "PROVED" else 1
    evidence = record_kernel_check(
        request, checker_exit_code=exit_code, axioms=[],
        log_bytes=_canonical_json(result))
    return {
        "schema": INTAKE_RESULT_SCHEMA,
        "request_id": request["request_id"],
        "backend": {
            "name": "aristotle-agent",
            "repo": ARISTOTLE_AGENT_REPO,
            "commit": ARISTOTLE_AGENT_COMMIT,
            "platform": "harmonic-aristotle",
            "project_id": result.get("project_id"),
            "task_status": task_status,
            "property": match,
        },
        "kernel_check_evidence": evidence,
        "caveats": [HOST_ONLY_CAVEAT, NO_SBF_CAVEAT, CORRESPONDENCE_CAVEAT,
                    AXIOM_CAVEAT],
    }


class StubAristotleBackend:
    """Deterministic offline backend mirroring aristotle-agent's mock mode.

    ``outcomes`` maps a property name to (task_status, property_status);
    the default outcome is a COMPLETE task with an UNRESOLVED property,
    i.e. no verdict. No network, no Harmonic, no credits.
    """

    def __init__(self, outcomes=None):
        self.outcomes = dict(outcomes or {})
        self.submitted = []

    def submit(self, bundle_dir, prompt, name):
        manifest = json.loads((Path(bundle_dir) / "manifest.json").read_text())
        self.submitted.append({"bundle_dir": str(bundle_dir), "name": name,
                               "content_hash": manifest["content_hash"]})
        return {"project_id": "stub-project-0001", "task_id": "stub-task-0001"}

    def result(self, project_id, manifest):
        prop = manifest["property_name"]
        task_status, prop_status = self.outcomes.get(
            prop, ("COMPLETE", "UNRESOLVED"))
        return {
            "project_id": project_id,
            "task_status": task_status,
            "properties": [{
                "name": prop, "status": prop_status,
                "evidence": "STUB", "why": "deterministic stub outcome",
                "source": f"{manifest['model_module']}:1", "artifacts": [],
            }],
        }


class CliAristotleBackend:
    """Backend that invokes aristotle-agent's ``clawd-aristotle`` CLI.

    Submission (``verify``) spends Harmonic credits through aristotlelib,
    so it is hard-gated: without ``CRUST_ARISTOTLE_LIVE=1`` in the
    environment, :meth:`submit` raises and nothing is invoked. The
    operator sets that flag only under aristotle-agent's per-project
    disclosure approval. Property reads (``props``) spend nothing.
    """

    def __init__(self, executable="clawd-aristotle", runner=None, environ=None):
        self.executable = executable
        self.runner = runner or self._default_runner
        self.environ = os.environ if environ is None else environ
        self._task_status = {}

    @staticmethod
    def _default_runner(cmd):
        completed = subprocess.run(cmd, capture_output=True, text=True,
                                   timeout=3600)
        return completed.returncode, completed.stdout, completed.stderr

    def submit(self, bundle_dir, prompt, name):
        if self.environ.get("CRUST_ARISTOTLE_LIVE") != "1":
            raise RuntimeError(
                "live Aristotle submission is disabled in the Crust "
                "conformance lane: set CRUST_ARISTOTLE_LIVE=1 only "
                "under aristotle-agent's per-project disclosure approval. "
                "Nothing was submitted and no credits were spent.")
        rc, out, err = self.runner([self.executable, "verify", str(bundle_dir)])
        if rc != 0:
            raise RuntimeError(f"clawd-aristotle verify failed (exit {rc}): "
                               f"{(err or out).strip()[:500]}")
        task = re.search(r"task:\s*(\S+)\s+project:\s*(\S+)", out)
        if not task:
            raise RuntimeError("could not parse the clawd-aristotle verify "
                               "report; no result was recorded")
        task_status, project_id = task.group(1), task.group(2)
        self._task_status[project_id] = task_status
        return {"project_id": project_id, "task_status": task_status,
                "properties": _parse_property_table(out)}

    def result(self, project_id, manifest):
        if project_id in self._task_status:
            rc, out, _ = self.runner([self.executable, "props", project_id])
            properties = _parse_property_table(out) if rc == 0 else []
            return {"project_id": project_id,
                    "task_status": self._task_status[project_id],
                    "properties": properties}
        rc, out, err = self.runner([self.executable, "props", project_id])
        if rc != 0:
            raise RuntimeError(f"clawd-aristotle props failed (exit {rc}): "
                               f"{(err or out).strip()[:500]}")
        # `props` alone carries no task status, so no verdict can be
        # derived from it; evidence_from_result will refuse.
        return {"project_id": project_id, "task_status": "",
                "properties": _parse_property_table(out)}


def _parse_property_table(text):
    """Parse the `clawd-aristotle` property table (STATUS<spaces>NAME)."""
    properties = []
    for line in text.splitlines():
        match = re.match(r"^(PROVED|REFUTED|UNRESOLVED|IN_PROGRESS|REMOVED|"
                         r"FAILED)\s+(\S+)\s*$", line.strip())
        if match:
            status = match.group(1)
            if status == "FAILED":  # aristotle-agent labels FAILED as UNRESOLVED
                status = "UNRESOLVED"
            properties.append({"name": match.group(2), "status": status,
                               "evidence": None, "why": None,
                               "source": None, "artifacts": []})
    return properties


def run_intake(request, source_text, backend, bundle_dir):
    """Full intake pass: stage bundle -> submit -> convert the result.

    Returns (manifest, intake_result). Raises NoVerdictError when the
    backend run has no verdict; the staged bundle and the submission
    record remain available to the caller in that case.
    """
    manifest = write_bundle(request, source_text, bundle_dir)
    prompt = (Path(bundle_dir) / "PROMPT.txt").read_text()
    submission = backend.submit(bundle_dir, prompt,
                                f"crust/{request['request_id']}")
    result = backend.result(submission["project_id"], manifest)
    return manifest, evidence_from_result(request, result)
