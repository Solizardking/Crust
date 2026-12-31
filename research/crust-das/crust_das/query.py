"""Requests: the exact meaning of a method's parameters, shared by the server and the verifier."""
from __future__ import annotations

import base64
from dataclasses import dataclass
import json
from typing import Any

from .schema import SchemaError, canonical_json_bytes, sha256_hex, validate_pubkey

MAX_PAGE_LIMIT = 100
DEFAULT_PAGE_LIMIT = 50
MAX_IDS_PER_BATCH = 100
MAX_PAGE = 10_000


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


@dataclass(frozen=True)
class Query:
    """A checked request. `params` is what the receipt carries as normalized_params."""

    method: str
    params: dict[str, Any]
    cursor: str | None = None
    index: str | None = None       # "owner" or "mint" for a page over an index
    key: str | None = None         # the owner or the mint
    filter_hash: str | None = None

    @property
    def request_hash(self) -> str:
        return sha256_hex(canonical_json_bytes({"method": self.method, "params": self.params, "cursor": self.cursor}))

    @property
    def prefix(self) -> bytes:
        return (self.key + "\x00").encode("utf-8")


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
        obj = json.loads(base64.urlsafe_b64decode((cursor + pad).encode("ascii")).decode("utf-8"))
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
    if type(offset) is not int or offset < 0:
        raise RpcError(-32602, "Invalid cursor offset")
    if cursor != encode_cursor(expected_slot, expected_root, offset, expected_filter_hash):
        raise RpcError(-32602, "Cursor is not in its canonical form")
    return offset


def _pubkey(value: Any, name: str) -> str:
    try:
        return validate_pubkey(value, name)
    except SchemaError as exc:
        raise RpcError(-32602, str(exc)) from exc


def _only(method: str, params: dict[str, Any], allowed: set[str]) -> None:
    extra = sorted(set(params) - allowed)
    if extra:
        raise RpcError(-32602, f"unexpected params for {method}: {extra}")


def _page(params: dict[str, Any], slot: int, index_root: str, filter_hash: str) -> tuple[int, int, str | None]:
    if params.get("before") is not None or params.get("after") is not None:
        raise RpcError(-32602, "before/after keyset pagination is not supported in DAS-1; use cursor or page")
    limit = params.get("limit")
    if limit is None:
        limit = DEFAULT_PAGE_LIMIT
    if type(limit) is not int or not 1 <= limit <= MAX_PAGE_LIMIT:
        raise RpcError(-32602, f"limit must be an integer in 1..{MAX_PAGE_LIMIT}")
    cursor, page = params.get("cursor"), params.get("page")
    if cursor is not None and page is not None:
        raise RpcError(-32602, "cannot specify both cursor and page")
    if cursor is not None:
        return limit, decode_cursor(cursor, slot, index_root, filter_hash), cursor
    if page is not None:
        if type(page) is not int or not 1 <= page <= MAX_PAGE:
            raise RpcError(-32602, f"page must be an integer >= 1 and <= {MAX_PAGE}")
        return limit, (page - 1) * limit, None
    return limit, 0, None


def parse_query(method: str, params: dict[str, Any], *, slot: int, index_root: str) -> Query:
    """Check a request against the checkpoint it is asked of. Raises RpcError."""
    if method == "getAsset":
        _only(method, params, {"id", "options"})
        return Query(method, {"id": _pubkey(params.get("id"), "id")})
    if method in ("getAssets", "getAssetBatch"):
        _only(method, params, {"ids", "options"})
        ids = params.get("ids")
        if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_IDS_PER_BATCH:
            raise RpcError(-32602, f"ids must be a non-empty list of length <= {MAX_IDS_PER_BATCH}")
        return Query(method, {"ids": [_pubkey(one, f"ids[{at}]") for at, one in enumerate(ids)]})
    if method == "getAssetsByOwner":
        _only(method, params, {"ownerAddress", "limit", "page", "cursor", "before", "after", "sortBy", "options"})
        owner = _pubkey(params.get("ownerAddress"), "ownerAddress")
        sort_by = params.get("sortBy")
        if sort_by is not None:
            if not isinstance(sort_by, dict) or sort_by.get("sortBy") not in ("id", "none", None):
                raise RpcError(-32602, "DAS-1 supports canonical sortBy=id ascending only")
            if sort_by.get("sortDirection") not in ("asc", None):
                raise RpcError(-32602, "DAS-1 supports sortDirection=asc only")
        filter_hash = sha256_hex(canonical_json_bytes({"method": method, "ownerAddress": owner}))
        limit, offset, cursor = _page(params, slot, index_root, filter_hash)
        return Query(method, {"ownerAddress": owner, "limit": limit, "offset": offset}, cursor, "owner", owner, filter_hash)
    if method == "getTokenAccounts":
        _only(method, params, {"ownerAddress", "mintAddress", "limit", "page", "cursor", "before", "after", "options"})
        owner, mint = params.get("ownerAddress"), params.get("mintAddress")
        if owner is None and mint is None:
            raise RpcError(-32602, "getTokenAccounts requires at least one of ownerAddress or mintAddress")
        if owner is not None and mint is not None:
            raise RpcError(
                -32051,
                "Composite ownerAddress+mintAddress filter is deferred to DAS-2 (no composite secondary index in DAS-1)",
            )
        name, index = ("ownerAddress", "owner") if owner is not None else ("mintAddress", "mint")
        key = _pubkey(params[name], name)
        filter_hash = sha256_hex(canonical_json_bytes({"method": method, name: key}))
        limit, offset, cursor = _page(params, slot, index_root, filter_hash)
        checked = {"ownerAddress": None, "mintAddress": None, name: key, "limit": limit, "offset": offset}
        return Query(method, checked, cursor, index, key, filter_hash)
    raise RpcError(-32601, f"Method not found: {method}")


def query_of_receipt(receipt: dict[str, Any], *, slot: int, index_root: str) -> Query:
    """Read back the request that a receipt says it answers, with the rules above. Raises RpcError."""
    method, norm, cursor = receipt.get("method"), receipt.get("normalized_params"), receipt.get("cursor")
    if not isinstance(method, str) or not isinstance(norm, dict):
        raise RpcError(-32602, "missing method or normalized_params")
    params = {name: value for name, value in norm.items() if name != "offset"}
    offset = norm.get("offset")
    if method in ("getAssetsByOwner", "getTokenAccounts"):
        if cursor is not None:
            params["cursor"] = cursor
        else:
            limit = norm.get("limit")
            if type(offset) is not int or type(limit) is not int or limit < 1 or offset < 0 or offset % limit:
                raise RpcError(-32602, "offset is not at the start of a page")
            params["page"] = offset // limit + 1
    elif cursor is not None:
        raise RpcError(-32602, f"{method} takes no cursor")
    query = parse_query(method, params, slot=slot, index_root=index_root)
    if canonical_json_bytes(query.params) != canonical_json_bytes(norm):
        raise RpcError(-32602, "normalized_params are not in their canonical form")
    return query


def page_result(query: Query, total: int, items: list[Any], *, slot: int, index_root: str) -> dict[str, Any]:
    """The answer of a page over an index: its total, its place and the cursor of the next page."""
    limit, end = query.params["limit"], query.params["offset"] + len(items)
    return {
        "total": total,
        "limit": limit,
        "page": query.params["offset"] // limit + 1 if query.cursor is None else None,
        "cursor": encode_cursor(slot, index_root, end, query.filter_hash) if items and end < total else None,
        "items" if query.method == "getAssetsByOwner" else "token_accounts": items,
    }
