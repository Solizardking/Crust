#!/usr/bin/env python3
"""Draw the pictures of the factory as SVG. Every number on them is read from a recorded file, or stands in FACTS below with the page it comes from.

    python3 make.py           write the .svg files and manifest.json
    node render.cjs           make .webp from them in a real browser, and .png with --png

The lobster is drawn here with a few curves, one half and its mirror image, so it has exactly two claws. No picture of anybody else is used.
"""
import hashlib
import json
import random
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUN = json.loads((ROOT / "site/factory-runs/counter.json").read_text())
INDEX = json.loads((ROOT / "site/factory.json").read_text())["programs"]
PURPLE, GREEN, WHITE, GREY, DIM, LINE = "#9945FF", "#14F195", "#FFFFFF", "#B5B5BD", "#85858F", "#26262C"
SMALL = "Independent project. Not affiliated with the Solana Foundation or Solana Labs. Test programs, not audited."
PR = "https://github.com/Solizardking/Crust/pull/"
# From the descriptions of our own drafts on January 1, 2027. The other numbers come from the two files above.
FACTS = {
    "foundry": {"program": "Pay each invoice once", "rules": 7, "bytes": 8584, "calls": 1200, "different": 0, "from": PR + "1456"},
    "validator": {"blocks": 1414, "transactions": 2182, "different": 0, "from": PR + "1437"},
    "percolator": {"markets": 9, "fits": [57.7, 57.7, 57.4, 57.3, 57.4, 51.8, 34.3, 54.0, 23.0], "ten": [17.1, 17.1, 16.5, 16.0, 16.5, 5.3, None, 10.5, None], "from": PR + "1459"},
    "crust402": {"runs": 400, "events": 16000, "different": 0, "from": PR + "1442"},
}
build, proof, replay = (RUN["stations"][s] for s in ("build", "verification", "replay"))
assert proof["proved"] == proof["stated"] and replay["different"] == 0 and RUN["stations"]["review"]["fact"] == "not_run"
REPLAYED = sum(p["facts"]["replay"] == "checked_by_author" for p in INDEX)
REPEATED = sum(p["facts"]["review"] == "repeated_by_someone_else" for p in INDEX)


def text(x, y, words, size, fill=WHITE, weight=400, mono=False, anchor="start", space=None, extra=""):
    family = "'JetBrains Mono',monospace" if mono else "Inter,Arial,sans-serif"
    space = space if space is not None else (-size * .035 if size > 40 else 0)
    return f'<text x="{x:g}" y="{y:g}" font-family="{family}" font-size="{size:g}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" letter-spacing="{space:g}" {extra}>{escape(words)}</text>'


def lines(x, y, rows, size, step=1.35, **how):
    return "".join(text(x, y + n * size * step, row, size, **how) for n, row in enumerate(rows))


DEFS = f'''<defs>
<linearGradient id="brand" x1="0" x2="1"><stop offset="0" stop-color="{PURPLE}"/><stop offset="1" stop-color="{GREEN}"/></linearGradient>
<linearGradient id="shell" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FF9A5C"/><stop offset=".38" stop-color="#E2471F"/><stop offset="1" stop-color="#5A0F14"/></linearGradient>
<linearGradient id="shade" x1="1" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F0662F"/><stop offset=".55" stop-color="#98201A"/><stop offset="1" stop-color="#2E0810"/></linearGradient>
<linearGradient id="steel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3A3A46"/><stop offset=".5" stop-color="#17171D"/><stop offset="1" stop-color="#08080B"/></linearGradient>
<linearGradient id="paper" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#15121F"/><stop offset="1" stop-color="#07140F"/></linearGradient>
<linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GREEN}" stop-opacity=".42"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></linearGradient>
<radialGradient id="glowP"><stop offset="0" stop-color="{PURPLE}" stop-opacity=".55"/><stop offset="1" stop-color="{PURPLE}" stop-opacity="0"/></radialGradient>
<radialGradient id="glowG"><stop offset="0" stop-color="{GREEN}" stop-opacity=".34"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></radialGradient>
<radialGradient id="eye"><stop offset="0" stop-color="#fff"/><stop offset=".3" stop-color="{GREEN}"/><stop offset="1" stop-color="#04140D"/></radialGradient>
<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9"/></filter>
<filter id="dark" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="34"/></filter>
<clipPath id="all"><rect width="100%" height="100%"/></clipPath>
</defs>'''


def logo(x, y, height):
    """The lockup of site/brand, unchanged, only its size."""
    raw = (ROOT / "site/brand/crust-logo.svg").read_text()
    inside = raw[raw.index(">", raw.index("<svg")) + 1:raw.rindex("</svg>")]
    box = raw.split('viewBox="')[1].split('"')[0].split()
    return f'<svg x="{x:g}" y="{y:g}" width="{height * float(box[2]) / float(box[3]):g}" height="{height:g}" viewBox="{" ".join(box)}" color="#fff">{inside}</svg>'


def claw():
    """One claw that points down, with the wrist at 0, 0."""
    teeth = "".join(f'<path d="M{a} {b}l{c} 7l{-c} 7z" fill="#FFD9B8" opacity=".8"/>' for a, b, c in ((-22, 212, 11), (-27, 236, 11), (-27, 260, 9), (22, 206, -11), (29, 232, -11), (29, 258, -9)))
    return f'''<path d="M-34 -6C-92 34 -118 104 -101 176C-90 234 -62 286 -14 330C-25 286 -30 246 -18 206L2 176L16 20Z" fill="url(#shell)" stroke="#2E0810" stroke-width="5"/>
<path d="M14 168C22 196 36 236 8 328C70 288 104 226 100 160C98 108 76 50 34 -6L4 16L0 160Z" fill="url(#shade)" stroke="#2E0810" stroke-width="5"/>{teeth}
<path d="M-74 92C-84 142 -72 196 -44 244" fill="none" stroke="#FFC296" stroke-width="6" stroke-linecap="round" opacity=".75"/>
<path d="M-52 40Q0 74 54 38M-64 62Q0 100 68 60" fill="none" stroke="#2E0810" stroke-width="5" opacity=".7"/>
<circle cx="0" cy="134" r="19" fill="url(#steel)" stroke="{GREEN}" stroke-width="4"/><circle cx="0" cy="134" r="6" fill="{GREEN}"/>'''


def joint(x, y, r):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#steel)" stroke="{PURPLE}" stroke-width="4"/><circle cx="{x}" cy="{y}" r="{r * .36:g}" fill="{PURPLE}"/>'


def half():
    """The right half without its claw. The left one is the same, turned over."""
    legs = "".join(f'<path d="M{96 - n * 8} {60 + n * 46}Q{210 + n * 4} {24 + n * 46} {262 - n * 14} {206 + n * 34}" fill="none" stroke="#2E0810" stroke-width="26" stroke-linecap="round"/><path d="M{96 - n * 8} {60 + n * 46}Q{210 + n * 4} {24 + n * 46} {262 - n * 14} {206 + n * 34}" fill="none" stroke="#B5341F" stroke-width="16" stroke-linecap="round"/>' for n in range(3))
    return f'''{legs}
<path d="M26 -236C70 -410 230 -500 420 -470" fill="none" stroke="#E2471F" stroke-width="9" stroke-linecap="round"/><path d="M26 -236C70 -410 230 -500 420 -470" fill="none" stroke="#FFC296" stroke-width="2.5" stroke-linecap="round"/>
<path d="M14 -240C30 -330 90 -390 176 -392" fill="none" stroke="#B5341F" stroke-width="7" stroke-linecap="round"/>
<path d="M96 -128L232 -214L262 -154L122 -60Z" fill="url(#shade)" stroke="#2E0810" stroke-width="5"/><path d="M232 -216L356 -138L330 -72L240 -138Z" fill="url(#shell)" stroke="#2E0810" stroke-width="5"/>
{joint(246, -178, 30)}
<path d="M34 -214L62 -268" stroke="#2E0810" stroke-width="24" stroke-linecap="round"/><path d="M34 -214L62 -268" stroke="#B5341F" stroke-width="15" stroke-linecap="round"/><circle cx="66" cy="-276" r="44" fill="url(#glowG)"/><circle cx="66" cy="-276" r="24" fill="url(#eye)" stroke="#2E0810" stroke-width="5"/>'''


def claws(x, y, size):
    """Two: one, and its mirror image. They go over what the lobster holds."""
    one = f'<g transform="translate(350 -98) rotate(27)">{claw()}</g>{joint(348, -106, 26)}'
    return f'<g transform="translate({x:g} {y:g}) scale({size:g})"><g>{one}</g><g transform="scale(-1 1)">{one}</g></g>'


def lobster(x, y, size):
    tail = "".join(f'<path d="M{-w} {t}Q0 {t - 26} {w} {t}L{w - 13} {t + 46}Q0 {t + 26} {-w + 13} {t + 46}Z" fill="url(#{"shell" if n % 2 == 0 else "shade"})" stroke="#2E0810" stroke-width="5"/>' for n, (w, t) in enumerate(((98, 118), (90, 162), (80, 206), (68, 250))))
    return f'''<g transform="translate({x:g} {y:g}) scale({size:g})"><ellipse cx="0" cy="-40" rx="620" ry="480" fill="url(#glowP)"/>{tail}<g>{half()}</g><g transform="scale(-1 1)">{half()}</g>
<path d="M0 -250C78 -250 132 -192 142 -108C150 -30 132 62 96 136Q0 176 -96 136C-132 62 -150 -30 -142 -108C-132 -192 -78 -250 0 -250Z" fill="url(#shell)" stroke="#2E0810" stroke-width="6"/>
<path d="M0 -238V150M-132 -66Q0 -10 132 -66M-136 18Q0 78 136 18" fill="none" stroke="#2E0810" stroke-width="5" opacity=".65"/>
<path d="M-108 -150C-92 -206 -52 -232 -16 -236" fill="none" stroke="#FFC296" stroke-width="7" stroke-linecap="round" opacity=".8"/>
<path d="M-74 -142H74L56 -100H-56Z" fill="#0B0B10" stroke="{GREEN}" stroke-width="4"/><path d="M-50 -121H50" stroke="{GREEN}" stroke-width="5" stroke-linecap="round"/><path d="M-50 -121H50" stroke="{GREEN}" stroke-width="12" opacity=".5" filter="url(#soft)"/></g>'''


COUNTER = ("Counter", proof["proved"], build["elf_bytes"], replay["calls"])


def passport(x, y, width, of=COUNTER):
    """What the record of one small program really says, and what it lacks."""
    name, rules, size, calls = of
    rows = (("RULES", f"{rules} of {rules} proved"), ("PROGRAM", f"{size:,} bytes"), ("REPLAY", f"{calls:,} calls, 0 different"))
    body = "".join(text(34, 158 + n * 47, a, 17, DIM, 500, True, space=1.5) + text(152, 159 + n * 47, b, 24, WHITE, 600) for n, (a, b) in enumerate(rows))
    return f'''<g transform="translate({x - width / 2:g} {y:g}) scale({width / 440:g})"><rect x="-26" y="-26" width="492" height="392" rx="40" fill="{GREEN}" opacity=".16" filter="url(#soft)"/><rect width="440" height="340" rx="22" fill="url(#paper)" stroke="url(#brand)" stroke-width="4"/>
{text(221, 50, "PROOF PASSPORT", 18, GREEN, 600, True, "middle", 3)}{text(220, 100, name, 42 if len(name) < 12 else 29, WHITE, 700, anchor="middle", space=-.8)}<path d="M34 122H406" stroke="{LINE}" stroke-width="2"/>{body}
<rect x="34" y="282" width="372" height="36" rx="18" fill="none" stroke="#5B5B66" stroke-width="2" stroke-dasharray="6 6"/>{text(220, 306, "Repeated by somebody else: not yet", 17, GREY, 500, anchor="middle")}</g>'''


ICONS = {"Source": "M-24 -20L-44 0L-24 20M24 -20L44 0L24 20M9 -28L-9 28", "Build": "M-38 -24H38V-4H-38ZM-38 4H10V24H-38ZM20 4H38V24H20Z", "Prove": "M-34 -28L0 30L34 -28M-21 -5H21",
         "Replay": "M32 -14A35 35 0 1 0 35 8M36 -34V-12H14", "Passport": "M-34 -28H34V28H-34ZM-20 -10H20M-20 4H20M-20 18H4"}


def belt(x, y, width, labels=True, tile=150):
    """Five tiles on a moving belt. The last one is the passport."""
    gap = width / 5
    out = [f'<ellipse cx="{x + width / 2:g}" cy="{y + tile * .8:g}" rx="{width * .56:g}" ry="{tile * .7:g}" fill="url(#glowP)" opacity=".7"/>',
           f'<path d="M{x - tile * .2:g} {y + tile * .78:g}H{x + width + tile * .2:g}L{x + width + tile * .42:g} {y + tile * 1.1:g}H{x - tile * .42:g}Z" fill="url(#steel)" stroke="#4A4A57" stroke-width="2"/>',
           f'<rect x="{x - tile * .42:g}" y="{y + tile * 1.1:g}" width="{width + tile * .84:g}" height="{tile * .2:g}" rx="{tile * .1:g}" fill="#0C0C11" stroke="#33333D" stroke-width="2"/>']
    out += [f'<circle cx="{x - tile * .32 + n * tile * .215:g}" cy="{y + tile * 1.2:g}" r="{tile * .05:g}" fill="#2A2A33"/>' for n in range(int((width + tile * .64) / (tile * .215)) + 1)]
    for n, (name, icon) in enumerate(ICONS.items()):
        cx, last = x + gap * (n + .5), name == "Passport"
        out.append(f'<g transform="translate({cx:g} {y + tile * .42:g})"><path d="M{-tile * .5:g} {tile * .46:g}H{tile * .5:g}L{tile * .62:g} {tile * .6:g}H{-tile * .62:g}Z" fill="#000" opacity=".6"/>'
                   f'<rect x="{-tile * .5:g}" y="{-tile * .5:g}" width="{tile:g}" height="{tile:g}" rx="{tile * .16:g}" fill="#0B0B10" stroke="url(#brand)" stroke-width="{4 if last else 2.5}"/>'
                   f'<path d="{icon}" transform="scale({tile / 130:g})" fill="none" stroke="{GREEN if last else WHITE}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></g>')
        if n < 4:
            out.append(f'<path d="M{cx + gap / 2 - 9:g} {y + tile * .42 - 11:g}l14 11l-14 11" fill="none" stroke="{PURPLE}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
        if labels:
            out.append(text(cx, y + tile * 1.62, name, tile * .2, WHITE, 600, anchor="middle"))
    return "".join(out)


def hall(w, h, floor, seed=7):
    """The dark hall behind: beams of light, pillars, and a grid on the floor."""
    pick, out = random.Random(seed), [f'<rect width="{w}" height="{h}" fill="#000"/>']
    for n in range(9):
        x, wide = w * (n + .5) / 9, pick.uniform(.012, .03) * w
        out.append(f'<rect x="{x - wide:g}" y="0" width="{2 * wide:g}" height="{floor:g}" fill="#0A0A0F"/><path d="M{x - wide:g} 0V{floor:g}M{x + wide:g} 0V{floor:g}" stroke="#1B1B23" stroke-width="2"/>')
        out += [f'<rect x="{x - wide * .5:g}" y="{floor * (.06 + .09 * k):g}" width="{wide:g}" height="3" fill="{pick.choice((PURPLE, GREEN))}" opacity="{pick.uniform(.08, .5):.2f}"/>' for k in range(9)]
    out += [f'<path d="M{w / 2 + k * w * .012:g} {floor:g}L{w / 2 + k * w * .16:g} {h}" stroke="#1D1D27" stroke-width="2"/>' for k in range(-20, 21)]
    out += [f'<path d="M0 {floor + (h - floor) * (k / 9) ** 1.8:g}H{w}" stroke="#1D1D27" stroke-width="2"/>' for k in range(10)]
    out.append(f'<rect width="{w}" height="{floor * .45:g}" fill="url(#glowP)" opacity=".25"/><ellipse cx="{w * .9:g}" cy="{h:g}" rx="{w * .5:g}" ry="{h * .3:g}" fill="url(#glowG)" opacity=".6"/>')
    return "".join(out)


def quiet(x, y, w, h):
    """Dark behind words, so that nothing runs through them."""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#000" opacity=".86" filter="url(#dark)"/>'


def sheet(name, w, h, body, alt):
    return name, f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(alt, quote=True)}"><title>{escape(alt)}</title>{DEFS}<g clip-path="url(#all)">{body}</g></svg>\n', alt


def foot(w, h, pad, size=20):
    return f'<path d="M{pad} {h - pad - size * 1.9:g}H{w - pad}" stroke="{LINE}" stroke-width="2"/>' + text(pad, h - pad, SMALL, size, DIM) + text(w - pad, h - pad, "crust.trade", size * 1.35, WHITE, 600, anchor="end")


TAGLINE = "Don’t trust the developer. Verify the software."
SCENE = (f"A dark factory hall. A red lobster with two mechanical claws and a green visor holds a card over a conveyor belt with five tiles: source, build, prove, replay, passport. The card says: counter, {proof['proved']} of {proof['stated']} rules proved, "
         f"{build['elf_bytes']:,} bytes, {replay['calls']:,} calls and {replay['different']} different, repeated by somebody else: not yet. ")


def scene(x, y, size, card=.98):
    return lobster(x, y, size) + passport(x, y + 92 * size, 440 * size * card) + claws(x, y, size)


def poster():
    w, h = 1600, 2000
    return sheet("poster-4x5", w, h, hall(w, h, 1480) + quiet(40, 40, 1520, 500) + logo(90, 84, 62) + text(w - 90, 128, "DEVELOPER PREVIEW", 24, GREEN, 500, True, "end", 3)
                 + text(90, 300, "THE SOLANA", 150, WHITE, 800) + text(90, 438, "SOFTWARE FACTORY", 150, "url(#brand)", 800, extra='textLength="1420" lengthAdjust="spacingAndGlyphs"') + text(92, 510, TAGLINE, 44, GREY, 400, space=-.6)
                 + scene(800, 1066, .98) + belt(150, 1510, 1300, tile=158) + foot(w, h, 90, 22), SCENE + "Headline: the Solana software factory. Don't trust the developer. Verify the software.")


def banner():
    w, h = 1920, 1080
    return sheet("banner-16x9", w, h, hall(w, h, 800) + quiet(40, 30, 760, 640) + logo(90, 76, 54) + text(90, 300, "THE SOLANA", 104, WHITE, 800) + text(90, 408, "SOFTWARE", 104, WHITE, 800) + text(90, 516, "FACTORY", 104, "url(#brand)", 800)
                 + lines(92, 590, ["Don’t trust the developer.", "Verify the software."], 38, fill=GREY, space=-.5) + scene(1330, 426, .8) + belt(110, 770, 1700, labels=True, tile=112) + foot(w, h, 56, 18),
                 SCENE + "Headline: the Solana software factory. Don't trust the developer. Verify the software.")


def square():
    w, h = 1600, 1600
    return sheet("card-1x1", w, h, hall(w, h, 1180) + quiet(40, 40, 1520, 430) + logo(80, 74, 56) + text(w - 80, 114, "DEVELOPER PREVIEW", 22, GREEN, 500, True, "end", 3) + text(80, 268, "THE SOLANA", 112, WHITE, 800) + text(80, 380, "SOFTWARE FACTORY", 112, "url(#brand)", 800)
                 + text(82, 444, TAGLINE, 40, GREY, space=-.6) + scene(800, 860, .78) + belt(150, 1200, 1300, tile=130) + foot(w, h, 80, 20), SCENE + "Headline: the Solana software factory. Don't trust the developer. Verify the software.")


def mobile():
    w, h = 1080, 1600
    return sheet("mobile-hero", w, h, hall(w, h, 1240) + quiet(30, 30, 1020, 550) + logo(64, 64, 50) + text(64, 232, "THE SOLANA", 100, WHITE, 800) + text(64, 334, "SOFTWARE", 100, WHITE, 800) + text(64, 436, "FACTORY", 100, "url(#brand)", 800)
                 + lines(66, 506, ["Don’t trust the developer.", "Verify the software."], 40, fill=GREY, space=-.6) + scene(540, 960, .74) + belt(80, 1290, 920, tile=112)
                 + text(540, 1550, "crust.trade", 30, WHITE, 600, anchor="middle"), SCENE + "Headline: the Solana software factory. Don't trust the developer. Verify the software.")


def pipeline():
    w, h = 1920, 900
    says = {"Source": ["A program and its", "rules, in Crust"], "Build": ["Twice. The bytes", "must be the same"], "Prove": ["Each rule, for every", "input, on the bytes"], "Replay": ["Thousands of calls", "beside a second model"], "Passport": ["One list of files,", "hashes and gaps"]}
    return sheet("pipeline", w, h, hall(w, h, 620, 3) + quiet(40, 30, 1100, 230) + logo(90, 70, 50) + text(90, 232, "From source to passport.", 76, WHITE, 700) + belt(90, 320, 1740, tile=170)
                 + "".join(lines(90 + 348 * (n + .5), 644, rows, 25, fill=GREY, anchor="middle") for n, rows in enumerate(says.values()))
                 + text(960, 762, "A sixth station is empty: nobody else has repeated these files yet.", 30, GREEN, 500, anchor="middle") + foot(w, h, 50, 18),
                 "Five steps on a conveyor belt. Source: a program and its rules, in Crust. Build: twice, the bytes must be the same. Prove: each rule, for every input, on the bytes. Replay: thousands of calls beside a second model. Passport: one list of files, hashes and gaps. A sixth station is empty: nobody else has repeated these files yet.")


def receipt():
    w, h = 1600, 1200
    def side(x, colour, title, under, rows, dash):
        return (f'<rect x="{x}" y="330" width="690" height="650" rx="28" fill="#08080C" stroke="{colour}" stroke-width="3" {dash}/>' + text(x + 44, 408, title, 42, WHITE, 700) + text(x + 44, 452, under, 24, GREY)
                + "".join(f'<path d="M{x + 44} {500 + n * 92}H{x + 646}" stroke="{LINE}" stroke-width="2"/>' + text(x + 44, 540 + n * 92, a, 19, DIM, 500, True, space=1) + text(x + 44, 574 + n * 92, b, 28, WHITE if not dash else GREY, 500) for n, (a, b) in enumerate(rows)))
    mine = (("RULES", f"{proof['proved']} of {proof['stated']} proved on the compiled bytes"), ("REPLAY", f"{replay['calls']:,} calls, {replay['different']} different"), ("PROGRAM", build["elf_sha256"][:16] + "…"), ("WHO", "The author, on one Linux machine"), ("WORTH", "You can check it. You should not believe it."))
    theirs = (("RULES", "Not run"), ("REPLAY", "Not run"), ("PROGRAM", "Must name the same bytes"), ("WHO", "Another person, on another machine"), ("WORTH", "Only this can turn green, after a review"))
    return sheet("receipt-explained", w, h, hall(w, h, 1000, 5) + quiet(40, 30, 1100, 280) + logo(90, 74, 54) + text(90, 226, "Who says so?", 84, WHITE, 700) + text(92, 284, "The same program, counter, and two different kinds of word.", 30, GREY)
                 + side(90, PURPLE, "The author ran it", f"Today: {len(INDEX)} built and proved, {REPLAYED} replayed", mine, "") + side(820, "#5B5B66", "Somebody else did too", f"Today: {REPEATED} of {len(INDEX)} programs", theirs, 'stroke-dasharray="10 10"') + foot(w, h, 70, 20),
                 f"Two cards side by side. Left, the author ran it, {len(INDEX)} programs built and proved and {REPLAYED} replayed. For the counter: {proof['proved']} of {proof['stated']} rules proved on the compiled bytes, {replay['calls']:,} calls and {replay['different']} different, on one Linux machine. You can check it, you should not believe it. "
                 f"Right, somebody else did too, {REPEATED} of {len(INDEX)} programs: not run. Only this can turn green, after a review.")


def line(name, title, state, words, fact, source, art, alt):
    w, h = 1200, 675
    return sheet(f"line-{name}", w, h, f'<rect width="{w}" height="{h}" fill="#000"/><ellipse cx="1150" cy="40" rx="620" ry="420" fill="url(#glowP)" opacity=".6"/><ellipse cx="60" cy="675" rx="560" ry="300" fill="url(#glowG)" opacity=".5"/>' + logo(60, 50, 40)
                 + text(w - 60, 80, state.upper(), 18, GREY, 500, True, "end", 2) + text(60, 214, title, 62, WHITE, 700) + lines(62, 268, words, 27, fill=GREY) + art + text(60, 556, fact, 25, GREEN, 600) + foot(w, h, 40, 14), f"{title}. {state}. {' '.join(words)} {fact} {alt} Source: {source}")


def six():
    v, p, c = (FACTS[k] for k in ("validator", "percolator", "crust402"))
    grid = "".join(f'<rect x="{720 + n % 5 * 84}" y="{150 + n // 5 * 72}" width="70" height="58" rx="10" fill="{"url(#brand)" if row["facts"]["replay"] == "checked_by_author" else "none"}" stroke="{"none" if row["facts"]["replay"] == "checked_by_author" else "#6A6A76"}" stroke-width="2" {"" if row["facts"]["replay"] == "checked_by_author" else "stroke-dasharray=\'6 5\'"}/>' for n, row in enumerate(INDEX))
    chain = "".join(f'<g transform="translate({690 + n * 92} {330 - n * 32})">' + (f'<path d="M58 22l34 -14" stroke="{PURPLE}" stroke-width="4"/>' if n < 4 else "") + f'<rect width="60" height="60" rx="12" fill="#0B0B10" stroke="url(#brand)" stroke-width="3"/><path d="M16 22H44M16 31H44M16 40H32" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round"/></g>' for n in range(5))
    bars = "".join(f'<g transform="translate({690 + n * 50} 0)"><rect x="0" y="{440 - a * 4:g}" width="18" height="{a * 4:g}" rx="4" fill="{GREEN}"/>' + (f'<rect x="21" y="{440 - b * 4:g}" width="18" height="{b * 4:g}" rx="4" fill="{PURPLE}"/>' if b else '<path d="M23 424l14 14M37 424l-14 14" stroke="#FF7A59" stroke-width="4" stroke-linecap="round"/>') + "</g>" for n, (a, b) in enumerate(zip(p["fits"], p["ten"])))
    bars += f'<path d="M684 441H1142" stroke="#5B5B66" stroke-width="2"/>' + text(684, 474, "Room left in a transaction. Green: five together. Purple: ten.", 15, GREY) + text(684, 495, "Cross: does not fit.", 15, GREY)
    steps = "".join(f'<g transform="translate({664 + n * 124} 268)"><circle cx="50" cy="50" r="46" fill="#0B0B10" stroke="url(#brand)" stroke-width="3"/>' + text(50, 59, str(n + 1), 28, WHITE, 700, anchor="middle") + text(50, 130, s, 20, GREY, 500, anchor="middle") + (f'<path d="M102 50h16" stroke="{PURPLE}" stroke-width="4" stroke-linecap="round"/>' if n < 3 else "") + "</g>" for n, s in enumerate(("Limit", "Payment", "Receipt", "Delivery")))
    tools = f'<rect x="690" y="150" width="450" height="330" rx="18" fill="#08080C" stroke="#33333D" stroke-width="2"/>' + "".join(text(716, 200 + n * 52, s, 20, GREEN if n % 2 == 0 else WHITE, 500, True) for n, s in enumerate(("crust_verification_catalog", "programs, hashes, gaps", "crust_stack_evidence", "what was proved, by whom", "crust_perps_evidence", "test market, age of a price")))
    f = FACTS["foundry"]
    foundry = f'<g transform="translate(915 330) scale(.47)">{lobster(0, -10, 1)}</g>' + passport(915, 368, 210, (f["program"], f["rules"], f["bytes"], f["calls"])) + f'<g transform="translate(915 330) scale(.47)">{claws(0, -10, 1)}</g>'
    return [
        line("foundry", "Proof Foundry", "Works, as a draft", ["One small program, from its source", "to a package that you can check."], f"{f['rules']} rules proved, {f['calls']:,} calls replayed. By its author only.", f["from"], foundry, f"Picture: the lobster holds the passport of the program {f['program']}."),
        line("library", "Program library", "Works, as a draft", ["Small Crust programs with the rules", "that were proved about them."], f"{len(INDEX)} programs. {REPLAYED} replayed beside a second model, {len(INDEX) - REPLAYED} not yet.", PR + "1458", grid, f"Picture: {len(INDEX)} tiles, {REPLAYED} filled and {len(INDEX) - REPLAYED} with a dashed edge."),
        line("validator", "Validator and Lean client", "Research. It does not vote", ["A bank in Crust beside Agave 4.5.2,", "on a local, made-up chain."], f"{v['blocks']:,} blocks, {v['transactions']:,} transactions, {v['different']} different.", v["from"], chain, "Picture: five blocks in a row."),
        line("percolator", "Percolator", "Research. Test tokens", ["How many settlements fit in one", "transaction, on nine made-up markets?"], "Five always fit. Ten fail on two of the nine.", p["from"], bars, "Picture: bars for the room left with five and with ten settlements."),
        line("crust402", "Crust402", "Simulated. No payment", ["An agent pays for a service, and never", "more than its owner allowed."], f"{c['runs']} simulated runs, {c['events']:,} events, {c['different']} different from Lean.", c["from"], steps, "Picture: limit, payment, receipt, delivery."),
        line("mcp", "Agent tools (MCP)", "Three that only read", ["An agent can look up what was proved,", "and what nobody has checked."], "These three never sign, pay or run code.", "https://crust.trade/mcp", tools, "Picture: three tool names."),
    ]


def main():
    sheets, listed = [poster(), banner(), square(), mobile(), pipeline(), receipt(), *six()], []
    for name, svg, alt in sheets:
        (HERE / f"{name}.svg").write_text(svg)
        listed.append({"file": f"{name}.svg", "also": f"{name}.webp", "sha256": hashlib.sha256(svg.encode()).hexdigest(), "alt": alt})
    (HERE / "manifest.json").write_text(json.dumps({
        "schema": "crust/marketing-manifest/draft-1", "state": "draft, for the owner to look at. Nothing here was posted", "made_by": "marketing/factory/make.py",
        "art": "Drawn for this project by a script. No picture, model or logo of anybody else", "license": "No license to the Crust name, logo or art is given here. See BRAND.md and LICENSING.md",
        "fonts": "Inter and JetBrains Mono, OFL-1.1, from site/fonts", "logo": "site/brand/crust-logo.svg, unchanged",
        "numbers": {"site/factory-runs/counter.json": hashlib.sha256((ROOT / "site/factory-runs/counter.json").read_bytes()).hexdigest(), "site/factory.json": hashlib.sha256((ROOT / "site/factory.json").read_bytes()).hexdigest(), "from drafts": FACTS},
        "files": listed}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
