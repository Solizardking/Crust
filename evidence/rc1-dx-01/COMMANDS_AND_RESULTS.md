# Reproduction commands and observed results

Environment: Windows PowerShell; Python 3.12.10; z3-solver 5.5.0. Use the repository's existing virtual environment when available.

## Baseline discovery

```powershell
python .\crust templates
python .\crust new solana-program --out .\agent_budget.crust
```

Observed template: `solana-program [solana | sbpf-program] Your Own Proved Solana Program`. The generated source declares `program agent_budget;` and matches the Studio starter byte-for-byte (SHA-256 `95cb811fede30e666991106371ec326a73ed7b708212f90e72afa275528fe82a`).

Before the patch, MCP `crust_example` with `{"target":"agent_budget"}` returned `Unknown target. Call crust_targets for the list.` The existing `{"target":"sbpf-counter"}` request succeeded.

## After-patch MCP retrieval

Use local Studio/MCP (`python -m studio`, endpoint `http://127.0.0.1:8040/mcp`) and call:

```json
{"name":"crust_example","arguments":{"program":"agent_budget"}}
```

Observed: all six Studio starter IDs were returned with source identical to `studio.programs.programs()`. Native target retrieval using `{"target":"sbpf-counter"}` remained successful.

Calling `crust_check` with the returned `agent_budget` source produced `ok=true`, `kind=program`, and the note `The source parsed and type-checked. No proof was run.`

## Positive proof

```powershell
python .\crust program .\agent_budget_from_mcp.crust --out-dir .\mcp-build
```

Result: `agent_budget: PROVED. 9 of 9 rules, 1744 bytes`; exit code `0`.

## Negative proof

Remove the guard `require amount <= budget.limit - budget.spent;` from a copy of the source and run:

```powershell
python .\crust program .\broken_from_mcp.crust --out-dir .\mcp-broken-build
```

Observed: `BROKEN spend: always spent <= limit`, counterexample `amount = 1`, `agent_budget: NOT PROVED. 8 of 9 rules, 1680 bytes`; exit code `1`. No `.so` was written.

## Tests

Scoped regression suite: 98 tests, all passed. Conformance suite: 34 tests, all passed. Python compile check and `git diff --check` passed.

The repository-wide suite was attempted but not used as a pass claim; see `REPORT.md` for platform and baseline limitations.
