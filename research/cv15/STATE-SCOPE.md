# CV-15 state qualification

| Area | Evidence | Remaining |
|---|---|---|
| Named application accounts | 300 transfers, 1,800 account observations, 7,200 represented fields | Full runtime account set and rent_epoch |
| Runtime-owned state | Clock, Rent and EpochSchedule byte layouts agree with typed local LiteSVM getters (13 fields) | Independently derive and verify runtime state against Agave |
| Commitments | Domain-separated projected account digest matches across ordinary runs | Complete reference bank-hash inputs, reference serialization, independent equality on complete bank state |
| Recovery | Local checkpoints replay | Full ledger recovery |
| Consensus | Not implemented | Review, qualification, private cluster and owner decision |

The fresh CV-14 M4 Agave 4.5.2 receipt matched on the owner's Mac (platform field excluded), but the Agave hash only agrees between its own reference runs. No independent Crust bank hash is computed. No votes, deployment or network activity.

Reference: https://github.com/anza-xyz/agave and #1087.

## Independent owner Mac reproductions (Dec 28, 2026)

| Slice | Exact tested head | Result |
|---|---|---|
| CV-14 M4 reference | `8bc55642890678b0e7038a4e8664a797564813d4` (included in CV-15 checkout) | Rust 1.99.1, fresh locked Agave runtime 4.5.2 reference build; recorded receipt matched excluding platform |
| Authenticated local bank | `e1f9e83d67b52666de11a4b95961d1addc3c380f` | 4 focused tests passed (0.114s) |
| Named-account state | `a4e2456aa89f4ee887d08b22291d091a4a0fc812` | 1 test passed (0.115s); 7,200 field comparisons |
| Sysvar observation | `5390cc10ee44a561f4f01eb3b69493896ad3be82` | 1 test passed (0.001s); 13 typed fields |
| Independent bounded runtime arithmetic | `25219c5743acdf3c020441b48bf5a6e7fa5bafb9` | 1 test passed (0.009s); 987 ordinary epoch/rent comparisons |

Times are owner terminal output, not comparative benchmarks. The next qualification must compare independently derived runtime-owned state against the pinned Agave bank on ordinary local blocks. No public networking or voting. Existing evidence and source pins stay intact.

### Agave runtime state observation

Owner Mac at `631077ca9322adda3a57235e6362bac9de2c5586`: actual locally built Agave 4.5.2 runtime, 16 synthetic empty blocks plus genesis, 153 ordinary comparisons matched. Compared Clock slot/epoch, Rent configuration and EpochSchedule against explicit model. No full bank-hash or voting claim. User terminal JSON reported `bank_hash_parity: false` and `voting: false`.

### Reference-input outer bank hash
Owner Mac at `7a35aa8021d569c2080f934f677aaa68a069405a`: diagnostic executable built from pinned Agave 4.5.2 crates (Rust 1.99.1, locked offline cached build, 2.85s). All 17 outer hash calculations matched the reference-supplied inputs on genesis and 16 synthetic empty blocks. Account lattice is supplied by the reference; independent full bank-hash parity remains false. No voting.

### Snapshot-derived bank hash parity
Owner Mac at `cdd0f467989eb434d00804da3e8fd4cc85e86730`: Agave 4.5.2 diagnostic build succeeded in 2.53s. Python 3.12 with blake3 1.0.8, solders 0.29.0 and z3-solver 5.5.0 produced 17/17 hash matches across 5,541 synthetic account observations. The reference supplied the complete account snapshots and outer metadata; the candidate independently derived the lattice and hash. No independent runtime execution, full validator bank-hash parity, or voting. This is snapshot-derived recomputation evidence only.

### Independent local named-account execution
Owner Mac at `fa748162d20ca0769c8fc025f46975dedf826524`: 100 ordinary signed local fixture transfers, 20 synthetic blocks, 100 complete named-account comparisons matched the pinned Agave 4.5.2 bank. Candidate executes from initial application state and does not copy later reference application state. Agave harness is a test-only execution reference. Still not full runtime, independent full bank hash, or voting.

### Combined evidence on one ledger
Owner Mac at `ea55109b00199c244b70f708c323273eae06f11e`: 100 signed local transfers in 20 synthetic blocks, 100 independent named-account comparisons, 6,929 reference-supplied account observations and 21/21 snapshot-derived hashes matched. The candidate's named state is executed directly; the full snapshot is still obtained from Agave. Full independent runtime execution, full bank-hash parity and voting are explicitly false.

### Authenticated ordinary account lifecycle
Owner Mac at `a9c45c6a5fcd8a0ff3cd531ebf1e84a4ddb226cf`: 12 accounts created, 24 signed ordinary transfers/creations, 102 complete named-account comparisons across 12 synthetic blocks, matched pinned Agave 4.5.2. Extends ordinary positive conformance for the existing supported System instruction subset, not new full runtime coverage. No voting.

### Authenticated compiled program execution
Owner Mac at `0128a6a4c5bfc310b89f02a87f748efc1591b9c4`: 100 signed ordinary compiled fictional inventory program calls across 20 synthetic blocks; 80 named-account comparisons matched pinned local Agave 4.5.2. This is bounded program execution, not complete runtime parity, network consensus or voting.

### Runtime-owned state inventory
Owner Mac at `1addf4048100e454467b1d4dcbe540607aeaac50`: ordinary snapshot inventory test passed. Pinned local Agave produced 17 snapshots (genesis and 16 synthetic empty blocks), 5,541 account observations across 326 unique accounts, four unique changed accounts, one addition, no removals and 63 updates. Counts describe this reference-supplied fixture only; they do not establish independent runtime execution, full bank-hash parity or voting. Next: identify the changing runtime records and qualify independent transitions from the fixed initial state before comparing full commitments.

### Independently generated bounded sysvar data
Owner Mac at `9d91403318eac9b7fc2f17b6efd4836e4081c642` classified the four changing accounts as Clock, RecentBlockhashes, SlotHashes and SlotHistory. Initial independent Clock comparison at `abdd13510cdf3416c0e70686afdf4f7f63dd1237` failed at slot 4 (timestamp); SlotHistory matched all snapshots. The model was corrected to use the pinned solana-clock 4.0.0 default 300 ms slot duration for this fixed zero-time synthetic fixture. At `7f3bfc5b14267ab3d4bba4ac00c11302875f4813` both focused tests passed and Clock plus SlotHistory each matched 17/17 reference account data byte strings. This qualifies only these two data records for this bounded fixture. Runtime account metadata, remaining sysvars, full independent bank hashes and voting are not qualified.

### Conditional bounded hash-history data
Owner Mac at `72ca47e0149c3cf3724bd6e9e88b6e28d8678650`: both focused tests passed; 17/17 RecentBlockhashes and 16/16 SlotHashes serialized account-data comparisons matched Agave 4.5.2. RecentBlockhashes uses the initial reference queue and supplied synthetic block hashes; SlotHashes uses reference parent bank hashes. Together with Clock and SlotHistory, all four changing record types have matching data in the fixed empty-block fixture (67 comparisons, not 67 independent full-account matches). Full independent runtime execution, bank-hash parity and voting remain unqualified.

### Bounded empty-block replay from a single starting snapshot
Owner Mac at `22aec470110bdd9574c458a93a32360a31f909e9`: ordinary progression test passed (0.010s). 17/17 bank hashes and 5,541 represented account comparisons matched Agave 4.5.2. The initial snapshot is reference-supplied; after that the candidate derives its own represented state and parent hash chain from the fixed synthetic inputs and compares against later reference outputs without using them for execution. Scope is one zero-transaction genesis-plus-16-block fixture, not independent genesis construction, general runtime execution, complete validator bank-hash qualification, network consensus or voting. The receipt explicitly keeps full runtime, independent full parity, and voting false.

### Bounded transaction-bearing replay from a single starting snapshot
Owner Mac at `7836c392184ea260b0ef37a4d3406a96cb56b95e`: 80 ordinary signed local fixture transfers in 16 synthetic blocks, 17/17 bank hash comparisons and 5,609 represented account comparisons matched Agave 4.5.2. Initial state supplied by reference; later state and parent hashes are independently computed by the candidate and reference outputs are used only for comparison. This qualifies the declared ordinary transfer fixture, not all runtime instructions, independent genesis, proof of history, full validator bank parity or consensus/voting. The receipt keeps these scope flags false.

### Bounded compiled-program replay from a single starting snapshot
Owner Mac at `485264b975dafc2318253660c217b85a259a1868`: 80 ordinary signed fictional inventory Crust program calls over 16 synthetic blocks; 17/17 bank hashes and 5,626 represented account comparisons matched Agave 4.5.2. The initial snapshot is supplied, but later reference account state and parent hashes are not used for candidate execution. Together these three fixed initial-snapshot experiments produce 51 matching bank commitments. Scope remains bounded; complete runtime, full independently initialized bank parity, consensus and voting are not qualified.

### Consolidated bounded qualification
Owner Mac at `390a170a2c16175aea30bd5ada79d994cccc4cda`: all three ordinary initial-reference-snapshot fixtures passed together. 51 bank hashes, 16,776 represented account comparisons and 160 signed ordinary local transactions. Local Agave diagnostic SHA-256 `171e29b4c9efc8e58358efd973c38e01494139ae500471f2fe43e31e3fc6f271`. These counts summarize the repeated suite, not additional independent coverage. Full runtime execution, independent full bank-hash parity, consensus qualification and voting remain false.

### Owner Linux ARM64 cross-platform reproduction
Owner's isolated Ubuntu ARM64 VM at `fb7cbcb56e6ded7d1a40d40e03022f06bff4dd35`: locked Rust 1.99.1 Agave 4.5.2 diagnostic release build completed in 2m57s. Linux diagnostic executable SHA-256 `a41fd06d20ea314d6f07ecb22aeef058f7b675edca6ac11d304c2b5bd384b789`. Consolidated qualification output agrees with macOS counts: 51 bank hash matches, 16,776 represented account comparisons, 160 signed ordinary local transactions, same fixture results and scope flags. Different native executables and disposable identities mean this is matching conformance counts, not an assertion of identical individual hash transcripts across architectures. Full runtime execution, independent full bank-hash parity, consensus qualification and voting remain false.

### Cross-platform clean-process checkpoint continuation
Owner Linux ARM64 and macOS at `bca8e4ba3b0d89dcfbede3fc31cff66bdb54ab6f`: both transaction-bearing ordinary initial-snapshot fixtures passed after checkpoint restore roundtrips in a fresh Python subprocess at slots 4, 8 and 12. Per platform: six successful roundtrips, 34 bank-hash comparisons, 11,235 represented account comparisons, 80 transfers and 80 compiled inventory calls. The parent continues from restored state. This is clean-process checkpoint roundtrip and continuation, not abrupt process death, durable database crash recovery, full runtime, independent full bank-hash qualification or voting. The scope flags remain false.

### Atomic checkpoint publication
Owner Linux ARM64 at `7016e2330f9a55cb85ca39fb845c4db209dec144`: ordinary successive-publication test passed (0.001s); both transaction-bearing fixtures retained 6 clean-process restore roundtrips, 34 bank hashes and 11,235 represented account comparisons after atomic file replacement and filesystem synchronization. macOS replay of this change remains pending. No abrupt-crash or power-loss recovery claim, full runtime qualification, independent full bank-hash parity or voting.
