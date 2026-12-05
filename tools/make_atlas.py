#!/usr/bin/env python3
"""Build-time tool: render glyph atlases from Liberation fonts with Pillow.

This script runs NOW, on the builder's machine. It is NOT used by main.py.
main.py (the entry) is pure Python stdlib: it reads the atlas PNGs + JSON maps
produced here and blits glyphs onto its canvas. The atlases are committed to
the repository under assets/ so the graded run needs no fonts and no network.

Fonts: Liberation Serif / Liberation Sans, licensed under the SIL Open Font
License 1.1 (see assets/README.md). Glyphs are rendered white-on-black
grayscale; main.py treats the pixel value as alpha and tints it.

Usage: python3 tools/make_atlas.py
Writes: assets/atlas_<name>.png + assets/atlas_<name>.json
"""

import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "assets")

SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
SERIF_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
SANS = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
SANS_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

# (atlas name, font file, pixel size)
SPECS = [
    ("masthead", SERIF_BOLD, 56),
    ("lead_head", SERIF_BOLD, 40),
    ("card_head", SERIF_BOLD, 24),
    ("lead_body", SERIF, 21),
    ("card_body", SERIF, 17),
    ("tag", SANS_BOLD, 14),
    ("label", SANS_BOLD, 16),
    ("body_sans", SANS, 16),
    ("small", SANS, 13),
    ("stat", SANS_BOLD, 20),
]

# Printable ASCII plus the punctuation the copy uses.
EXTRA = "—–·°€’‘“”×−…"
CHARS = "".join(chr(c) for c in range(32, 127)) + EXTRA


def build(name, font_path, size):
    font = ImageFont.truetype(font_path, size)
    glyphs = {}
    # Measure every glyph first. getbbox is relative to the anchor point:
    # (left, top, right, bottom); the ink occupies that rectangle.
    for ch in CHARS:
        bbox = font.getbbox(ch)
        adv = font.getlength(ch)
        glyphs[ch] = {
            "bbox": bbox,
            "size": (bbox[2] - bbox[0], bbox[3] - bbox[1]),
            "advance": adv,
        }

    # Pack glyphs into rows. Pad 2px; keep a 2px margin so no glyph bleeds.
    # A row must span every glyph's full vertical extent relative to the
    # anchor (bbox top..bottom), since descenders reach below the baseline.
    pad = 2
    max_row_w = 1024
    rows = []
    cur = []
    cur_w = pad
    cur_top, cur_bottom = 0, 0
    for ch in CHARS:
        w, h = glyphs[ch]["size"]
        top, bottom = glyphs[ch]["bbox"][1], glyphs[ch]["bbox"][3]
        gw = w + pad * 2
        if cur and cur_w + gw > max_row_w:
            rows.append((cur, cur_top, cur_bottom))
            cur, cur_w, cur_top, cur_bottom = [], pad, 0, 0
        cur.append(ch)
        cur_w += gw
        cur_top = min(cur_top, top)
        cur_bottom = max(cur_bottom, bottom)
    if cur:
        rows.append((cur, cur_top, cur_bottom))

    total_h = sum(b - t + pad * 2 for _, t, b in rows) + pad
    atlas = Image.new("L", (max_row_w, total_h), 0)
    draw = ImageDraw.Draw(atlas)

    y = pad
    out = {}
    ascent, descent = font.getmetrics()
    for row_chars, row_top, row_bottom in rows:
        row_h = row_bottom - row_top + pad * 2
        anchor_y = y + pad - row_top
        x = pad
        for ch in row_chars:
            w, h = glyphs[ch]["size"]
            # Draw the glyph with its anchor at (x+pad, anchor_y).
            draw.text((x + pad, anchor_y), ch, font=font, fill=255)
            left, top, right, bottom = glyphs[ch]["bbox"]
            out[ch] = {
                # Ink rectangle inside the atlas (anchor + bbox offset).
                "x": x + pad + left,
                "y": anchor_y + top,
                "w": right - left,
                "h": bottom - top,
                # Offset of the glyph ink's top-left relative to the
                # text baseline origin: bbox offset from the anchor, with
                # the anchor sitting one ascent above the baseline.
                "dx": left,
                "dy": top,
                "advance": round(glyphs[ch]["advance"], 3),
            }
            x += w + pad * 2
        y += row_h

    png_path = os.path.join(ASSETS, f"atlas_{name}.png")
    json_path = os.path.join(ASSETS, f"atlas_{name}.json")
    atlas.save(png_path, optimize=True)
    meta = {
        "font": os.path.basename(font_path),
        "size": size,
        "ascent": ascent,
        "descent": descent,
        "line_height": ascent + descent,
        "glyphs": out,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{name}: {atlas.size[0]}x{atlas.size[1]} "
          f"{os.path.getsize(png_path)//1024} KiB, {len(out)} glyphs")


def main():
    os.makedirs(ASSETS, exist_ok=True)
    for name, path, size in SPECS:
        if not os.path.exists(path):
            print(f"MISSING FONT: {path}", file=sys.stderr)
            sys.exit(1)
        build(name, path, size)


if __name__ == "__main__":
    main()
