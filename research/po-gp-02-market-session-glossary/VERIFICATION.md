# PO-GP-02 verification

Offline checks, run 2026-12-31. The checker is stdlib-only, makes no network
calls, and is path-independent (package root resolves from the script
location). It reconciles glossary.json, manifest.json, README.md tables,
divergence references/classifications, gap classifications and
SOURCE-TRAIL.md against the separately declared inventory.json (17 terms x
4 providers, every pair exactly once including the 19 not-defined cells).
The test suite includes negative controls: tampered quote, tampered excerpt
(checksum), duplicate entry, missing excerpt, deleted negative cell,
duplicated pair, swapped provider, changed source URL keeping the quote,
and a README-table-only edit must all fail.

Independent review status: **pending**. No independent reviewer has replayed
this package yet; that claim is only made after a reviewer re-runs the
command below against the final submitted commit and reports the expected
counts (17 terms, 4 providers, 68 entries, 49 defined, 19 not defined).

```text
$ python3 check_glossary.py
OK: 17 terms, 4 providers, 68 entries (49 defined, 19 not defined); inventory, README tables, divergence references, gap classes and source trail reconciled; all quotes found in excerpt files; all checksums match
exit=0

$ cd /tmp && python3 ~/workspace/crust-bounty/po-gp-02/check_glossary.py
OK: 17 terms, 4 providers, 68 entries (49 defined, 19 not defined); inventory, README tables, divergence references, gap classes and source trail reconciled; all quotes found in excerpt files; all checksums match
exit=0

$ python3 -m unittest test_check_glossary -v
test_changed_source_url_keeping_quote_fails (test_check_glossary.CheckGlossaryTest.test_changed_source_url_keeping_quote_fails) ... ok
test_deleted_negative_cell_fails (test_check_glossary.CheckGlossaryTest.test_deleted_negative_cell_fails) ... ok
test_duplicate_entry_fails (test_check_glossary.CheckGlossaryTest.test_duplicate_entry_fails) ... ok
test_duplicate_pair_fails (test_check_glossary.CheckGlossaryTest.test_duplicate_pair_fails) ... ok
test_missing_excerpt_fails (test_check_glossary.CheckGlossaryTest.test_missing_excerpt_fails) ... ok
test_readme_table_only_edit_fails (test_check_glossary.CheckGlossaryTest.test_readme_table_only_edit_fails) ... ok
test_real_tree_passes (test_check_glossary.CheckGlossaryTest.test_real_tree_passes) ... ok
test_swapped_provider_fails (test_check_glossary.CheckGlossaryTest.test_swapped_provider_fails) ... ok
test_tampered_excerpt_checksum_fails (test_check_glossary.CheckGlossaryTest.test_tampered_excerpt_checksum_fails) ... ok
test_tampered_quote_fails (test_check_glossary.CheckGlossaryTest.test_tampered_quote_fails) ... ok

----------------------------------------------------------------------
Ran 10 tests in 0.184s

OK
exit=0
```

Independent recomputation (separate script, not the checker):

```text
independent: manifest entries=68 unique excerpt files=18 checksum mismatches=0
independent: defined quotes verified as substrings=49/49
```

Spot checksum cross-check with `sha256sum` against `manifest.json` /
`inventory.json` values matched for `sources/alpaca-245.md`
(89a3b86fcb9f4bc0be4e3299c9158e1af29869a1c6acd1255e26920961cd6ec6) and
`sources/nyse-arca-memo.md`
(1683e1faca9a186a384bc21d13847e03c130c6ce0a2132d362262e0f562ba2cb).
Excerpt hashes changed from the first draft because excerpt headers gained
section/locator and retrieval-time lines; manifest, inventory and
SOURCE-TRAIL.md were regenerated together.

Note: these checks prove internal consistency (quotes match excerpt files,
checksums match the manifest/inventory/trail, README tables match
glossary.json). The excerpt hash proves quote == excerpt, **not**
excerpt == live provider page. Source fidelity rests on the
retrieval-date excerpts in `sources/`; re-fetch the URLs in
SOURCE-TRAIL.md to check for drift since 2026-12-31.
