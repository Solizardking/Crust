# M17 owner Linux ARM64 execution receipt

Owner ran the pinned harness at `8849f17911b2235e17491e6662789029cdcc2450` with Agave 4.5.2 (source `cc3309b573fc46ea7e5beece3bcfb2b455cf3599`, validator SHA-256 `44fb720a87f04aef4cd357ca1cb4d5fc8dcbec1430f088f0e1e5da1cfb9fb50d`), wrapper SHA-256 `6afacadef4b755f04fa209030b0874c3e9dd9cdf77a611c7f07ef641e613df9d` and probe SHA-256 `862865dc81c487a1b3a0db5b3c551d1869525d2c33386175d74f135c02801489`.

Owner-reported execution: local fixture crank finalized at slot 3, target 59.493092 USD, same ledger restarted, market bytes retained. No public network or real funds used. The uploaded archive was independently inspected without re-executing the validator. All five recorded member hashes matched, before/after/restart snapshots were each 3,082 bytes, before differed from after, after and restart were byte-identical. SHA-256 of genesis.bin encoded in base58 matched the reported genesis hash. The pinned 1,456,680-byte wrapper ELF was found exactly once within genesis.bin at offset 1,476,414.

Archive SHA-256: `5348eaf1f520333a2adcb70e082530f64e15745ba359c64e1841a06188b5ab0f`.

| Artifact | SHA-256 |
|---|---|
| persistence.json | 12f1bbb52a6bbd4980569a090b3f41ab1ca7f91e7f52a93c10257931f1b65271 |
| before-market.bin | cdbca50ee086cc264b90d4cde0a041784cd8500237801213d25aba084560a585 |
| after-market.bin | e5da94d63705037fcb01f7b449aa54235b5bbbc359445e179d82d1681bdc148e |
| restart-market.bin | e5da94d63705037fcb01f7b449aa54235b5bbbc359445e179d82d1681bdc148e |
| ledger/genesis.tar.bz2 | 41c99add3578bff0c29fa163077139c76104582089201ed91b692181fe6a62ba |

Raw ledger/archive and logs remain private. Independent byte verification does not attest live RPC finality or independently replay the transaction. Fresh authenticated price delivery, independent execution on a second host, public-network deployment, and production qualification are not demonstrated. This receipt uses timestamp-rebased local fixtures only.
