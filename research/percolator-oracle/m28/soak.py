"""How much of the time is the market open? M27's market on a private cluster, fed for some minutes from one of two sources.

    python soak.py --source hermes|mainnet --minutes 6 --tools FOLDER/WITH/solana-test-validator --elf PATCHED-V3.so --output NEW/FOLDER

``mainnet`` is M26's relay, which copies the public report of about once a minute. ``hermes`` asks Pyth's server and needs a key, see hermes.py.
While the relay works, a second thread asks the cluster about once a second whether a trade would pass, without sending it. The market is
open when it would. Everything is signed and sent to 127.0.0.1 only, with keys made for this run, and M27's repetition in LiteSVM stays on.
"""
import argparse
import base64
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys
import threading
import time

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m27 = load("m27_rehearse", HERE.parent / "m27" / "rehearse.py")
hermes = load("m28_hermes", HERE / "hermes.py")
positions, relay, m26 = m27.positions, m27.relay, m27.m26
EVERY = 8                                                                 # seconds between two prices of the fast source


class Probe:
    """A link that only asks what would happen."""

    def __init__(self, link):
        self.net, self.payer, self.data, self.seen = link.net, link.payer, link.data, []

    def step(self, name, instructions, *signers, expect=None):
        blockhash = self.net.blockhash()
        tx = m27.Transaction([self.payer, *signers], m27.Message.new_with_blockhash(instructions, self.payer.pubkey(), blockhash), blockhash)
        answer = self.net.rpc("simulateTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "commitment": "confirmed"})["value"]
        self.seen.append((time.time(), m26.error_of(answer["err"])))


def setup(link, desk, market, mint, keeper, first):
    net, me = link.net, link.payer.pubkey()
    new = lambda key, size, owner: positions.create_account(positions.CreateAccountParams(from_pubkey=me, to_pubkey=key.pubkey(), lamports=net.rent(size), space=size, owner=owner))
    admin, group = positions.signer(me), positions.writable(market.pubkey())
    link.step("mint", [new(mint, 82, positions.TOKEN), positions.Instruction(positions.TOKEN, bytes([20, 6]) + bytes(me) + b"\0", [positions.writable(mint.pubkey())])], mint)
    link.step("market account", [new(market, m27.ABI["market_bytes"], desk.program)], market)
    desk.call("init market", bytes.fromhex(m27.ABI["init_hex"]), [admin, group, positions.readonly(mint.pubkey())])
    link.deliver("first price", first)
    desk.call("set the feed", positions.configure(bytes.fromhex(m27.ABI["configure_hex"])), [admin, group, positions.readonly(m26.PRICE_KEY)])
    desk.open_accounts(10**9)
    desk.open_keeper(keeper)
    desk.configure_exit()


def story_from(source, minutes):
    index, keys = hermes.known_signers()
    read, gave_up = (lambda after: hermes.newest(index, keys, after)) if source == "hermes" else (lambda after: relay.newest(after=after, patience=100)), []

    def newest(after):
        while True:
            try:
                return read(after)
            except (RuntimeError, OSError, hermes.Refused) as error:              # an operator would ask again too, and the market stays closed meanwhile
                gave_up.append(type(error).__name__)
                time.sleep(20)
                m27.check(len(gave_up) < 10, "the source does not deliver")

    def story(link, desk, market, mint, keeper):
        live = hermes.evidence.signer_set(link.net.account(m27.Pubkey.from_string(relay.ACCOUNTS["signers"]))[2])
        m27.check(live[:2] == (index, keys), "Pyth has another signer set now")
        setup(link, desk, market, mint, keeper, newest(link.price()[0]["publish_time"]))
        signed = newest(link.price()[0]["publish_time"])
        link.deliver("price", signed)
        m27.catch_up(link, desk, m26.PRICE_KEY, "start")
        desk.trade("open 10 units", 10)
        probe = Probe(link)
        asked = positions.Desk(probe, desk.program, desk.market, desk.mint, desk.traders)
        stop, broken = threading.Event(), []

        def ask():
            try:
                while not stop.is_set():
                    asked.trade("would a trade pass?", 1)
                    stop.wait(1)
            except Exception as error:                                       # told to the main thread below
                broken.append(repr(error))
        thread = threading.Thread(target=ask)
        started, prices, cranks, before = time.time(), [], 0, len(link.rows)
        thread.start()
        try:
            while time.time() < started + 60 * minutes:
                if source == "hermes":
                    time.sleep(max(0, signed["publish_time"] + EVERY - time.time()))
                signed = newest(signed["publish_time"])
                fetched = time.time()
                link.deliver("price", signed)
                cranks += m27.catch_up(link, desk, m26.PRICE_KEY, "crank")[0]
                prices.append({"publish_time": signed["publish_time"], "age_when_fetched": round(fetched - signed["publish_time"], 1), "age_in_the_market": round(time.time() - signed["publish_time"], 1)})
        finally:
            stop.set()
            thread.join()
        m27.check(not broken, f"the second thread stopped: {broken}")
        found = Counter("open" if error is None else str(error) for _, error in probe.seen)
        return {"source": source, "seconds": round(time.time() - started), "asked": len(probe.seen), "answers": dict(sorted(found.items())),
                "open_percent": round(100 * found["open"] / len(probe.seen), 1), "cranks": cranks, "source_gave_up": len(gave_up), "fees_lamports": sum(row["fee"] for row in link.rows[before:]), "prices": prices}
    return story


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=("hermes", "mainnet"), required=True)
    parser.add_argument("--minutes", type=float, default=6)
    ours, rest = parser.parse_known_args()
    m27.story, sys.argv = story_from(ours.source, ours.minutes), [sys.argv[0], *rest]
    m27.main()
    path = Path(rest[rest.index("--output") + 1]) / "rehearsal.json"
    report = json.loads(path.read_text())
    rows = report.pop("transactions")
    report |= {"schema": "crust/percolator-oracle-m28-soak/v1", "transactions": len(rows), "refused_transactions": sum(row["error"] is not None for row in rows),
               "repeated_in_litesvm": sum("litesvm" in row for row in rows)}
    (path.parent / "soak.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "prices"}, indent=1))


if __name__ == "__main__":
    main()
