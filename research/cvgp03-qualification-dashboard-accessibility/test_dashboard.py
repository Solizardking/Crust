#!/usr/bin/env python3
"""Tests for check_dashboard, incl. negative controls. Stdlib only, offline."""
import unittest
from pathlib import Path

from check_dashboard import check

HTML = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")


class DashboardTests(unittest.TestCase):
    def test_real_dashboard_passes(self):
        self.assertEqual(check(HTML), [])

    def test_external_resource_rejected(self):
        bad = HTML.replace("</body>", '<script src="https://example.invalid/x.js"></script></body>')
        self.assertTrue(any("external" in f for f in check(bad)))

    def test_network_call_rejected(self):
        bad = HTML.replace('"use strict";', '"use strict"; fetch("/x");')
        self.assertTrue(any("fetch(" in f for f in check(bad)))

    def test_missing_unknown_state_rejected(self):
        bad = HTML.replace('data-status="unknown"', 'data-status="pass"')
        self.assertTrue(any("unknown" in f for f in check(bad)))

    def test_missing_not_run_state_rejected(self):
        bad = HTML.replace('data-status="not-run"', 'data-status="unknown"')
        self.assertTrue(any("not-run" in f for f in check(bad)))

    def test_skip_link_removal_rejected(self):
        bad = HTML.replace('class="skip-link"', 'class="plain"')
        self.assertTrue(any("skip link" in f for f in check(bad)))

    def test_unscoped_th_rejected(self):
        bad = HTML.replace('<th scope="col">Status</th>', "<th>Status</th>")
        self.assertTrue(any("scope" in f for f in check(bad)))

    def test_fictional_notice_removal_rejected(self):
        bad = HTML.replace("Fictional", "Real").replace("fictional", "real")
        self.assertTrue(any("fictional" in f for f in check(bad)))

    def test_two_pressed_filters_rejected(self):
        bad = HTML.replace('data-filter="pass" aria-pressed="false"',
                           'data-filter="pass" aria-pressed="true"')
        self.assertTrue(any("exactly one" in f for f in check(bad)))


if __name__ == "__main__":
    unittest.main()
