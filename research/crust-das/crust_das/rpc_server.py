"""Read-only wire-compatible DAS JSON-RPC 2.0 handler and loopback HTTP harness.

Supports DAS-0 + DAS-1 methods:
- getAsset
- getAssets (and compat alias getAssetBatch)
- getAssetsByOwner
- getTokenAccounts
- getCrustAssetEvidence (Crust proof-carrying receipt extension: crust/das-query/v2)

All other pinned OpenRPC methods return explicit structured unsupported errors.
No signing, no writes, no external RPC calls, no Helius dependency, no secrets in logs.
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import time
from typing import Any

from .index_store import DasIndexStore
from .projection import das_asset, is_token_account, token_account_view
from .query import RpcError, page_result, parse_query
from .schema import (
    Checkpoint,
    QueryReceipt,
    RECEIPT_SCHEMA_VERSION,
    canonical_json_bytes,
    commitment_label,
    receipt_claims,
    sha256_hex,
)

MAX_REQUEST_BYTES = 65_536
MAX_RPC_BATCH = 16

UNSUPPORTED_OPENRPC_METHODS: dict[str, str] = {
    "getAssetProof": "DAS-3 (Bubblegum compressed NFT Merkle proofs)",
    "getAssetProofs": "DAS-3 (Bubblegum batch proofs)",
    "getAssetProofBatch": "DAS-3 (Helius alias for getAssetProofs)",
    "getAssetsByGroup": "DAS-2 (Metaplex Token Metadata / Core collections & groups)",
    "getAssetsByCreator": "DAS-2 (Metaplex Token Metadata creators)",
    "getAssetsByAuthority": "DAS-2 (Metaplex Token Metadata / Core authorities)",
    "searchAssets": "DAS-2/DAS-4 (composite authenticated search)",
    "getAssetSignatures": "DAS-3 (historical archive / compression event replay)",
    "getSignaturesForAsset": "DAS-3 (Helius alias for getAssetSignatures)",
    "getGrouping": "DAS-2 (collection/group summary)",
    "getNftEditions": "DAS-2 (Metaplex master/print editions)",
}

TOOLCHAIN_HASHES = {
    "spec_openrpc_sha256": "d34024c7834e5c913e77e9d79846072841803da8373eec3b0e0ec8ceb784213a",
    "spec_commit": "13b853f52a7236896e3adfdcff3f02810555788e",
    "lean_toolchain": "leanprover/lean4:v4.36.0",
}


class TokenBucketLimiter:
    """Simple in-memory rate limiter for local RPC harness."""

    def __init__(self, rate_per_sec: float = 100.0, burst: int = 100) -> None:
        self.rate = rate_per_sec
        self.burst = float(burst)
        self.tokens = float(burst)
        self.last = time.monotonic()

    def allow(self) -> bool:
        now = time.monotonic()
        elapsed = max(0.0, now - self.last)
        self.last = now
        self.tokens = min(self.burst, self.tokens + elapsed * self.rate)
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False


class DasRpcHandler:
    """Read-only JSON-RPC 2.0 dispatcher backed by DasIndexStore."""

    def __init__(
        self,
        store: DasIndexStore,
        *,
        max_request_bytes: int = MAX_REQUEST_BYTES,
        max_batch: int = MAX_RPC_BATCH,
        rate_limiter: TokenBucketLimiter | None = None,
    ) -> None:
        self.store = store
        self.max_request_bytes = max_request_bytes
        self.max_batch = max_batch
        self.rate_limiter = rate_limiter or TokenBucketLimiter(rate_per_sec=1000.0, burst=1000)

    def _require_checkpoint(self, *, allow_incomplete: bool = False) -> Checkpoint:
        cp = self.store.latest_checkpoint()
        if cp is None:
            raise RpcError(-32050, "No sealed checkpoint available")
        if not allow_incomplete and (cp.gap_count > 0 or not cp.complete_domain):
            raise RpcError(
                -32052,
                "INCOMPLETE_COVERAGE: index has gap markers or incomplete snapshot domain; refusing to serve complete result",
                {
                    "complete_domain": cp.complete_domain,
                    "gap_count": cp.gap_count,
                    "gaps": self.store.list_gaps(),
                    "earliest_complete_slot": cp.earliest_complete_slot,
                },
            )
        return cp

    def _extract_params_obj(self, raw_params: Any) -> dict[str, Any]:
        if isinstance(raw_params, dict):
            return raw_params
        if isinstance(raw_params, list) and len(raw_params) == 1 and isinstance(raw_params[0], dict):
            return raw_params[0]
        raise RpcError(-32602, "params must be a JSON object (or single-element array containing one)")

    def _exec_with_evidence(
        self,
        method: str,
        params: dict[str, Any],
    ) -> tuple[Any, QueryReceipt]:
        cp = self._require_checkpoint(allow_incomplete=False)
        primary_tree, owner_tree, mint_tree = self.store.build_trees()
        # Sanity check: sealed checkpoint matches current materialized trees
        if primary_tree.root_hex != cp.primary_root or owner_tree.root_hex != cp.owner_index_root or mint_tree.root_hex != cp.mint_index_root:
            raise RpcError(-32054, "Materialized index has unsealed writes; seal checkpoint before querying")

        query = parse_query(method, params, slot=cp.slot, index_root=cp.index_root)
        rows: dict[str, Any] = {}

        def committed(pubkey: str) -> dict[str, Any] | None:
            """The row of an account; what proves it goes into the receipt."""
            row, key = self.store.get_account_row(pubkey), pubkey.encode("utf-8")
            if row is None:
                rows[pubkey] = {"proof": primary_tree.prove_nonmembership(key), "data_b64": None}
            else:
                rows[pubkey] = {"proof": primary_tree.prove_membership(key), "data_b64": row["data_b64"]}
            return row

        def asset(pubkey: str) -> dict[str, Any] | None:
            row = committed(pubkey)
            return das_asset(row, committed(row["decoded"]["mint"]) if is_token_account(row) else None)

        if query.index is None:
            ids = query.params.get("ids") or [query.params["id"]]
            assets = [asset(one) for one in ids]
            proof: dict[str, Any] = {"kind": "rows"}
            if method == "getAsset":
                result: Any = assets[0]
                proof_type = "primary_membership" if rows[ids[0]]["data_b64"] is not None else "primary_nonmembership"
            else:
                result, proof_type = assets, "primary_batch"
        else:
            tree = owner_tree if query.index == "owner" else mint_tree
            proof = tree.prove_prefix_range(query.prefix, query.params["offset"], query.params["limit"])
            proof_type = f"{query.index}_prefix_range"
            found = [json.loads(bytes.fromhex(one["value_hex"]))["address"] for one in proof["inclusions"]]
            if method == "getAssetsByOwner":
                items = [asset(one) for one in found]
            else:
                items = [token_account_view(committed(one)) for one in found]
            result = page_result(query, proof["total_matching"], items, slot=cp.slot, index_root=cp.index_root)

        receipt = QueryReceipt(
            schema_version=RECEIPT_SCHEMA_VERSION,
            request_hash=query.request_hash,
            method=method,
            normalized_params=query.params,
            cursor=query.cursor,
            genesis_hash=cp.genesis_hash,
            cluster=self.store.cluster,
            checkpoint_slot=cp.slot,
            commitment=commitment_label(cp.trust_level),
            source_trust_level=cp.trust_level,
            coverage={
                "complete_domain": cp.complete_domain,
                "earliest_complete_slot": cp.earliest_complete_slot,
                "gap_count": cp.gap_count,
                "gaps": self.store.list_gaps(),
            },
            index_root=cp.index_root,
            primary_root=cp.primary_root,
            owner_index_root=cp.owner_index_root,
            mint_index_root=cp.mint_index_root,
            prev_checkpoint_root=cp.prev_checkpoint_root,
            proof_type=proof_type,
            proof=proof,
            result_digest=sha256_hex(canonical_json_bytes(result)),
            toolchain_hashes=dict(TOOLCHAIN_HASHES),
            freshness={"checkpoint_slot": cp.slot, "journal_offset": cp.journal_offset},
            claims=receipt_claims(cp.complete_domain and cp.gap_count == 0),
            limitations=[
                "index_root is a Crust index commitment, not a Solana bank hash or consensus finality proof.",
                "DAS-1 covers SPL Token legacy and selected SPL Token-2022 mints/accounts only.",
                "Confidential transfer balances are never fabricated (amount is null when confidential extension present).",
                "toolchain_hashes, freshness.journal_offset and coverage.earliest_complete_slot are the server's own words; no proof covers them.",
            ],
            rows=rows,
        )
        return result, receipt

    def handle_single(self, req: Any) -> dict[str, Any]:
        if not isinstance(req, dict):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
        req_id = req.get("id")
        if req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str):
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32600, "message": "Invalid Request"}}
        if not self.rate_limiter.allow():
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32029, "message": "Rate limit exceeded"}}

        method = req["method"]
        if method in UNSUPPORTED_OPENRPC_METHODS:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32051,
                    "message": f"Method {method!r} is not implemented in DAS-1",
                    "data": {
                        "planned_stage": UNSUPPORTED_OPENRPC_METHODS[method],
                        "coverage_manifest": "research/crust-das/SPEC-COVERAGE.json",
                    },
                },
            }

        try:
            params_obj = self._extract_params_obj(req.get("params", {}))
            if method == "getCrustAssetEvidence":
                inner_method = params_obj.get("method")
                inner_params = params_obj.get("params")
                if not isinstance(inner_method, str) or not isinstance(inner_params, dict):
                    raise RpcError(-32602, "getCrustAssetEvidence requires {method: string, params: object}")
                if inner_method in UNSUPPORTED_OPENRPC_METHODS:
                    raise RpcError(-32051, f"Inner method {inner_method!r} not implemented in DAS-1")
                res, receipt = self._exec_with_evidence(inner_method, inner_params)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"result": res, "receipt": receipt.to_dict()},
                }
            res, _receipt = self._exec_with_evidence(method, params_obj)
            return {"jsonrpc": "2.0", "id": req_id, "result": res}
        except RpcError as exc:
            return {"jsonrpc": "2.0", "id": req_id, "error": exc.to_dict()}
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": f"Internal error: {type(exc).__name__}"},
            }

    def handle_raw_bytes(self, raw_body: bytes) -> bytes:
        if len(raw_body) > self.max_request_bytes:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {
                    "code": -32600,
                    "message": f"Request exceeds max size {self.max_request_bytes} bytes",
                },
            }
            return canonical_json_bytes(resp)
        try:
            parsed = json.loads(raw_body.decode("utf-8"))
        except Exception:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            return canonical_json_bytes(resp)

        if isinstance(parsed, list):
            if len(parsed) == 0 or len(parsed) > self.max_batch:
                resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {
                        "code": -32600,
                        "message": f"Batch size must be 1..{self.max_batch}",
                    },
                }
                return canonical_json_bytes(resp)
            return canonical_json_bytes([self.handle_single(item) for item in parsed])

        return canonical_json_bytes(self.handle_single(parsed))


def make_local_http_server(handler: DasRpcHandler, host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    """Create a loopback-only read-only HTTP JSON-RPC server."""
    if host not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("crustDAS M0 HTTP harness only binds to loopback")

    class _ReqHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # Silent by default; never logs request bodies or secrets

        def do_POST(self) -> None:  # noqa: N802
            clen = int(self.headers.get("Content-Length", "0"))
            if clen > handler.max_request_bytes:
                body = canonical_json_bytes(
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Payload too large"}}
                )
                self.send_response(413)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            raw = self.rfile.read(clen)
            out = handler.handle_raw_bytes(raw)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

    return ThreadingHTTPServer((host, port), _ReqHandler)
