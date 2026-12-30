"""M27's program with Chainlink's price on Devnet, or the same steps on a private cluster first.

    python devnet.py deploy --url URL --keys FOLDER --tools FOLDER/WITH/solana --elf PATCHED-V3.so
    python devnet.py market --url URL --keys FOLDER
    python devnet.py watch  --url URL --keys FOLDER --minutes 10

URL is https://api.devnet.solana.com or http://127.0.0.1:PORT, and mainnet is refused. FOLDER is outside every repository, has ``payer.json``
and ``program.json``, and gets the other keys. ``state.json`` there has public facts only. A step that is done is not sent again, and
nothing is sent once the payer has spent 4 test SOL. Test tokens only. Preflight finds a refusal before it is sent and paid for.
"""
import argparse
import base64
from collections import Counter
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sources                                                                                                      # noqa: E402
from solders.hash import Hash                                                                                       # noqa: E402
from solders.keypair import Keypair                                                                                 # noqa: E402
from solders.pubkey import Pubkey                                                                                   # noqa: E402

compare, positions = sources.compare, sources.positions
DEVNET, DEVNET_GENESIS = "https://api.devnet.solana.com", "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
MAINNET_GENESIS = "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"
LOADER = Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")
RECORD = json.loads(sources.RECORDS["chainlink-devnet"].read_text())
FEED, STORE = Pubkey.from_string(RECORD["feed"]), RECORD["store"]
NAMES = ("market", "mint", "keeper", "long", "long_book", "long_purse", "short", "short_book", "short_purse")
SINGLES, GAP = 5, .3
OWNER = "EVDV9jkJx3E7U2vfsZkKdYjKv7TFBZGUv7ekZQdjnJCe"                              # has the upgrade right on Devnet since the hand-over


def check(good, why):
    if not good:
        raise SystemExit(f"stopped: {why}")


class Refused(Exception):
    pass


class Link:
    def __init__(self, url, folder):
        check(url == DEVNET or url.startswith("http://127.0.0.1:"), "only Devnet or this computer")
        check(folder.stat().st_mode & 0o077 == 0, "other users can read the key folder")
        self.url, self.folder, self.path = url, folder, folder / "state.json"
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if url != DEVNET else urllib.request.build_opener()
        self.limit = (4 if url == DEVNET else 12) * 10**9                     # storage costs about 2.7 times as much on a new private cluster
        genesis = self.rpc("getGenesisHash")
        check(genesis != MAINNET_GENESIS and (genesis == DEVNET_GENESIS) == (url == DEVNET), "another network")
        self.payer = self.key("payer", make=False)
        self.state = json.loads(self.path.read_text()) if self.path.exists() else {"genesis": genesis, "payer": str(self.payer.pubkey()), "start_lamports": self.balance(), "steps": []}
        check((self.state["genesis"], self.state["payer"]) == (genesis, str(self.payer.pubkey())), "this folder belongs to another network or payer")

    def key(self, name, make=True):
        path = self.folder / f"{name}.json"
        if not path.exists():
            check(make, f"{name}.json is missing")
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
                out.write(json.dumps(list(bytes(Keypair()))))
        return Keypair.from_bytes(bytes(json.loads(path.read_text())))

    def save(self):
        fresh = self.path.with_suffix(".new")
        fresh.write_text(json.dumps(self.state, indent=1) + "\n")
        fresh.replace(self.path)

    def rpc(self, method, *params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        for wait in (2, 5, 10, 20, None):
            try:
                with self.opener.open(urllib.request.Request(self.url, body, {"content-type": "application/json", "user-agent": "python"}), timeout=20) as reply:
                    answer = json.load(reply)
                break
            except OSError as error:                                          # the same bytes again; a signed transaction counts once
                if wait is None or (isinstance(error, urllib.error.HTTPError) and error.code not in (429, 502, 503)):
                    raise
                time.sleep(wait)
        if "error" in answer:
            raise Refused(json.dumps(answer["error"])[:600])
        return answer["result"]

    def balance(self):
        return self.rpc("getBalance", str(self.payer.pubkey()), {"commitment": "confirmed"})["value"]

    def spent(self):
        return self.state["start_lamports"] - self.balance()

    def account(self, key):
        value = self.rpc("getAccountInfo", str(key), {"encoding": "base64", "commitment": "confirmed"})["value"]
        return value and (value["owner"], base64.b64decode(value["data"][0]))

    def data(self, key):
        return self.account(key)[1]

    def rent(self, size):
        return self.rpc("getMinimumBalanceForRentExemption", size)

    def slot(self):
        return self.rpc("getSlot", {"commitment": "confirmed"})

    def signed(self, instructions, signers):
        latest = self.rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]
        blockhash = Hash.from_string(latest["blockhash"])
        message = compare.Message.new_with_blockhash(instructions, self.payer.pubkey(), blockhash)
        return compare.Transaction([self.payer, *signers], message, blockhash), latest["lastValidBlockHeight"]

    def would(self, instructions, *signers):
        """What a transaction would do now: None if it passes, else the program's number or the runtime's word."""
        tx, _ = self.signed(instructions, signers)
        err = self.rpc("simulateTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "commitment": "confirmed"})["value"]["err"]
        what = err["InstructionError"][1] if isinstance(err, dict) and "InstructionError" in err else err
        return what["Custom"] if isinstance(what, dict) and "Custom" in what else what

    def send(self, name, instructions, *signers):
        check(self.spent() < self.limit, f"{self.limit / 1e9:.0f} test SOL are spent")
        tx, last = self.signed(instructions, signers)
        raw, signature = base64.b64encode(bytes(tx)).decode(), str(tx.signatures[0])
        self.state["sent"] = {"name": name, "signature": signature}          # known before it leaves, so an unclear end can be looked up
        self.save()
        self.rpc("sendTransaction", raw, {"encoding": "base64", "preflightCommitment": "confirmed"})
        while True:
            time.sleep(.8)
            status = self.rpc("getSignatureStatuses", [signature])["value"][0]
            if status and status.get("confirmationStatus") in ("confirmed", "finalized"):
                break
            check(self.rpc("getBlockHeight", {"commitment": "confirmed"}) <= last, f"{name}: {signature} did not arrive. Look it up before you go on")
        check(status["err"] is None, f"{name}: {status['err']} in {signature}")
        self.state["steps"].append({"name": name, "slot": status["slot"], "signature": signature})
        self.save()
        print(f"{name}: slot {status['slot']}", flush=True)

    def step(self, name, instructions, *signers, expect=None):
        if not any(done["name"] == name for done in self.state["steps"]):
            self.send(name, instructions, *signers)


class Ask:
    """Lets positions.Desk ask instead of send."""

    def __init__(self, link):
        self.link, self.payer, self.data = link, link.payer, link.data

    def step(self, name, instructions, *signers, expect=None):
        self.found = self.link.would(instructions, *signers)


def feed(link):
    owner, data = link.account(FEED)
    check(owner == STORE and len(data) == 248 and data[106:115] == b"SOL / USD", "the price account is not Chainlink's SOL/USD")
    return data


def desk_of(link, program):
    keys = {name: link.key(name) for name in NAMES}
    traders = [tuple(keys[side + part] for part in ("", "_book", "_purse")) for side in ("long", "short")]
    desk = positions.Desk(link, program, keys["market"].pubkey(), keys["mint"].pubkey(), traders)
    return desk, keys


def deploy(link, args):
    elf, program = compare.known(args.elf, "v3"), link.key("program", make=False).pubkey()
    if link.account(program) is None:
        need = link.rent(45 + len(elf)) + 10**8
        check(link.balance() >= need, f"the payer {link.payer.pubkey()} needs {need / 1e9:.2f} test SOL")
        link.key("buffer")                                                    # kept, so that a broken upload goes on where it stopped
        done = subprocess.run([str(args.tools / "solana"), "--url", link.url, "--keypair", str(link.folder / "payer.json"), "program", "deploy", str(args.elf), "--program-id", str(link.folder / "program.json"), "--buffer", str(link.folder / "buffer.json"), "--use-rpc"],
                              capture_output=True, text=True, timeout=900)
        check(done.returncode == 0, f"deploy: {done.stderr[-500:]}")
        link.state["deploy_signature"] = done.stdout.split("Signature:")[-1].strip() if "Signature:" in done.stdout else None
    where = Pubkey.find_program_address([bytes(program)], LOADER)[0]
    owner, stored = link.account(where)
    check(owner == str(LOADER) and stored[45:45 + len(elf)] == elf and not any(stored[45 + len(elf):]), "another file is deployed")
    check(stored[12] == 1 and str(Pubkey.from_bytes(stored[13:45])) in (str(link.payer.pubkey()), OWNER), "another upgrade authority")
    link.state |= {"program": str(program), "program_data": str(where), "elf_sha256": compare.m24.sha(elf), "deployed_slot": struct.unpack_from("<Q", stored, 4)[0]}
    link.save()
    print("deployed and read back:", program)


def catch_up(link, desk, trade, tries=10):
    """Cranks through the operator's empty portfolio until a trade would pass.

    The program takes a new price only in a crank that comes at most 4 slots after the slot it has reached, and moves towards it in steps.
    On Devnet a transaction arrives 6 to 10 slots after its lag was measured, so counting cranks beforehand always falls short. Therefore one
    transaction covers the known lag, and single cranks follow it closely. One that has nothing to do fails alone and costs its fee.
    Returns accepted cranks, accepted transactions and failed transactions."""
    done = [0, 0, 0]
    for turn in range(tries):
        lag = link.slot() - desk.priced_at()
        if lag <= 40 and trade() is None and (turn or lag <= 12):
            return done
        check(link.spent() < link.limit, f"{link.limit / 1e9:.0f} test SOL are spent")
        counts, sent = ([min(sources.CRANKS_IN_ONE, lag // 4)] if lag >= 8 else []) + [1] * SINGLES, {}
        for number, count in enumerate(counts):
            budget = [positions.request_heap_frame(128 * 1024), positions.set_compute_unit_limit(60_000 + 70_000 * count - number)]        # the number makes each transaction another one
            tx, _ = link.signed([*budget, *[desk.crank_instruction(FEED, 2)] * count], [])
            link.rpc("sendTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "skipPreflight": True})
            sent[str(tx.signatures[0])] = count
            time.sleep(GAP)
        for _ in range(8):
            found = link.rpc("getSignatureStatuses", list(sent))["value"]
            if all(found):
                break
            time.sleep(.6)
        for count, status in zip(sent.values(), found):
            if status and status["err"] is None:
                done[0], done[1] = done[0] + count, done[1] + 1
            elif status:
                done[2] += 1
    link.state["catch_up_gave_up"] = link.state.get("catch_up_gave_up", 0) + 1
    return done


def ready(link):
    check("program" in link.state, "deploy first")
    desk, keys = desk_of(link, Pubkey.from_string(link.state["program"]))
    ask = positions.Desk(Ask(link), desk.program, desk.market, desk.mint, desk.traders)

    def trade(units=1):
        ask.trade("ask", units)
        return ask.link.found
    return desk, keys, trade


def market(link, args):
    desk, keys, trade = ready(link)
    me = link.payer.pubkey()
    new = lambda name, size, owner: positions.create_account(positions.CreateAccountParams(from_pubkey=me, to_pubkey=keys[name].pubkey(), lamports=link.rent(size), space=size, owner=owner))
    admin, group = positions.signer(me), positions.writable(desk.market)
    link.step("mint", [new("mint", 82, positions.TOKEN), compare.Instruction(positions.TOKEN, bytes([20, 6]) + bytes(me) + b"\0", [positions.writable(desk.mint)])], keys["mint"])
    link.step("market account", [new("market", compare.ABI["market_bytes"], desk.program)], keys["market"])
    desk.call("init market", bytes.fromhex(compare.ABI["init_hex"]), [admin, group, positions.readonly(desk.mint)])
    feed(link)
    desk.call("set the feed", sources.configure(RECORD), [admin, group, positions.readonly(FEED)])
    desk.open_accounts(10**9)
    desk.open_keeper(keys["keeper"])
    desk.configure_exit()
    link.state["accounts"] = {"market": str(desk.market), "mint": str(desk.mint), "vault": str(desk.vault), "feed": str(FEED)}
    catch_up(link, desk, trade)
    desk.trade("open 10 units", 10)
    catch_up(link, desk, trade)                                               # with a position in it, the market also waits for the price to arrive
    asked = {"fresh price": trade()}
    time.sleep(35)
    asked["no crank for 35 seconds"] = trade()
    catch_up(link, desk, trade)
    asked["after cranks"] = trade()
    link.state["would_a_trade_pass"] = asked
    link.save()
    check(asked == {"fresh price": None, "no crank for 35 seconds": positions.STALE, "after cranks": None}, f"unexpected: {asked}")
    print(json.dumps({"accounts": link.state["accounts"], "would_a_trade_pass": asked}, indent=1))


def watch(link, args):
    """Runs the operator. A second thread asks all the time, also while the operator works, whether a trade would pass."""
    desk, keys, trade = ready(link)
    desk.traders.append((link.payer, keys["keeper"], None))
    _, _, other = ready(Link(args.url, args.keys.resolve()))
    answers, ages, broken, stop, trail = Counter(), [], [], threading.Event(), []

    def ask():
        try:
            while not stop.is_set():
                ages.append(int(time.time()) - sources.published(feed(link)))
                found = other()
                answers["open" if found is None else str(found)] += 1
                stop.wait(args.ask)
        except (Exception, SystemExit) as error:                             # told below
            broken.append(repr(error))
    catch_up(link, desk, trade)
    before, started, total = link.balance(), time.monotonic(), [0, 0, 0]
    thread = threading.Thread(target=ask)
    thread.start()
    try:
        while time.monotonic() - started < 60 * args.minutes:
            begun = time.monotonic()
            total = [a + b for a, b in zip(total, catch_up(link, desk, trade))]
            trail.append(round(time.monotonic() - begun, 1))
            time.sleep(max(0, begun + args.every - time.monotonic()))
    finally:
        stop.set()
        thread.join()
    check(not broken, f"the second thread stopped: {broken}")
    asked = sum(answers.values())
    found = {"operator_every_seconds": args.every, "seconds": round(time.monotonic() - started), "asked": asked, "answers": dict(sorted(answers.items())), "open_percent": round(100 * answers["open"] / asked, 1),
             "cranks": total[0], "crank_transactions": total[1], "failed_crank_transactions": total[2], "seconds_of_each_round": trail, "lamports": before - link.balance(), "price_age_seconds": {"least": min(ages), "most": max(ages)}, "price_e6": desk.price()}
    link.state.setdefault("watch", []).append(found)
    link.save()
    print(json.dumps(found, indent=1))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("deploy", "market", "watch"))
    parser.add_argument("--url", required=True)
    parser.add_argument("--keys", type=Path, required=True)
    parser.add_argument("--tools", type=Path)
    parser.add_argument("--elf", type=Path)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--every", type=float, default=15, help="seconds between two rounds of the operator")
    parser.add_argument("--ask", type=float, default=2, help="seconds between two questions whether a trade would pass")
    args = parser.parse_args()
    {"deploy": deploy, "market": market, "watch": watch}[args.what](Link(args.url, args.keys.resolve()), args)


if __name__ == "__main__":
    main()
