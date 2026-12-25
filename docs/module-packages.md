# Crust module and package integration preview

This isolated candidate combines source-module resolution and package manifests from #481, explicit standard-library and crate-local imports from #479, and the separate native arithmetic linker from #478. The existing PRs remain unchanged.

- `crust pkg init`, `crust pkg info`, and `crust lock --check` operate on local package directories; `Crust.toml` is a manifest and `Crust.lock` records module provenance.
- A source program can import explicitly named functions with `use std::amounts::saturating_add;` or `use crate::arithmetic::saturating_add;`. Wildcard imports are intentionally not offered in this preview. Namespace imports and aliases follow the package resolver.
- `crust program` resolves modules before compilation and records module and package metadata in its proof receipt. `crust link` remains a separate, explicitly limited arithmetic-object pipeline and validates the final linked bytes before writing outputs. It is not a replacement for the program compiler.
- All six sample package lockfiles are present and checkable. The share-vault sample uses `vault_policy` rather than the reserved word `policy`.

Local smoke: `python -m unittest tests.test_package_integration tests.test_link`. No deployment, network benchmark or full-program audit is implied. The linker proof retains its documented arithmetic-helper assumptions. Production readiness requires cross-platform CI, broader regression testing, review of manifest/namespace semantics, and the author's sign-off. Do not merge independent overlapping PRs blindly.
