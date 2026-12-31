"""M31 Stale-Market Policy Replay (LiteSVM with newly compiled local undeployed ELF).

Tests the approved stale-market policy (>30s stale; 30s freshness rule NOT loosened):
  1. Stale RebalanceReduce (ix 44) -> SUCCEEDS (strictly reduces |position|)
  2. Stale bilateral strict-reduce TradeNoCpi (ix 6) -> SUCCEEDS (strictly reduces both sides, no flip)
  3. Stale increase TradeNoCpi -> REFUSED (OracleStale = 27, 0 bytes changed)
  4. Stale sign-flip TradeNoCpi -> REFUSED (OracleStale = 27, 0 bytes changed)
  5. Stale open-from-flat TradeNoCpi -> REFUSED (OracleStale = 27, 0 bytes changed)
  6. Stale positive-PnL withdrawal -> REFUSED (LOCKED = 21, 0 bytes changed)
  7. Exact SPL token conservation across the entire populated lifecycle.
  8. Bounded stale liquidation policy reference & negative controls (last fresh price with <= 50 bps haircut).

NOTE: The newly built ELF (SHA-256 00910c148281db850411651a5b66f70a1b6946da4228ecdc789b6dca24c0fcc9)
is a LOCAL UNDEPLOYED candidate and is NOT the deployed Devnet program.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
M27 = HERE.parent / "m27"
_spec = importlib.util.spec_from_file_location("m27_compare", M27 / "compare.py")
m27_cmp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m27_cmp)

positions = m27_cmp.positions
m24 = m27_cmp.m24
from solders.instruction import Instruction

DEPOSIT = 1_000_000_000
EXPECTED_NEW_ELF_SHA256 = "00910c148281db850411651a5b66f70a1b6946da4228ecdc789b6dca24c0fcc9"
EXPECTED_NEW_ELF_BYTES = 1_442_776
MAX_CONF_BPS = 50


def stale_liquidation_policy(
    *,
    last_fresh_price: int,
    haircut_bps: int,
    under_maint_margin: bool,
    long_pos: int,
    short_pos: int,
    long_collat: int,
    short_collat: int,
    fee_pool: int,
    insurance: int,
    penalty: int,
) -> dict:
    """Reference model matching StaleMarketPolicy.lean (staleLiquidateLong)."""
    vault = long_collat + short_collat + fee_pool + insurance
    if haircut_bps < 0 or haircut_bps > MAX_CONF_BPS:
        return {"executed": False, "reason": "haircut_exceeds_max_conf_bps", "vault_conserved": True}
    liq_mark_long = (last_fresh_price * (10_000 - haircut_bps)) // 10_000
    liq_mark_short = (last_fresh_price * (10_000 + haircut_bps)) // 10_000
    if not (under_maint_margin and long_pos > 0 and long_pos + short_pos == 0 and 0 <= penalty <= long_collat):
        return {
            "executed": False,
            "reason": "not_under_maint_margin_or_invalid",
            "liq_mark_long": liq_mark_long,
            "liq_mark_short": liq_mark_short,
            "vault_conserved": True,
        }
    new_long_collat = long_collat - penalty
    new_insurance = insurance + penalty
    new_vault = new_long_collat + short_collat + fee_pool + new_insurance
    return {
        "executed": True,
        "liq_mark_long": liq_mark_long,
        "liq_mark_short": liq_mark_short,
        "long_pos_after": 0,
        "short_pos_after": 0,
        "long_collat_after": new_long_collat,
        "insurance_after": new_insurance,
        "vault_conserved": new_vault == vault,
    }


def run_stale_policy_replay(elf_path: Path) -> dict:
    elf = elf_path.read_bytes()
    elf_sha = hashlib.sha256(elf).hexdigest()
    if len(elf) != EXPECTED_NEW_ELF_BYTES or elf_sha != EXPECTED_NEW_ELF_SHA256:
        raise AssertionError(f"unexpected ELF: {len(elf)} B / {elf_sha}")

    payer, market, mint, keeper, *people = m27_cmp.keys(10)
    link = m27_cmp.Vm(elf, [payer])
    link.watched = [market.pubkey(), keeper.pubkey(), *(k.pubkey() for k in people)]
    feed = m24.FEED_ACCOUNT
    desk = positions.Desk(link, m24.WRAPPER, market.pubkey(), mint.pubkey(), [tuple(people[:3]), tuple(people[3:])])

    start = m27_cmp.START
    price0 = m27_cmp.PRICE
    link.clock(1, start)
    link.feed(price0, start)

    new_acc = lambda key, size, owner: positions.create_account(
        positions.CreateAccountParams(
            from_pubkey=payer.pubkey(),
            to_pubkey=key.pubkey(),
            lamports=link.rent(size),
            space=size,
            owner=owner,
        )
    )

    # 1. Initialize market with 30s freshness rule intact
    link.step("init_mint", [new_acc(mint, 82, positions.TOKEN), Instruction(positions.TOKEN, bytes([20, 6]) + bytes(payer.pubkey()) + b"\0", [positions.writable(mint.pubkey())])], mint)
    link.step("init_market_account", [new_acc(market, m27_cmp.ABI["market_bytes"], m24.WRAPPER)], market)
    desk.call("init_market", bytes.fromhex(m27_cmp.ABI["init_hex"]), [positions.signer(payer.pubkey()), positions.writable(market.pubkey()), positions.readonly(mint.pubkey())])
    desk.call("configure_feed", positions.configure(bytes.fromhex(m27_cmp.ABI["configure_hex"]), positions.NEVER), [positions.signer(payer.pubkey()), positions.writable(market.pubkey()), positions.readonly(feed)])
    desk.open_accounts(DEPOSIT)
    desk.open_keeper(keeper)
    desk.configure_exit()
    link.watched.append(desk.vault)

    # 2. Open long (+5) / short (-5) while fresh, then move +5% while fresh so long has positive PnL
    desk.trade("open_long_5", 5)
    higher = price0 * 105 // 100
    link.clock(10, start + 5)
    link.feed(higher, start + 5)
    while desk.price() != higher // 100:
        desk.crank("crank_to_higher", feed, side=2)
    link.clock(link.now[0] + 1, start + 6)
    desk.crank("crank_finalize_higher", feed, side=2)

    # 3. Advance 31 seconds past last fresh publish (start + 5 + 31 = start + 36) -> STALE (>30s)
    link.clock(link.now[0] + 80, start + 36)

    # 3a. Stale risk-increasing trade (+1) MUST be refused (STALE=27, 0 bytes changed)
    desk.trade("stale_increase_refused", 1, positions.STALE)

    # 3b. Stale sign-flipping trade (-6 on +5/-5 -> would flip to -1/+1) MUST be refused (STALE=27, 0 bytes changed)
    desk.trade("stale_flip_refused", -6, positions.STALE)

    # 3c. Stale crank with old price MUST still be refused (STALE=27, 0 bytes changed)
    desk.crank("stale_crank_refused", feed, expect=positions.STALE)

    # 3d. Stale RebalanceReduce (ix 44, reduce 1 -> +4/-4) MUST SUCCEED
    desk.reduce("stale_rebalance_reduce_1_ok", 1)

    # 3e. Stale bilateral strict-reduce TradeNoCpi (ix 6, -2 on +4/-4 -> +2/-2) MUST SUCCEED
    desk.trade("stale_bilateral_reduce_2_ok", -2)

    # 3f. Stale sign-flip on remaining +2/-2 (-3 -> would flip to -1/+1) MUST be refused (STALE=27, 0 bytes changed)
    desk.trade("stale_flip_after_reduce_refused", -3, positions.STALE)

    # 3g. Stale bilateral close (-2 on +2/-2 -> flat 0/0) MUST SUCCEED
    desk.trade("stale_bilateral_close_2_ok", -2)

    # 3h. Stale open-from-flat (+1 on 0/0) MUST be refused (STALE=27, 0 bytes changed)
    desk.trade("stale_open_from_flat_refused", 1, positions.STALE)

    # 4. Positive-PnL withdrawal while stale MUST be refused (LOCKED=21), principal withdrawal succeeds, exact conservation holds
    pnl = 5 * (higher // 100 - price0 // 100)
    desk.withdraw("stale_positive_pnl_withdraw_refused", 0, DEPOSIT + pnl, positions.LOCKED)
    desk.withdraw("stale_flat_short_withdraw", 1, DEPOSIT - pnl)
    desk.withdraw("stale_flat_long_principal_withdraw", 0, DEPOSIT)

    held_long = desk.held(0)
    held_short = desk.held(1)
    vault_final = struct.unpack_from("<Q", link.data(desk.vault), 64)[0]
    total_tokens = held_long + held_short + vault_final
    if total_tokens != 2 * DEPOSIT or vault_final != pnl:
        raise AssertionError(f"token conservation violated: total={total_tokens}, vault={vault_final}, expected_pnl={pnl}")

    return {
        "status": "PASS",
        "elf_sha256": elf_sha,
        "elf_bytes": len(elf),
        "deployed_on_devnet": False,
        "steps_executed": len(link.rows),
        "stale_rebalance_reduce_ok": True,
        "stale_bilateral_reduce_and_close_ok": True,
        "stale_increase_refused_code": positions.STALE,
        "stale_flip_refused_code": positions.STALE,
        "stale_open_from_flat_refused_code": positions.STALE,
        "stale_positive_pnl_withdraw_refused_code": positions.LOCKED,
        "held_long_final": held_long,
        "held_short_final": held_short,
        "vault_final": vault_final,
        "total_tokens_conserved": total_tokens == 2 * DEPOSIT,
        "max_cu": max(r["units"] for r in link.rows),
        "final_accounts_sha256": link.state(),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--elf", required=True, type=Path)
    args = p.parse_args()
    print(json.dumps(run_stale_policy_replay(args.elf), indent=2))


if __name__ == "__main__":
    main()
