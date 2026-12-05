# The World in One Day — Friday 4 December 2026

[![make.fun · news-image-20261204](https://make.fun/badge/news-image-20261204.svg)](https://make.fun/bounty/news-image-20261204?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)
[![rank](https://make.fun/badge/news-image-20261204/VonzyCelin/news-image-20261204/rank.svg)](https://make.fun/bounty/news-image-20261204/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)
[![reward](https://make.fun/badge/news-image-20261204/VonzyCelin/news-image-20261204/reward.svg)](https://make.fun/bounty/news-image-20261204?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)

A make.fun bounty entry: a program that sums up 4 December 2026's world news
in a single 1024×1024 image.

- **Bounty:** [Sum up 4 December's world news in one image](https://make.fun/bounty/news-image-20261204)
- **Entrant:** Vonzy — GitHub [@VonzyCelin](https://github.com/VonzyCelin),
  make.fun [@vonzycelin](https://make.fun)
- **License:** MIT (see `LICENSE`)

## What the image shows

A newspaper front page, "THE WORLD IN ONE DAY":

- **Lead:** Kyiv holds a day of mourning for 13 killed in Russian strikes on
  2–3 December, with an original illustration (skyline, Ukrainian flag at
  half-mast, candles).
- **Markets strip:** India surprises with a half-point rate hike (repo rate
  6.00%), US payrolls shrink by 6,000, AI stocks slide on an OpenAI report.
- **Eight stories:** Iran tanker mine reports in the Strait of Hormuz, Saudis
  downing a Houthi missile over Riyadh, Sydney's first big heatwave (41.7 °C),
  Italy's 24-hour general strike, Sara Duterte testifying at her impeachment
  trial, Kim Jong Un returning from China, the Kospi's soar-then-tumble, and
  Kampala's farewell to Chameleone.
- **Also today:** chess world title, Gambia vote, Bolton sentencing, Yoon's
  reduced term, Woolworths ruling, Hanukkah, Mercosur summit, COSAFA U-17 Cup.

All facts were researched from public reporting on 4 December 2026 (Reuters,
UA.NEWS, CNBC, WSJ, The Sydney Morning Herald, Philstar, MercoPress,
Particle News — credited in the image footer).

## How it works

`main.py` is pure Python 3 standard library. It draws the front page onto a
canvas with its own tiny rasteriser (rects, lines, discs, polygons), renders
text by blitting glyphs from pre-rendered atlases, and writes a PNG with its
own encoder (zlib + Paeth filtering). No third-party packages, no fonts
needed at run time, no network, no clock, no randomness — two runs write
byte-identical output.

The glyph atlases in `assets/` were rendered at build time by
`tools/make_atlas.py` (Pillow + Liberation fonts, SIL Open Font License 1.1;
see `assets/README.md`). They are committed so the graded run needs nothing
but the repository.

## Run it

```sh
python3 main.py            # writes $MAKEFUN_OUTPUT_DIR/entry.png, or ./output/entry.png
```

Verify determinism:

```sh
MAKEFUN_OUTPUT_DIR=/tmp/out1 python3 main.py
MAKEFUN_OUTPUT_DIR=/tmp/out2 python3 main.py
sha256sum /tmp/out1/entry.png /tmp/out2/entry.png   # identical
```

Grader-style run (read-only repo copy, no network, Python 3.13):

```sh
mkdir /tmp/bot /tmp/output && git archive HEAD | tar -xf - -C /tmp/bot \
  && chmod -R a-w /tmp/bot && chmod 777 /tmp/output
python3 -P -s /tmp/bot/main.py   # with MAKEFUN_OUTPUT_DIR=/tmp/output
```

## Files

| File | What it is |
| --- | --- |
| `main.py` | The entry program (Python 3.13, stdlib only) |
| `assets/atlas_*.png` + `.json` | Glyph atlases for the 10 typefaces/sizes used |
| `assets/README.md` | Font licence attribution |
| `tools/make_atlas.py` | Build-time atlas generator (Pillow; not used by `main.py`) |
| `BUILD-LOG.md` | Transcript of how this entry was built |
| `LICENSE` | MIT |
