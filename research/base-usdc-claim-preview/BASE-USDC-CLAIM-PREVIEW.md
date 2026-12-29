# Optional Base USDC claim preview
Status: proposal / standalone offline preview, **not live**. Existing claim terms and records remain unchanged.

Contributor request: https://github.com/Solizardking/Crust/issues/1128#issuecomment-8196294518

## Current behavior (main pinned at 5b42a35af148e99447217f97f99bf9239982e484)
- bounty-site/public/claim.html and claim.js describe Solana addresses and SOL/USDC.
- bounty-site/claims.mjs validates Solana addresses and only the two existing asset options; claims are encrypted and approvals lock the address.
- Existing payout documentation and ledger describe Solana mainnet-beta only.
- The standalone preview adds no route, server, storage, signing or payout code; it contains no actual address fields.

## Review checklist before any separate release proposal
- Preserve all active and approved claims and the original terms and deadlines. Do not silently migrate recipients or modify locked addresses.
- Review network-specific address handling, chain/asset labels, consent, error states, privacy, authorized eligibility and existing claim-window gates. Request independent review of any eventual changes.
- Review how the network would be represented throughout private claims, maintainer review, accounting, public receipts and reconciliation; public receipts stay opt-in.
- Confirm exact native USDC identity from Circle's official documentation, and distinguish it from bridged or similarly named tokens. See https://developers.circle.com/stablecoins/what-is-usdc and https://docs.base.org/get-started/connect-to-base.
- Keep any future payout execution human-controlled and separate from claim collection. No spending, bridging, transfers or signing are authorized by this preview.
- Obtain explicit owner approval for any change to public bounty terms and launch readiness. Existing Solana claims remain available only under existing gates.

## Check the preview
Open base-usdc-preview.html from this directory. No server required. Review labels, keyboard navigation and disabled Base radio; no network or actual claim submission. The checked-in tests examine the markup and privacy/availability messaging. They are not a security audit or evidence of production readiness.

## Independent review follow-up (gfoptm / NEUROLAB AI)
Reviewer-reported Chromium/Playwright keyboard and no-network checks plus enlarged-text reflow and disabled cursor findings: https://github.com/Solizardking/Crust/pull/1169#issuecomment-8196666136. The revised preview explicitly ties the disabled state to the Base label in markup checks, adds text wrapping and fieldset shrinkability, and removes the pointer cursor from disabled controls. These are ordinary presentation changes only. Local static checks do not independently reproduce the browser or screen-reader results. Further exact-head review remains requested.
