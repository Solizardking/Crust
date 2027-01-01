"""Bounded public evidence discovery; never executes a proof or accepts a path/URL."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_ARTIFACT_BYTES = 2_000_000
SHA256 = re.compile(r"[0-9a-f]{64}")

# IDs, paths and evidence types are server-owned; never read arbitrary caller paths.
# These files exist on the main revision. Their contents are not proof verdicts from this call.
ARTIFACTS = {
    "program-proofs": ("verification", "verify/receipts/program-proofs.json", "recorded scoped sBPF/Z3 results"),
    "finance-proofs": ("verification", "verify/receipts/finance-proofs.json", "recorded finance opcode proof results"),
    "exact-canary-lean": ("verification", "native/ExactCanary.lean", "exact-byte theorem source; kernel check not run"),
    "once-lean": ("verification", "lean/Once.lean", "general theorem source; kernel check not run"),
    "percolator-devnet": ("perps", "research/percolator-oracle/m28/devnet.json", "recorded Devnet test-market receipt"),
    "percolator-soak": ("perps", "research/percolator-oracle/m28/soak-mainnet.json", "source observation only; no mainnet market qualification"),
    "percolator-local": ("perps", "research/percolator-oracle/m27/receipt.json", "recorded local rehearsal"),
    "amm-pool": ("amm", "site/amm-pool.json", "public Devnet test-pool manifest; not live readback"),
    "amm-research": ("amm", "site/amm-evidence.json", "local research measurements; not the Devnet pool ELF"),
    "validator-replay": ("validator", "research/cv17/block-replay-receipt.json", "scoped Agave replay; no whole-bank hash or voting"),
    "validator-voting-gate": ("validator", "research/cv17/VOTING-QUALIFICATION.md", "voting qualification requirements"),
    "lean-client": ("lean-client", "research/crust-client/receipt.json", "recorded scoped client replay"),
    "lean-client-journal": ("lean-client", "research/crust-client/journal-runner/receipt.json", "recorded scoped journal replay"),
    "agent-constitution-m0": ("agent-kit", "research/agent-kit/Constitution.lean", "theorem source; kernel check not run"),
    "agent-constitution-m1": ("agent-kit", "research/agent-kit/ConstitutionM1.lean", "theorem source; kernel check not run"),
    "agent-evidence": ("agent-kit", "research/agent-kit/m1-evidence.json", "recorded local agent-kit evidence"),
    "crust402-model": ("payments", "research/crust402/Crust402.lean", "theorem source about a payment model; kernel check not run"),
    "crust402-runs": ("payments", "research/crust402/receipt.json", "test only; simulator and Lean model compared, no payment"),
    "crust402-index": ("payments", "research/crust402/evidence.json", "test only; list of x402 evidence with what was not run"),
    "x402-release": ("payments", "native/receipts/x402-release.json", "recorded scoped release program proof and local replay; not deployed"),
    "foundry-pay-once": ("payments", "evidence/foundry/pay_once/receipt.json", "test only; one program from source to bytes, rules, model and local replay, by its author; not audited"),
    "crust402-workbench": ("payments", "evidence/foundry/crust402/workbench.json", "simulated invoice, payment and delivery; no network, no signature, no payment"),
}
COMPONENTS = ("verification", "perps", "amm", "validator", "lean-client", "agent-kit", "payments")


def artifact(artifact_id):
    if type(artifact_id) is not str or artifact_id not in ARTIFACTS:
        raise ValueError("Unknown artifact ID. Call crust_verification_catalog or crust_stack_evidence.")
    component, path, scope = ARTIFACTS[artifact_id]
    row = dict(id=artifact_id, component=component, path=path, scope=scope,
               state="unavailable", sha256=None, bytes=None, checked_proof=False)
    try:
        # Read at most the cap plus sentinel; symlinks and missing files fail closed.
        file = ROOT / path
        if file.resolve() != file or not file.is_file():
            return row
        with file.open("rb") as stream:
            raw = stream.read(MAX_ARTIFACT_BYTES + 1)
        if len(raw) > MAX_ARTIFACT_BYTES:
            return row
        row.update(state="repository_artifact", sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    except OSError:
        pass
    return row


def catalog(component=None):
    if component is not None and (type(component) is not str or component not in COMPONENTS):
        raise ValueError("Unknown component.")
    return {"schema": "crust/mcp-verification-catalog/v1", "read_only": True,
            "proof_executed": False, "artifacts": [artifact(key) for key, value in ARTIFACTS.items()
                                                   if component is None or value[0] == component],
            "source": "bundled repository files on this server; missing is unavailable",
            "limits": ["A file SHA-256 is not a proof or an audit.",
                       "Proof scope and independent reproduction are separate from artifact identity.",
                       "No upload, arbitrary code, signing, broadcast or deployment."]}


def integrity(args):
    supplied = args.get("sha256")
    if type(supplied) is not str or not SHA256.fullmatch(supplied):
        raise ValueError("sha256 must be exactly 64 lowercase hexadecimal characters.")
    row = artifact(args.get("artifact_id"))
    return {"schema": "crust/mcp-artifact-integrity/v1", "read_only": True,
            "artifact": row, "supplied_sha256": supplied,
            "status": ("unknown" if row["sha256"] is None else
                       "digest_match" if supplied == row["sha256"] else "digest_mismatch"),
            "proof_executed": False,
            "note": "Digest equality only, not authenticity, deployed-byte parity, or a proof verdict."}


def proof_lookup(args):
    digest = args.get("elf_sha256")
    if type(digest) is not str or not SHA256.fullmatch(digest):
        raise ValueError("elf_sha256 must be exactly 64 lowercase hexadecimal characters.")
    matches, unavailable = [], []
    for key, expected in (("program-proofs", "crust/program-proofs/v1"),
                          ("finance-proofs", "crust/verify-finance/v1")):
        row = artifact(key)
        if row["sha256"] is None:
            unavailable.append(key)
            continue
        try:
            with (ROOT / row["path"]).open("rb") as stream:
                raw = stream.read(MAX_ARTIFACT_BYTES + 1)
            if len(raw) > MAX_ARTIFACT_BYTES or hashlib.sha256(raw).hexdigest() != row["sha256"]:
                raise ValueError("changed receipt")
            data = json.loads(raw)
            if type(data) is not dict or data.get("schema") != expected:
                raise ValueError("unrecognized receipt")
            records = data["programs"] if key == "program-proofs" else [data]
            if not isinstance(records, list) or len(records) > 100:
                raise ValueError("unrecognized records")
            for record in records:
                if not isinstance(record, dict) or record.get("elf_sha256") != digest:
                    continue
                result = {"artifact_id": key, "receipt_sha256": row["sha256"], "scope": row["scope"],
                          "elf_bytes": record.get("elf_bytes"), "program": record.get("program"),
                          "recorded_status": record.get("status"), "claim": record.get("claim"),
                          "limits": data.get("limits", data.get("scope"))}
                if key == "finance-proofs":
                    result["recorded_opcode_results"] = [
                        {k: item.get(k) for k in ("name", "opcode", "status")}
                        for item in record.get("results", [])[:50] if isinstance(item, dict)]
                matches.append(result)
        except (OSError, ValueError, TypeError, KeyError):
            unavailable.append(key)
    return {"schema": "crust/mcp-program-proof-lookup/v1", "read_only": True, "proof_executed": False,
            "elf_sha256": digest, "status": "recorded_matches" if matches else
            "unknown" if unavailable else "no_recorded_match", "matches": matches,
            "unavailable_sources": unavailable,
            "note": "Recorded results for matching ELF digest only. Reproduce locally and review the spec/assumptions. No new proof or deployment verification."}


def workflow():
    return {"schema": "crust/mcp-verification-workflow/v1", "read_only": True,
            "status": "local_reproduction_required", "proof_executed": False,
            "profiles": [
                {"kind": "source_rules", "command": "crust program SOURCE.crust --out-dir OUT",
                 "recheck": "crust program SOURCE.crust --receipt OUT/PROGRAM.proof.json --json",
                 "scope": "bounded supported Crust programs, emitted ELF and declared rules"},
                {"kind": "exact_elf_abi", "command": "crust verify-artifact PROGRAM.so --abi PROFILE --require-proved --json",
                 "profiles": ["finance", "counter", "checked-debit", "hello"],
                 "scope": "supported ABI/spec profiles, not arbitrary Solana programs or general runtime security"},
                {"kind": "lean_kernel", "command": "lean lean/Once.lean",
                 "required_version": "4.36.0", "scope": "pinned general theorem only; no source-to-ELF correspondence implied"}],
            "studio": {"url": "https://studio.crust.trade",
                       "existing_routes": ["/api/proof-studio/run", "/api/proof-studio/check-receipt"],
                       "note": "Existing Studio proof sandbox; follow Studio access rules. MCP does not proxy these routes."},
            "tools": ["crust_targets", "crust_compile", "crust_devnet_compare",
                      "crust_verification_catalog", "crust_artifact_integrity", "crust_program_proof_lookup"],
            "requirements": ["Pin source, compiler/checker revision, ABI, ELF SHA-256 and theorem/spec.",
                             "Reproduce in a trusted offline environment; inspect assumptions and unknown/refused results.",
                             "Compare deployed bytes separately if applicable; an upgrade can replace them.",
                             "Independent review and runtime coverage are required before production qualification."]}


def stack_evidence():
    return {"schema": "crust/mcp-stack-evidence/v1", "read_only": True, "mainnet_ready": False,
            "proof_executed": False, "components": [
                {"id": "perps", "mode": "devnet_test_or_external_comparison", "tool": "crust_perps_evidence",
                 "url": "https://percolator.crust.trade"},
                {"id": "amm", "mode": "devnet_test_pool_and_distinct_local_research", "tool": "crust_amm_pool",
                 "url": "https://amm.crust.trade"},
                {"id": "observer", "mode": "rpc_observer_not_consensus", "tool": "crust_observer_status",
                 "url": "https://observer.crust.trade"},
                {"id": "validator", "mode": "scoped_replay_voting_no_go", "tool": "crust_validator_capabilities"},
                {"id": "lean-client", "mode": "scoped_local_replay"},
                {"id": "indexer", "mode": "recorded_confirmed_blocks_only", "tool": "crust_index_status",
                 "note": "A fixed capture, not a live chain and not a finality verifier."},
                {"id": "agent-kit", "mode": "local_prepare_only"},
                {"id": "verification", "mode": "local_reproduction_required", "tool": "crust_verification_workflow"},
                {"id": "launchpad", "mode": "devnet_test_only", "tool": "crust_launchpad_status",
                 "url": "https://launch.crust.trade"},
            ], "artifacts": catalog()["artifacts"], "note": "Discovery only, no live status or voting claim."}


def perps_evidence():
    # Reuse main's fixed-source, freshness-checked, metered market aggregator;
    # do not create an alternate price feed or stale-cache fallback.
    from studio import market_overview
    overview = market_overview.status()
    return {"schema": "crust/mcp-perps-evidence/v1", "read_only": True,
            "checked_at": overview["checked_at"], "mainnet_ready": False,
            "market": overview["markets"]["percolator"],
            "external_comparison": overview["markets"]["external_perps"],
            "artifacts": catalog("perps")["artifacts"], "proof_executed": False,
            "note": "Devnet test observation and distinct external comparison; never a verified trade price."}


def tools(tool):
    return [
        tool("crust_stack_evidence", "Discover the current stack components and repository artifact hashes, with test and local evidence separated."),
        tool("crust_perps_evidence", "Read the same fresh Devnet Percolator observation and separately labeled external comparison as crust_market_overview; include scoped receipts.", open_world=True),
        tool("crust_verification_catalog", "Discover repository proof, replay and theorem artifacts by fixed component; no proof execution.",
             {"component": {"type": "string", "enum": list(COMPONENTS)}}),
        tool("crust_artifact_integrity", "Compare a caller-supplied SHA-256 with a fixed repository artifact; digest match is not formal verification.",
             {"artifact_id": {"type": "string", "enum": list(ARTIFACTS)}, "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"}},
             ("artifact_id", "sha256")),
        tool("crust_program_proof_lookup", "Find recorded scope and proof results for a supplied ELF SHA-256 in fixed committed receipt sets; no checker runs.",
             {"elf_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"}}, ("elf_sha256",)),
        tool("crust_verification_workflow", "Discover local supported formal verification workflows, exact ELF/ABI profiles and existing Studio proof routes; no remote proof execution."),
    ]


def call(name, args):
    if name == "crust_verification_catalog":
        if "component" in args and args["component"] is None:
            raise ValueError("Unknown component.")
        return catalog(args.get("component"))
    if name == "crust_program_proof_lookup":
        return proof_lookup(args)
    if name == "crust_artifact_integrity":
        return integrity(args)
    if name == "crust_perps_evidence":
        return perps_evidence()
    if name == "crust_stack_evidence":
        return stack_evidence()
    if name == "crust_verification_workflow":
        return workflow()
    raise ValueError("Unknown verification tool.")
