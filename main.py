#!/usr/bin/env python3
"""The World in One Day — Friday 4 December 2026.

Entry for the make.fun bounty "Sum up 4 December's world news in one image"
(https://make.fun/bounty/news-image-20261204).

The program draws a newspaper front page summarising the day's world news
and writes it to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).

Pure Python 3 standard library: no third-party packages, no fonts on disk at
run time, no network, no clock, no randomness. The text is rendered from
glyph atlases baked into assets/ at build time by tools/make_atlas.py
(Liberation fonts, SIL Open Font License 1.1). Two runs write byte-identical
PNGs.

Run:  python3 main.py
Check: python3 main.py twice into two output dirs and compare sha256 sums.
"""

import json
import math
import os
import struct
import sys
import zlib

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.path.join(os.getcwd(), "output")

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (251, 248, 241)
CARD = (255, 255, 255)
INK = (24, 30, 46)
NAVY = (23, 35, 63)
NAVY2 = (31, 48, 84)
DARK = (14, 22, 40)
GOLD = (198, 154, 66)
GOLD_LT = (232, 222, 200)
RED = (178, 44, 36)
GREEN = (31, 111, 92)
AMBER = (146, 96, 20)
SLATE = (60, 80, 120)
ORANGE = (196, 96, 24)
PURPLE = (96, 64, 128)
TEAL = (18, 110, 130)
ROSE = (150, 60, 90)
MUTED = (96, 92, 84)
RULE = (214, 206, 192)
BORDER = (222, 216, 204)
WHITE = (255, 255, 255)
STAR = (178, 188, 208)
MOON = (240, 230, 200)
FLAME = (232, 178, 60)
FLAG_BLUE = (0, 91, 172)
FLAG_YELLOW = (255, 213, 0)

# ---------------------------------------------------------------- PNG codec
# Minimal decoder: 8-bit, non-interlaced, colour types 0 (grey), 2 (RGB),
# 6 (RGBA). Enough for the Pillow-written atlas PNGs.


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_png_grey(path):
    """Return (width, height, bytes) of grey pixels from an 8-bit PNG."""
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG: " + path
    pos, idat, width, height, bitdepth, ctype, interlace = 8, b"", 0, 0, 0, 0, 0
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        kind = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width, height, bitdepth, ctype, _c, _f, interlace = struct.unpack(
                ">IIBBBBB", chunk)
        elif kind == b"IDAT":
            idat += chunk
        elif kind == b"IEND":
            break
        pos += 12 + length
    assert bitdepth == 8 and interlace == 0, "unsupported PNG: " + path
    assert ctype in (0, 2, 6), "unsupported colour type: " + path
    bpp = {0: 1, 2: 3, 6: 4}[ctype]
    raw = zlib.decompress(idat)
    stride = width * bpp
    out = bytearray(width * height)
    prev = bytearray(stride)
    p = 0
    for y in range(height):
        ftype = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ftype == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ftype == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ftype == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 255
        elif ftype != 0:
            raise ValueError("bad PNG filter")
        if ctype == 0:
            out[y * width:(y + 1) * width] = line
        else:
            for x in range(width):
                out[y * width + x] = line[x * bpp]
        prev = line
    return width, height, bytes(out)


def write_png_rgb(path, width, height, rgb):
    """Write 8-bit RGB PNG. Paeth filter on every row; zlib level 9."""
    raw = bytearray()
    stride = width * 3
    prev = bytes(stride)
    for y in range(height):
        row = rgb[y * stride:(y + 1) * stride]
        filt = bytearray(stride)
        for i in range(stride):
            a = row[i - 3] if i >= 3 else 0
            b = prev[i]
            c = prev[i - 3] if i >= 3 else 0
            filt[i] = (row[i] - _paeth(a, b, c)) & 255
        raw.append(4)
        raw.extend(filt)
        prev = row
    comp = zlib.compress(bytes(raw), 9)

    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload +
                struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)
        self.fill_rect(0, 0, w, h, bg)

    def _px(self, x, y):
        return (y * self.w + x) * 3

    def fill_rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        r, g, b = color
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.buf[i], self.buf[i + 1], self.buf[i + 2] = r, g, b

    def rect(self, x, y, w, h, color, t=1):
        self.fill_rect(x, y, w, t, color)
        self.fill_rect(x, y + h - t, w, t, color)
        self.fill_rect(x, y, t, h, color)
        self.fill_rect(x + w - t, y, t, h, color)

    def hline(self, x, y, w, color, t=1):
        self.fill_rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.fill_rect(x, y, t, h, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        x, y = x0, y0
        while True:
            self.fill_rect(x - t // 2, y - t // 2, t, t, color)
            if x == x1 and y == y1:
                return
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy

    def disc(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            dx = int((r * r - dy * dy) ** 0.5)
            self.fill_rect(cx - dx, yy, dx * 2 + 1, 1, color)

    def ring(self, cx, cy, r, color, t=2):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            dx = int((r * r - dy * dy) ** 0.5)
            dx2 = int(max(0, (r - t) * (r - t) - dy * dy) ** 0.5) if abs(dy) < r - t else 0
            self.fill_rect(cx - dx, yy, dx - dx2, 1, color)
            self.fill_rect(cx + dx2 + 1, yy, dx - dx2, 1, color)

    def polygon(self, pts, color):
        # Even-odd scanline fill.
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.fill_rect(int(xs[i]), y, max(1, int(xs[i + 1]) - int(xs[i])), 1, color)


# ---------------------------------------------------------------- fonts
class Font:
    def __init__(self, name):
        with open(os.path.join(ASSETS, "atlas_%s.json" % name),
                  encoding="utf-8") as f:
            meta = json.load(f)
        self.w, self.h, self.pix = read_png_grey(
            os.path.join(ASSETS, "atlas_%s.png" % name))
        self.ascent = meta["ascent"]
        self.descent = meta["descent"]
        self.line_height = meta["line_height"]
        self.glyphs = meta["glyphs"]

    def width(self, text):
        total = 0.0
        for ch in text:
            g = self.glyphs.get(ch)
            if g is None:
                g = self.glyphs["?"]
            total += g["advance"]
        return total

    def draw(self, cv, x, baseline, text, color, align="left"):
        if align == "center":
            x -= int(self.width(text) / 2)
        elif align == "right":
            x -= int(self.width(text))
        r, g, b = color
        pen = float(x)
        for ch in text:
            gl = self.glyphs.get(ch)
            if gl is None:
                gl = self.glyphs["?"]
            gw, gh = gl["w"], gl["h"]
            if gw and gh:
                ox = int(pen) + gl["dx"]
                oy = baseline - self.ascent + gl["dy"]
                for yy in range(gh):
                    cy = oy + yy
                    if cy < 0 or cy >= cv.h:
                        continue
                    for xx in range(gw):
                        cx = ox + xx
                        if cx < 0 or cx >= cv.w:
                            continue
                        a = self.pix[(gl["y"] + yy) * self.w + gl["x"] + xx]
                        if a == 0:
                            continue
                        i = (cy * cv.w + cx) * 3
                        if a == 255:
                            cv.buf[i], cv.buf[i + 1], cv.buf[i + 2] = r, g, b
                        else:
                            cv.buf[i] = (a * r + (255 - a) * cv.buf[i]) // 255
                            cv.buf[i + 1] = (a * g + (255 - a) * cv.buf[i + 1]) // 255
                            cv.buf[i + 2] = (a * b + (255 - a) * cv.buf[i + 2]) // 255
            pen += gl["advance"]
        return pen


FONTS = {}


def font(name):
    if name not in FONTS:
        FONTS[name] = Font(name)
    return FONTS[name]


def wrap(fnt, text, max_w, max_lines=None):
    """Greedy word wrap; truncate with an ellipsis if max_lines is hit."""
    words = text.split(" ")
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if fnt.width(trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        while lines and lines[-1] and fnt.width(lines[-1] + "…") > max_w:
            cut = lines[-1].rsplit(" ", 1)
            lines[-1] = cut[0] if len(cut) > 1 else cut[0][:-1]
        lines[-1] += "…"
    return lines


def draw_lines(fnt, cv, x, first_baseline, lines, step, color):
    y = first_baseline
    for ln in lines:
        fnt.draw(cv, x, y, ln, color)
        y += step
    return y


# ---------------------------------------------------------------- icons
# Small white pictograms drawn inside a coloured disc (centre cx, cy).


def icon_oil(cv, cx, cy, color):
    cv.polygon([(cx, cy - 13), (cx + 9, cy + 2), (cx - 9, cy + 2)], color)
    cv.disc(cx, cy + 3, 9, color)


def icon_missile(cv, cx, cy, color):
    cv.polygon([(cx, cy - 14), (cx + 5, cy - 4), (cx - 5, cy - 4)], color)
    cv.fill_rect(cx - 4, cy - 4, 8, 14, color)
    cv.polygon([(cx - 4, cy + 4), (cx - 10, cy + 12), (cx - 4, cy + 10)], color)
    cv.polygon([(cx + 4, cy + 4), (cx + 10, cy + 12), (cx + 4, cy + 10)], color)
    cv.polygon([(cx, cy + 16), (cx + 3, cy + 10), (cx - 3, cy + 10)], FLAME)


def icon_sun(cv, cx, cy, color):
    cv.disc(cx, cy, 7, color)
    for k in range(8):
        ang = k * math.pi / 4
        x0 = int(cx + 10 * math.cos(ang))
        y0 = int(cy + 10 * math.sin(ang))
        x1 = int(cx + 14 * math.cos(ang))
        y1 = int(cy + 14 * math.sin(ang))
        cv.line(x0, y0, x1, y1, color, 2)


def icon_train(cv, cx, cy, color):
    cv.fill_rect(cx - 11, cy - 10, 22, 20, color)
    cv.fill_rect(cx - 8, cy - 6, 6, 5, NAVY2)
    cv.fill_rect(cx + 2, cy - 6, 6, 5, NAVY2)
    cv.fill_rect(cx - 8, cy + 2, 16, 2, NAVY2)
    cv.disc(cx - 6, cy + 12, 2, color)
    cv.disc(cx + 6, cy + 12, 2, color)
    cv.hline(cx - 13, cy + 15, 26, color, 2)


def icon_court(cv, cx, cy, color):
    cv.polygon([(cx - 12, cy - 4), (cx + 12, cy - 4), (cx, cy - 13)], color)
    cv.fill_rect(cx - 10, cy - 2, 3, 11, color)
    cv.fill_rect(cx - 2, cy - 2, 3, 11, color)
    cv.fill_rect(cx + 7, cy - 2, 3, 11, color)
    cv.fill_rect(cx - 13, cy + 10, 26, 3, color)


def icon_globe(cv, cx, cy, color):
    cv.ring(cx, cy, 12, color, 2)
    cv.line(cx - 12, cy, cx + 12, cy, color, 2)
    cv.line(cx, cy - 12, cx, cy + 12, color, 2)


def icon_chart(cv, cx, cy, color):
    cv.fill_rect(cx - 11, cy - 2, 5, 12, color)
    cv.fill_rect(cx - 3, cy - 8, 5, 18, color)
    cv.fill_rect(cx + 5, cy + 2, 5, 8, color)
    cv.line(cx - 13, cy - 13, cx + 13, cy - 13, color, 2)
    cv.polygon([(cx + 13, cy - 13), (cx + 7, cy - 16), (cx + 7, cy - 10)], color)


def icon_music(cv, cx, cy, color):
    cv.disc(cx - 4, cy + 6, 5, color)
    cv.fill_rect(cx, cy - 12, 3, 18, color)
    cv.polygon([(cx + 3, cy - 12), (cx + 11, cy - 8), (cx + 3, cy - 7)], color)


ICONS = {
    "oil": icon_oil,
    "missile": icon_missile,
    "sun": icon_sun,
    "train": icon_train,
    "gavel": icon_court,
    "globe": icon_globe,
    "chart": icon_chart,
    "music": icon_music,
}


# ---------------------------------------------------------------- content
LEAD = {
    "kicker": "EUROPE · WAR",
    "headline": "Kyiv holds a day of mourning for 13 killed",
    "body": ("Flags at half-mast and entertainment cancelled after Russian "
             "strikes on 2–3 December hit homes and a shopping centre in Obolon."),
    "why": ("Thirteen civilians killed in two days of strikes on the capital."),
}

MARKETS = [
    ("INDIA · RBI", "Repo rate 6.00%  (+0.50)", GREEN),
    ("USA · JOBS", "Payrolls −6,000", RED),
    ("AI STOCKS", "Slide on OpenAI report", RED),
]

CARDS = [
    dict(tag="STRAIT OF HORMUZ", color=AMBER, icon="oil",
         head="More tankers hit by sea mines",
         body="Iran reports more hits amid a US blockade; a fifth of world oil sails the strait."),
    dict(tag="MIDDLE EAST · YEMEN", color=SLATE, icon="missile",
         head="Saudis down Houthi missile",
         body="Coalition air defences stop a missile over Riyadh for a second night running."),
    dict(tag="OCEANIA · WEATHER", color=ORANGE, icon="sun",
         head="Sydney's first big heatwave",
         body="41.7°C at Sydney Airport as total fire bans take hold across New South Wales."),
    dict(tag="EUROPE · LABOUR", color=PURPLE, icon="train",
         head="General strike stops Italy",
         body="Grassroots unions walk out for 24 hours over pay, halting trains and flights."),
    dict(tag="ASIA · POLITICS", color=NAVY2, icon="gavel",
         head="Sara Duterte takes the stand",
         body="The vice-president testifies at her own impeachment trial on its fifth day."),
    dict(tag="ASIA · CHINA", color=TEAL, icon="globe",
         head="Kim back home by train",
         body="Kim Jong Un returns at dawn from his first state visit to China."),
    dict(tag="ASIA · MARKETS", color=TEAL, icon="chart",
         head="Kospi soars, then tumbles",
         body="Up 21% from its November low, the index closes down 5% on the day."),
    dict(tag="AFRICA · CULTURE", color=ROSE, icon="music",
         head="Kampala's farewell to Chameleone",
         body="Requiem mass and a free tribute concert for the singer."),
]

ALSO = [
    "Chess: Sindarov leads the world title 5–3",
    "Gambia votes as Barrow seeks a third term",
    "Bolton faces sentencing in Maryland",
    "Yoon's drone-case term cut to 23 years",
    "Court: Woolworths discounts misled shoppers",
    "Hanukkah's first candle lit at sundown",
    "Mercosur summit opens in Montevideo",
    "COSAFA U-17 Cup kicks off in Maputo",
]

FOOTER_SOURCES = ("Sources: Reuters · UA.NEWS · CNBC · WSJ · The Sydney Morning "
                  "Herald · Philstar · MercoPress · Particle News")


# ---------------------------------------------------------------- drawing
def draw_masthead(cv):
    cv.fill_rect(0, 0, W, 116, NAVY)
    f = font("masthead")
    f.draw(cv, W // 2, 66, "THE WORLD IN ONE DAY", WHITE, align="center")
    cv.hline(48, 84, W - 96, GOLD, 2)
    lf = font("label")
    lf.draw(cv, 48, 106, "FRIDAY · 4 DECEMBER 2026", GOLD_LT)
    lf.draw(cv, W // 2, 106, "THE DAY IN WORLD NEWS", GOLD_LT, align="center")
    lf.draw(cv, W - 48, 106, "23 STORIES · SIX CONTINENTS", GOLD_LT, align="right")


def draw_lead(cv):
    tag_f, head_f, body_f = font("tag"), font("lead_head"), font("lead_body")
    stat_f = font("stat")
    x, w = 36, 580
    # Kicker chip.
    label = LEAD["kicker"]
    chip_w = int(tag_f.width(label)) + 18
    cv.fill_rect(x, 134, chip_w, 22, RED)
    tag_f.draw(cv, x + 9, 150, label, WHITE)
    # Headline, two lines.
    lines = wrap(head_f, LEAD["headline"], w, max_lines=2)
    draw_lines(head_f, cv, x, 198, lines, 46, INK)
    # Body.
    blines = wrap(body_f, LEAD["body"], w, max_lines=3)
    draw_lines(body_f, cv, x, 282, blines, 27, (58, 56, 50))
    # Why it matters.
    tag_f.draw(cv, x, 366, "WHY IT MATTERS", RED)
    cv.hline(x, 376, w, RULE, 1)
    slines = wrap(stat_f, LEAD["why"], w, max_lines=2)
    draw_lines(stat_f, cv, x, 406, slines, 26, INK)


def draw_illustration(cv):
    px, py, pw, ph = 640, 132, 348, 328
    cv.fill_rect(px, py, pw, ph, NAVY)
    cv.fill_rect(px, py, pw, 2, GOLD)
    # Stars (fixed).
    for sx, sy, r in [(668, 210, 1), (700, 176, 1), (748, 196, 2), (812, 168, 1),
                      (872, 190, 1), (916, 172, 2), (952, 208, 1), (780, 220, 1),
                      (640 + 300, 240, 1), (900, 240, 1)]:
        cv.disc(sx, sy, r, STAR)
    # Moon.
    cv.disc(944, 168, 15, MOON)
    cv.disc(939, 164, 13, NAVY)
    # Caption.
    lf = font("label")
    lf.draw(cv, px + 16, py + 30, "KYIV · UKRAINE", GOLD_LT)
    cv.hline(px + 16, py + 40, 120, GOLD, 2)
    # Skyline silhouette.
    base = py + ph - 30
    buildings = [
        (648, 26, 92), (678, 20, 120), (702, 30, 76), (736, 18, 140),
        (758, 34, 98), (796, 22, 126), (822, 28, 84), (854, 20, 118),
        (878, 30, 70), (912, 24, 104), (940, 26, 88), (966, 14, 66),
    ]
    for bx, bw, bh in buildings:
        cv.fill_rect(bx, base - bh, bw, bh, DARK)
    # Lit windows (fixed pattern).
    for wx, wy in [(654, 380), (684, 360), (708, 396), (742, 330), (764, 384),
                   (802, 356), (828, 400), (860, 344), (884, 392), (918, 372),
                   (946, 388), (972, 404), (690, 420), (810, 420), (930, 420)]:
        cv.fill_rect(wx, wy, 4, 6, GOLD)
    # Ground line.
    cv.hline(px, base, pw, GOLD, 2)
    # Flagpole with the Ukrainian flag at half-mast.
    pole_x = 700
    cv.fill_rect(pole_x, 214, 3, base - 214, (205, 205, 198))
    cv.disc(pole_x + 1, 212, 4, GOLD)
    cv.fill_rect(pole_x + 3, 252, 60, 16, FLAG_BLUE)
    cv.fill_rect(pole_x + 3, 268, 60, 16, FLAG_YELLOW)
    # Three candles in the foreground.
    for cx, ch in [(812, 40), (838, 30), (864, 36)]:
        cv.fill_rect(cx, base - ch, 12, ch, (238, 234, 226))
        cv.disc(cx + 6, base - ch - 9, 6, FLAME)
        cv.disc(cx + 6, base - ch - 8, 3, (255, 236, 170))
    # Caption at the foot of the panel.
    sf = font("small")
    sf.draw(cv, px + 16, py + ph - 12, "FLAGS AT HALF-MAST · DAY OF MOURNING",
            GOLD_LT)


def draw_markets(cv):
    x, y, w, h = 32, 476, 960, 52
    cv.fill_rect(x, y, w, h, CARD)
    cv.rect(x, y, w, h, BORDER, 1)
    lf, sf, tf = font("label"), font("stat"), font("tag")
    lf.draw(cv, x + 20, y + 33, "MARKETS", NAVY)
    cv.vline(x + 148, y + 10, h - 20, RULE, 1)
    cols = [x + 168, x + 448, x + 728]
    divs = [x + 428, x + 708]
    for dx in divs:
        cv.vline(dx, y + 10, h - 20, RULE, 1)
    for (label, value, color), cx in zip(MARKETS, cols):
        tf.draw(cv, cx, y + 20, label, MUTED)
        sf.draw(cv, cx, y + 44, value, color)


def draw_card(cv, x, y, w, h, card):
    cv.fill_rect(x, y, w, h, CARD)
    cv.rect(x, y, w, h, BORDER, 1)
    tag_f, head_f, body_f = font("tag"), font("card_head"), font("card_body")
    # Tag chip.
    chip_w = int(tag_f.width(card["tag"])) + 16
    cv.fill_rect(x + 12, y + 12, chip_w, 20, card["color"])
    tag_f.draw(cv, x + 20, y + 27, card["tag"], WHITE)
    # Icon disc, top right.
    cx, cy = x + w - 32, y + 32
    cv.disc(cx, cy, 19, card["color"])
    ICONS[card["icon"]](cv, cx, cy, WHITE)
    # Headline (2 lines) and body (3 lines).
    inner = w - 24
    lines = wrap(head_f, card["head"], inner, max_lines=2)
    draw_lines(head_f, cv, x + 12, y + 66, lines, 27, INK)
    blines = wrap(body_f, card["body"], inner, max_lines=3)
    draw_lines(body_f, cv, x + 12, y + 118, blines, 21, (58, 56, 50))


def draw_grid(cv):
    cw, ch, gap = 229, 168, 14
    xs = [32 + i * (cw + gap) for i in range(4)]
    ys = [544, 728]
    for i, card in enumerate(CARDS):
        draw_card(cv, xs[i % 4], ys[i // 4], cw, ch, card)


def draw_also(cv):
    lf, bf = font("label"), font("body_sans")
    x, y = 32, 912
    lf.draw(cv, x, y + 16, "ALSO TODAY", RED)
    # Flow items into two lines after the label on the first line.
    sep = "   ·   "
    first_w = 960 - int(lf.width("ALSO TODAY")) - 24
    lines, cur, cur_w, first = [], "", 0.0, True
    for item in ALSO:
        add = item if not cur else sep + item
        w = bf.width(add)
        limit = first_w if first else 960
        if cur and cur_w + w > limit:
            lines.append(cur)
            cur, cur_w, first = item, bf.width(item), False
        else:
            cur += add
            cur_w += w
    if cur:
        lines.append(cur)
    lx = x + int(lf.width("ALSO TODAY")) + 24
    bf.draw(cv, lx, y + 16, lines[0], INK)
    if len(lines) > 1:
        bf.draw(cv, x, y + 40, lines[1], INK)
    if len(lines) > 2:
        bf.draw(cv, x, y + 64, lines[2], INK)


def draw_footer(cv):
    sf = font("small")
    cv.hline(32, 988, 960, RULE, 1)
    sf.draw(cv, 32, 1010, FOOTER_SOURCES, MUTED)
    sf.draw(cv, 992, 1010, "by @vonzycelin", MUTED, align="right")


def main():
    cv = Canvas(W, H, PAPER)
    draw_masthead(cv)
    draw_lead(cv)
    draw_illustration(cv)
    draw_markets(cv)
    draw_grid(cv)
    draw_also(cv)
    draw_footer(cv)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "entry.png")
    write_png_rgb(path, W, H, bytes(cv.buf))
    size = os.path.getsize(path)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, W, H))
    if size > 1024 * 1024:
        print("WARNING: over the 1 MiB limit", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
