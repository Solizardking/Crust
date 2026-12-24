# `rootbit-abi-1` ABI 1.0 negative corpus

Invalid manifests derived from `fixtures/rootbit-abi-1/v2/manifest.rootbit-abi-1.json`
(which is a valid Rootbit 4.0.0 ABI 1.0 manifest and stays accepted). Each file
violates exactly one rule from the ABI 1.0 schema/cross-field checks; `index.json`
maps every file to the rule it breaks and records `"expected": "reject"`.

- `45_duplicate_json_key.json` is valid JSON text with a duplicated `"program"`
  key, so duplicate-key rejection is exercised through the loader.
- `01_error_code_below_16.json` (code 15) pairs with the positive v2 manifest
  (which has code 16) to pin the custom-error lower bound.

`SHA256SUMS` lists the SHA-256 of every corpus manifest, `index.json` and this README.

No Rootbit source is copied here. The reference validator is
`protocols/rootbit-abi-1/check.py` in the pinned
`SrMessiSOL/rootbit-tools@20ccc26835db8e7aab70d1988be633579abcb01f` checkout
(required for the optional differential test via `ROOTBIT`).

Verify:

```sh
python3 -m unittest tests.test_rootbit_abi10_rejection_parity
ROOTBIT=/path/to/rootbit-tools python3 -m unittest tests.test_rootbit_abi10_rejection_parity
```

Every corpus manifest must be rejected by both Rootbit `check.py` and
`crust idl-import --check --profile abi-1.0`; the positive v2 manifest must be
accepted by both, and the v1 adapter fixture must still import under the
default (adapter) profile.
