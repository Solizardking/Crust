# M0 constitution rules (draft)

1. A proposal is typed and names only an explicitly supported fixture tool. Identity is obtained from the bound runtime signer, not from a model-provided field. The local VM models signatures; it does not authenticate real users.
2. The allocation limit and principals are immutable after initialization. The amount is positive and no admission may exceed the remaining allocation.
3. A proposal must carry the next nonce, and admission increments it without wrapping. Rejected admissions leave the gate unchanged. A replay of an already-admitted nonce is refused.
4. The admitted request digest is stored by the compiled gate. Receipts bind the canonical proposal, tool manifest, exact constitution source and ELF, before/after state and previous receipt digest.
5. M0 admits fixture quote/risk computations only. It does not authorize real financial operations. No external tool executes from this gate. A deployment preview is a separate owner-invoked build/proof operation and is not an authorization to deploy.

The Lean model covers rules 1–3 abstractly, not compiled correspondence or receipt cryptography. The source/ELF checker covers its written rules and supported instruction semantics. Neither establishes system-wide soundness or safe real-money operation.
