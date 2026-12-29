# Interoperability and Crust Shield

Crust targets multiple independent chain execution and settlement models.
Shared types do not imply shared consensus, runtime, asset identity, privacy
guarantees, or a bridge. The present library is selection vocabulary only.

| Target | Finality requirement | P0 capability |
| --- | --- | --- |
| Bitcoin UTXO | Explicit positive confirmation depth | Fixture request shape only |
| Solana EdgeNet | Solana finalized | Public, local fixture selection |
| Ethereum EVM | Ethereum finalized | Fixture request shape only |
| Zcash Sapling | Explicit positive confirmation depth | Fixture request shape only |

Depth values in tests are arbitrary fixture inputs, not production recommendations.
Target names are model profiles, not live endpoint identifiers. No adapters
perform network requests, verify payment facts, sign, encrypt, or move funds.

## An exact, fail-closed interface

An AdapterRequest contains a target, mode, chain-specific finality requirement,
post-quantum signature requirement, encryption requirement, and trust boundary.
Each protection must be specified independently. NONE means the caller explicitly
did not require that protection; it is not a fallback. Unknown fields, mismatched
finality, nonpositive depth, unsupported capabilities, and all live modes reject.
A successful AdapterSelection returns the original request unchanged and describes
availability of the fixture profile only. It is not a trusted receipt.

The only selectable combination is Solana EdgeNet, fixture mode, Solana finalized,
no PQ signature requested, no encryption requested, and a public fixture boundary.
The compiler accepts explicit requirements in its native grammar and rejects
unsupported combinations rather than emitting an executable policy with fewer
requirements.

## ANTT-inspired non-touch boundaries

The name describes a software design analogy to aseptic non-touch technique;
it is not a clinical application, a security certification, or a claim that
clinical procedures map directly to software.

- **Key counterparts:** secret signing keys, encryption/decryption keys, private
  witness data, and privileged authorization contexts.
- **Critical sites:** operations that authorize value movement, release protected
  data, change key state, or accept trusted on-chain evidence.
- **General field:** public, synthetic fixture data; the only P0 field.
- **Isolated field:** planned boundary for sensitive operations; requests for it
  currently reject. A future implementation must use explicit typed handles,
  reviewed isolation, and narrowly scoped authority, not raw secret arguments.
- **Four Cs:** concern (risk assessment), clarity (typed interfaces), competence
  (reviewed implementations), compliance (testable enforcement and audit).

No cryptographic secret or private witness enters the P0 adapter interface.

## Crust Shield

Shield owns the capability and application interface, not a new cipher, key
exchange, proof system, or novel unreviewed wire composition. PQ intent
signatures, authenticated encryption, PQ authenticated encryption, and ledger
finality are independent. Payment receipts do not imply the other guarantees.
A shielded Sapling state transition is not the same as encrypted application
data; a future Sapling adapter must separately account for its wallet-side
evidence and disclosure model.

Evaluate maintained implementations of standardized post-quantum mechanisms and
reviewed authenticated-encryption profiles, pin versions, review key lifecycle
and wire format, and validate official vectors before enabling a capability.
The P0 adapter does not generate keys, make network calls, sign, encrypt or
decrypt. The separate [Shield lab](DEVELOPER-PREVIEW.md#shield-ml-dsa-44-and-edgenet)
uses only ephemeral demo keys and an opt-in read-only RPC probe; neither enables
a production adapter.

## Internet and finance direction (not implemented)

The future standard library should express typed amounts and units, chain and
network identities, typed payment intents, replay-resistant request identities,
exact protection requirements, evidence, and versioned transport-neutral
messages. HTTP and x402-style payment negotiation can be transport bindings;
chain settlement is a separate adapter responsibility. Neither raw secrets nor
implicit currency, finality, or privacy conversions belong in a common message.
Bitcoin, Solana, Ethereum, and Zcash do not execute Crust source directly:
future independently validated backends and adapters will translate explicitly
supported operations. No cross-chain bridge or universal compiler is claimed.
