"""Read-only wire-compatible DAS JSON-RPC 2.0 handler and loopback HTTP harness.

Supports DAS-0 + DAS-1 methods:
- getAsset
- getAssets (and compat alias getAssetBatch)
- getAssetsByOwner
- getTokenAccounts
- getCrustAssetEvidence (Crust proof-carrying receipt extension: crust/das-query/v1)

All other pinned OpenRPC methods return explicit structured unsupported errors.
No signing, no writes, no external RPC calls, no Helius dependency, no secrets in logs.
"""
from __future__ import annotations

import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import time
from typing import Any

from .index_store import DasIndexStore
from .schema import (
    Checkpoint,
    QueryReceipt,
    RECEIPT_SCHEMA_VERSION,
    SPL_TOKEN_2022_PROGRAM_ID,
    SchemaError,
    canonical_json_bytes,
    sha256_hex,
    validate_pubkey,
)

MAX_REQUEST_BYTES = 65_536
MAX_RPC_BATCH = 16
MAX_IDS_PER_BATCH = 100
MAX_PAGE_LIMIT = 100
DEFAULT_PAGE_LIMIT = 50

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


class RpcError(Exception):
    def __init__(self, code: int, message: str, data: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.data is not None:
            out["data"] = self.data
        return out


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


def encode_cursor(slot: int, index_root: str, offset: int, filter_hash: str) -> str:
    payload = canonical_json_bytes(
        {"v": 1, "slot": slot, "root": index_root, "offset": offset, "filter_hash": filter_hash}
    )
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_cursor(cursor: str, expected_slot: int, expected_root: str, expected_filter_hash: str) -> int:
    if not isinstance(cursor, str) or not cursor or len(cursor) > 512:
        raise RpcError(-32602, "Invalid cursor format")
    pad = "=" * ((4 - len(cursor) % 4) % 4)
    try:
        raw = base64.urlsafe_b64decode((cursor + pad).encode("ascii"))
        obj = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise RpcError(-32602, f"Malformed cursor: {exc}") from exc
    if not isinstance(obj, dict) or obj.get("v") != 1:
        raise RpcError(-32602, "Unsupported cursor version")
    if obj.get("slot") != expected_slot or obj.get("root") != expected_root:
        raise RpcError(
            -32053,
            "Cursor belongs to a different checkpoint snapshot",
            {"cursor_slot": obj.get("slot"), "current_slot": expected_slot},
        )
    if obj.get("filter_hash") != expected_filter_hash:
        raise RpcError(-32602, "Cursor does not match query filter")
    offset = obj.get("offset")
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise RpcError(-32602, "Invalid cursor offset")
    return offset


def _build_das_asset(row: dict[str, Any], mint_row: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Project a committed primary account row to a wire-compatible Metaplex DAS Asset."""
    if row["is_tombstone"]:
        return None
    dec = row["decoded"]
    if dec is None:
        return None

    if row["asset_kind"] == "spl_mint":
        t_meta = dec.get("extensions", {}).get("TokenMetadata")
        content = None
        if isinstance(t_meta, dict):
            content = {
                "json_uri": t_meta.get("uri", ""),
                "metadata": {
                    "name": t_meta.get("name", ""),
                    "symbol": t_meta.get("symbol", ""),
                },
            }
        return {
            "interface": "FungibleToken",
            "id": row["pubkey"],
            "burnt": False,
            "mutable": dec["mint_authority"] is not None,
            "content": content,
            "ownership": None,
            "token_info": {
                "supply": dec["supply"],
                "decimals": dec["decimals"],
                "token_program": dec["token_program"],
                "mint_authority": dec["mint_authority"],
                "freeze_authority": dec["freeze_authority"],
            },
            "mint_extensions": dec["extensions"] if dec["extensions"] else None,
            "unknown_plugins": dec["unsupported_extensions"] if dec["unsupported_extensions"] else None,
        }

    if row["asset_kind"] == "spl_token_account":
        token_info: dict[str, Any] | None = None
        if mint_row and not mint_row["is_tombstone"] and mint_row["decoded"]:
            mdec = mint_row["decoded"]
            token_info = {
                "supply": mdec["supply"],
                "decimals": mdec["decimals"],
                "token_program": mdec["token_program"],
                "mint_authority": mdec["mint_authority"],
                "freeze_authority": mdec["freeze_authority"],
                "balance": dec["amount"],
                "associated_token_address": row["pubkey"],
            }
        else:
            token_info = {
                "supply": 0,
                "decimals": 0,
                "token_program": dec["token_program"],
                "balance": dec["amount"],
                "associated_token_address": row["pubkey"],
            }
        return {
            "interface": "FungibleToken",
            "id": row["pubkey"],
            "burnt": False,
            "mutable": False,
            "ownership": {
                "frozen": dec["frozen"],
                "delegated": dec["delegate"] is not None,
                "delegate": dec["delegate"],
                "ownership_model": "token",
                "owner": dec["owner"],
            },
            "token_info": token_info,
            "mint_extensions": dec["extensions"] if dec["extensions"] else None,
            "unknown_plugins": dec["unsupported_extensions"] if dec["unsupported_extensions"] else None,
        }

    return None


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

    def _normalize_pagination(
        self,
        params: dict[str, Any],
        cp: Checkpoint,
        filter_hash: str,
    ) -> tuple[int, int, str | None]:
        if params.get("before") is not None or params.get("after") is not None:
            raise RpcError(-32602, "before/after keyset pagination is not supported in DAS-1; use cursor or page")
        limit = params.get("limit")
        if limit is None:
            limit = DEFAULT_PAGE_LIMIT
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > MAX_PAGE_LIMIT:
            raise RpcError(-32602, f"limit must be an integer in 1..{MAX_PAGE_LIMIT}")

        cursor = params.get("cursor")
        page = params.get("page")
        if cursor is not None and page is not None:
            raise RpcError(-32602, "cannot specify both cursor and page")
        if cursor is not None:
            offset = decode_cursor(cursor, cp.slot, cp.index_root, filter_hash)
            return limit, offset, cursor
        if page is not None:
            if isinstance(page, bool) or not isinstance(page, int) or page < 1 or page > 10_000:
                raise RpcError(-32602, "page must be an integer >= 1 and <= 10000")
            return limit, (page - 1) * limit, None
        return limit, 0, None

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

        if method == "getAsset":
            allowed = {"id", "options"}
            if set(params.keys()) - allowed:
                raise RpcError(-32602, f"unexpected params for getAsset: {sorted(set(params.keys()) - allowed)}")
            try:
                asset_id = validate_pubkey(params.get("id"), "id")
            except SchemaError as exc:
                raise RpcError(-32602, str(exc)) from exc
            row = self.store.get_account_row(asset_id)
            key = asset_id.encode("utf-8")
            if row is None:
                result: Any = None
                proof_type = "primary_nonmembership"
                proof = primary_tree.prove_nonmembership(key)
            else:
                mint_row = None
                if row["asset_kind"] == "spl_token_account" and row["decoded"]:
                    mint_row = self.store.get_account_row(row["decoded"]["mint"])
                result = _build_das_asset(row, mint_row)
                proof_type = "primary_membership"
                proof = primary_tree.prove_membership(key)
            norm_params: dict[str, Any] = {"id": asset_id}
            cursor_used = None

        elif method in ("getAssets", "getAssetBatch"):
            allowed = {"ids", "options"}
            if set(params.keys()) - allowed:
                raise RpcError(-32602, f"unexpected params for {method}")
            ids = params.get("ids")
            if not isinstance(ids, list) or len(ids) == 0 or len(ids) > MAX_IDS_PER_BATCH:
                raise RpcError(-32602, f"ids must be a non-empty list of length <= {MAX_IDS_PER_BATCH}")
            norm_ids: list[str] = []
            for idx, aid in enumerate(ids):
                try:
                    norm_ids.append(validate_pubkey(aid, f"ids[{idx}]"))
                except SchemaError as exc:
                    raise RpcError(-32602, str(exc)) from exc
            results: list[Any] = []
            item_proofs: list[dict[str, Any]] = []
            for aid in norm_ids:
                row = self.store.get_account_row(aid)
                key = aid.encode("utf-8")
                if row is None:
                    results.append(None)
                    item_proofs.append(primary_tree.prove_nonmembership(key))
                else:
                    mint_row = None
                    if row["asset_kind"] == "spl_token_account" and row["decoded"]:
                        mint_row = self.store.get_account_row(row["decoded"]["mint"])
                    results.append(_build_das_asset(row, mint_row))
                    item_proofs.append(primary_tree.prove_membership(key))
            result = results
            proof_type = "primary_batch"
            proof = {"items": item_proofs}
            norm_params = {"ids": norm_ids}
            cursor_used = None

        elif method == "getAssetsByOwner":
            allowed = {"ownerAddress", "limit", "page", "cursor", "before", "after", "sortBy", "options"}
            if set(params.keys()) - allowed:
                raise RpcError(-32602, f"unexpected params for getAssetsByOwner: {sorted(set(params.keys()) - allowed)}")
            try:
                owner = validate_pubkey(params.get("ownerAddress"), "ownerAddress")
            except SchemaError as exc:
                raise RpcError(-32602, str(exc)) from exc
            sort_by = params.get("sortBy")
            if sort_by is not None:
                if not isinstance(sort_by, dict) or sort_by.get("sortBy") not in ("id", "none", None):
                    raise RpcError(-32602, "DAS-1 supports canonical sortBy=id ascending only")
                if sort_by.get("sortDirection") not in ("asc", None):
                    raise RpcError(-32602, "DAS-1 supports sortDirection=asc only")
            filter_hash = sha256_hex(canonical_json_bytes({"method": "getAssetsByOwner", "ownerAddress": owner}))
            limit, offset, cursor_used = self._normalize_pagination(params, cp, filter_hash)
            prefix = (owner + "\x00").encode("utf-8")
            proof = owner_tree.prove_prefix_range(prefix, offset, limit)
            proof_type = "owner_prefix_range"
            items: list[dict[str, Any]] = []
            for inc in proof["inclusions"]:
                entry = json.loads(bytes.fromhex(inc["value_hex"]).decode("utf-8"))
                row = self.store.get_account_row(entry["address"])
                mint_row = self.store.get_account_row(entry["mint"])
                assert row is not None
                asset = _build_das_asset(row, mint_row)
                assert asset is not None
                items.append(asset)
            next_cursor = (
                encode_cursor(cp.slot, cp.index_root, offset + len(items), filter_hash)
                if (offset + len(items)) < proof["total_matching"]
                else None
            )
            result = {
                "total": proof["total_matching"],
                "limit": limit,
                "page": (offset // limit) + 1 if cursor_used is None else None,
                "cursor": next_cursor,
                "items": items,
            }
            norm_params = {"ownerAddress": owner, "limit": limit, "offset": offset}

        elif method == "getTokenAccounts":
            allowed = {"ownerAddress", "mintAddress", "limit", "page", "cursor", "before", "after", "options"}
            if set(params.keys()) - allowed:
                raise RpcError(-32602, f"unexpected params for getTokenAccounts: {sorted(set(params.keys()) - allowed)}")
            owner_raw = params.get("ownerAddress")
            mint_raw = params.get("mintAddress")
            if owner_raw is None and mint_raw is None:
                raise RpcError(-32602, "getTokenAccounts requires at least one of ownerAddress or mintAddress")
            if owner_raw is not None and mint_raw is not None:
                raise RpcError(
                    -32051,
                    "Composite ownerAddress+mintAddress filter is deferred to DAS-2 (no composite secondary index in DAS-1)",
                )
            if owner_raw is not None:
                try:
                    owner = validate_pubkey(owner_raw, "ownerAddress")
                except SchemaError as exc:
                    raise RpcError(-32602, str(exc)) from exc
                filter_hash = sha256_hex(canonical_json_bytes({"method": "getTokenAccounts", "ownerAddress": owner}))
                limit, offset, cursor_used = self._normalize_pagination(params, cp, filter_hash)
                prefix = (owner + "\x00").encode("utf-8")
                proof = owner_tree.prove_prefix_range(prefix, offset, limit)
                proof_type = "owner_prefix_range"
                norm_params = {"ownerAddress": owner, "mintAddress": None, "limit": limit, "offset": offset}
            else:
                try:
                    mint = validate_pubkey(mint_raw, "mintAddress")
                except SchemaError as exc:
                    raise RpcError(-32602, str(exc)) from exc
                filter_hash = sha256_hex(canonical_json_bytes({"method": "getTokenAccounts", "mintAddress": mint}))
                limit, offset, cursor_used = self._normalize_pagination(params, cp, filter_hash)
                prefix = (mint + "\x00").encode("utf-8")
                proof = mint_tree.prove_prefix_range(prefix, offset, limit)
                proof_type = "mint_prefix_range"
                norm_params = {"ownerAddress": None, "mintAddress": mint, "limit": limit, "offset": offset}

            accts: list[dict[str, Any]] = []
            for inc in proof["inclusions"]:
                entry = json.loads(bytes.fromhex(inc["value_hex"]).decode("utf-8"))
                row = self.store.get_account_row(entry["address"])
                ext = row["decoded"]["extensions"] if (row and row["decoded"]) else None
                accts.append(
                    {
                        "address": entry["address"],
                        "mint": entry["mint"],
                        "owner": entry["owner"],
                        "amount": entry["amount"],
                        "delegated_amount": entry["delegated_amount"],
                        "frozen": entry["frozen"],
                        "delegate": entry["delegate"],
                        "close_authority": entry["close_authority"],
                        "extensions": ext if ext else None,
                    }
                )
            next_cursor = (
                encode_cursor(cp.slot, cp.index_root, offset + len(accts), filter_hash)
                if (offset + len(accts)) < proof["total_matching"]
                else None
            )
            result = {
                "total": proof["total_matching"],
                "limit": limit,
                "page": (offset // limit) + 1 if cursor_used is None else None,
                "cursor": next_cursor,
                "token_accounts": accts,
            }
        else:
            raise RpcError(-32601, f"Method not found: {method}")

        req_hash = sha256_hex(
            canonical_json_bytes({"method": method, "params": norm_params, "cursor": cursor_used})
        )
        res_digest = sha256_hex(canonical_json_bytes(result))
        receipt = QueryReceipt(
            schema_version=RECEIPT_SCHEMA_VERSION,
            request_hash=req_hash,
            method=method,
            normalized_params=norm_params,
            cursor=cursor_used,
            genesis_hash=cp.genesis_hash,
            cluster=self.store.cluster,
            checkpoint_slot=cp.slot,
            commitment="finalized" if cp.trust_level != "rpc_observed_unauthenticated" else "observed_unverified",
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
            result_digest=res_digest,
            toolchain_hashes=dict(TOOLCHAIN_HASHES),
            freshness={"checkpoint_slot": cp.slot, "journal_offset": cp.journal_offset},
            claims={
                "index_inclusion": True,
                "query_completeness": bool(cp.complete_domain and cp.gap_count == 0),
                "source_authenticated_by_consensus": False,
                "solana_bank_hash_bound": False,
            },
            limitations=[
                "index_root is a Crust index commitment, not a Solana bank hash or consensus finality proof.",
                "DAS-1 covers SPL Token legacy and selected SPL Token-2022 mints/accounts only.",
                "Confidential transfer balances are never fabricated (amount is null when confidential extension present).",
            ],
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
