"""Read-only MCP tools for the proof-aware stack (P5).

- Fixed upstream URLs only (allowlist), HTTPS, no redirects, byte/time/rate caps, short cache.
- No caller-supplied URL, path, clock or identity. Large integers travel as decimal strings.
- Unknown or stale is reported as unknown; no price fallback and no invented proof.
- Proof receipts are re-proved from their source; Lean checks run only on pinned repository files.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STACK_STATUS_URL = "https://crust-stack-status-production.up.railway.app/api/stack/status"
STACK_COMPONENTS_URL = "https://crust-stack-status-production.up.railway.app/api/stack/components"
ALLOWLIST = frozenset({STACK_STATUS_URL, STACK_COMPONENTS_URL})
MAX_BYTES = 512_000
TIMEOUT_SECONDS = 4
CACHE_SECONDS = 30
UPSTREAM_PER_MINUTE = 60
MAX_RECEIPT_BYTES = 65_536
LEAN_PIN = "Lean (version 4.36.0,"
U64 = (1 << 64) - 1
DECIMAL = re.compile(r"^(0|[1-9][0-9]{0,19})$")

_CACHE: dict[str, dict] = {}
_LOCK = threading.Lock()
_CALLS: list[float] = []


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _iso(ts):
    if type(ts) not in (int, float):
        return None
    try:
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OverflowError, OSError, ValueError):
        return None


def _sha_file(path: Path):
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _http(url: str):
    import urllib.request
    if url not in ALLOWLIST:
        raise ValueError("URL is not on the fixed MCP allowlist.")

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    req = urllib.request.Request(url, headers={"User-Agent": "crust-mcp", "Accept": "application/json"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=TIMEOUT_SECONDS) as resp:
        body = resp.read(MAX_BYTES + 1)
        status = getattr(resp, "status", 200)
    if len(body) > MAX_BYTES:
        raise ValueError("Upstream answer exceeds the MCP size limit.")
    return status, body


def fetch(url: str, getter=_http) -> dict:
    import urllib.error
    if url not in ALLOWLIST:
        raise ValueError("URL is not on the fixed MCP allowlist.")
    now = time.monotonic()
    with _LOCK:
        hit = _CACHE.get(url)
        if hit and now - hit["at"] < CACHE_SECONDS:
            return dict(hit["result"], cached=True)
        _CALLS[:] = [t for t in _CALLS if now - t < 60]
        if len(_CALLS) >= UPSTREAM_PER_MINUTE:
            if hit:
                return dict(hit["result"], cached=True, note="Upstream rate cap reached; last answer shown.")
            return {"ok": False, "http_status": None, "data": None, "fetched_at": _now(),
                    "error": "upstream rate cap reached", "cached": False}
        _CALLS.append(now)
    result = {"ok": False, "http_status": None, "data": None, "fetched_at": _now(), "error": None}
    try:
        status, body = getter(url)
        result["http_status"] = status
        result["sha256"] = hashlib.sha256(body).hexdigest()
        if len(body) > MAX_BYTES:
            raise ValueError("Upstream answer exceeds the MCP size limit.")
        result["data"] = json.loads(body.decode("utf-8"))
        result["ok"] = status == 200
        if status != 200:
            result["error"] = f"HTTP {status}"
    except urllib.error.HTTPError as exc:
        result.update(http_status=exc.code, error=f"HTTP {exc.code}")
    except Exception as exc:
        result["error"] = f"unreachable or invalid ({type(exc).__name__})"
    with _LOCK:
        _CACHE[url] = {"at": time.monotonic(), "result": result}
    return dict(result, cached=False)


def _components(getter=_http) -> tuple[dict, dict]:
    got = fetch(STACK_COMPONENTS_URL, getter)
    data = got["data"] if got["ok"] and isinstance(got["data"], dict) else {}
    rows = {c.get("id"): c for c in data.get("components", []) if isinstance(c, dict)} if data else {}
    return got, rows


def _component(cid: str, rows: dict) -> dict | None:
    row = rows.get(cid)
    if not row:
        return None
    return {"gate": row.get("gate"), "evidence": row.get("evidence_text"), "summary": row.get("summary"),
            "shown": [{"label": str(s.get("label"))[:60], "value": str(s.get("value"))[:120]}
                      for s in row.get("shown", []) if isinstance(s, dict)][:8],
            "missing": [str(m)[:200] for m in row.get("missing", []) if isinstance(m, str)][:8],
            "commit": row.get("commit"), "independent_review": bool(row.get("independent_review", False))}


def oracle_status(getter=_http) -> dict:
    got = fetch(STACK_STATUS_URL, getter)
    out = {"schema": "crust/mcp-oracle-status/v2", "read_only": True, "source": STACK_STATUS_URL,
           "source_pr": "https://github.com/Solizardking/Crust/pull/1292", "fetched_at": got["fetched_at"],
           "cached": got.get("cached", False), "state": "unknown", "mainnet": False, "mainnet_ready": False,
           "price": None}
    data = got["data"]
    if not got["ok"] or not isinstance(data, dict) or data.get("schema") != "crust/stack-status/v1":
        out["why"] = got["error"] or "unexpected answer from the status service"
        out["http_status"] = got["http_status"]
        return out
    market = data.get("market") if isinstance(data.get("market"), dict) else {}
    observed = market.get("observed_at")
    limit = data.get("stale_after_seconds") if type(data.get("stale_after_seconds")) in (int, float) else 60
    age = time.time() - observed if type(observed) in (int, float) else None
    stale = age is None or age > limit or age < -limit
    state = market.get("state") if market.get("state") in ("open", "stale", "refused") else "unknown"
    if stale:
        state = "unknown"
    src = market.get("source") if isinstance(market.get("source"), dict) else {}
    pif = market.get("price_in_force") if isinstance(market.get("price_in_force"), dict) else {}
    dep = data.get("deployment") if isinstance(data.get("deployment"), dict) else {}
    seen = dep.get("seen") if isinstance(dep.get("seen"), dict) else {}
    addr = market.get("addresses") if isinstance(market.get("addresses"), dict) else {}
    windows = data.get("windows") if isinstance(data.get("windows"), dict) else {}
    sampling = {}
    for name in ("1h", "24h"):
        w = windows.get(name)
        if isinstance(w, dict):
            sampling[name] = {k: w.get(k) for k in ("full", "scheduled", "sampled", "missing", "open", "stale",
                                                    "refused", "unknown", "coverage")}
    value = pif.get("value")
    out.update({
        "state": state, "upstream_state": market.get("state"), "stale": stale,
        "observed_at": _iso(observed), "reading_age_seconds": round(age) if age is not None else None,
        "stale_after_seconds": limit, "network": market.get("network"), "tokens": market.get("tokens"),
        "why": market.get("why") or ("last reading is older than the freshness limit" if stale else None),
        "price": None if stale or not isinstance(value, str) else {
            "value": value, "decimals": pif.get("decimals"), "age_seconds": market.get("price_age_seconds"),
            "age_limit_seconds": market.get("price_age_limit_seconds"), "feed": src.get("name"),
            "feed_account": src.get("account"), "confidence": src.get("confidence"),
            "confidence_note": src.get("confidence_note")},
        "program": addr.get("program"), "market": addr.get("market"),
        "program_readback": {"status": dep.get("status"), "checked_at": _iso(dep.get("checked_at")),
                             "elf_sha256": seen.get("elf_sha256"), "elf_bytes": seen.get("elf_bytes"),
                             "deployed_slot": seen.get("deployed_slot")},
        "keeper_sampling": sampling,
        "sampling_note": "One observer, readings about every 15 s at random moments; gaps between readings are not seen.",
        "service_commit": (data.get("service") or {}).get("commit") if isinstance(data.get("service"), dict) else None,
        "response_sha256": got.get("sha256"),
        "limits": [x for x in data.get("limits", []) if isinstance(x, str)][:6]
                  + ["Devnet test market with test tokens. Mainnet is a no-go."],
    })
    return out


def validator_capabilities(getter=_http) -> dict:
    got, rows = _components(getter)
    receipt_path = ROOT / "research" / "cv17" / "block-replay-receipt.json"
    receipt = None
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    replay = None
    if isinstance(receipt, dict):
        ex = receipt.get("execution", {})
        st = receipt.get("slot_72_state_agreement", {})
        claims = receipt.get("claims", {})
        replay = {"receipt": "research/cv17/block-replay-receipt.json", "sha256": _sha_file(receipt_path),
                  "blocks": receipt.get("blocks", {}).get("total_blocks"),
                  "transactions": ex.get("transactions"), "same": ex.get("same"),
                  "different": ex.get("different"), "unsupported": ex.get("unsupported"),
                  "modeled_accounts_same": st.get("modeled_scope_accounts_same"),
                  "modeled_accounts_total": st.get("modeled_scope_accounts_total"),
                  "recent_blockhashes": st.get("recent_blockhashes_count"),
                  "whole_bank_hash_computed": claims.get("whole_bank_hash_computed"),
                  "snapshot_authenticated_by_votes": claims.get("snapshot_authenticated_by_votes")}
    return {"schema": "crust/mcp-validator-capabilities/v2", "read_only": True,
            "milestone": "CV-17", "combined_pr": "https://github.com/Solizardking/Crust/pull/1295",
            "syscalls_supported": 23, "syscalls_total": 44,
            "syscalls_source": "research/cv17/syscalls_parity.py (20/44 to 23/44)",
            "scoped_block_replay": replay if replay else {"status": "unknown", "why": "receipt missing on this revision"},
            "stack_component": _component("validator", rows),
            "stack_component_source": STACK_COMPONENTS_URL, "fetched_at": got["fetched_at"],
            "not_qualified": ["whole-bank hash (seven runtime-owned accounts are not modeled)", "voting",
                              "tower/lockout and fork choice", "consensus", "public cluster operation"],
            "voting_status": "NO-GO", "mainnet": False,
            "limits": ["Scoped local replay against a private Agave 4.5.2 chain. Not consensus and not a validator claim.",
                       "No node control, votes or keys."]}


def _u64_arg(args: dict, name: str) -> int:
    v = args.get(name)
    if type(v) is not str or not DECIMAL.fullmatch(v) or int(v) > U64:
        raise ValueError(f"{name} must be a decimal string for a u64 (0 to 18446744073709551615).")
    return int(v)


def amm_quote_preview(args: dict) -> dict:
    sys.path.insert(0, str(ROOT))
    from native import draft_amm_reference as ref
    x = _u64_arg(args, "reserve_x")
    y = _u64_arg(args, "reserve_y")
    amount = _u64_arg(args, "amount_in")
    direction = args.get("direction")
    if direction not in ("x_for_y", "y_for_x"):
        raise ValueError("direction must be x_for_y or y_for_x.")
    minimum = _u64_arg(args, "min_out") if "min_out" in args else 0
    tag = ref.SWAP_X_FOR_Y if direction == "x_for_y" else ref.SWAP_Y_FOR_X
    out = {"schema": "crust/mcp-amm-quote-preview/v1", "read_only": True,
           "scope": "deterministic local integer model of the sbpf-draft-amm research program (native/draft_amm_reference.py)",
           "fixture": "local model, not a pool on any chain", "execution": False, "financial_advice": False,
           "fee": "0.3%, rounded down", "input": {"reserve_x": str(x), "reserve_y": str(y),
                                                   "amount_in": str(amount), "direction": direction,
                                                   "min_out": str(minimum)}}
    try:
        after = ref.process((ref.POOL_HEADER, x, y), (tag, amount, minimum))
        quote = ref.quote_only((ref.POOL_HEADER, x, y), tag, amount)
        out.update(status="quoted", amount_out=str(quote), reserves_after={"x": str(after[1]), "y": str(after[2])})
    except ref.Reject as exc:
        names = {ref.ERR_SLIPPAGE: "slippage: output below min_out", ref.ERR_ZERO_INPUT: "zero input",
                 ref.ERR_NO_LIQUIDITY: "no liquidity or output out of range"}
        out.update(status="refused", error_code=exc.code, reason=names.get(exc.code, "refused"), amount_out=None)
    out["model_sha256"] = _sha_file(ROOT / "native" / "draft_amm_reference.py")
    return out


def amm_evidence(getter=_http) -> dict:
    got, rows = _components(getter)
    receipts = []
    for path in sorted((ROOT / "native" / "receipts").glob("*amm*.json")):
        receipts.append({"path": path.relative_to(ROOT).as_posix(), "sha256": _sha_file(path)})
    return {"schema": "crust/mcp-amm-evidence/v1", "read_only": True,
            "stack_component": _component("amm", rows), "stack_component_source": STACK_COMPONENTS_URL,
            "fetched_at": got["fetched_at"], "receipts": receipts,
            "prs": ["https://github.com/Solizardking/Crust/pull/1258", "https://github.com/Solizardking/Crust/pull/1269"],
            "mainnet": False,
            "limits": ["Author-reported research measurements unless a receipt says otherwise.",
                       "Not a deployed AMM, not execution, not financial advice."]}


def _sandbox_check(receipt: dict, source: str) -> dict:
    from studio import sandbox
    return sandbox.run("mcp_proof_receipt", receipt, source, wall_seconds=60)


def proof_receipt(args: dict) -> dict:
    receipt, source = args.get("receipt"), args.get("source")
    if type(source) is not str or not 1 <= len(source) <= 16384:
        raise ValueError("source must be the .crust source text (1-16384 characters).")
    if type(receipt) is not dict:
        raise ValueError("receipt must be an object.")
    if len(json.dumps(receipt)) > MAX_RECEIPT_BYTES:
        raise ValueError("receipt is larger than the MCP limit.")
    if receipt.get("schema") != "crust/program-proof/v1":
        return {"schema": "crust/mcp-proof-receipt/v1", "read_only": True, "status": "refused",
                "why": "only crust/program-proof/v1 receipts are checked"}
    try:
        differences = _sandbox_check(receipt, source)
    except ImportError:
        return {"schema": "crust/mcp-proof-receipt/v1", "read_only": True, "status": "unknown",
                "why": "the checker is not available on this server"}
    except ValueError as exc:
        return {"schema": "crust/mcp-proof-receipt/v1", "read_only": True, "status": "unknown",
                "why": f"the checker did not finish: {str(exc)[:160]}"}
    return {"schema": "crust/mcp-proof-receipt/v1", "read_only": True,
            "status": "verified" if not differences else "refused", "differences": [str(d)[:200] for d in differences][:20],
            "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "receipt_elf_sha256": receipt.get("elf_sha256") if isinstance(receipt.get("elf_sha256"), str) else None,
            "checked_at": _now(),
            "note": "Re-proved from the source with Z3 in the sandbox. The receipt's own verdict is not trusted. Not a signature."}


LEAN_FILES = {
    "once": ("lean/Once.lean", None),
    "agent_kit_constitution_m0": ("research/agent-kit/Constitution.lean", None),
    "agent_kit_constitution_m1": ("research/agent-kit/ConstitutionM1.lean", None),
}


def lean_check_receipt(args: dict) -> dict:
    target = args.get("target")
    if target not in LEAN_FILES:
        raise ValueError("target must be one of: " + ", ".join(sorted(LEAN_FILES)))
    rel = LEAN_FILES[target][0]
    path = ROOT / rel
    out = {"schema": "crust/mcp-lean-check/v1", "read_only": True, "target": target, "file": rel,
           "sha256": _sha_file(path), "status": "unknown", "checked_at": _now()}
    if not path.is_file():
        out["why"] = "file missing on this revision"
        return out
    text = path.read_text(encoding="utf-8")
    if re.search(r"\b(sorry|admit|native_decide)\b|^\s*(axiom|unsafe)\b", text, re.M):
        out.update(status="refused", why="file contains sorry, admit, axiom, unsafe or native_decide")
        return out
    lean = shutil.which("lean")
    if not lean:
        out["why"] = "Lean is not installed on this server"
        return out
    try:
        version = subprocess.run([lean, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
        out["lean_version"] = version[:120]
        if not version.startswith(LEAN_PIN):
            out["why"] = "installed Lean is not the pinned 4.36.0"
            return out
        done = subprocess.run([lean, str(path)], capture_output=True, text=True, timeout=120)
    except (subprocess.TimeoutExpired, OSError):
        out["why"] = "Lean did not finish in time"
        return out
    out["exit_code"] = done.returncode
    out["status"] = "verified" if done.returncode == 0 else "failed"
    if done.returncode:
        out["why"] = (done.stdout + done.stderr)[:300]
    out["scope"] = "Kernel check of this pinned repository file only. No caller-supplied Lean code is accepted."
    return out


def agent_kit() -> dict:
    folder = ROOT / "research" / "agent-kit"
    files = ["constitution.crust", "Constitution.lean", "ConstitutionM1.lean", "SPEC.md", "SPEC-M1.md", "SPEC-M2.md",
             "m1-evidence.json", "m2-benchmarks.json", "mcp_server.py", "cli.py"]
    evidence = {}
    try:
        evidence = json.loads((folder / "m1-evidence.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    summary = (evidence.get("anton_local_bundle") or {}).get("summary") if isinstance(evidence, dict) else None
    return {"schema": "crust/mcp-agent-kit/v1", "read_only": True,
            "files": [{"path": f"research/agent-kit/{f}", "sha256": _sha_file(folder / f)} for f in files],
            "lean_theorem_summary_recorded": summary,
            "cli": ["crust agent init DIR --name NAME", "crust agent inspect DIR",
                    "crust agent propose DIR --tool TOOL --nonce N --amount A", "crust agent verify DIR",
                    "crust agent run DIR", "crust agent prepare DIR --devnet", "crust agent mcp DIR"],
            "constitution_example": (folder / "constitution.crust").read_text(encoding="utf-8")[:4096]
                                    if (folder / "constitution.crust").is_file() else None,
            "boundaries": ["Local only. prepare --devnet writes unsigned artifacts.", "No signing, sending or deployment.",
                           "Receipt hashes show integrity, not authentication."],
            "source": "https://github.com/Solizardking/Crust/tree/main/research/agent-kit"}


def tools() -> list[dict]:
    u64 = {"type": "string", "pattern": "^(0|[1-9][0-9]{0,19})$", "maxLength": 20,
           "description": "u64 as a decimal string, to keep full integer precision."}

    def tool(name, description, properties=None, required=(), open_world=False):
        return {"name": name, "description": description,
                "inputSchema": {"type": "object", "properties": properties or {}, "required": list(required),
                                "additionalProperties": False},
                "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": open_world}}

    return [
        tool("crust_amm_quote_preview", "Deterministic local integer quote for the draft AMM research model. Preview only: not execution, not a pool on chain, not financial advice.",
             {"reserve_x": u64, "reserve_y": u64, "amount_in": u64, "min_out": u64,
              "direction": {"type": "string", "enum": ["x_for_y", "y_for_x"]}},
             ("reserve_x", "reserve_y", "amount_in", "direction")),
        tool("crust_amm_evidence", "Read-only AMM research evidence: status component, committed receipt hashes and limits.", {}, open_world=True),
        tool("crust_proof_receipt", "Re-prove a crust/program-proof/v1 receipt from its .crust source in the sandbox and list differences. Unknown if the checker cannot run.",
             {"receipt": {"type": "object", "description": "A crust/program-proof/v1 receipt."},
              "source": {"type": "string", "minLength": 1, "maxLength": 16384}}, ("receipt", "source")),
        tool("crust_lean_check_receipt", "Run the pinned Lean 4.36.0 kernel on one pinned repository Lean file. No caller-supplied code.",
             {"target": {"type": "string", "enum": sorted(LEAN_FILES)}}, ("target",)),
        tool("crust_agent_kit", "Agent Kit M0-M2 constitution, specs and evidence hashes, and the local crust agent commands. Read-only.", {}),
    ]
