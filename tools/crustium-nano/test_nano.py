"""Offline test suite for Crustium Nano (P0 regression + P1 rendering + P3 host policy)."""
import hashlib
import json
import pathlib
import struct
import subprocess
import tempfile
import unittest
import zlib

ROOT = pathlib.Path(__file__).resolve().parent
BIN = ROOT / "nano"
FIXTURE = (ROOT / "fixture.html").read_text()
DEMO_V2 = (ROOT / "demo-v2.html").read_text()


def decode_png_rgb(png: bytes):
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    data = b""
    ihdr = None
    while pos < len(png):
        n, typ = struct.unpack(">I4s", png[pos:pos + 8])
        body = png[pos + 8:pos + 8 + n]
        crc = struct.unpack(">I", png[pos + 8 + n:pos + 12 + n])[0]
        assert zlib.crc32(typ + body) == crc
        if typ == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            data += body
        pos += 12 + n
    assert ihdr == (320, 200, 8, 2, 0, 0, 0)
    raw = zlib.decompress(data)
    assert len(raw) == 200 * 961
    return raw


class Nano(unittest.TestCase):
    def run_fixture(self, source):
        mode = "wb" if isinstance(source, (bytes, bytearray)) else "w"
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            p = pathlib.Path(d)
            inp = p / "fixture.html"
            out = p / "out.png"
            with open(inp, mode) as f:
                f.write(source)
            r = subprocess.run([BIN, inp, out], capture_output=True, timeout=5)
            png = out.read_bytes() if out.exists() else None
            return r, png

    def assert_refused(self, source, expected_prefix=None):
        r, png = self.run_fixture(source)
        self.assertEqual(r.returncode, 2, f"expected rc=2, got {r.returncode}, stderr={r.stderr!r}")
        self.assertIsNone(png)
        if expected_prefix:
            err = r.stderr.decode("utf-8", errors="replace")
            self.assertIn(expected_prefix, err, f"expected {expected_prefix!r} in {err!r}")

    def test_exact_pixels_and_snapshot(self):
        r, png = self.run_fixture(FIXTURE)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(
            hashlib.sha256(png).hexdigest(),
            "c6bc744ca6593034c2ae8863da0cb72e1cf67db558bc1c6ce8fa86b39243ad3b",
        )
        self.assertEqual(
            hashlib.sha256(r.stdout).hexdigest(),
            "63dda4c2ae2bb31ed849187b8cf3ca64b23f02f2f241504e26a8c8a6bb4b6bf9",
        )
        snap = json.loads(r.stdout)
        self.assertEqual(snap["boxes"][0]["rgb"], "#14f195")
        self.assertEqual(snap["boxes"][1]["rgb"], "#2200ff")
        raw = decode_png_rgb(png)
        for y in range(200):
            self.assertEqual(raw[y * 961], 0)
            for x in range(320):
                want = (
                    (34, 0, 255) if 64 <= x < 164 and 40 <= y < 100
                    else (20, 241, 149) if 16 <= x < 96 and 20 <= y < 70
                    else (255, 255, 255)
                )
                i = y * 961 + 1 + 3 * x
                self.assertEqual(tuple(raw[i:i + 3]), want)
        self.assertEqual(self.run_fixture(FIXTURE)[1], png)

    def test_rejections(self):
        cases = [
            FIXTURE.replace("left:16px", "left:319px"),
            FIXTURE.replace("width:80px", "width:0px"),
            FIXTURE.replace("left:16px", "left:-1px"),
            FIXTURE.replace("left:16px", "left:4294967312px"),
            FIXTURE.replace('id="second"', 'id="first"'),
            FIXTURE.replace("</body>", "<img src='https://example.com'>\n</body>"),
            FIXTURE.replace('document.getElementById("first")', 'document.getElementById("missing")'),
            FIXTURE.replace('document.getElementById("first").style.backgroundColor="#14f195";', "while(true) {}"),
            FIXTURE.replace('document.getElementById("first").style.backgroundColor="#14f195";', 'fetch("https://example.com")'),
            FIXTURE + "x",
            "a" * 32769,
        ]
        for idx, src in enumerate(cases):
            with self.subTest(case=idx):
                self.assert_refused(src)

    def test_p1_font_and_utf8(self):
        html = """<!doctype html>
<html>
<head><style>
  #t8 { font-size: 8px; color: #ff0000; background: #ffffff; width: 120px; }
  #t16 { font-size: 16px; color: #0000ff; background: #ffffff; width: 120px; }
  #uni { font-size: 8px; color: #000000; background: #ffffff; width: 120px; }
</style></head>
<body>
  <p id="t8">HI</p>
  <p id="t16">HI</p>
  <p id="uni">A\u00e9\u2713</p>
</body>
</html>"""
        r, png = self.run_fixture(html)
        self.assertEqual(r.returncode, 0, r.stderr)
        snap = json.loads(r.stdout)
        self.assertEqual(snap["profile"], "crustium-nano-profile/v2")
        self.assertEqual(snap["utf8_replacements"], 2)
        self.assertEqual(snap["boxes"][0]["h"], 8)
        self.assertEqual(snap["boxes"][1]["h"], 16)
        raw = decode_png_rgb(png)
        # Confirm red glyph pixels exist in t8 row and blue glyph pixels in t16 row
        red_px = sum(
            1 for y in range(0, 8) for x in range(0, 16)
            if tuple(raw[y * 961 + 1 + 3 * x:y * 961 + 4 + 3 * x]) == (255, 0, 0)
        )
        blue_px = sum(
            1 for y in range(8, 24) for x in range(0, 32)
            if tuple(raw[y * 961 + 1 + 3 * x:y * 961 + 4 + 3 * x]) == (0, 0, 255)
        )
        self.assertGreater(red_px, 10)
        self.assertEqual(blue_px, red_px * 4)  # exact 2x integer pixel scale!
        # Invalid UTF-8 and control bytes must be refused with E_UTF8
        self.assert_refused(b"<!doctype html><body><p>bad\xff</p></body>", "E_UTF8")
        self.assert_refused(b"<!doctype html><body><p>over\xc0\xaf</p></body>", "E_UTF8")
        self.assert_refused(b"<!doctype html><body><p>sur\xed\xa0\x80</p></body>", "E_UTF8")
        self.assert_refused(b"<!doctype html><body><p>ctl\x07</p></body>", "E_UTF8")

    def test_p1_css_cascade_layout_and_entities(self):
        html = """<!doctype html>
<html>
<head><style>
  div, p { background: #111111; color: #ffffff; padding: 2px; }
  .mid { background: #222222; }
  #win { background: #333333; border: 2px solid #ff00ff; margin: 4px; }
  .hidden { display: none; }
</style></head>
<body>
  <section id="wrap" style="padding:4px;background:#eeeeee">
    <div id="win" class="mid">A&amp;B&lt;C&gt;&quot;</div>
    <p id="inline" class="mid" style="background:#445566">ok</p>
    <p id="gone" class="hidden">no</p>
  </section>
</body>
</html>"""
        r, png = self.run_fixture(html)
        self.assertEqual(r.returncode, 0, r.stderr)
        snap = json.loads(r.stdout)
        by_id = {b["id"]: b for b in snap["boxes"]}
        self.assertEqual(by_id["win"]["rgb"], "#333333")       # #id beats .class & tag
        self.assertEqual(by_id["win"]["text"], 'A&B<C>"')
        self.assertEqual(by_id["win"]["border_width"], 2)
        self.assertEqual(by_id["win"]["border_color"], "#ff00ff")
        self.assertEqual(by_id["inline"]["rgb"], "#445566")    # inline beats .class
        self.assertEqual(by_id["gone"]["display"], "none")
        self.assert_refused("<!doctype html><body><p>&nbsp;</p></body>", "E_GRAMMAR")

    def test_p1_dom_events_and_js_hardening(self):
        html = """<!doctype html>
<html>
<head><style>
  .item { padding: 2px; background: #cccccc; color: #000000; }
</style></head>
<body>
  <p id="a" class="item">start</p>
  <p id="b" class="item">two</p>
  <script>
    const all = document.querySelectorAll(".item");
    if (all.length !== 2) throw new Error("expected 2");
    const a = document.querySelector("#a");
    a.addEventListener("click", function() {
      a.textContent = "clicked";
      a.style.backgroundColor = "#00ff00";
    });
  </script>
  <script>
    const a2 = document.getElementById("a");
    a2.dispatchEvent("click");
    a2.addEventListener("input", function() {
      document.getElementById("b").style.color = "#123456";
    });
    a2.dispatchEvent({ type: "input" });
  </script>
</body>
</html>"""
        r, png = self.run_fixture(html)
        self.assertEqual(r.returncode, 0, r.stderr)
        snap = json.loads(r.stdout)
        self.assertEqual(snap["boxes"][0]["text"], "clicked")
        self.assertEqual(snap["boxes"][0]["rgb"], "#00ff00")
        self.assertEqual(snap["boxes"][1]["color"], "#123456")

        # JS hardening refusals
        js_bad = [
            ('eval("1+1");', "E_JS_API"),
            ('new Function("return 1")();', "E_JS_API"),
            ('({}).constructor.constructor("return 1")();', "E_JS_API"),
            ('Promise.resolve().then(()=>{});', "E_JS"),
            ('document.getElementById("first").addEventListener("load",()=>{});', "E_JS_API"),
            ('const e=document.getElementById("first");e.addEventListener("click",()=>e.dispatchEvent("click"));e.dispatchEvent("click");', "E_JS_API"),
            ('document.getElementById("first").style.width="310px";', "E_BOUNDS"),
        ]
        for code, prefix in js_bad:
            with self.subTest(js=code):
                src = FIXTURE.replace('document.getElementById("first").style.backgroundColor="#14f195";', code)
                self.assert_refused(src, prefix)

    def test_p1_structured_refusal_codes(self):
        nested = "<!doctype html><body>" + ("<div>" * 17) + ("</div>" * 17) + "</body>"
        too_many = "<!doctype html><body>" + ("<div></div>" * 65) + "</body>"
        cases = [
            ('<!doctype html><body><iframe src="https://x"></iframe></body>', "E_TAG"),
            ('<!doctype html><body><script src="https://x.js"></script></body>', "E_ATTR"),
            ('<!doctype html><body><div onclick="x()"></div></body>', "E_ATTR"),
            ('<!doctype html><html><head><style>@import "x.css";</style></head><body></body></html>', "E_CSS"),
            ('<!doctype html><html><head><style>div{background:url(https://x);}</style></head><body></body></html>', "E_CSS"),
            ('<!doctype html><html><head><style>div{width:calc(10px);}</style></head><body></body></html>', "E_CSS"),
            ('<!doctype html><html><head><style>div > p{color:#000000;}</style></head><body></body></html>', "E_CSS"),
            ('<!doctype html><body><div style="color:red"></div></body>', "E_COLOR"),
            (nested, "E_DEPTH"),
            (too_many, "E_NODE_LIMIT"),
            ("<!doctype html><body><!-- hi --></body>", "E_GRAMMAR"),
        ]
        for src, code in cases:
            with self.subTest(code=code):
                self.assert_refused(src, code)

    def test_p3_host_wallet_policy(self):
        # End-to-end synthetic Devnet preview card (demo-v2.html)
        r1, png1 = self.run_fixture(DEMO_V2)
        r2, png2 = self.run_fixture(DEMO_V2)
        self.assertEqual(r1.returncode, 0, r1.stderr)
        self.assertEqual(png1, png2)
        snap = json.loads(r1.stdout)
        self.assertEqual(snap["meta_network"], "devnet")
        self.assertEqual(snap["policy_checks"], 1)
        self.assertEqual(snap["policy_refusals"], 0)
        by_id = {b["id"]: b for b in snap["boxes"]}
        self.assertEqual(by_id["badge"]["text"], "DEVNET (SYNTHETIC)")
        self.assertEqual(by_id["status"]["text"], "OK 1000000000 RO")
        self.assertEqual(by_id["btn"]["rgb"], "#16a34a")

        # Edgenet preview allowed with explicit label
        edge = DEMO_V2.replace('content="devnet"', 'content="edgenet"').replace("network: 1", "network: 2")
        re, _ = self.run_fixture(edge)
        self.assertEqual(re.returncode, 0, re.stderr)
        esnap = json.loads(re.stdout)
        self.assertEqual(esnap["meta_network"], "edgenet")
        self.assertEqual({b["id"]: b for b in esnap["boxes"]}["badge"]["text"], "EDGENET (SYNTHETIC)")

        # Meta mainnet refused before rendering
        self.assert_refused(
            '<!doctype html><html><head><meta name="crustium-network" content="mainnet"></head><body></body></html>',
            "E_POLICY",
        )

        # checkPreview rejects BigInt(2^64-1), mainnet(3), 0, non-public, non-local, signed, write
        check_js = """<!doctype html><body><div id="ok" style="position:absolute;left:0px;top:0px;width:10px;height:10px;background-color:#000000"></div><script>
const bad = [
  {network: 0, isPublic: true, localFixture: true, signedRequest: false, writes: false},
  {network: 3, isPublic: true, localFixture: true, signedRequest: false, writes: false},
  {network: 18446744073709551615n, isPublic: true, localFixture: true, signedRequest: false, writes: false},
  {network: 1, isPublic: false, localFixture: true, signedRequest: false, writes: false},
  {network: 1, isPublic: true, localFixture: false, signedRequest: false, writes: false},
  {network: 1, isPublic: true, localFixture: true, signedRequest: true, writes: false},
  {network: 1, isPublic: true, localFixture: true, signedRequest: false, writes: true},
];
for (const c of bad) {
  if (crustPolicy.checkPreview(c).allowed !== false) throw new Error("should deny");
}
if (!crustPolicy.checkPreview({network: 1, isPublic: true, localFixture: true, signedRequest: false, writes: false}).allowed) throw new Error("devnet");
if (!crustPolicy.checkPreview({network: 2, isPublic: true, localFixture: true, signedRequest: false, writes: false}).allowed) throw new Error("edgenet");
</script></body>"""
        rc, _ = self.run_fixture(check_js)
        self.assertEqual(rc.returncode, 0, rc.stderr)
        csnap = json.loads(rc.stdout)
        self.assertEqual(csnap["policy_checks"], 9)
        self.assertEqual(csnap["policy_refusals"], 7)

        # requestPreview refusals inside C host
        bad_reqs = [
            "network: 3",
            "isPublic: false",
            "localFixture: false",
            "signedRequest: true",
            "writes: true",
            'domain: "api.mainnet-beta.solana.com"',
            'method: "signTransaction"',
            'method: "sendRawTransaction"',
            "network: 2",  # mismatches <meta crustium-network="devnet">
            "network: 1.5",
            "isPublic: 1",
        ]
        for patch in bad_reqs:
            with self.subTest(patch=patch):
                key = patch.split(":")[0]
                if key == "network":
                    src = DEMO_V2.replace("network: 1", patch)
                elif key == "isPublic":
                    src = DEMO_V2.replace("isPublic: true", patch)
                elif key == "localFixture":
                    src = DEMO_V2.replace("localFixture: true", patch)
                elif key == "signedRequest":
                    src = DEMO_V2.replace("signedRequest: false", patch)
                elif key == "writes":
                    src = DEMO_V2.replace("writes: false", patch)
                elif key == "domain":
                    src = DEMO_V2.replace('domain: "local.fixture"', patch)
                else:
                    src = DEMO_V2.replace('method: "previewAccount"', patch)
                self.assert_refused(src, "E_POLICY")

    def test_cli_info_matches_profile(self):
        r = subprocess.run([BIN, "--info"], capture_output=True, timeout=5)
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        prof = json.loads((ROOT / "profile.json").read_text())
        self.assertEqual(info["profile"], prof["schema"])
        self.assertEqual(info["width"], prof["viewport"]["width"])
        self.assertEqual(info["height"], prof["viewport"]["height"])
        self.assertTrue(info["policy_enforced_in_host"])
        self.assertFalse(info["chromium"])


if __name__ == "__main__":
    unittest.main()
