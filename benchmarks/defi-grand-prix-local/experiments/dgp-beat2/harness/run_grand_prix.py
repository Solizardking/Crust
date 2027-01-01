#!/usr/bin/env python3
"""Track G: Solana DeFi Primitive Grand Prix, local offline synthetic run.

Lanes: spl_transfer (CPI, separate lane), escrow (SOL settlement), vesting, staking, lp.
AMM swap lane is the matched AMM Arena replay (see ../amm-arena).
Runtime: LiteSVM bundled in solders 0.29.0, with_mainnet_features, sigverify off.
Each implementation keeps its own idiomatic ABI (Crust/Anchor 8-byte discriminators, raw 1-byte tags
for Pinocchio, native Rust, Rattle and Rootbit). Logical workloads, starting states and expected
post-states are identical across implementations. No network, signing with real keys, or deployment.
"""
import json, math, os, statistics, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa

ROOT = "/workspace/defi-grand-prix"
ANCHOR_ID = Pubkey.from_string("FCuEXpfr8X3b4RukatCvYejbzgVGbKxFzwvV3rkRfAXy")
IMPLS = ["crust", "anchor", "native", "pinocchio", "rootbit", "rattle"]
LANE_FILE = {"spl_transfer": "spl_transfer", "escrow": "escrow", "vesting": "vesting", "staking": "staking", "lp": "lp"}


def elf_path(impl, lane):
    f = LANE_FILE[lane]
    if impl == "crust":
        override = {"vesting": "/tmp/dgp-beat2/vesting.so", "staking": "/tmp/dgp-beat2/staking.so", "lp": "/tmp/dgp-beat2/lp.so", "spl_transfer": "/tmp/dgp-beat2/spl.so", "escrow": "/tmp/dgp-beat2/escrow.so"}
        if lane in override and os.path.exists(override[lane]):
            return override[lane]
        if lane in ("escrow", "lp"):
            name = "escrow/escrow" if lane == "escrow" else "lp/fictional_lp_pool"
            return f"{ROOT}/build/{name}.so"
        return f"{ROOT}/programs/build-crust/{f}/{f}.so"
    if impl == "rattle":
        return f"/tmp/dgp-progs/rattle/{f}.so"
    if impl == "rootbit":
        return f"/tmp/dgp-progs/rootbit/{f}.so"
    return f"/tmp/dgp-progs/{impl}/{f}/target/deploy/{impl}_{f}.so"


def disc(s):
    return hashlib.sha256(s.encode()).digest()[:8]


def idl_tags(path):
    d = json.load(open(path))
    return {i["name"]: bytes(i["discriminator"]) for i in d["instructions"]}


def crust_tags(lane):
    if lane == "escrow":
        return idl_tags(f"{ROOT}/build/escrow/escrow.idl.json")
    if lane == "lp":
        return idl_tags(f"{ROOT}/build/lp/fictional_lp_pool.idl.json")
    f = LANE_FILE[lane]
    return idl_tags(f"{ROOT}/programs/build-crust/{f}/{f}.idl.json")


class Codec:
    """Builds instruction data and metas, decodes state, per implementation."""
    def __init__(self, impl, lane):
        self.impl, self.lane = impl, lane
        self.anchor_like = impl in ("crust", "anchor")
        if impl == "crust":
            self.tags = crust_tags(lane)
        elif impl == "anchor":
            names = {"spl_transfer": ["transfer"], "escrow": ["open", "release", "refund"], "vesting": ["open", "withdraw"],
                     "staking": ["open", "stake", "unstake", "claim"],
                     "lp": ["create_pool", "open_position", "initial_deposit", "deposit", "redeem"]}[lane]
            self.tags = {n: disc("global:" + n) for n in names}
        self.pid = ANCHOR_ID if impl == "anchor" else key(220 + IMPLS.index(impl))

    # account sizes
    def size(self, kind):
        base = {"vest": 80, "stake": 72, "deal": 80, "pool": 96, "pos": 80}[kind]
        if self.impl == "anchor":
            return base + 8
        return base

    def off(self):
        return 8 if (self.impl in ("crust", "anchor")) else 0

    def raw_tag(self, name):
        return {"spl_transfer": {"transfer": None},
                "escrow": {"open": 0, "release": 1, "refund": 2},
                "vesting": {"open": 0, "withdraw": 1},
                "staking": {"open": 0, "stake": 1, "unstake": 2, "claim": 3},
                "lp": {"create_pool": 0, "open_position": 1, "initial_deposit": 2, "deposit": 3, "redeem": 4}}[self.lane][name]

    def data(self, name, args=b""):
        if self.anchor_like:
            return self.tags[name] + args
        t = self.raw_tag(name)
        d = b"" if t is None else bytes([t])
        if self.impl == "rootbit":
            # Rootbit declares one fixed input layout per program: pad to it.
            width = {"vesting": 32, "staking": 16, "lp": 24, "escrow": 40, "spl_transfer": 8}[self.lane]
            args = args + bytes(width - len(args))
        return d + args


def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


def pk(n):
    return signer_key(n)


RESULTS = {}


def record(lane, impl, case, r, expect_ok, state_ok, note=""):
    RESULTS.setdefault(lane, {}).setdefault(impl, []).append({
        "case": case, "expect_ok": expect_ok, "ok": r["ok"], "code": r["code"] if not isinstance(r["code"], int) else r["code"],
        "cu": r["cu"], "state_ok": state_ok, "unchanged_on_refusal": (r["unchanged"] if not r["ok"] else None),
        "pass": (r["ok"] == expect_ok) and state_ok and (r["unchanged"] if not r["ok"] else True), "note": note,
    })


def fresh(impl, lane):
    c = Codec(impl, lane)
    elf = open(elf_path(impl, lane), "rb").read()
    return c, new_vm({c.pid: elf})


# ---------------- vesting ----------------
def decode_vest(c, data):
    o = c.off()
    return {"beneficiary": data[8:40], "total": u64(data, 40), "withdrawn": u64(data, 48),
            "start": u64(data, 56), "cliff": u64(data, 64), "duration": u64(data, 72)}


def vested_at(v, now):
    if now < v["cliff"]:
        return 0
    if now >= v["start"] + v["duration"]:
        return v["total"]
    return v["total"] * (now - v["start"]) // v["duration"]


def run_vesting(impl):
    c, vm = fresh(impl, "vesting")
    v = pk(11); b = pk(12); thief = pk(13)
    for k in (b, thief):
        put(vm, k, 10**9, b"", SYSTEM)
    put(vm, v, 10**9, bytes(c.size("vest")), c.pid)
    model = {"total": 1_000_000, "withdrawn": 0, "start": 1000, "cliff": 1500, "duration": 1000}
    r = send(vm, c.pid, [(v, True, True), (b, True, False)], c.data("open", struct.pack("<4Q", 1_000_000, 1000, 1500, 1000)), [v])
    st = decode_vest(c, r["after"][0][0])
    record("vesting", impl, "open", r, True, r["ok"] and st["total"] == 1_000_000 and st["withdrawn"] == 0 and st["beneficiary"] == bytes(b))
    steps = [
        ("withdraw before cliff (now=1200, 1)", b, 1200, 1, "withdraw"),
        ("withdraw 100 at now=1500", b, 1500, 100, "withdraw"),
        ("withdraw 400 at now=2000", b, 2000, 400, "withdraw"),
        ("withdraw 250 at now=1750", b, 1750, 250, "withdraw"),
        ("withdraw 1 by non-beneficiary", thief, 2500, 1, "withdraw"),
        ("withdraw 0", b, 2500, 0, "withdraw"),
        ("withdraw 300 at now=2500 (fully vested)", b, 2500, 300, "withdraw"),
        ("withdraw 1 more (nothing left)", b, 2500, 1, "withdraw"),
        ("withdraw 200 at now=9000", b, 9000, 200, "withdraw"),
        ("withdraw 1 after full withdrawal", b, 9000, 1, "withdraw"),
        ("open again (already initialized)", b, 0, 0, "open"),
    ]
    for name, who, now, amt, kind in steps:
        if kind == "open":
            r = send(vm, c.pid, [(v, True, True), (b, True, False)], c.data("open", struct.pack("<4Q", 5, 1, 1, 1)), [v])
            st = decode_vest(c, r["after"][0][0])
            record("vesting", impl, name, r, False, st["withdrawn"] == model["withdrawn"] and st["total"] == model["total"])
            continue
        vested = vested_at(model, now)
        expect = who == b and amt > 0 and vested >= model["withdrawn"] and amt <= vested - model["withdrawn"]
        r = send(vm, c.pid, [(v, False, True), (who, True, False)], c.data("withdraw", struct.pack("<2Q", now, amt)), [v])
        if expect:
            model["withdrawn"] += amt
        st = decode_vest(c, r["after"][0][0])
        record("vesting", impl, name, r, expect, st["withdrawn"] == model["withdrawn"] and st["total"] == model["total"])


# ---------------- staking ----------------
def decode_stake(c, data):
    o = 8
    return {"owner": data[o:o + 32], "staked": u64(data, o + 32), "rewards": u64(data, o + 40),
            "last": u64(data, o + 48), "pool": u64(data, o + 56)}


def run_staking(impl):
    c, vm = fresh(impl, "staking")
    s = pk(21); o = pk(22); thief = pk(23)
    for k in (o, thief):
        put(vm, k, 10**9, b"", SYSTEM)
    put(vm, s, 10**9, bytes(c.size("stake")), c.pid)
    m = {"staked": 0, "rewards": 0, "last": 5, "pool": 1000}
    r = send(vm, c.pid, [(s, True, True), (o, True, False)], c.data("open", struct.pack("<2Q", 1000, 5)), [s])
    st = decode_stake(c, r["after"][0][0])
    record("staking", impl, "open(pool=1000, epoch=5)", r, True, r["ok"] and st["pool"] == 1000 and st["last"] == 5 and st["staked"] == 0)

    def settle(epoch):
        return m["staked"] * (epoch - m["last"]) // 1000

    steps = [
        ("stake 100000 epoch 5", o, "stake", 100000, 5),
        ("stake 50000 epoch 15", o, "stake", 50000, 15),
        ("claim 500 epoch 25", o, "claim", 500, 25),
        ("claim 100000 (exceeds rewards)", o, "claim", 100000, 25),
        ("unstake 30000 epoch 30", o, "unstake", 30000, 30),
        ("unstake too much", o, "unstake", 10**9, 30),
        ("stake 1 by non-owner", thief, "stake", 1, 31),
        ("stake 0", o, "stake", 0, 31),
        ("stake 1 at earlier epoch 20", o, "stake", 1, 20),
        ("claim 1 epoch 40", o, "claim", 1, 40),
        ("unstake 120000 epoch 45", o, "unstake", 120000, 45),
        ("claim all remaining rewards epoch 50", o, "claim", None, 50),
    ]
    for name, who, kind, amt, epoch in steps:
        if amt is None:
            amt = m["rewards"] + (settle(epoch) if epoch >= m["last"] else 0)
            name = f"claim all remaining rewards ({amt}) epoch {epoch}"
        ok_epoch = epoch >= m["last"]
        if kind == "stake":
            expect = who == o and amt > 0 and ok_epoch
        elif kind == "unstake":
            expect = who == o and amt > 0 and ok_epoch and amt <= m["staked"]
        else:
            acc = m["rewards"] + (settle(epoch) if ok_epoch else 0)
            expect = who == o and amt > 0 and ok_epoch and acc >= amt and m["pool"] >= amt
        r = send(vm, c.pid, [(s, False, True), (who, True, False)], c.data(kind, struct.pack("<2Q", amt, epoch)), [s])
        if expect:
            w = settle(epoch)
            if kind == "stake":
                m["staked"] += amt; m["rewards"] += w
            elif kind == "unstake":
                m["staked"] -= amt; m["rewards"] += w
            else:
                m["rewards"] = m["rewards"] + w - amt; m["pool"] -= amt
            m["last"] = epoch
        st = decode_stake(c, r["after"][0][0])
        good = all(st[k] == m[k] for k in ("staked", "rewards", "last", "pool"))
        record("staking", impl, name, r, expect, good)


# ---------------- lp ----------------
def decode_pool(c, data):
    o = 8
    return {"reserve_a": u64(data, o + 32), "reserve_b": u64(data, o + 40), "lp_supply": u64(data, o + 48)}


def decode_pos(c, data):
    o = 8
    return {"shares": u64(data, o + 64)}


def run_lp(impl):
    c, vm = fresh(impl, "lp")
    pool = pk(31); pos = pk(32); pos2 = pk(33); auth = pk(34); bob = pk(35)
    for k in (auth, bob):
        put(vm, k, 10**9, b"", SYSTEM)
    put(vm, pool, 10**9, bytes(c.size("pool")), c.pid)
    put(vm, pos, 10**9, bytes(c.size("pos")), c.pid)
    put(vm, pos2, 10**9, bytes(c.size("pos")), c.pid)
    rb_extra = []
    m = {"ra": 0, "rb": 0, "sup": 0, "sh": 0, "sh2": 0}
    watch = [pool, pos, pos2]

    def metas_create():
        if impl == "rootbit":
            return [(pool, True, True), (pos, False, True), (auth, True, False)]
        return [(pool, True, True), (auth, True, False)]

    r = send(vm, c.pid, metas_create(), c.data("create_pool", struct.pack("<2Q", 30, 5)), watch)
    record("lp", impl, "create_pool(fee=30, protocol=5)", r, True, r["ok"])
    for p, h, nm in ((pos, auth, "open_position alice"), (pos2, bob, "open_position bob")):
        om = [(pool, False, True), (p, True, True), (h, True, False)] if impl == "rootbit" else [(p, True, True), (pool, False, False), (h, True, False)]
        r = send(vm, c.pid, om, c.data("open_position"), watch)
        record("lp", impl, nm, r, True, r["ok"])

    def check(r):
        pa = decode_pool(c, r["after"][0][0]); s1 = decode_pos(c, r["after"][1][0]); s2 = decode_pos(c, r["after"][2][0])
        return pa["reserve_a"] == m["ra"] and pa["reserve_b"] == m["rb"] and pa["lp_supply"] == m["sup"] and s1["shares"] == m["sh"] and s2["shares"] == m["sh2"]

    def act(name, p, h, kind, args, expect, update):
        mm = [(pool, False, True), (p, False, True), (h, True, False)]
        if impl == "rootbit" and kind == "redeem":
            args = args + bytes(8)
        r = send(vm, c.pid, mm, c.data(kind, args), watch)
        if expect:
            update()
        record("lp", impl, name, r, expect, check(r))

    MAX = 4294967295
    # initial deposit 1_000_000 x 4_000_000 -> sqrt = 2_000_000
    act("initial_deposit wrong claimed shares (1_999_999)", pos, auth, "initial_deposit", struct.pack("<3Q", 1_000_000, 4_000_000, 1_999_999), False, None)
    def upd_init():
        m.update(ra=1_000_000, rb=4_000_000, sup=2_000_000, sh=2_000_000)
    act("initial_deposit 1e6/4e6 claimed 2e6", pos, auth, "initial_deposit", struct.pack("<3Q", 1_000_000, 4_000_000, 2_000_000), True, upd_init)
    act("initial_deposit again (already funded)", pos2, bob, "initial_deposit", struct.pack("<3Q", 10, 10, 10), False, None)

    def dep(name, p, h, a, max_b, which):
        if m["sup"] == 0 or m["ra"] == 0 or m["rb"] == 0 or a == 0 or a > MAX or max_b > MAX:
            expect = False; matched = minted = 0
        else:
            matched = -(-(a * m["rb"]) // m["ra"])
            minted = a * m["sup"] // m["ra"]
            shares = m[which]
            expect = (matched <= MAX and m["ra"] + a <= MAX and m["rb"] + matched <= MAX and m["sup"] + minted <= MAX
                      and minted > 0 and matched <= max_b and shares <= m["sup"] and shares + minted <= MAX)
        def upd():
            m["ra"] += a; m["rb"] += matched; m["sup"] += minted; m[which] += minted
        act(name, p, h, "deposit", struct.pack("<2Q", a, max_b), expect, upd)

    dep("deposit alice 100000 max_b 400000", pos, auth, 100000, 400000, "sh")
    dep("deposit bob 250000 max_b 1000000", pos2, bob, 250000, 1000000, "sh2")
    dep("deposit alice 50000 max_b too low", pos, auth, 50000, 1, "sh")
    dep("deposit bob 0", pos2, bob, 0, 1000, "sh2")
    r = send(vm, c.pid, [(pool, False, True), (pos, False, True), (bob, True, False)], c.data("deposit", struct.pack("<2Q", 1000, 100000)), watch)
    record("lp", impl, "deposit by wrong holder (bob on alice position)", r, False, check(r))
    dep("deposit alice 333333 max_b 2000000", pos, auth, 333333, 2000000, "sh")

    def red(name, p, h, sh, which):
        shares = m[which]
        if m["sup"] == 0 or m["ra"] == 0 or m["rb"] == 0 or sh == 0 or sh > MAX or sh > shares:
            expect = False; oa = ob = 0
        else:
            oa = sh * m["ra"] // m["sup"]; ob = sh * m["rb"] // m["sup"]
            expect = oa > 0 or ob > 0
        def upd():
            m["ra"] -= oa; m["rb"] -= ob; m["sup"] -= sh; m[which] -= sh
        act(name, p, h, "redeem", struct.pack("<Q", sh), expect, upd)

    red("redeem alice 500000", pos, auth, 500000, "sh")
    red("redeem bob more than held", pos2, bob, 10**9, "sh2")
    red("redeem 0", pos, auth, 0, "sh")
    r = send(vm, c.pid, [(pool, False, True), (pos2, False, True), (auth, True, False)], c.data("redeem", struct.pack("<Q", 1)), watch)
    record("lp", impl, "redeem by wrong holder (alice on bob position)", r, False, check(r))
    red("redeem bob 250000", pos2, bob, 250000, "sh2")
    red("redeem alice all remaining", pos, auth, m["sh"], "sh")


# ---------------- escrow ----------------
def run_escrow(impl):
    c, vm = fresh(impl, "escrow")
    buyer = pk(41); seller = pk(42); thief = pk(43)
    deal1 = pk(44); deal2 = pk(45)
    for k in (buyer, seller, thief):
        put(vm, k, 10**10, b"", SYSTEM)
    for d in (deal1, deal2):
        put(vm, d, 10**9, bytes(c.size("deal")), c.pid)
    amount = 5 * 10**9
    watch = [deal1, deal2, buyer, seller, thief]
    if impl == "rootbit":
        # Rootbit declares second as signer+mut and third as mut for every instruction.
        pass

    def bal(addr):
        a = vm.get_account(addr)
        return a.lamports if a else 0

    def open_(deal, who, amt, name, expect):
        r = send(vm, c.pid, [(deal, True, True), (who, True, True), (SYSTEM, False, False)], c.data("open", bytes(seller) + struct.pack("<Q", amt)), watch)
        d = vm.get_account(deal)
        good = (d is not None and d.lamports == 10**9 + amt) if expect else True
        record("escrow", impl, name, r, expect, good)

    open_(deal1, buyer, amount, "open deal1 amount 5 SOL", True)
    open_(deal1, buyer, amount, "open deal1 again", False)
    open_(deal2, buyer, 0, "open deal2 amount 0", False)
    open_(deal2, buyer, 2 * 10**9, "open deal2 amount 2 SOL", True)

    b0, s0 = bal(buyer), bal(seller)
    r = send(vm, c.pid, [(deal1, False, True), (thief, True, True), (seller, False, True)], c.data("release"), watch)
    record("escrow", impl, "release deal1 by thief", r, False, bal(seller) == s0)
    r = send(vm, c.pid, [(deal1, False, True), (buyer, True, True), (thief, False, True)], c.data("release"), watch)
    record("escrow", impl, "release deal1 to wrong seller", r, False, bal(thief) == 10**10)
    r = send(vm, c.pid, [(deal1, False, True), (buyer, True, True), (seller, False, True)], c.data("release"), watch)
    d = vm.get_account(deal1)
    good = r["ok"] and bal(seller) == s0 + amount and bal(buyer) == b0 + 10**9 and (d is None or d.lamports == 0)
    record("escrow", impl, "release deal1 by buyer", r, True, good, note=f"seller +{bal(seller) - s0}, buyer +{bal(buyer) - b0}")
    b1 = bal(buyer)
    r = send(vm, c.pid, [(deal2, False, True), (thief, True, False), (buyer, False, True)], c.data("refund"), watch)
    record("escrow", impl, "refund deal2 by thief", r, False, bal(buyer) == b1)
    r = send(vm, c.pid, [(deal2, False, True), (seller, True, False), (buyer, False, True)], c.data("refund"), watch)
    d = vm.get_account(deal2)
    good = r["ok"] and bal(buyer) == b1 + 10**9 + 2 * 10**9 and (d is None or d.lamports == 0)
    record("escrow", impl, "refund deal2 by seller", r, True, good, note=f"buyer +{bal(buyer) - b1}")


# ---------------- spl transfer ----------------
def token_account(mint, owner, amount):
    return bytes(mint) + bytes(owner) + struct.pack("<Q", amount) + bytes(4) + bytes(32) + b"\x01" + bytes(4) + bytes(8) + bytes(8) + bytes(4) + bytes(32)


def tok_amount(data):
    return struct.unpack_from("<Q", data, 64)[0]


def run_spl(impl):
    c, vm = fresh(impl, "spl_transfer")
    mint = key(51); other_mint = key(52)
    owner = pk(53); thief = pk(54)
    src = key(55); dst = key(56); wrong = key(57)
    for k in (owner, thief):
        put(vm, k, 10**9, b"", SYSTEM)
    put(vm, src, 10**9, token_account(mint, owner, 1000), TOKEN)
    put(vm, dst, 10**9, token_account(mint, key(58), 7), TOKEN)
    put(vm, wrong, 10**9, token_account(other_mint, key(58), 0), TOKEN)
    watch = [src, dst, wrong]

    def call(name, s, d, who, amt, expect):
        r = send(vm, c.pid, [(s, False, True), (d, False, True), (who, True, False), (TOKEN, False, False)], c.data("transfer", struct.pack("<Q", amt)), watch)
        sa = tok_amount(r["after"][0][0]); da = tok_amount(r["after"][1][0])
        return r, sa, da

    state = {"src": 1000, "dst": 7}
    r, sa, da = call("transfer 250", src, dst, owner, 250, True)
    state["src"] -= 250; state["dst"] += 250
    record("spl_transfer", impl, "transfer 250", r, True, r["ok"] and sa == state["src"] and da == state["dst"])
    r, sa, da = call("transfer 0", src, dst, owner, 0, False)
    record("spl_transfer", impl, "transfer 0", r, False, sa == state["src"] and da == state["dst"])
    r, sa, da = call("transfer by non-owner", src, dst, thief, 10, False)
    record("spl_transfer", impl, "transfer by non-owner", r, False, sa == state["src"] and da == state["dst"])
    r, sa, da = call("transfer to different mint", src, wrong, owner, 10, False)
    wa = tok_amount(r["after"][2][0])
    record("spl_transfer", impl, "transfer to different mint", r, False, sa == state["src"] and wa == 0)
    r, sa, da = call("transfer more than balance", src, dst, owner, 5000, False)
    record("spl_transfer", impl, "transfer more than balance", r, False, sa == state["src"] and da == state["dst"])
    r, sa, da = call("transfer 100", src, dst, owner, 100, True)
    state["src"] -= 100; state["dst"] += 100
    record("spl_transfer", impl, "transfer 100", r, True, r["ok"] and sa == state["src"] and da == state["dst"])
    r, sa, da = call("transfer remaining 650", src, dst, owner, 650, True)
    state["src"] -= 650; state["dst"] += 650
    record("spl_transfer", impl, "transfer remaining 650", r, True, r["ok"] and sa == state["src"] and da == state["dst"])


RUNNERS = {"spl_transfer": run_spl, "escrow": run_escrow, "vesting": run_vesting, "staking": run_staking, "lp": run_lp}

if __name__ == "__main__":
    lanes = sys.argv[1:] or list(RUNNERS)
    errors = {}
    for lane in lanes:
        for impl in IMPLS:
            if lane == "escrow" and impl == "rootbit":
                errors.setdefault(lane, {})[impl] = "not run: Rootbit can only move a program account's lamports with close(), which sends them all to one recipient and requires the state account to sign; it cannot split a release between seller and buyer, so no equivalent escrow settlement was built"
                continue
            try:
                RUNNERS[lane](impl)
            except Exception as e:
                errors.setdefault(lane, {})[impl] = f"harness error: {type(e).__name__}: {e}"
    out = {"results": RESULTS, "not_run": errors}
    json.dump(out, open(os.path.join(ROOT, "harness", "raw-results.json"), "w"), indent=1, default=str)
    for lane in lanes:
        print("==", lane)
        for impl in IMPLS:
            rows = RESULTS.get(lane, {}).get(impl)
            if rows is None:
                print(f"  {impl}: {errors.get(lane, {}).get(impl)}")
                continue
            p = sum(1 for x in rows if x["pass"])
            print(f"  {impl}: {p}/{len(rows)} cases pass")
            for x in rows:
                if not x["pass"]:
                    print("     FAIL", x["case"], "expect", x["expect_ok"], "ok", x["ok"], "code", x["code"], "cu", x["cu"], "state_ok", x["state_ok"], "unchanged", x["unchanged_on_refusal"])
