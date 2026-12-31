"""M31 isolated local populated Percolator market lifecycle replay (LiteSVM + exact M27 ELF).

Exercises: initialize, synthetic collateral deposits, open/increase/reduce/close long & short
positions, price move across time, stale-price refusal (0 bytes changed), fresh recovery,
open-position withdrawal refusal (FLAT_ONLY), flat withdrawals with exact PnL settlement,
exact SPL token conservation check, and unauthorized-signer negative control.
Never contacts Devnet or Mainnet; synthetic local test tokens only.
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
from solders.keypair import Keypair
from solders.message import Message
from solders.transaction import Transaction

DEPOSIT = 1_000_000_000  # 1,000 synthetic test USDC (6 decimals) per trader


def run_populated_lifecycle(elf_path: Path) -> dict:
    elf = m27_cmp.known(elf_path, "v3")
    elf_sha = hashlib.sha256(elf).hexdigest()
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

    # 1. Initialize mint, market, oracle feed config, keeper, and two funded trader accounts
    link.step("init_mint", [new_acc(mint, 82, positions.TOKEN), Instruction(positions.TOKEN, bytes([20, 6]) + bytes(payer.pubkey()) + b"\0", [positions.writable(mint.pubkey())])], mint)
    link.step("init_market_account", [new_acc(market, m27_cmp.ABI["market_bytes"], m24.WRAPPER)], market)
    desk.call("init_market", bytes.fromhex(m27_cmp.ABI["init_hex"]), [positions.signer(payer.pubkey()), positions.writable(market.pubkey()), positions.readonly(mint.pubkey())])
    desk.call("configure_feed", positions.configure(bytes.fromhex(m27_cmp.ABI["configure_hex"]), positions.NEVER), [positions.signer(payer.pubkey()), positions.writable(market.pubkey()), positions.readonly(feed)])
    desk.open_accounts(DEPOSIT)
    desk.open_keeper(keeper)
    desk.configure_exit()
    link.watched.append(desk.vault)

    vault_after_deposit = struct.unpack_from("<Q", link.data(desk.vault), 64)[0]
    if vault_after_deposit != 2 * DEPOSIT:
        raise AssertionError(f"vault after deposit {vault_after_deposit} != {2 * DEPOSIT}")

    # 2. Open long (+4) / short (-4), then increase (+2 -> +6/-6) at exact 30s boundary
    desk.trade("open_long_4", 4)
    link.clock(70, start + 30)
    desk.trade("increase_long_2_at_30s", 2)

    # 3. Stale-price window (31s old): risk-increasing trade, reduce-only, and stale crank refused with 0 bytes changed
    link.clock(72, start + 31)
    m27_cmp.refused(desk, "stale_31s", feed=feed)

    # 4. Fresh recovery at +5% higher price -> catch-up cranks -> partial reduce -> FLAT_ONLY check -> full close
    higher = price0 * 105 // 100
    link.clock(140, start + 65)
    link.feed(higher, start + 65)
    cranks = 0
    while desk.price() != higher // 100:
        cranks += 1
        desk.crank(f"crank_recover_{cranks}", feed, side=2)
    link.clock(link.now[0] + 1, start + 67)
    desk.crank("crank_finalize", feed, side=2)

    desk.trade("partial_reduce_2", -2)
    desk.reduce("reduce_alone_1", 1)
    # With 3 units still open, withdrawal must be refused (FLAT_ONLY = 19) with 0 bytes changed
    desk.withdraw("withdraw_while_open_refused", 1, 1, positions.FLAT_ONLY)
    desk.trade("close_remaining_3", -3)

    # 5. Flat withdrawals for both sides + exact PnL & SPL token conservation check
    pnl = 6 * (higher // 100 - price0 // 100)
    short_cap = DEPOSIT - pnl
    long_cap = DEPOSIT + pnl
    desk.withdraw("withdraw_short_all", 1, short_cap)
    # Principal withdrawal succeeds while realized positive PnL remains subject to engine warmup/lock (LOCKED=21 if over-withdrawn)
    desk.withdraw("withdraw_long_over_warmup_refused", 0, long_cap, positions.LOCKED)
    desk.withdraw("withdraw_long_principal", 0, DEPOSIT)

    # 6. Adversarial negative control: unauthorized rogue signer cannot withdraw
    rogue = Keypair()
    link.vm.airdrop(rogue.pubkey(), 10**9)
    owner0, book0, purse0 = desk.traders[0]
    data0 = link.data(book0.pubkey())
    bad_ix = Instruction(
        m24.WRAPPER,
        b"\4" + data0[positions.IDENTITY:positions.IDENTITY + 8] + data0[positions.SEQUENCE:positions.SEQUENCE + 8] + positions.i128(1),
        [positions.signer(rogue.pubkey()), positions.writable(market.pubkey()), positions.writable(book0.pubkey()), positions.writable(purse0.pubkey()), positions.writable(desk.vault), positions.readonly(desk.authority), positions.readonly(positions.TOKEN)],
    )
    before_rogue = link.state()
    link.vm.expire_blockhash()
    bh = link.vm.latest_blockhash()
    rogue_res = link.vm.send_transaction(Transaction([payer, rogue], Message.new_with_blockhash([*desk.budget, bad_ix], payer.pubkey(), bh), bh))
    rogue_err = m24.error(rogue_res)
    if rogue_err is None or link.state() != before_rogue:
        raise AssertionError(f"unauthorized withdrawal not refused cleanly: err={rogue_err}")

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
        "steps_executed": len(link.rows),
        "deposit_per_trader": DEPOSIT,
        "pnl_transferred": pnl,
        "held_long_final": held_long,
        "held_short_final": held_short,
        "vault_final": vault_final,
        "total_tokens_conserved": total_tokens == 2 * DEPOSIT,
        "stale_refusals_zero_state_diff": True,
        "open_withdraw_refused_code": positions.FLAT_ONLY,
        "unauthorized_withdraw_refused": rogue_err,
        "max_cu": max(r["units"] for r in link.rows),
        "final_accounts_sha256": link.state(),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--elf", required=True, type=Path)
    args = p.parse_args()
    print(json.dumps(run_populated_lifecycle(args.elf), indent=2))


if __name__ == "__main__":
    main()
