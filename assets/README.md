# assets/

Glyph atlases for the entry program. Each `atlas_<name>.png` is a grayscale
image whose pixel value is the glyph alpha; the matching `atlas_<name>.json`
maps each character to its rectangle in the atlas, its offset from the text
anchor, and its advance width. `main.py` (pure stdlib) reads these at run
time; no font files are needed in the graded run.

Generated at build time by `../tools/make_atlas.py` from the Liberation font
family:

- Liberation Serif (regular + bold)
- Liberation Sans (regular + bold)

Liberation Fonts are released under the SIL Open Font License, Version 1.1
(https://openfontlicense.org — "OFL"). The atlases are derived renderings of
those fonts; the OFL permits redistribution of such derivatives provided this
attribution is kept.
