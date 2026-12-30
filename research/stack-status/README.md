# Stack status

A page that shows the Percolator test market on Devnet as an outsider sees it, and what each part of the Crust stack has shown so far. **Read only: no wallet, no key, no button that sends anything.** It is online at [crust-stack-status-production.up.railway.app](https://crust-stack-status-production.up.railway.app).

```sh
python -m pip install --require-hashes --only-binary=:all: -r research/stack-status/requirements.lock   # Python 3.12
mkdir -p /tmp/stack && python research/stack-status/server.py --data /tmp/stack                         # http://localhost:8080
python -m unittest research/stack-status/test_stack.py                                                  # no network
node research/stack-status/browser_check.cjs http://localhost:8080                                      # needs Playwright and the running service
```

## What it measures

Every 15 seconds [`collector.py`](collector.py) reads the market, Chainlink's account and the network's clock from **one** answer of a Devnet node. Then it asks the node what a small trade would get, without a signature and without sending it.

| State | When |
|---|---|
| open | The trade would pass |
| stale | Error 27: the price in the market is older than 30 seconds |
| refused | Any other error of the program. Mostly 21, while a new price takes effect |
| unknown | The node did not answer, an account is not the recorded one, or two nodes disagree |

- **The age is that of the price in the market**, which the program itself compares with its limit. Chainlink's newest price is usually some seconds younger and has its own field. The limit is read from the market too.
- **Unknown never counts as open.** The share of open readings and the coverage are two numbers, and a time without a reading lowers the coverage.
- **Once an hour the whole program is read back** and compared with the tested file: hash, size, slot and owner.
- **Each reading comes at a random moment of its 15 seconds.** The operator also works every 15 seconds, and a fixed time met it at the same point of every round: 11 readings in a row showed a price of 11 seconds.
- It doesn't use the operator's log. Fees and the last refresh come from the chain.

A second node is optional: `STACK_RPC_2` (https, may hold a key, never shown) and `STACK_RPC_2_NAME`. Without it the page says that no comparison was run.

## Imperial

[`imperial.py`](imperial.py) reads the public SOL order book of [Imperial](https://imperial.trade), a separate exchange for real money, every 15 seconds. We are not affiliated with it.

- **It never enters our market.** Not its price, not its state. If Imperial is away, only its section says so.
- **It places no order and gives no quote.** Imperial quotes only to a wallet. The cost is our own sum over the public book plus its documented fee of 0.01% ([docs](https://docs.imperial.trade/imperial/fees.md)).
- A book that is older than 60 seconds, crossed, out of order or in another form counts as unavailable.

## Answers

GET only. An answer is made once per reading and kept in memory, so a visitor never causes a request to a node.

| Path | What |
|---|---|
| `/api/stack/status` | Everything the page shows |
| `/api/stack/markets/sol-usd` | The market and the readings of the last hour |
| `/api/stack/components`, `/api/stack/components/{id}` | What each part has shown, who ran it, what is missing |
| `/api/stack/receipts/{1h,24h,72h,7d}` | One window with its SHA-256 |
| `/api/stack/venues/imperial` | Imperial's SOL market |
| `/health` | 503 after 60 seconds without a reading |

Pages of `crust.trade` may read these answers from a browser; other websites may not. Large whole numbers and Imperial's decimals are strings. `mainnet_ready` is false everywhere, and no code can set it. [`make_components.py`](make_components.py) writes `components.json`; its numbers come from the linked pull requests and were not measured again here.

## Who controls the test market

Read from Devnet on Dec 30, 2026:

| Right | Holder |
|---|---|
| Replace the program | The owner's wallet, `EVDV9jkJx3E7U2vfsZkKdYjKv7TFBZGUv7ekZQdjnJCe` |
| Change, resolve or close the market, and five rights over its asset: insurance, insurance operator, backing, price source and administrator | `C5LMFZWbXATSxznjYEHj4q3xqq6kyuTAczAzoF4T8PKK`, a key of an agent's session |
| Refresh the price | Anybody. The operator's wallet only pays fees |

The second row still has to go to the owner. `UpdateAuthority` (instruction 32 of the program) moves all six rights at once. **Both the old and the new holder must sign**, and the right cannot be thrown away. So the handover needs:

1. The owner names a wallet, best a separate one or a multisig.
2. One unsigned transaction is prepared and tried with the node first.
3. The owner reads and signs it in their own wallet. The old key signs too. Nobody passes on a key.
4. This page has to show the new holder for all six rights. `EXPECTED` in `collector.py` gets the new address.

## Limits

One observer in one place, and a public node that may be slow. A reading every 15 seconds does not see what happens in between. Both traders are the project's own. The alerts only appear on the page. Nobody outside the project has reviewed it, and it has not run for a day yet.
