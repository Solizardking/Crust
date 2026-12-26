"""Offline fixture-only smoke tests, independent PNG decode and pixels."""
import json, pathlib, struct, subprocess, sys, tempfile, unittest, zlib
ROOT=pathlib.Path(__file__).resolve().parent
BIN=ROOT/"nano"
FIXTURE=(ROOT/"fixture.html").read_text()
class Nano(unittest.TestCase):
    def run_fixture(self, source):
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            p=pathlib.Path(d); (p/"fixture.html").write_text(source)
            r=subprocess.run([BIN,p/"fixture.html",p/"out.png"],capture_output=True,timeout=5)
            return r, (p/"out.png").read_bytes() if (p/"out.png").exists() else None
    def test_exact_pixels_and_snapshot(self):
        r,png=self.run_fixture(FIXTURE)
        self.assertEqual(r.returncode,0,r.stderr)
        snap=json.loads(r.stdout)
        self.assertEqual(snap["boxes"][0]["rgb"],"#14f195")
        self.assertEqual(snap["boxes"][1]["rgb"],"#2200ff")
        self.assertEqual(png[:8],b"\x89PNG\r\n\x1a\n")
        pos=8; data=b""
        while pos<len(png):
            n,typ=struct.unpack(">I4s",png[pos:pos+8]); body=png[pos+8:pos+8+n]
            self.assertEqual(zlib.crc32(typ+body),struct.unpack(">I",png[pos+8+n:pos+12+n])[0])
            if typ==b"IHDR":self.assertEqual(struct.unpack(">IIBBBBB",body),(320,200,8,2,0,0,0))
            if typ==b"IDAT":data+=body
            pos+=12+n
        raw=zlib.decompress(data)
        self.assertEqual(len(raw),200*961)
        for y in range(200):
            self.assertEqual(raw[y*961],0)
            for x in range(320):
                want=(34,0,255) if 64<=x<164 and 40<=y<100 else (20,241,149) if 16<=x<96 and 20<=y<70 else (255,255,255)
                i=y*961+1+3*x
                self.assertEqual(tuple(raw[i:i+3]),want)
        self.assertEqual(self.run_fixture(FIXTURE)[1],png)
    def test_rejections(self):
        cases=[FIXTURE.replace("left:16px","left:319px"),FIXTURE.replace("width:80px","width:0px"),FIXTURE.replace("left:16px","left:-1px"),FIXTURE.replace("left:16px","left:4294967312px"),FIXTURE.replace('id="second"','id="first"'),FIXTURE.replace("</body>","<img src='https://example.com'>\n</body>"),FIXTURE.replace('document.getElementById("first")','document.getElementById("missing")'),FIXTURE.replace('document.getElementById("first").style.backgroundColor="#14f195";','while(true) {}'),FIXTURE.replace('document.getElementById("first").style.backgroundColor="#14f195";','fetch("https://example.com")'),FIXTURE+"x",'a'*32769]
        for idx,src in enumerate(cases):
            with self.subTest(case=idx):
                r,png=self.run_fixture(src)
                self.assertEqual(r.returncode,2,r.stderr); self.assertIsNone(png)
if __name__=="__main__":unittest.main()
