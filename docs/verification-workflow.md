# Crust: compile → run → prove

Crust's local client brings the compiler, deterministic simulator and Lean
checker into one command. It does not equate their results. Run from the
repository root under the current developer-preview terms.

```sh
python3 -m crust_client compile unlock.crust
python3 -m crust_client fixture unlock.crust --scenario replay
python3 -m crust_client prove unlock.crust
python3 -m crust_prover unlock.crust
python3 -m crust_client verify unlock.crust > crust-solana-result.json
```

Install the Lean toolchain named in `lean-toolchain` (4.36.0). Use the pinned
Elan shim on PATH, or pass `--lean /absolute/path/to/lean`. The prover invokes
that local executable, so use a toolchain you trust. It rejects another version,
invalid input, a timeout, or a checker error. Users supply Crust, not arbitrary
Lean source; a fresh temporary directory holds the shipped models and generated
obligations. No network request is needed once the toolchain is installed.

Choose one of `solana.edgenet`, `bitcoin.fixture`, `ethereum.fixture`, or
`zcash.fixture` with `--target`. The current input is a Solana-shaped Crust
policy across all lanes. Non-Solana outputs do not prove a Bitcoin, Ethereum
or Zcash program or translate the Solana policy into one.

| Target | Local fixture | Lean obligations in this workflow |
| --- | --- | --- |
| Solana | Matching synthetic receipt, replay and rejection paths | Generated policy eligibility, matching receipt, wrong-request refusal, and Solana evidence shape |
| Bitcoin | BTC depth evidence interface only | Abstract Bitcoin evidence shape, not headers or Script |
| Ethereum | ETH finalized evidence interface only | Abstract Ethereum evidence shape, not EVM bytecode or receipts |
| Zcash | Transparent ZEC depth interface only | Abstract transparent evidence shape, not Sapling proofs |

The result labels the claim, records source/model/artifact digests and names the
checker version. For interface-only targets, the source digest identifies the
input run, not a theorem derived from that source. The JSON is unsigned;
reproduce it locally instead of treating it as a third-party attestation.
No chain execution, consensus, Python-to-Lean correspondence, or deployed
bytecode is verified by this workflow.

## What a program proof still needs

Prove that the same Crust source semantics and the exact target artifact agree
under stated assumptions. Start with a Solana sBPF checked-debit canary built
from a narrow, typed Crust subset. Bind a successful exact binary replay to the
artifact digest. Bitcoin Script and Ethereum EVM need their own semantics and
lowering; Zcash transparent scripts and shielded verification are separate
targets. Keep unsupported paths fail-closed rather than reporting a model check
as deployed-code verification.
