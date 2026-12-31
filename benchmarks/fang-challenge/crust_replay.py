"""Crust replays the blocks of a Fang window: every signature, every swap in order, and the hash of the bank after each block.

    PYTHONPATH=.:sdk/python python3 -I ... benchmarks/fang-challenge/crust_replay.py CORPUS [--blocks N] [--jobs N] [--receipt FILE]

What the blocks and ``slots.idx`` claim about a hash or a number of units is compared, never used. No keys, no network.

Workers take whole markets, so that the swaps of a market run in the order of the ledger. After the run, no account that one
worker wrote may have been named by another one; then the result is that of one long run in order.
"""
import argparse
import concurrent.futures
import json
from pathlib import Path
import struct
import sys
import time

if __package__ in (None, ""):
    ROOT = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT), str(ROOT / "sdk/python")]

import crust_bls as bls
import crust_corpus as corpus
import crust_engine as engine
import crust_state as rules
from crust_corpus import Refused
from crust_sdk.app import address_bytes

SWAP = "HqNpftoR7UBzCEm4tt6uiXfE8FjkzqgbZAZdPpmkDTKd"
TOKEN = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
PROGRAMS = (SWAP, TOKEN)
AGE = 150


def load(folder):
    engine.keep_results()
    from crust_sdk.app import address
    return {address(key): engine.Account(lamports, data, address(owner), executable)
            for key, owner, lamports, data, executable in corpus.accounts(folder)}


def work(folder, blocks, job, jobs, blockhashes):
    """The swaps of the markets of one worker in all blocks. Per block: numbers, and the sum of the changes of accounts."""
    state = load(folder)
    window, bank = corpus.Window(folder), engine.ReplayBank(state, PROGRAMS)
    swap, markets = address_bytes(SWAP), {}
    for key, account in state.items():
        if account.owner == SWAP:
            markets[address_bytes(key)] = len(markets) % jobs
    allowed, seen, named, wrote, results = list(blockhashes), set(), set(), set(), []
    for row in window.rows[:blocks]:
        block = window.block(row)
        swaps = signatures = units = 0
        before = {}
        for entry in block.entries:
            for raw, body in entry.transactions:
                keys = [body[4 + 32 * n:36 + 32 * n] for n in range(body[3])]
                found = [markets[k] for k in keys if k in markets]
                if len(found) != 1:
                    raise Refused("a transaction that is not on one market")
                if found[0] != job:
                    continue
                if swap not in keys:
                    raise Refused("a transaction without the program of the swap")
                tx = corpus.check_signatures(raw, body)
                if body[4 + 32 * len(keys):36 + 32 * len(keys)] not in allowed:
                    raise Refused("a transaction that is too old, or from the future")
                if body in seen:
                    raise Refused("a transaction that was there before")
                seen.add(body)
                named.update(tx.keys)
                for n, key in enumerate(tx.keys):
                    if tx.writable(n) and key not in before:
                        before[key] = state.get(key)
                outcome = engine.run(bank, state, tx)
                if outcome.status != "processed" or outcome.error or outcome.fee != rules.FEE * tx.signers:
                    raise Refused(f"a swap that failed: {outcome.status}, {outcome.error}")
                swaps += 1
                signatures += tx.signers
                units += outcome.units
        wrote |= before.keys()
        total = rules.Lattice()
        for key, old in before.items():
            total.change(key, old, state.get(key))
        results.append((swaps, signatures, units, total.packed()))
        allowed = [block.tick, *allowed[:AGE - 1]]
    return results, named, wrote, {k: state.get(k) for k in wrote}


def certificate(job):
    try:
        return bls.verify(*job)
    except bls.Wrong:
        return False


def apart(parts):
    """Whether no worker named an account that another one wrote."""
    return not any(a is not b and a[2] & b[1] for a in parts for b in parts)


def books(folder, state):
    """Compares the balances with a list that upstream made from the formula of the swap alone. Returns how many accounts it names."""
    places, right = {"pool": (8, 16, 24, 32), "vault": (64,), "purse": (64,), "wallet": ()}, 0
    for line in (Path(folder) / "books.txt").read_text().splitlines():
        if line.startswith("#"):
            continue
        kind, key, *want = line.split()
        account = state[key]
        have = [account.lamports, *(struct.unpack_from("<Q", account.data, at)[0] for at in places[kind])]
        if have != [int(x) for x in want]:
            raise Refused(f"{key} holds {have}, and the list says {want}")
        right += 1
    return right


def replay(folder, blocks=None, jobs=4, say=lambda text: None):
    started = time.monotonic()
    folder = Path(folder)
    about = json.loads((folder / "window.json").read_text())
    window = corpus.Window(folder)
    chosen = window.rows[:blocks]
    archive = next((folder / "parent/metadata-only").glob("*.tar.zst"))
    checksum = archive.name.split(".")[0].split("-")[2]
    before = rules.parent(rules.bank_file(archive), checksum)
    state = load(folder)
    from crust_sdk.app import address
    if before.slot != window.parent.slot or address(before.hash) != about["parent"]["bank_hash"]:
        raise Refused("the bank of another slot")
    chain = rules.Chain(state, before)
    say(f"bank of slot {before.slot}: its hash and {len(chain.ranks)} voters are right, after {time.monotonic() - started:.1f} s")
    with concurrent.futures.ProcessPoolExecutor(jobs) as pool:
        parts = list(pool.map(work, *zip(*((folder, len(chosen), n, jobs, before.blockhashes[:AGE]) for n in range(jobs)))))
        say(f"swaps done after {time.monotonic() - started:.1f} s")
        blocks_read = [window.block(row) for row in chosen]
        footers = [rules.footer(b.footer) for b in blocks_read]
        certificates = [c for foot in footers for c in rules.signed(foot, chain.ranks, about["shred_version"])]
        if not all(pool.map(certificate, certificates)):
            raise Refused("a certificate with a wrong signature")
        say(f"{len(certificates)} certificates are right, after {time.monotonic() - started:.1f} s")
    if not apart(parts):
        raise Refused("two workers with the same account")
    traded = set().union(*(p[2] for p in parts))
    found, tick = [], before.blockhashes[0]
    for n, (row, block, foot) in enumerate(zip(chosen, blocks_read, footers)):
        tick = corpus.check_chain(block, tick)
        slot, _ = rules.header(block.header)
        if slot != chain.slot or row.parent != chain.slot:
            raise Refused("a block with another parent")
        swaps, signatures, units = (sum(p[0][n][at] for p in parts) for at in range(3))
        inside = sum(len(e.transactions) for e in block.entries)
        if (swaps, signatures) != (inside, sum(len(e.signatures) for e in block.entries)):
            raise Refused("a swap that no worker ran")
        own = chain.finish(row.slot, tick, foot, address(row.vote), signatures, rules.add(*(p[0][n][3] for p in parts)))
        if chain.written.keys() & traded:
            raise Refused("an account that both a swap and the end of a block write")
        found.append({"slot": row.slot, "bank_hash": address(own), "footer_bank_hash": address(foot.bank_hash), "units": units,
                      "recorded_units": row.units, "swaps": swaps, "signatures": signatures, "blockhash_matches": tick == row.blockhash})
        say(f"slot {row.slot}: {'the same hash' if own == foot.bank_hash else 'ANOTHER HASH'}, {swaps} swaps, {units} units")
        if own != foot.bank_hash:
            break
    whole = len(found) == len(window.rows)
    right = books(folder, {k: a for p in parts for k, a in p[3].items()} ) if whole else None
    return {"blocks": found, "certificates": len(certificates), "accounts_in_books": right, "seconds": round(time.monotonic() - started, 1), "jobs": jobs}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--blocks", type=int)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    found = replay(args.corpus, args.blocks, args.jobs, lambda text: print(text, flush=True))
    if args.out:
        args.out.write_text(json.dumps(found, indent=1) + "\n")
    good = all(b["bank_hash"] == b["footer_bank_hash"] and b["units"] == b["recorded_units"] and b["blockhash_matches"] for b in found["blocks"])
    print(f"{len(found['blocks'])} blocks, {sum(b['swaps'] for b in found['blocks'])} swaps in {found['seconds']} s: {'all agree' if good else 'NOT THE SAME'}")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
