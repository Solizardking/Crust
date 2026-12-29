"""Client for a CLAWD prover v2 endpoint (POST /v1/prove/v2).

Used by the prover engine only as a fallback for obligations the
local Lean kernel could not discharge, and only when the operator
configured it: ``CRUST_PROVER_URL`` names the endpoint base URL and
``CRUST_PROVER_API_KEY`` the API key. The engine fails closed when
the URL is set but the key is not — this module is never called in
that state, and nothing is ever submitted without a key.

The endpoint speaks the lean-prover gateway protocol: the request
body is {"source": <Lean source with the theorem stated and
`by sorry` as its proof>, "max_attempts": n}; the response is the
gateway's prove-v2 receipt JSON. This client transports the response
verbatim; deciding whether it amounts to a kernel verdict is the
engine's job, and the engine requires an explicit kernel-checked
field — a bare success status is not accepted as proof.
"""
import json
import urllib.error
import urllib.request


class V2Error(Exception):
    """The endpoint could not be used; the obligation stays open."""


def submit_obligation(base_url, api_key, source_text, *, timeout=120,
                      opener=None):
    """POST one obligation source; return the parsed response dict."""
    endpoint = base_url.rstrip("/") + "/v1/prove/v2"
    body = json.dumps({"source": source_text, "max_attempts": 2}).encode()
    request = urllib.request.Request(
        endpoint, data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "X-API-Key": api_key})
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(request, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        raise V2Error(f"prover v2 endpoint returned HTTP {exc.code}") from exc
    except Exception as exc:  # URLError, timeouts, TLS, ...
        raise V2Error(f"prover v2 endpoint unreachable: {exc}") from exc
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise V2Error("prover v2 endpoint returned a non-JSON response") from exc
    if type(parsed) is not dict:
        raise V2Error("prover v2 endpoint returned a non-object response")
    return parsed


def kernel_verdict(response):
    """Extract an explicit kernel verdict from a prove-v2 response.

    Returns (proved: bool, fields: dict). `proved` is True only when
    the response carries an explicit kernel-checked marker; the
    recorded fields are what the receipt may cite (backend, attempts,
    axioms) — all labeled as endpoint-reported, never locally audited.
    """
    receipt = response.get("receipt") if type(response.get("receipt")) is dict else {}
    verification = receipt.get("verification") if type(receipt.get("verification")) is dict else {}
    kernel_checked = (
        response.get("kernel_checked") is True
        or verification.get("kernel_checked") is True
        or receipt.get("kernel_checked") is True)
    status = str(response.get("status") or receipt.get("status") or "")
    attempts = response.get("attempts", receipt.get("attempts"))
    if isinstance(attempts, list):
        attempts = len(attempts)
    axioms = (verification.get("axiom_dependencies")
              or response.get("axioms") or receipt.get("axioms") or [])
    fields = {
        "backend": response.get("backend") or receipt.get("model") or "prover-v2",
        "status": status,
        "attempts": attempts,
        "axioms": list(axioms) if isinstance(axioms, list) else [],
        "kernel_checked": kernel_checked,
    }
    proved = kernel_checked and status in ("proved", "accepted", "kernel_checked", "")
    return proved, fields
