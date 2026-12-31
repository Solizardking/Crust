"""Python SDK entry point for crustDAS with offline receipt verification and honest fallback."""
from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any
import urllib.request

from .rpc_server import DasRpcHandler
from .verifier import TrustedCheckpointPolicy, VerificationResult, verify_receipt


@dataclass(frozen=True)
class DasQueryResponse:
    """SDK response wrapper that strictly separates verified from unverified/fallback results."""

    data: Any
    verified: bool
    verification_reason: str
    receipt: dict[str, Any] | None = None
    fallback_used: bool = False


class CrustDasClient:
    """Read-only SDK client for crustDAS (in-process handler or local loopback HTTP URL)."""

    def __init__(self, *, handler: DasRpcHandler | None = None, rpc_url: str | None = None) -> None:
        if (handler is None) == (rpc_url is None):
            raise ValueError("Specify exactly one of handler or rpc_url")
        self._handler = handler
        self._rpc_url = rpc_url
        self._next_id = 1

    def _call_rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        payload = json.dumps({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}).encode("utf-8")
        if self._handler is not None:
            return json.loads(self._handler.handle_raw_bytes(payload).decode("utf-8"))
        assert self._rpc_url is not None
        req = urllib.request.Request(
            self._rpc_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def raw_call(self, method: str, params: dict[str, Any]) -> Any:
        resp = self._call_rpc(method, params)
        if "error" in resp:
            raise RuntimeError(f"DAS RPC error {resp['error']['code']}: {resp['error']['message']}")
        return resp["result"]

    def get_asset(self, asset_id: str) -> Any:
        return self.raw_call("getAsset", {"id": asset_id})

    def get_assets(self, asset_ids: list[str]) -> list[Any]:
        return self.raw_call("getAssets", {"ids": asset_ids})

    def get_assets_by_owner(self, owner: str, *, limit: int = 50, cursor: str | None = None, page: int | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"ownerAddress": owner, "limit": limit}
        if cursor is not None:
            params["cursor"] = cursor
        if page is not None:
            params["page"] = page
        return self.raw_call("getAssetsByOwner", params)

    def get_token_accounts(
        self,
        *,
        owner: str | None = None,
        mint: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
        page: int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit}
        if owner is not None:
            params["ownerAddress"] = owner
        if mint is not None:
            params["mintAddress"] = mint
        if cursor is not None:
            params["cursor"] = cursor
        if page is not None:
            params["page"] = page
        return self.raw_call("getTokenAccounts", params)

    def query_verified(
        self,
        method: str,
        params: dict[str, Any],
        policy: TrustedCheckpointPolicy,
        *,
        allow_unverified_fallback: bool = False,
    ) -> DasQueryResponse:
        """Query with getCrustAssetEvidence and verify offline against policy.

        Guarantee: if fallback is used or verification fails, verified is ALWAYS False.
        """
        resp = self._call_rpc("getCrustAssetEvidence", {"method": method, "params": params})
        if "error" in resp:
            if not allow_unverified_fallback:
                return DasQueryResponse(
                    data=None,
                    verified=False,
                    verification_reason=f"evidence RPC error {resp['error']['code']}: {resp['error']['message']}",
                    receipt=None,
                    fallback_used=False,
                )
            # Explicit unverified fallback: NEVER sets verified=True
            fb = self._call_rpc(method, params)
            if "error" in fb:
                return DasQueryResponse(
                    data=None,
                    verified=False,
                    verification_reason=f"fallback RPC error {fb['error']['code']}: {fb['error']['message']}",
                    receipt=None,
                    fallback_used=True,
                )
            return DasQueryResponse(
                data=fb["result"],
                verified=False,
                verification_reason="UNVERIFIED_FALLBACK: evidence unavailable; consumer must not show verified badge",
                receipt=None,
                fallback_used=True,
            )

        bundle = resp["result"]
        data = bundle["result"]
        receipt = bundle["receipt"]
        vres: VerificationResult = verify_receipt(receipt, data, policy, request=(method, params))
        if not vres.ok:
            return DasQueryResponse(
                data=data if allow_unverified_fallback else None,
                verified=False,
                verification_reason=f"verification_failed: {vres.reason}",
                receipt=receipt,
                fallback_used=allow_unverified_fallback,
            )
        return DasQueryResponse(
            data=data,
            verified=True,
            verification_reason="ok",
            receipt=receipt,
            fallback_used=False,
        )
