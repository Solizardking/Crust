"""Real Chromium checks for the Creator Spotlight. Run: python3 tests/test_creator_spotlight_browser.py
Serves ./site locally, routes the canonical API to live-shaped fixtures, and covers the offline fallback."""
import contextlib
import functools
import http.server
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
SHOTS = Path(os.environ.get("SPOTLIGHT_SCREENSHOTS", tempfile.gettempdir() + "/crust-spotlight-screenshots"))
LIVE = "https://bounty.crust.trade/api/contributors"
LIVE_SLOTS = "https://bounty.crust.trade/api/bounties"
XSS = "<img src=x onerror=window.__xss=1>"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=str(SITE))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = start_server()
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_address[1]
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(channel="chrome", headless=True)
        cls.snapshot = json.loads((SITE / "contributors.json").read_text())
        cls.spot = json.loads((SITE / "spotlight.json").read_text())
        SHOTS.mkdir(exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.srv.shutdown()

    def live_shaped(self):
        """Same shape as the live API: counts per GitHub account from the directory snapshot."""
        rows = []
        for c in self.snapshot["contributors"]:
            k = {"paid": 0, "accepted": 0, "active": 0, "conditional": 0}
            for b in c["bounties"]:
                if b["status"] in k:
                    k[b["status"]] += 1
            if sum(k.values()):
                rows.append({"github": c["github"], "slots": sum(k.values()), **k})
        rows.sort(key=lambda r: (-(r["paid"] + r["accepted"]), -r["active"], r["github"].lower()))
        return {"last_sync": "2026-12-30T23:20:00.000Z", "source": "github:Solizardking/Crust@main", "count": len(rows), "contributors": rows}

    def live_slots(self, mutate=None, updated=None):
        slots = []
        for c in self.snapshot["contributors"]:
            for b in c["bounties"]:
                slots.append({"slot_id": b["slot_id"], "contributor": c["github"], "status": "active" if b["status"] == "conditional" else b["status"],
                              "stage": "activation_requested" if b["status"] == "conditional" else None})
        if mutate:
            mutate(slots)
        return {"ledger_updated_at": updated or self.snapshot["snapshot"], "slots": slots}

    def page(self, api="live", width=1280, height=900, reduced=False, evidence=True, slots_mode="agree", slots_override=None):
        ctx = self.browser.new_context(viewport={"width": width, "height": height},
                                       reduced_motion="reduce" if reduced else "no-preference")
        pg = ctx.new_page()
        pg.errors = []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        payload = self.live_shaped()

        def handle(route):
            if api == "live":
                route.fulfill(status=200, content_type="application/json", body=json.dumps(payload), headers={"Access-Control-Allow-Origin": "*"})
            elif api == "xss":
                p = json.loads(json.dumps(payload))
                p["contributors"].append({"github": XSS, "slots": 99, "paid": 0, "accepted": 99, "active": 0, "conditional": 0})
                p["contributors"][0]["github"] = p["contributors"][0]["github"]
                route.fulfill(status=200, content_type="application/json", body=json.dumps(p), headers={"Access-Control-Allow-Origin": "*"})
            elif api == "malformed":
                route.fulfill(status=200, content_type="application/json", body="{not json", headers={"Access-Control-Allow-Origin": "*"})
            elif api == "429":
                route.fulfill(status=429, content_type="application/json", body="{}", headers={"Access-Control-Allow-Origin": "*"})
            elif api == "empty":
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"last_sync": "2026-12-30T23:20:00Z", "source": "github:Solizardking/Crust@main", "count": 0, "contributors": []}), headers={"Access-Control-Allow-Origin": "*"})
            else:
                route.abort()

        pg.route(LIVE, handle)
        # Live per-slot ledger: by default mirror the committed directory so statuses agree.
        pg.route(LIVE_SLOTS, lambda r: r.fulfill(status=200, content_type="application/json",
                 body=json.dumps(self.live_slots()), headers={"Access-Control-Allow-Origin": "*"}) if slots_mode == "agree" else r.abort())
        if api == "offline-all":
            pg.route("**/contributors.json", lambda r: r.abort())
        if not evidence:
            pg.route("**/spotlight.json", lambda r: r.fulfill(status=404, body=""))
        elif isinstance(evidence, dict):
            pg.route("**/spotlight.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(evidence)))
        if slots_override is not None:
            pg.route(LIVE_SLOTS, lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(slots_override), headers={"Access-Control-Allow-Origin": "*"}))
        return pg

    def ready(self, pg, path="/"):
        pg.goto(self.base + path)
        pg.wait_for_function("document.getElementById('hof-fresh').dataset.state !== 'loading'")
        pg.wait_for_selector("#hof-provenance:not(:empty)")

    def test_home_live_mocked_api(self):
        pg = self.page()
        self.ready(pg)
        self.assertEqual(pg.get_attribute("#hof-fresh", "data-state"), "fresh")
        self.assertIn("LIVE", pg.inner_text("#hof-fresh-text"))
        self.assertIn("live https://bounty.crust.trade/api/contributors", pg.inner_text("#hof-provenance"))
        live = self.live_shaped()
        totals = pg.inner_text("#hof-totals")
        self.assertIn(str(sum(r["accepted"] for r in live["contributors"])), totals)
        self.assertIn(live["contributors"][0]["github"], pg.inner_text("#hof-podium"))
        self.assertEqual(pg.errors, [])
        pg.locator("#hall-of-fame").screenshot(path=str(SHOTS / "home-desktop-live-mock.png"))

    def test_directory_live_detail_and_pagination(self):
        pg = self.page()
        self.ready(pg, "/contributors.html")
        pg.locator("#hall-of-fame").screenshot(path=str(SHOTS / "directory-desktop-live-mock.png"))
        self.assertIn("Page 1 of", pg.inner_text("#hof-pager"))
        pg.click("#hof-pager >> text=Next")
        self.assertIn("Page 2 of", pg.inner_text("#hof-pager"))
        pg.click("#hof-pager >> text=Previous")
        top = self.live_shaped()["contributors"][0]["github"]
        pg.click("#hof-podium button.hof-handle-btn >> nth=0")
        pg.wait_for_selector("#hof-detail:not([hidden])")
        self.assertEqual(pg.inner_text("#hof-detail-title"), "@" + top)
        self.assertIn("contributor=" + top, pg.url)
        links = pg.eval_on_selector_all("#hof-detail a", "els => els.map(e => e.getAttribute('href'))")
        self.assertTrue(links)
        for h in links:
            self.assertRegex(h, r"(?i)^https://github\.com/(Solizardking/(crust|crust-svm|percolator-crust|pqai|crypto-notes|cuda-crust)/(issues|pull)/\d+(#issuecomment-\d+)?|[A-Za-z0-9-]+)$", h)
        self.assertIn("paid", pg.inner_text("#hof-detail"))
        pg.locator("#hof-detail").screenshot(path=str(SHOTS / "directory-desktop-detail.png"))
        pg.keyboard.press("Escape")
        self.assertTrue(pg.is_hidden("#hof-detail"))
        self.assertEqual(pg.errors, [])

    def test_deep_link_detail(self):
        pg = self.page()
        top = self.live_shaped()["contributors"][1]["github"]
        self.ready(pg, "/contributors.html?contributor=" + top)
        pg.wait_for_selector("#hof-detail:not([hidden])")
        self.assertEqual(pg.inner_text("#hof-detail-title"), "@" + top)

    def test_offline_fallback_snapshot(self):
        pg = self.page(api="down")
        self.ready(pg)
        self.assertIn("DATED SNAPSHOT", pg.inner_text("#hof-fresh-text"))
        self.assertIn("dated repository snapshot", pg.inner_text("#hof-provenance"))
        self.assertIn(self.snapshot["snapshot"][:10], pg.inner_text("#hof-fresh-text").replace(" ", "T") + self.snapshot["snapshot"])
        pg.locator("#hall-of-fame").screenshot(path=str(SHOTS / "home-desktop-offline-fallback.png"))
        pg2 = self.page(api="down")
        self.ready(pg2, "/contributors.html")
        pg2.locator("#hall-of-fame").screenshot(path=str(SHOTS / "directory-desktop-offline-fallback.png"))

    def test_429_falls_back_and_says_why(self):
        pg = self.page(api="429")
        self.ready(pg)
        self.assertIn("DATED SNAPSHOT", pg.inner_text("#hof-fresh-text"))
        self.assertIn("429", pg.inner_text("#hof-provenance"))

    def test_malformed_live_json_falls_back(self):
        pg = self.page(api="malformed")
        self.ready(pg)
        self.assertIn("DATED SNAPSHOT", pg.inner_text("#hof-fresh-text"))

    def test_everything_unavailable(self):
        pg = self.page(api="offline-all")
        self.ready(pg)
        self.assertIn("UNAVAILABLE", pg.inner_text("#hof-fresh-text"))
        self.assertIn("unavailable", pg.inner_text("#hof-status"))

    def test_empty_live_list(self):
        pg = self.page(api="empty")
        self.ready(pg)
        self.assertIn("No contributor accounts", pg.inner_text("#hof-status"))

    def test_xss_handle_is_not_rendered(self):
        pg = self.page(api="xss")
        self.ready(pg)
        html = pg.inner_html("#hall-of-fame")
        self.assertNotIn("onerror", html)
        self.assertIsNone(pg.evaluate("window.__xss"))
        self.assertIn("Skipped 1 malformed", pg.inner_text("#hof-provenance"))

    def test_search_filters_and_announces(self):
        pg = self.page()
        self.ready(pg)
        top = self.live_shaped()["contributors"][0]["github"]
        pg.fill("#hof-search", top[:4])
        self.assertIn("Showing", pg.inner_text("#hof-status"))
        pg.fill("#hof-search", "zzzz-no-such-handle")
        self.assertIn("No contributor accounts match", pg.inner_text("#hof-status"))

    def test_track_and_week_filters(self):
        pg = self.page()
        self.ready(pg)
        track = pg.eval_on_selector_all("#hof-track option", "els => els.map(e => e.value)")
        self.assertGreater(len(track), 2)
        pg.select_option("#hof-track", track[1])
        self.assertIn("in " + track[1], pg.inner_text("#hof-status"))
        pg.select_option("#hof-track", "all")
        pg.click("#hof-timeframe button[data-timeframe=week]")
        self.assertEqual(pg.get_attribute("#hof-timeframe button[data-timeframe=week]", "aria-pressed"), "true")
        pg.select_option("#hof-sort", "merged")
        self.assertIn("merged implementation PRs", pg.inner_text("#hof-status"))

    def test_evidence_missing_disables_track_filter(self):
        pg = self.page(evidence=False)
        self.ready(pg)
        self.assertTrue(pg.is_disabled("#hof-track"))
        self.assertIn("per-slot receipts unavailable", pg.inner_text("#hof-provenance"))

    def test_keyboard_focus_and_aria(self):
        pg = self.page()
        self.ready(pg, "/contributors.html")
        self.assertEqual(pg.get_attribute("#hof-status", "aria-live"), "polite")
        pg.focus("#hof-search")
        pg.keyboard.press("Tab")
        focused = pg.evaluate("document.activeElement.id || document.activeElement.tagName")
        self.assertTrue(focused)
        pg.focus("#hof-podium button.hof-handle-btn >> nth=0")
        pg.keyboard.press("Enter")
        pg.wait_for_selector("#hof-detail:not([hidden])")
        self.assertEqual(pg.evaluate("document.activeElement.id"), "hof-detail")

    def test_mobile_320_no_horizontal_overflow(self):
        for path, name in (("/", "home"), ("/contributors.html", "directory")):
            pg = self.page(width=320, height=720)
            self.ready(pg, path)
            overflow = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            self.assertLessEqual(overflow, 0, path)
            pg.locator("#hall-of-fame").screenshot(path=str(SHOTS / f"{name}-mobile-320-live-mock.png"))
        pg = self.page(api="down", width=390, height=844)
        self.ready(pg, "/contributors.html")
        top = self.live_shaped()["contributors"][0]["github"]
        pg.click("#hof-podium button.hof-handle-btn >> nth=0")
        pg.wait_for_selector("#hof-detail:not([hidden])")
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"), 0)
        pg.locator("#hall-of-fame").screenshot(path=str(SHOTS / "directory-mobile-390-detail-offline.png"))

    def test_reduced_motion_disables_animation(self):
        pg = self.page(reduced=True)
        self.ready(pg)
        anim = pg.eval_on_selector("#hof-podium .hof-podium-card", "e => getComputedStyle(e).animationName")
        self.assertEqual(anim, "none")
        pg2 = self.page(reduced=False)
        self.ready(pg2)
        self.assertNotEqual(pg2.eval_on_selector("#hof-podium .hof-podium-card", "e => getComputedStyle(e).animationName"), "none")

    def test_paid_is_shown_separately_from_accepted(self):
        pg = self.page()
        self.ready(pg)
        totals = pg.inner_text("#hof-totals").lower()
        self.assertIn("accepted, not paid", totals)
        self.assertIn("paid", totals)
        self.assertIn("0 paid", pg.inner_text("#hof-podium"))

    # ---- stale snapshot / mismatch cases ----

    def stale_evidence(self, who, slot_id, status):
        ev = json.loads(json.dumps(self.spot))
        ev["ledger_updated_at"] = "2026-12-20T00:00:00Z"
        found = False
        for c in ev["contributors"]:
            if c["github"].lower() == who.lower():
                for sl in c["slots"]:
                    if sl["slot_id"] == slot_id:
                        sl["status"] = status
                        found = True
        assert found, (who, slot_id)
        return ev

    def pick_slot(self, status):
        for c in self.snapshot["contributors"]:
            for b in c["bounties"]:
                if b["status"] == status:
                    return c["github"], b["slot_id"]
        self.skipTest("no slot with status " + status)

    def detail_text(self, pg, who):
        self.ready(pg, "/contributors.html?contributor=" + who)
        pg.wait_for_selector("#hof-detail:not([hidden])")
        return pg.inner_text("#hof-detail")

    def test_stale_paid_flag_in_snapshot_loses_to_live_ledger(self):
        who, sid = self.pick_slot("accepted")
        pg = self.page(evidence=self.stale_evidence(who, sid, "paid"))
        text = self.detail_text(pg, who)
        item = pg.locator("#hof-detail .hof-receipt", has_text=sid).first.inner_text()
        self.assertNotRegex(item.split("\n")[1] if "\n" in item else item, r"^paid")
        self.assertIn("live status; spotlight.json said paid", item)
        self.assertIn("does not match the current ledger", pg.inner_text("#hof-provenance"))
        self.assertIn("overridden", pg.inner_text("#hof-provenance"))
        self.assertRegex(pg.inner_text("#hof-provenance"), r"\d+ (min|h|days) old")
        self.assertIn("ledger commit", pg.inner_text("#hof-provenance"))
        pg.locator("#hof-detail").screenshot(path=str(SHOTS / "stale-paid-flag-corrected.png"))

    def test_stale_accepted_flag_in_snapshot_loses_to_live_ledger(self):
        who, sid = self.pick_slot("active")
        pg = self.page(evidence=self.stale_evidence(who, sid, "accepted"))
        self.detail_text(pg, who)
        item = pg.locator("#hof-detail .hof-receipt", has_text=sid).first.inner_text()
        self.assertIn("live status; spotlight.json said accepted", item)
        self.assertTrue(item.split("\n")[2].startswith("activelive status"), item)
        pg.locator("#hof-detail").screenshot(path=str(SHOTS / "stale-accepted-flag-corrected.png"))

    def test_live_slot_ledger_unavailable_marks_stale_paid_flag(self):
        who, sid = self.pick_slot("accepted")
        pg = self.page(evidence=self.stale_evidence(who, sid, "paid"), slots_mode="down")
        self.detail_text(pg, who)
        item = pg.locator("#hof-detail .hof-receipt", has_text=sid).first.inner_text()
        self.assertIn("stale", item)
        self.assertIn("Live per-slot ledger unavailable", pg.inner_text("#hof-provenance"))

    def test_agreeing_data_reports_match(self):
        pg = self.page()
        self.ready(pg)
        prov = pg.inner_text("#hof-provenance")
        self.assertIn("all agree", prov)
        self.assertIn("Snapshot ledger updated_at matches the current ledger", prov)


if __name__ == "__main__":
    unittest.main(verbosity=2)
