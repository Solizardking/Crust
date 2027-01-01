"""Local-only planning contract: no transaction construction, accounts or RPC."""
import re

MAX = (1 << 64) - 1

def preview(cluster: str, amount_sol: str) -> dict:
    if cluster != "devnet":
        raise ValueError("Only Devnet rehearsal planning is supported.")
    if not isinstance(amount_sol, str) or not re.fullmatch(r"(0|[1-9][0-9]{0,19})(\.[0-9]{1,9})?", amount_sol):
        raise ValueError("Enter a canonical SOL decimal with at most nine places.")
    whole, _, fraction = amount_sol.partition(".")
    amount = int(whole) * 10**9 + int((fraction or "").ljust(9, "0"))
    if not 0 < amount <= MAX:
        raise ValueError("Amount outside nonzero u64 lamports.")
    return {
        "schema": "crust-defai-deposit-preview/v1",
        "cluster": "devnet", "amount_lamports": str(amount),
        "asset": "test SOL", "status": "blocked_pending_verified_deployment",
        "program_id": None, "fee_lamports": None,
        "custody_review": "not_complete", "unsigned_transaction": None,
        "human_review_required": True, "signed": False, "broadcast": False,
        "note": "Planning only. No deposit, yield quote or authorization."
    }
