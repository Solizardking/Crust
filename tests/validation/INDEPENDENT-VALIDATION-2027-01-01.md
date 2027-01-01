# Independent validation record — Release Scanner and Creator Spotlight Browser CI

Date: 2027-01-01  
Tested PR head: `9162cd4cb385a30c1b0e273b5f18d8cb50fd4094`  
Repository: `Solizardking/Crust`  
Scope: independent local checks only; this record is not hosted-CI output or maintainer approval.

## Results

| Check | Result |
|---|---:|
| Creator Spotlight Chromium browser suite | PASS — 16/16 |
| Focused Release Acceptance/Installer/Command tests | PASS — 9 passed, 1 skipped |
| Release dependency pin scan | PASS |
| Linux installer acceptance command | PASS |
| Installer behavior tests | PASS — 2/2 |
| Full release archive reproducibility test | NOT RUN |
| Full repository-wide unit suite | NOT RUN |
| GitHub-hosted Actions | NOT PASSED / unavailable under billing restriction |

### Browser regression suite

Command: `python -m unittest -v tests.test_creator_spotlight_browser`

Executed with Playwright 1.66.1 and the installed Google Chrome browser. Result: **16 tests passed, zero failures, zero errors** (25.979 seconds).

Coverage includes mocked live API data, contributor detail and deep links, pagination, offline and dated-snapshot fallback, HTTP 429, malformed JSON, empty/unavailable data, XSS input handling, search and filters, keyboard/ARIA behavior, mobile horizontal overflow, reduced-motion behavior, and separation of paid from accepted rewards.

### Focused release, installer and command tests

The independent run selected `AcceptanceTest`, `InstallerTest` and `CommandTest` from `tests/test_release.py` in a separate Linux container using Python 3.12.

Result: **10 tests run; 9 passed, 1 skipped, zero failures**. The one skip was `test_a_receipt_from_the_command_line`, because `z3-solver` was not installed in that container. The run included scanner legacy-encoding behavior, fail/NOT-RUN handling, checklist coverage, quick version/pin/installer/contributor checks, installer release-ref validation, and command argument/exit-code forwarding.

Additional focused checks:
- `python scripts/acceptance.py pins`: PASS; Z3 5.5.0 pin scan found 55 references and verified locked dependency hashes.
- `python scripts/acceptance.py installer` in Linux: PASS.
- `InstallerTest`: 2/2 PASS.

The 9/1 result above applies only to the selected test classes; it is not a claim that the entire `tests/test_release.py` module or repository-wide test suite passed.

## Not verified by this run

- `ArchiveTest.test_the_archive_is_repeatable_and_its_manifest_is_right` was not run in the final independent test set.
- The complete repository-wide unit suite was not run.
- The Z3-backed receipt CLI test was skipped because Z3 was unavailable in the Linux container.
- GitHub-hosted workflow execution was not successful or confirmed. The upstream runs failed before creating jobs, and the fork's push-triggered workflow also returned failure with zero jobs. No hosted-CI pass is claimed.

These results are focused independent local evidence for the listed test groups only. They do not replace hosted CI or maintainer review.
