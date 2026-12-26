"""MB-05 main campaign: seeded randomized search + directed probes over the
compiled Lever program (Tier C, LiteSVM) against the independent oracle
(oracle.ProgramModel), per SETUP.md sections 5.3-5.4.

Everything runs off *traces*: a JSON-able dict {config, placements, ops}.
The same runner executes directed probes, randomized sequences, shrinker
candidates and clean-room replays, so any divergence replays identically
(modulo fresh random pubkeys, which the program's behaviour does not depend
on -- the smoke test relies on the same property).

Ops:
  {"op": "at", "t": int}
  {"op": "oracle", "market": m, "price": p, "conf": c, "exponent": e,
   "publish_time": t, "posted_slot": s, "full": bool}
  {"op": "settle", "user": u, "market": m, "nonce": n, "salt": byte}
  {"op": "rescue", "user": u, "market": m, "nonce": n}
Salts are a single byte b meaning bytes([b] * 32).

Run modes (exit codes measured directly, never through a pipe):
  directed | random | replay TRACE.json | shrink TRACE.json
"""
import argparse
import hashlib
import json
import random
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import harness  # noqa: E402
import oracle  # noqa: E402
from solders.account import Account  # noqa: E402
from solders.instruction import AccountMeta, Instruction  # noqa: E402
from solders.keypair import Keypair  # noqa: E402
from solders.litesvm import LiteSVM  # noqa: E402
from solders.pubkey import Pubkey  # noqa: E402
from solders.transaction import Transaction  # noqa: E402
from solders.transaction_metadata import TransactionMetadata  # noqa: E402

PROGRAM = harness.PROGRAM
TOKEN = harness.TOKEN
ATA = harness.ATA
CRANK = harness.CRANK
ORACLE_PROGRAM = harness.ORACLE_PROGRAM
FEED_ID = harness.FEED_ID
ELF_DEFAULT = HERE / "evidence-18d3d8d" / "leveraged_prediction.so"
T0 = 1_000_000


def salt_bytes(b):
    return bytes([b] * 32)


# --------------------------------------------------------------------------
# MultiWorld: generalized byte-constructed world (multiple markets/users).
# Mirrors harness.World's account layouts exactly; the single-market,
# single-user case is still run through harness.World itself (proven path).
# The canonical model has ONE pool, so for multi-market configs the model
# pool is the aggregate of the per-market pools; multi-market scenarios keep
# every payout far inside its own market's pool so the aggregate modelling
# cannot manufacture an insufficiency difference (documented limit).
# --------------------------------------------------------------------------
class MultiWorld:
    def __init__(self, elf, *, pools, users, placements, now=0,
                 wrong_mint=None):
        wrong_mint = wrong_mint or {}
        self.svm = LiteSVM().with_sigverify(False)
        self.svm.add_program_from_file(PROGRAM, elf)
        self.payer = Keypair()
        assert isinstance(self.svm.airdrop(self.payer.pubkey(), 10**10),
                          TransactionMetadata)
        self.mint = Pubkey.new_unique()
        self.config, config_bump = harness.pda(PROGRAM, b"protocol_config")
        total_pool = sum(pools.values())
        self.put(self.mint, TOKEN, struct.pack(
            "<I32sQBBI32s", 0, bytes(32), total_pool * 10 + 10**12, 6, 1, 0,
            bytes(32)))
        self.put(self.config, PROGRAM,
                 harness.sighash("account", "ProtocolConfig") + bytes(64)
                 + bytes(self.mint) + bytes([config_bump]))
        self.markets = {}
        for mid, amount in pools.items():
            market, bump = harness.pda(PROGRAM, b"market",
                                       struct.pack("<H", mid))
            fee_authority, _ = harness.pda(PROGRAM, b"fee_authority", market)
            oracle_key = Pubkey.new_unique()
            pool = self._token(market, amount)
            fees = self._token(fee_authority, 0)
            here = [p for p in placements if p["market"] == mid]
            open_collateral = sum(p["collateral"] for p in here)
            data = (harness.sighash("account", "Market")
                    + struct.pack("<H", mid) + bytes(oracle_key) + FEED_ID
                    + (10**11).to_bytes(16, "little")
                    + struct.pack("<QQIIBB", open_collateral, amount,
                                  len(here),
                                  max([p["nonce"] for p in here],
                                      default=-1) + 1, 0, bump))
            self.put(market, PROGRAM, data)
            self.markets[mid] = dict(key=market, fee_authority=fee_authority,
                                     pool=pool, fees=fees, oracle=oracle_key)
            # The market's Pyth feed account exists from deployment onward;
            # initialise it with a stale baseline sample so a settle before
            # any oracle op reads an existing-but-stale account (the model
            # treats that as "no qualifying sample" -> no-op), instead of
            # LiteSVM's default empty account, whose system-program owner
            # trips the program's owner check into an InvalidOraclePrice
            # error -- a state unreachable on-chain.
            self.put(oracle_key, ORACLE_PROGRAM,
                     harness.price_update_data(price=1, publish_time=0))
        self.users = {}
        for name in users:
            ukey = Pubkey.new_unique()
            positions_key, _ = harness.pda(PROGRAM, b"user_positions", ukey)
            escrow = self._token(positions_key, 0)
            if wrong_mint.get(name):
                wallet = self._token(ukey, 0, mint=Pubkey.new_unique())
            else:
                wallet = self._token(ukey, 0)
            mine = [p for p in placements if p["user"] == name]
            entries = b"".join(
                struct.pack("<HI32sIqIB", p["market"], p["nonce"],
                            salt_bytes(p["salt"]), p["collateral"],
                            p["entry_price"], p["expires_at"], p["direction"])
                for p in mine)
            self.put(positions_key, PROGRAM,
                     (harness.sighash("account", "UserPositions")
                      + struct.pack("<I", len(mine)) + entries).ljust(452, b"\0"))
            self.users[name] = dict(key=ukey, positions=positions_key,
                                    wallet=wallet, escrow=escrow)
        self._prev_open = {
            name: {(p["market"], p["nonce"]) for p in placements
                   if p["user"] == name} for name in users}
        self.closings = {}
        self._inflow = total_pool
        self.at(now)

    def put(self, key, owner, data):
        self.svm.set_account(key, Account(10**9, data, owner))

    def _token(self, owner, amount, mint=None):
        mint = mint or self.mint
        key = harness.pda(ATA, owner, TOKEN, mint)[0]
        self.put(key, TOKEN, struct.pack(
            "<32s32sQI32sBIQQI32s", bytes(mint), bytes(owner), amount, 0,
            bytes(32), 1, 0, 0, 0, 0, bytes(32)))
        return key

    def set_oracle(self, mid, data):
        self.put(self.markets[mid]["oracle"], ORACLE_PROGRAM, data)

    def at(self, now):
        clock = self.svm.get_clock()
        clock.unix_timestamp = now
        self.svm.set_clock(clock)
        self.now = now

    def _amount(self, key):
        return struct.unpack_from("<Q", self.svm.get_account(key).data, 64)[0]

    def projection(self):
        positions = []
        for name, u in self.users.items():
            data = self.svm.get_account(u["positions"]).data
            count = struct.unpack_from("<I", data, 8)[0]
            open_keys = set()
            for i in range(count):
                off = 12 + 55 * i
                mid, nonce = struct.unpack_from("<HI", data, off)
                collateral, entry, expires, direction = struct.unpack_from(
                    "<IqIB", data, off + 38)
                positions.append((name, mid, nonce, collateral, entry,
                                  expires, "Up" if direction == 0 else "Down"))
                open_keys.add((mid, nonce))
            for gone in self._prev_open[name] - open_keys:
                self.closings[gone] = self.closings.get(gone, 0) + 1
            self._prev_open[name] = open_keys
        markets = {}
        pool = fees = 0
        for mid, m in self.markets.items():
            mdata = self.svm.get_account(m["key"]).data
            oc, _eq, active, next_nonce, mode = struct.unpack_from(
                "<QQIIB", mdata, 8 + 2 + 32 + 32 + 16)
            markets[mid] = (oc, active, next_nonce,
                            "Open" if mode == 0 else "CloseOnly")
            pool += self._amount(m["pool"])
            fees += self._amount(m["fees"])
        user_token = {n: self._amount(u["wallet"])
                      for n, u in self.users.items()}
        user_escrow = {n: self._amount(u["escrow"])
                       for n, u in self.users.items()}
        return {
            "pool": pool, "fees": fees,
            "paid_user": sum(user_token.values()),
            "paid_escrow": sum(user_escrow.values()),
            "paid_lp": 0, "inflow": self._inflow, "now": self.now,
            "markets": markets, "positions": sorted(positions),
            "closings": dict(sorted(self.closings.items())),
            "user_token": user_token, "user_escrow": user_escrow,
        }

    def _send(self, name, args, metas):
        self.svm.expire_blockhash()
        tx = Transaction.new_with_payer(
            [Instruction(PROGRAM, harness.sighash("global", name) + args,
                         metas)], self.payer.pubkey())
        tx.partial_sign([self.payer], self.svm.latest_blockhash())
        result = self.svm.send_transaction(tx)
        if isinstance(result, TransactionMetadata):
            return "ok", "\n".join(result.logs())
        return "error", "\n".join(result.meta().logs())

    def settle(self, user, mid, nonce, salt):
        m = self.markets[mid]
        u = self.users[user]
        crank, _ = harness.pda(CRANK, b"crank-executor", m["key"])
        order = ((u["key"], 0), (self.config, 0), (m["key"], 1),
                 (u["positions"], 1), (m["pool"], 1), (u["wallet"], 1),
                 (u["escrow"], 1), (m["fee_authority"], 0), (m["fees"], 1),
                 (self.mint, 0), (m["oracle"], 0), (TOKEN, 0))
        metas = [AccountMeta(k, False, bool(w)) for k, w in order]
        metas.append(AccountMeta(crank, True, False))
        return self._send("settle_position",
                          struct.pack("<I", nonce) + salt, metas)

    def rescue(self, user, mid, nonce):
        m = self.markets[mid]
        u = self.users[user]
        names = (u["key"], self.config, m["key"], u["positions"], m["pool"],
                 u["escrow"], self.mint)
        writable = (False, False, True, True, True, True, False)
        metas = [AccountMeta(k, False, w) for k, w in zip(names, writable)]
        metas.append(AccountMeta(TOKEN, False, False))
        return self._send("rescue_position", struct.pack("<I", nonce), metas)


# --------------------------------------------------------------------------
# Adapters: one interface over harness.World (single) and MultiWorld.
# --------------------------------------------------------------------------
class SingleAdapter:
    def __init__(self, elf, trace):
        cfg = trace["config"]
        positions = [dict(nonce=p["nonce"], salt=salt_bytes(p["salt"]),
                          collateral=p["collateral"],
                          entry_price=p["entry_price"],
                          expires_at=p["expires_at"],
                          direction=p["direction"])
                     for p in trace["placements"]]
        self.world = harness.World(
            elf, pool_amount=cfg["pool"], positions=positions,
            now=cfg.get("now0", 0),
            wallet_wrong_mint=cfg.get("wrong_mint", {}).get("user", False))
        # Same deployment-faithful baseline as MultiWorld: the Pyth feed
        # account exists (stale) before any oracle op in the trace.
        self.world.set_oracle(harness.price_update_data(price=1,
                                                        publish_time=0))
        self.wrong_mint = cfg.get("wrong_mint", {})

    def at(self, t):
        self.world.at(t)

    def set_oracle(self, mid, kw):
        self.world.set_oracle(harness.price_update_data(**kw))

    def settle(self, user, mid, nonce, salt):
        return self.world.settle(nonce, salt)

    def rescue(self, user, mid, nonce):
        return self.world.rescue(nonce)

    def projection(self):
        return self.world.projection()


class MultiAdapter:
    def __init__(self, elf, trace):
        cfg = trace["config"]
        self.world = MultiWorld(
            elf, pools={int(k): v for k, v in cfg["pools"].items()},
            users=cfg["users"], placements=trace["placements"],
            now=cfg.get("now0", 0), wrong_mint=cfg.get("wrong_mint", {}))
        self.wrong_mint = cfg.get("wrong_mint", {})

    def at(self, t):
        self.world.at(t)

    def set_oracle(self, mid, kw):
        self.world.set_oracle(mid, harness.price_update_data(**kw))

    def settle(self, user, mid, nonce, salt):
        return self.world.settle(user, mid, nonce, salt)

    def rescue(self, user, mid, nonce):
        return self.world.rescue(user, mid, nonce)

    def projection(self):
        return self.world.projection()


def build_model(trace):
    cfg = trace["config"]
    if cfg["kind"] == "single":
        total = cfg["pool"]
        users = ["user"]
    else:
        total = sum(cfg["pools"].values())
        users = cfg["users"]
    st = oracle.CanonicalState(pool=total, inflow=total,
                               now=cfg.get("now0", 0))
    for name in users:
        st.user_token[name] = 0
        st.user_escrow[name] = 0
    # Canonical form includes every constructed market, even one holding no
    # positions (the world always creates the market accounts; the model
    # must too, or the projections differ on an empty market forever).
    market_ids = [1] if cfg["kind"] == "single" else \
        [int(k) for k in cfg["pools"]]
    for mid in market_ids:
        st.markets[mid] = oracle.MarketState()
    model = oracle.ProgramModel(st)
    for p in trace["placements"]:
        model.place_position(oracle.Position(
            user=p["user"], market_id=p["market"], nonce=p["nonce"],
            collateral=p["collateral"], entry_price=p["entry_price"],
            expires_at=p["expires_at"],
            direction="Up" if p["direction"] == 0 else "Down",
            task_salt=salt_bytes(p["salt"])))
    return model


def sample_from_op(op):
    return oracle.OracleSample(
        price=op["price"], conf=op.get("conf", 1),
        exponent=op.get("exponent", oracle.ORACLE_EXPONENT),
        publish_time=op.get("publish_time", 0),
        posted_slot=op.get("posted_slot", 1),
        verification_full=op.get("full", True))


def sample_kwargs(op):
    return dict(price=op["price"], conf=op.get("conf", 1),
                exponent=op.get("exponent", oracle.ORACLE_EXPONENT),
                publish_time=op.get("publish_time", 0),
                posted_slot=op.get("posted_slot", 1),
                full=op.get("full", True))


# --------------------------------------------------------------------------
# Runner: execute a trace against program + model, compare after every op.
# Returns dict(ok, failures, notes, events, steps, backing_steps).
# An event is recorded per settle/rescue with class + boundary tags, for
# coverage accounting (SETUP.md 5.3) and divergence-class attribution (3.4).
# --------------------------------------------------------------------------
def run_trace(elf, trace):
    cfg = trace["config"]
    adapter = (SingleAdapter(elf, trace) if cfg["kind"] == "single"
               else MultiAdapter(elf, trace))
    model = build_model(trace)
    samples = {}  # market -> OracleSample | None
    failures, notes, events = [], [], []
    signatures = set()
    backing_steps = 0
    steps = 0

    def compare(label):
        nonlocal backing_steps
        wp = adapter.projection()
        mp = model.state.project()
        if wp != mp:
            diffs = {k: (wp.get(k), mp.get(k)) for k in set(wp) | set(mp)
                     if wp.get(k) != mp.get(k)}
            failures.append(f"{label}: projection mismatch {diffs}")
            if label != "initial state":
                signatures.add("projection:" + ",".join(sorted(diffs)))
        problems = model.state.check_invariants()
        hard = [p for p in problems if not p.startswith("backing")]
        if any(p.startswith("backing") for p in problems):
            backing_steps += 1
        if hard:
            failures.append(f"{label}: invariant violations {hard}")
            if label != "initial state":
                for p in hard:
                    signatures.add("invariant:" + p.split(":")[0])
        return wp

    before = compare("initial state")
    for i, op in enumerate(trace["ops"]):
        kind = op["op"]
        label = f"op{i}:{kind}"
        if kind == "at":
            adapter.at(op["t"])
            model.state.now = op["t"]
            before = compare(label)
        elif kind == "oracle":
            adapter.set_oracle(op["market"], sample_kwargs(op))
            samples[op["market"]] = sample_from_op(op)
        elif kind in ("settle", "rescue"):
            steps += 1
            user, mid, nonce = op["user"], op["market"], op["nonce"]
            pos = model.state.positions.get((user, mid, nonce))
            pool_before = model.state.pool
            now_before = model.state.now
            was_closed = (mid, nonce) in model.state.closings
            tags = set()
            if pos is None:
                tags.add("unknown-or-repeat")
                if was_closed:
                    tags.add("repeat")
            else:
                exp = pos.expires_at
                if kind == "settle":
                    if now_before < exp:
                        tags.add("time:pre-expiry")
                    elif now_before == exp:
                        tags.add("time:at-expiry")
                    elif now_before < exp + 10:
                        tags.add("time:window")
                    elif now_before == exp + 10:
                        tags.add("time:refund-edge")
                    else:
                        tags.add("time:post-refund")
                    if op["salt"] != pos.task_salt[0]:
                        tags.add("wrong-salt")
                else:
                    delta = now_before - exp
                    if delta in (59, 60, 61):
                        tags.add(f"time:rescue-edge-{delta}")
                    elif delta < 60:
                        tags.add("time:rescue-early")
                    else:
                        tags.add("time:rescue-late")
            # Gate detail is fetched directly (it is a pure predicate):
            # ProgramModel returns _close's (cls, None) for closes, which
            # would otherwise hide the branch/amounts from coverage tagging.
            if kind == "settle":
                gate_cls, gate_detail = oracle.gate_settle(
                    model.state, user, mid, nonce, salt_bytes(op["salt"]),
                    samples.get(mid))
            else:
                gate_cls, gate_detail = oracle.gate_rescue(
                    model.state, user, mid, nonce)
            if kind == "settle":
                usable = not adapter.wrong_mint.get(user, False)
                predicted, detail = model.settle(
                    user, mid, nonce, salt_bytes(op["salt"]),
                    samples.get(mid), user_destination_usable=usable)
                status, logs = adapter.settle(user, mid, nonce,
                                              salt_bytes(op["salt"]))
            else:
                predicted, detail = model.rescue(user, mid, nonce)
                status, logs = adapter.rescue(user, mid, nonce)
            after = adapter.projection()
            observed = harness.classify(status, before, after, (mid, nonce))
            if predicted != observed:
                failures.append(
                    f"{label}({nonce}): class mismatch model={predicted} "
                    f"program={observed} (model detail: {detail})")
                signatures.add(f"class:{predicted}>{observed}")
            if predicted == "error" and isinstance(detail, str) \
                    and detail not in logs:
                notes.append(f"{label}({nonce}): error-name note: model "
                             f"detail {detail!r} not verbatim in logs")
            # arithmetic + branch tags from the gate detail (amounts the
            # program computed for this call, whether the close then
            # succeeded or failed on insufficient pool funds)
            if gate_cls == "close" and isinstance(gate_detail, dict):
                if gate_detail.get("branch") == "settle" and pos is not None:
                    sample = samples.get(mid)
                    directed = (sample.price - pos.entry_price) \
                        if pos.direction == "Up" \
                        else (pos.entry_price - sample.price)
                    raw = oracle.tdiv(pos.collateral * 1000 * directed,
                                      pos.entry_price)
                    gross = gate_detail.get("gross", 0)
                    fee_total = gross // 10
                    if gross == 0 and gate_detail.get("loss", 0) == 0:
                        tags.add("arith:breakeven")
                    if raw > 5 * pos.collateral:
                        tags.add("arith:cap-capped")
                    elif raw == 5 * pos.collateral:
                        tags.add("arith:cap-exact")
                    if gross > 0 and fee_total == 0:
                        tags.add("arith:fee-zero")
                    tags.add(f"arith:gross-mod-10={gross % 10}")
                    tags.add(f"arith:fee-mod-5={fee_total % 5}")
                    if gate_detail.get("loss", 0) == pos.collateral:
                        tags.add("arith:total-loss")
                    elif gate_detail.get("loss", 0) > 0:
                        tags.add("arith:partial-loss")
                    else:
                        tags.add("arith:win")
                else:
                    tags.add("branch:refund")
                if gate_detail.get("user_payout", 0) \
                        + gate_detail.get("protocol_fee", 0) > pool_before:
                    tags.add("class1:insufficient-pool")
            if observed == "close":
                if after["paid_user"] > before["paid_user"]:
                    tags.add("dest:user")
                if after["paid_escrow"] > before["paid_escrow"]:
                    tags.add("dest:escrow")
                if pos is not None:
                    # swap_remove matters when the closed position was not
                    # the last entry of the owner's vec; placement order is
                    # the initial vec order, so tag closes whose placement
                    # index is below the max index open just before.
                    idx = {(p["user"], p["market"], p["nonce"]): j
                           for j, p in enumerate(trace["placements"])}
                    open_before = {(p[0], p[1], p[2])
                                   for p in before["positions"]}
                    mine = idx.get((user, mid, nonce))
                    if mine is not None and open_before and \
                            mine < max(idx[k] for k in open_before
                                       if k in idx):
                        tags.add("swap:nonlast")
            sample = samples.get(mid)
            if kind == "settle" and sample is not None and pos is not None:
                pub, exp = sample.publish_time, pos.expires_at
                if pub < exp:
                    tags.add("pub:before-expiry")
                elif pub == exp:
                    tags.add("pub:at-expiry")
                elif pub < exp + 10:
                    tags.add("pub:in-window")
                elif pub == exp + 10:
                    tags.add("pub:at-refund-at")
                else:
                    tags.add("pub:after-refund-at")
                if pub > now_before:
                    tags.add("pub:future")
                if pub + oracle.ORACLE_MAX_AGE_SECONDS < now_before:
                    tags.add("pub:stale")
            events.append({"op": kind, "class": observed,
                           "predicted": predicted, "tags": sorted(tags),
                           "user": user, "market": mid, "nonce": nonce})
            before = compare(label)
        else:
            raise ValueError(f"unknown op {op!r}")
    return {"ok": not failures, "failures": failures, "notes": notes,
            "events": events, "steps": steps, "backing_steps": backing_steps,
            "signatures": sorted(signatures)}


def coverage_from_events(events):
    """Aggregate (op x class) counters, tag counters, and the SETUP.md 3.4
    divergence-class exercise counters."""
    op_class, tags = {}, {}
    for e in events:
        key = f"{e['op']}:{e['class']}"
        op_class[key] = op_class.get(key, 0) + 1
        for t in e["tags"]:
            tags[t] = tags.get(t, 0) + 1
    classes = {
        "1-insufficient-pool": tags.get("class1:insufficient-pool", 0),
        "2-time-gate-regions": sum(tags.get(t, 0) for t in (
            "time:pre-expiry", "time:window", "time:rescue-early")),
        "3-destination-user": tags.get("dest:user", 0),
        "3-destination-escrow": tags.get("dest:escrow", 0),
        "4-list-order-closes": tags.get("swap:nonlast", 0),
        "5-arithmetic-amounts-compared": sum(
            1 for e in events if e["op"] == "settle"
            and any(t.startswith("arith:") for t in e["tags"])),
        "6-repeat-ops": tags.get("repeat", 0),
        "7-unmodelled-dims": sum(tags.get(t, 0) for t in (
            "wrong-salt", "unknown-or-repeat")),
    }
    return {"op_class": dict(sorted(op_class.items())),
            "tags": dict(sorted(tags.items())), "classes": classes}


# --------------------------------------------------------------------------
# Directed probes (SETUP.md 3.4 remaining classes + BUILD-LOG list).
# E = T0 + 10 is the standard expiry; the settlement window is
# now in [E, E+10) with publish_time in [E, E+10) and publish_time + 2 >= now.
# --------------------------------------------------------------------------
E = T0 + 10
POOL_BIG = 100_000_000_000


def P(nonce, *, user="user", market=1, salt=9, collateral=1_000_000,
      entry=100_000_000, expires=E, direction=0):
    return {"user": user, "market": market, "nonce": nonce, "salt": salt,
            "collateral": collateral, "entry_price": entry,
            "expires_at": expires, "direction": direction}


def AT(t):
    return {"op": "at", "t": t}


def OR(price, publish, *, market=1, **kw):
    op = {"op": "oracle", "market": market, "price": price,
          "publish_time": publish}
    op.update(kw)
    return op


def ST(nonce, *, salt=9, user="user", market=1):
    return {"op": "settle", "user": user, "market": market,
            "nonce": nonce, "salt": salt}


def RS(nonce, *, user="user", market=1):
    return {"op": "rescue", "user": user, "market": market, "nonce": nonce}


def single(name, placements, ops, *, pool=POOL_BIG, wrong_mint=None):
    return name, {"config": {"kind": "single", "pool": pool,
                             "wrong_mint": wrong_mint or {}, "now0": 0},
                  "placements": placements, "ops": ops}


def multi(name, pools, users, placements, ops, *, wrong_mint=None):
    return name, {"config": {"kind": "multi",
                             "pools": {str(k): v for k, v in pools.items()},
                             "users": users,
                             "wrong_mint": wrong_mint or {}, "now0": 0},
                  "placements": placements, "ops": ops}


def directed_traces():
    traces = []
    # swap_remove: close a middle position, then the one swapped into its
    # slot, then refund/rescue the rest; repeats are no-ops.
    traces.append(single("D01 swap-remove order (4 positions)", [
        P(0, collateral=1_000_000), P(1, collateral=2_000_000),
        P(2, collateral=3_000_000), P(3, collateral=4_000_000)], [
        AT(E + 1), OR(101_000_000, E), ST(1), ST(3),
        AT(E + 60), RS(0), ST(2), ST(1), RS(3), ST(3, salt=3)]))
    # Fee-floor ladder: entry 1e9, c 1e6 -> raw == price delta exactly.
    for g in (9, 10, 11, 49, 50, 51, 99, 100, 101, 499, 500, 501):
        traces.append(single(f"D02 fee-ladder gross={g}", [
            P(0, entry=1_000_000_000)], [
            AT(E + 1), OR(1_000_000_000 + g, E), ST(0)]))
    # Gross-cap boundary: entry 1e8, c 1e6 -> raw = 10 * delta.
    for d in (499_999, 500_000, 500_001, 2_000_000):
        traces.append(single(f"D03 cap-boundary delta={d}", [P(0)], [
            AT(E + 1), OR(100_000_000 + d, E), ST(0)]))
    traces.append(single("D04 breakeven Up", [P(0)], [
        AT(E + 1), OR(100_000_000, E), ST(0)]))
    traces.append(single("D04 breakeven Down", [P(0, direction=1)], [
        AT(E + 1), OR(100_000_000, E), ST(0)]))
    traces.append(single("D05 Down win", [P(0, direction=1)], [
        AT(E + 1), OR(99_000_000, E), ST(0)]))
    traces.append(single("D05 Down partial loss", [P(0, direction=1)], [
        AT(E + 1), OR(100_010_000, E), ST(0)]))
    traces.append(single("D05 Down total loss", [P(0, direction=1)], [
        AT(E + 1), OR(200_000_000, E), ST(0)]))
    traces.append(single("D06 entry=1 win (raw=c*1000, capped)", [
        P(0, entry=1)], [AT(E + 1), OR(2, E), ST(0)]))
    traces.append(single("D06 entry=1 breakeven", [P(0, entry=1)], [
        AT(E + 1), OR(1, E), ST(0)]))
    huge = 2**62
    traces.append(single("D06 entry=2^62 win", [P(0, entry=huge)], [
        AT(E + 1), OR(huge + huge // 1000, E), ST(0)]))
    traces.append(single("D06 entry=2^62 loss", [P(0, entry=huge)], [
        AT(E + 1), OR(huge - huge // 1000, E), ST(0)]))
    traces.append(single("D07 zero collateral, settle in window", [
        P(0, collateral=0)], [AT(E + 1), OR(101_000_000, E), ST(0)]))
    traces.append(single("D07 zero collateral, rescue", [
        P(0, collateral=0)], [AT(E + 60), RS(0)]))
    traces.append(single("D07 zero collateral, settle refund branch", [
        P(0, collateral=0)], [AT(E + 10), ST(0)]))
    traces.append(single("D08 collateral=1 win", [P(0, collateral=1)], [
        AT(E + 1), OR(101_000_000, E), ST(0)]))
    traces.append(single("D08 collateral=MIN-1 win", [
        P(0, collateral=999_999)], [AT(E + 1), OR(101_000_000, E), ST(0)]))
    traces.append(single("D09 conf at validity boundary (valid)", [P(0)], [
        AT(E + 1), OR(100_000_000, E, conf=10_000), ST(0)]))
    traces.append(single("D09 conf too wide then valid", [P(0)], [
        AT(E + 1), OR(101_000_000, E, conf=10_001), ST(0),
        OR(101_000_000, E, conf=1), ST(0)]))
    traces.append(single("D10 exponent mismatch", [P(0)], [
        AT(E + 1), OR(101_000_000, E, exponent=9), ST(0)]))
    traces.append(single("D11 posted_slot=0 then valid", [P(0)], [
        AT(E + 1), OR(101_000_000, E, posted_slot=0), ST(0),
        OR(101_000_000, E), ST(0)]))
    traces.append(single("D12 partial verification then valid", [P(0)], [
        AT(E + 1), OR(101_000_000, E, full=False), ST(0),
        OR(101_000_000, E), ST(0)]))
    traces.append(single("D13 future publish becomes valid", [P(0)], [
        AT(E + 2), OR(101_000_000, E + 3), ST(0), AT(E + 4), ST(0)]))
    traces.append(single("D14 pool == payout+fee exactly", [P(0)], [
        AT(E + 1), OR(101_000_000, E), ST(0)], pool=5_600_000))
    traces.append(single("D14 pool == payout+fee-1 (insufficient)", [P(0)], [
        AT(E + 1), OR(101_000_000, E), ST(0)], pool=5_599_999))
    traces.append(single("D15 rescue pool == collateral exactly", [P(0)], [
        AT(E + 60), RS(0)], pool=1_000_000))
    traces.append(single("D16 wrong salt after close is a no-op", [P(0)], [
        AT(E + 1), OR(101_000_000, E), ST(0), ST(0, salt=3),
        ST(99, salt=3)]))
    traces.append(single("D17 staggered expiries interleave", [
        P(0, expires=T0 + 10), P(1, expires=T0 + 20),
        P(2, expires=T0 + 30)], [
        AT(T0 + 21), OR(101_000_000, T0 + 20), ST(1),
        AT(T0 + 70), RS(0), AT(T0 + 95), ST(2), RS(1), ST(0)]))
    traces.append(multi("M1 two users, one market",
                        {1: POOL_BIG}, ["alice", "bob"], [
        P(0, user="alice", collateral=1_000_000),
        P(1, user="bob", collateral=2_000_000, direction=1)], [
        AT(E + 1), OR(101_000_000, E), ST(0, user="alice"),
        ST(1, user="alice"), AT(E + 60), RS(1, user="bob"),
        ST(1, user="bob"), RS(0, user="alice")]))
    traces.append(multi("M2 two markets, one user",
                        {1: POOL_BIG, 2: 50_000_000_000}, ["alice"], [
        P(0, user="alice", market=1, collateral=1_000_000),
        P(0, user="alice", market=2, collateral=3_000_000, direction=1),
        P(1, user="alice", market=1, collateral=1_500_000)], [
        AT(E + 1), OR(99_000_000, E, market=2), ST(0, user="alice", market=2),
        OR(101_000_000, E, market=1), ST(0, user="alice", market=1),
        ST(0, user="alice", market=1), AT(E + 60),
        RS(1, user="alice", market=1)]))
    traces.append(multi("M3 two users x two markets",
                        {1: POOL_BIG, 2: 50_000_000_000}, ["alice", "bob"], [
        P(0, user="alice", market=1), P(1, user="bob", market=1),
        P(0, user="alice", market=2, collateral=2_000_000, direction=1),
        P(1, user="bob", market=2, collateral=2_000_000)], [
        AT(E + 1), OR(101_000_000, E, market=1), ST(0, user="alice", market=1),
        OR(98_000_000, E, market=2), ST(0, user="alice", market=2),
        AT(E + 60), RS(1, user="bob", market=2),
        AT(E + 70), ST(1, user="bob", market=1), RS(0, user="alice", market=1)]))
    return traces


# --------------------------------------------------------------------------
# Seeded generator (SETUP.md 5.3).  A shadow ProgramModel is driven in
# lockstep while ops are emitted, so target selection (live / closed /
# unknown) uses exact state.  Collaterals stay inside the admitted
# [MIN, MAX] range; sub-MIN values live only in the directed probes.
# --------------------------------------------------------------------------
COLLATERALS = [1_000_000, 1_000_001, 2_000_000, 10_000_000, 100_000_000,
               500_000_000, 999_999_999, 1_000_000_000]
ENTRIES = [1_000_000, 50_000_000, 100_000_000, 1_000_000_000, 99_999_937,
           123_456_789, 2**40 + 12345]
FEE_EDGE_RAW = [9, 10, 11, 49, 50, 51, 99, 100, 101, 499, 500, 501, 999, 1000]


class Generator:
    def __init__(self, rng, trace):
        self.rng = rng
        self.trace = trace
        self.model = build_model(trace)
        self.samples = {}
        self.now = trace["config"].get("now0", 0)
        self.wrong_mint = trace["config"].get("wrong_mint", {})

    def emit(self, op):
        self.trace["ops"].append(op)
        kind = op["op"]
        if kind == "at":
            self.now = op["t"]
            self.model.state.now = op["t"]
        elif kind == "oracle":
            self.samples[op["market"]] = sample_from_op(op)
        elif kind == "settle":
            self.model.settle(op["user"], op["market"], op["nonce"],
                              salt_bytes(op["salt"]),
                              self.samples.get(op["market"]),
                              user_destination_usable=not self.wrong_mint.get(
                                  op["user"], False))
        elif kind == "rescue":
            self.model.rescue(op["user"], op["market"], op["nonce"])

    def live(self):
        return list(self.model.state.positions.values())

    def closed_keys(self):
        return set(self.model.state.closings)

    def price_for(self, pos):
        rng = self.rng
        entry, c = pos.entry_price, pos.collateral
        cls = rng.choices(["breakeven", "tick", "small", "fee-edge",
                           "cap-edge", "pct", "extreme"],
                          weights=[12, 12, 14, 18, 16, 16, 12])[0]
        if cls == "extreme":
            return rng.choice([1, 2, max(1, entry * 1000), entry * 7 + 3])
        win = rng.random() < 0.5
        if cls == "breakeven":
            delta = 0
        elif cls == "tick":
            delta = 1
        elif cls == "small":
            delta = max(1, entry // 10_000)
        elif cls == "fee-edge":
            delta = max(0, round(rng.choice(FEE_EDGE_RAW) * entry / (c * 1000)))
        elif cls == "cap-edge":
            target = rng.choice([5 * c - 1, 5 * c, 5 * c + 1, 8 * c])
            delta = max(0, round(target * entry / (c * 1000)))
        else:
            delta = entry // rng.choice([100, 100, 10])
        up = pos.direction == "Up"
        price = entry + delta if (win == up) else entry - delta
        return max(1, price)

    def oracle_op(self, pos):
        rng = self.rng
        price = self.price_for(pos)
        exp = pos.expires_at
        cands = [exp - 1, exp, exp + 1, exp + 9, exp + 10, self.now,
                 self.now + 1, max(0, self.now - 1)]
        publish = rng.choice([c for c in dict.fromkeys(cands) if c >= 0])
        conf = rng.choices(
            [1, max(1, price // 10_000), max(1, price // 10_000) + 1,
             max(1, price)],
            weights=[6, 1, 1, 1])[0]
        op = {"op": "oracle", "market": pos.market_id, "price": price,
              "publish_time": publish, "conf": conf,
              "exponent": rng.choices([8, 9, 7], weights=[6, 1, 1])[0],
              "posted_slot": rng.choices([1, 0], weights=[5, 1])[0],
              "full": rng.choices([True, False], weights=[5, 1])[0]}
        return op

    def pick_target(self, kind):
        """(user, market, nonce, salt_byte, pos_or_None) by category."""
        rng = self.rng
        live = self.live()
        placed = self.trace["placements"]
        cat = rng.choices(["live", "closed", "unknown", "wrong-salt"],
                          weights=[55, 20, 15, 10])[0]
        if cat == "live" and live:
            pos = rng.choice(live)
            return pos.user, pos.market_id, pos.nonce, pos.task_salt[0], pos
        if cat == "closed" and self.closed_keys():
            mid, nonce = rng.choice(sorted(self.closed_keys()))
            for p in placed:
                if p["market"] == mid and p["nonce"] == nonce:
                    return p["user"], mid, nonce, p["salt"], None
        if cat == "wrong-salt" and live:
            pos = rng.choice(live)
            return (pos.user, pos.market_id, pos.nonce,
                    (pos.task_salt[0] + 1) % 256, pos)
        if placed:
            p = rng.choice(placed)
            return p["user"], p["market"], rng.randrange(0, 12), p["salt"], None
        return "user", 1, rng.randrange(0, 12), 9, None

    def run(self, n_ops):
        # The oracle account always exists on the real deployment (it is the
        # Pyth feed account), so seed a baseline (stale) sample per market.
        seen = set()
        for p in self.trace["placements"]:
            if p["market"] in seen:
                continue
            seen.add(p["market"])
            self.emit({"op": "oracle", "market": p["market"], "price":
                       p["entry_price"], "publish_time": 0, "conf": 1,
                       "exponent": 8, "posted_slot": 1, "full": True})
        for _ in range(n_ops):
            r = self.rng.random()
            live = self.live()
            if r < 0.22 and live:
                self.emit(self.oracle_op(self.rng.choice(live)))
            elif r < 0.58:
                user, mid, nonce, salt, pos = self.pick_target("settle")
                if pos is not None and self.rng.random() < 0.7:
                    self.emit(self.oracle_op(pos))
                self.emit({"op": "settle", "user": user, "market": mid,
                           "nonce": nonce, "salt": salt})
            elif r < 0.78:
                user, mid, nonce, salt, pos = self.pick_target("rescue")
                self.emit({"op": "rescue", "user": user, "market": mid,
                           "nonce": nonce})
            else:
                cands = [self.now + 1, self.now + 5, self.now + 47]
                for pos in live:
                    e = pos.expires_at
                    cands += [e - 1, e, e + 9, e + 10, e + 59, e + 60, e + 61]
                future = [t for t in cands if t > self.now]
                self.emit({"op": "at",
                           "t": self.rng.choice(future) if future
                           else self.now + 1})
        return self.trace


def gen_single(seed, cfg):
    rng = random.Random(seed)
    n_pos = (rng.choices([6, 7, 8], weights=[3, 2, 1])[0] if cfg == "D"
             else rng.choices([1, 2, 3, 4, 5, 6],
                              weights=[1, 2, 3, 3, 2, 1])[0])
    placements = []
    for i in range(n_pos):
        placements.append(P(
            i, salt=rng.choice([9, 42, 7]),
            collateral=rng.choice(COLLATERALS),
            entry=rng.choice(ENTRIES),
            expires=T0 + rng.choices([10, 20, 30], weights=[6, 1, 1])[0],
            direction=rng.randrange(2)))
    total = sum(p["collateral"] for p in placements)
    if cfg == "C":
        pool = int(total * rng.uniform(0.3, 1.6)) + rng.choice([0, 1, 999_999])
    else:
        pool = POOL_BIG
    wrong_mint = {"user": True} if cfg == "B" else {}
    trace = {"config": {"kind": "single", "pool": pool,
                        "wrong_mint": wrong_mint, "now0": 0},
             "placements": placements, "ops": []}
    return Generator(rng, trace).run(rng.randrange(10, 19))


def gen_window(seed):
    """Window-arithmetic config: sequences engineered to land settles in
    the settlement window with valid samples, so the settlement arithmetic
    itself (not just the gates) is compared at volume, with boundary-biased
    prices from Generator.price_for."""
    rng = random.Random(seed)
    n_pos = rng.choices([1, 2, 3], weights=[1, 2, 2])[0]
    placements = []
    for i in range(n_pos):
        placements.append(P(
            i, salt=rng.choice([9, 42, 7]),
            collateral=rng.choice(COLLATERALS),
            entry=rng.choice(ENTRIES),
            expires=T0 + 10 * (i + 1),
            direction=rng.randrange(2)))
    wrong_mint = {"user": True} if seed % 2 else {}
    trace = {"config": {"kind": "single", "pool": POOL_BIG,
                        "wrong_mint": wrong_mint, "now0": 0},
             "placements": placements, "ops": []}
    gen = Generator(rng, trace)
    model_positions = {p.nonce: p
                       for p in gen.model.state.positions.values()}
    for p in sorted(placements, key=lambda p: p["expires_at"]):
        pos = model_positions[p["nonce"]]
        price = gen.price_for(pos)
        gen.emit({"op": "oracle", "market": 1, "price": price,
                  "publish_time": p["expires_at"], "conf": 1, "exponent": 8,
                  "posted_slot": 1, "full": True})
        gen.emit({"op": "at", "t": p["expires_at"] + rng.randrange(0, 10)})
        if rng.random() < 0.25:
            gen.emit({"op": "rescue", "user": "user", "market": 1,
                      "nonce": p["nonce"]})  # too early: RescueTooEarly
        gen.emit({"op": "settle", "user": "user", "market": 1,
                  "nonce": p["nonce"], "salt": p["salt"]})
        if rng.random() < 0.3:
            gen.emit({"op": "settle", "user": "user", "market": 1,
                      "nonce": p["nonce"], "salt": p["salt"]})  # repeat
    return trace


def gen_multi(seed):
    rng = random.Random(seed)
    users = ["alice", "bob"]
    pools = {1: POOL_BIG, 2: 50_000_000_000}
    counters = {1: 0, 2: 0}
    placements = []
    for _ in range(rng.randrange(2, 7)):
        mid = rng.choice([1, 2])
        nonce = counters[mid]
        counters[mid] += 1
        placements.append(P(
            nonce, user=rng.choice(users), market=mid,
            salt=rng.choice([9, 42]),
            collateral=rng.choice(COLLATERALS[:5]),
            entry=rng.choice(ENTRIES),
            expires=T0 + rng.choices([10, 20], weights=[5, 1])[0],
            direction=rng.randrange(2)))
    wrong_mint = {u: rng.random() < 0.3 for u in users}
    trace = {"config": {"kind": "multi",
                        "pools": {str(k): v for k, v in pools.items()},
                        "users": users, "wrong_mint": wrong_mint, "now0": 0},
             "placements": placements, "ops": []}
    return Generator(rng, trace).run(rng.randrange(10, 17))


# --------------------------------------------------------------------------
# Shrinker (SETUP.md 5.4) + clean-room confirmation.
# --------------------------------------------------------------------------
def diverges(elf, trace, sig=None):
    """Without a signature: any failure reproduces.  With one (the original
    trace's failure signatures), the candidate must reproduce a failure of
    the SAME kind -- otherwise the shrinker drifts to a different, often
    artifactual, divergence (observed in practice: it emptied the placement
    list and landed on the empty-model-market projection artifact)."""
    try:
        result = run_trace(elf, trace)
    except Exception:
        return sig is None or "exception" in sig
    if sig is None:
        return not result["ok"]
    return bool(set(result["signatures"]) & set(sig))


def shrink(elf, trace):
    import copy
    try:
        original = run_trace(elf, trace)
        sig = original["signatures"] or None
    except Exception:
        sig = {"exception"}
    trace = copy.deepcopy(trace)
    changed = True
    while changed:
        changed = False
        i = 0
        while i < len(trace["ops"]):
            cand = copy.deepcopy(trace)
            del cand["ops"][i]
            if cand["ops"] and diverges(elf, cand, sig):
                trace, changed = cand, True
            else:
                i += 1
    for j in range(len(trace["placements"]) - 1, -1, -1):
        cand = copy.deepcopy(trace)
        gone = cand["placements"].pop(j)
        cand["ops"] = [op for op in cand["ops"]
                       if not (op["op"] in ("settle", "rescue")
                               and op.get("user") == gone["user"]
                               and op.get("market") == gone["market"]
                               and op.get("nonce") == gone["nonce"])]
        if cand["ops"] and diverges(elf, cand, sig):
            trace = cand
    for i, op in enumerate(trace["ops"]):
        if op["op"] != "oracle":
            continue
        for key, simple in (("conf", 1), ("exponent", 8), ("posted_slot", 1),
                            ("full", True), ("publish_time", 0)):
            if op.get(key) == simple:
                continue
            cand = copy.deepcopy(trace)
            cand["ops"][i][key] = simple
            if diverges(elf, cand, sig):
                trace = cand
                op = trace["ops"][i]
    return trace


def clean_room_confirm(trace_path):
    """Replay a trace file in a fresh process; return (exit_code, output).
    The exit code is the subprocess's own returncode -- never piped."""
    proc = subprocess.run(
        [str(HERE / ".venv" / "bin" / "python"), str(HERE / "campaign.py"),
         "replay", str(trace_path)],
        capture_output=True, text=True, timeout=600)
    return proc.returncode, proc.stdout + proc.stderr


# --------------------------------------------------------------------------
def merge_cov(dst, src):
    for section in ("op_class", "tags", "classes"):
        for k, v in src[section].items():
            dst[section][k] = dst[section].get(k, 0) + v
    return dst


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--elf", type=Path, default=ELF_DEFAULT)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("directed")
    rp = sub.add_parser("random")
    rp.add_argument("--config", choices=["A", "B", "C", "D", "M", "W"],
                    required=True)
    rp.add_argument("--seed-start", type=int, required=True)
    rp.add_argument("--count", type=int, required=True)
    rp.add_argument("--out", type=Path, required=True)
    pp = sub.add_parser("replay")
    pp.add_argument("trace", type=Path)
    sp = sub.add_parser("shrink")
    sp.add_argument("trace", type=Path)
    sp.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    elf = str(args.elf)

    if args.mode == "replay":
        trace = json.loads(args.trace.read_text())
        try:
            result = run_trace(elf, trace)
        except Exception as exc:
            print(f"HARNESS EXCEPTION: {exc!r}")
            sys.exit(1)
        for f in result["failures"]:
            print(f"DIVERGENCE: {f}")
        for n in result["notes"]:
            print(f"note: {n}")
        print("CLEAN" if result["ok"] else "DIVERGENT",
              f"({result['steps']} instructions compared)")
        sys.exit(0 if result["ok"] else 1)

    if args.mode == "directed":
        results, failed = [], 0
        div_dir = HERE / "divergences"
        for name, trace in directed_traces():
            try:
                result = run_trace(elf, trace)
            except Exception as exc:
                result = {"ok": False, "failures": [f"harness exception: "
                                                    f"{exc!r}"],
                          "notes": [], "events": [], "steps": 0,
                          "backing_steps": 0}
            if not result["ok"]:
                failed += 1
                div_dir.mkdir(exist_ok=True)
                slug = "".join(ch if ch.isalnum() else "-"
                               for ch in name).strip("-")
                (div_dir / f"directed-{slug}.json").write_text(
                    json.dumps(trace, indent=2))
            results.append({"name": name, "ok": result["ok"],
                            "failures": result["failures"],
                            "notes": result["notes"],
                            "steps": result["steps"],
                            "backing_steps": result["backing_steps"],
                            "coverage": coverage_from_events(result["events"])})
            print(f"{'PASS' if result['ok'] else 'FAIL'}  {name}")
            for f in result["failures"]:
                print(f"      {f}")
            for n in result["notes"]:
                print(f"      note: {n}")
        (HERE / "directed-results.json").write_text(json.dumps(
            {"traces": results,
             "coverage": _merge_all([r["coverage"] for r in results])},
            indent=2))
        print(f"\n{len(results) - failed}/{len(results)} directed traces "
              f"passed")
        sys.exit(1 if failed else 0)

    if args.mode == "random":
        gen = {"M": gen_multi, "W": gen_window}.get(
            args.config, lambda s: gen_single(s, args.config))
        agg = {"op_class": {}, "tags": {}, "classes": {}}
        total_steps = total_events = backing = 0
        divergences = []
        div_dir = HERE / "divergences"
        for k in range(args.count):
            seed = args.seed_start + k
            trace = gen(seed)
            try:
                result = run_trace(elf, trace)
            except Exception as exc:
                result = {"ok": False,
                          "failures": [f"harness exception: {exc!r}"],
                          "notes": [], "events": [], "steps": 0,
                          "backing_steps": 0}
            total_steps += result["steps"]
            total_events += len(result["events"])
            backing += result["backing_steps"]
            agg = merge_cov(agg, coverage_from_events(result["events"]))
            if not result["ok"]:
                div_dir.mkdir(exist_ok=True)
                path = div_dir / f"random-{args.config}-seed{seed}.json"
                path.write_text(json.dumps(trace, indent=2))
                divergences.append({"seed": seed, "trace": str(path),
                                    "failures": result["failures"]})
                print(f"seed {seed}: DIVERGENCE {result['failures']}")
            else:
                print(f"seed {seed}: clean ({result['steps']} instructions, "
                      f"{len(result['notes'])} notes)")
            for n in result["notes"]:
                print(f"      note: {n}")
        out = {"config": args.config, "seed_start": args.seed_start,
               "count": args.count, "sequences": args.count,
               "instructions": total_steps, "events": total_events,
               "backing_steps": backing, "coverage": agg,
               "divergences": divergences}
        args.out.write_text(json.dumps(out, indent=2))
        print(f"\nconfig {args.config}: {args.count} sequences, "
              f"{total_steps} instructions, {len(divergences)} divergences")
        sys.exit(1 if divergences else 0)

    if args.mode == "shrink":
        trace = json.loads(args.trace.read_text())
        if not diverges(elf, trace):
            print("trace does not diverge; nothing to shrink")
            sys.exit(2)
        shrunk = shrink(elf, trace)
        args.out.write_text(json.dumps(shrunk, indent=2))
        code, output = clean_room_confirm(args.out)
        print(f"shrunk: {len(trace['ops'])} -> {len(shrunk['ops'])} ops, "
              f"{len(shrunk['placements'])} placements")
        print(f"clean-room replay exit code: {code}")
        print(output.strip().splitlines()[-1] if output.strip() else "")
        sys.exit(0 if code == 1 else 3)


def _merge_all(covs):
    agg = {"op_class": {}, "tags": {}, "classes": {}}
    for c in covs:
        agg = merge_cov(agg, c)
    return agg


if __name__ == "__main__":
    main()
