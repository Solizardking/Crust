# Checked debit on Apple Silicon

The three JSON wrappers transcribe owner-supplied terminal results. No independent
rerun is claimed. The 4.3.2 run recorded an archive check but no validator binary
hash. The 141-case corpus was repeated three times with the same pinned 232-byte
ELF, 423 matches and 12 CU maximum per version. No claim about public devnet,
consensus or other programs follows.

## Extended run

From a checkout with the locally built Agave 4.5.2 sibling directory run
`bash scripts/mac_program_suite.sh`. The wrapper uses the existing Mac pins,
writes to a fresh ~/Crust-replays directory and never changes the active CLI.
It checks LIB-01 synthetic inventory fixtures, LIB-02 types, LIB-04 quote
metadata and LIB-05 interpreter/generated Python agreement. LIB-05 compiler
digest drift is reported separately from exact receipt identity. LIB-03 is
outside this revision.

One temporary Agave reference node runs the original canary plus 15 separate
unsigned simulations across counter, AMM, CTC1 token and vault. The top-level
case count covers only the canary. See programs for each additional case.
The suite checks successful output data and owners, and exact instruction
errors on rejection. No rollback proof, signature verification, persistence,
live program calls or independent network validator is implied.

## Source inventory

Open site/program-library.html over local HTTP. To regenerate site/spl-index.json
run `python3 scripts/spl_index.py tree.json repos.json` and redirect stdout.
Use GitHub REST responses from the recursive git tree for
solana-labs/solana-program-library at 264ca72de06b0c2b45c0b15d298000fe3f82db2e
and /orgs/solana-program/repos?per_page=100 (append further page files if needed).
Repository links move over time. Review snapshot count changes in
scripts/check_program_library.py. No third-party implementation or ranking
table is bundled. For a licensed private snapshot use the upstream LIB-01
builder in research/solana-usage with --snapshot.
