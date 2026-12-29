# CV-16 owner local replay evidence

## Linux ARM64 (Dec 28, 2026)

- `3465d46b1e2abced9830fb2fb3b4e661ccf9a14b`: existing bounded dispatch inventory emitted successfully. The reference ISA denominator remains unverified.
- `bce48e0850ac1830905fdb8c992d863ade3d15ec`: 768 ordinary scalar model comparisons with independent per-bit truth tables, covering AND, OR, XOR.
- `feade657e045d0771740ce8b2142af1a90185523`: 24 ordinary execution comparisons of six bitwise forms (immediate/register AND, OR, XOR) agreed with local Agave 4.5.2 on output account data, status, fee and consumed units. The candidate uses the separate CV-16 interpreter. Reference diagnostic SHA-256 `a41fd06d20ea314d6f07ecb22aeef058f7b675edca6ac11d304c2b5bd384b789` from the prior build.

These are narrow, ordinary positive fixtures only. The diagnostic is not a
production signature-ingress path. The extended interpreter is not wired into
the frozen bank and does not establish complete ISA, runtime, consensus or
voting qualification. Mac reproduction and external review remain pending.

### Integrated ordinary bank preview
Owner Linux ARM64 at `9287962777ae851e0ad3a09139774af5bc919ada`: six ordinary bitwise forms, 24 local execution comparisons, 48 represented named-account comparisons matched Agave 4.5.2; status, fee, units and data matched. The extended interpreter is used by a separate CV-16 research bank. No complete runtime or signature-ingress claim, and no voting.

Hosted CI: Preview checks run 52451870680 showed a failed Python 3.10 job and cancelled 3.12 job without accessible logs; retry requested. This is not a hosted CI pass, and the failure cause is unverified.

### macOS ARM64 reproduction
Owner Mac at `9287962777ae851e0ad3a09139774af5bc919ada`: same integrated ordinary bank receipt as Linux ARM64: 24 execution comparisons, 48 represented account comparisons, six forms, status/fee/units/data matched. Both platforms retain `reference_signature_enforcement: false`, `full_runtime_execution: false`, and `voting: false`.

The requested Preview checks retry also failed/cancelled with no recorded steps; hosted CI remains unqualified.

### Ordinary shift forms on both platforms
Owner Linux ARM64 and macOS at `fad385b43e8dcbca8f9fbacf8081f81fca3c1b7e`: 36 ordinary execution comparisons, 72 represented account comparisons, six shift forms (immediate/register logical left/right and arithmetic right) matched local Agave 4.5.2 on status, fee, consumed units and data. The tested shift operand is 15; the candidate explicitly limits the modeled count to 0..63. This adds ordinary fixture evidence, not exhaustive shift semantics. Combined with bitwise fixtures: 12 forms and 60 execution/120 named-account comparisons per platform, not complete runtime coverage. No voting.
