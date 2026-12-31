A Neo-Grotesque Font developed from Mona Sans.(Beta)

![Mediocris Sans variable font specimen with a wide bold title, Regular and Bold glyphs, text sizes, five display styles, and a Mediocris Sans Mono code sample using weight instead of color](assets/Mediocris-Sans.png)

## Families

- **Mediocris Sans** and **Mediocris Sans Mono** — variable text families with hinted variants.
- **Mediocris Sans Headline** — a display family developed from Hubot Sans, with weight, width, italic and spacing (`SPEC`) axes, redesigned figures and lowercase y, and a static Regular.

Font files live in `fonts/`; their sources and build scripts live in `sources/`.

All three families automatically center `:` vertically between digits (e.g. `12:34:56`)
using OpenType contextual alternates (`calt`). Text punctuation stays unchanged.
This also works with tabular figures (`tnum`) and stylistic alternates.

## Building from source

Requires Python 3.10+ and `fonttools[woff]`. To build the complete font set with hinted Sans and Mono, also install `ttfautohint` 1.8.4 and make it available on `PATH` (or set `TTFAUTOHINT`).

```sh
python3 -m pip install -r sources/requirements.txt

# All families: Sans and Mono (unhinted and hinted) plus Headline (unhinted).
python3 sources/build.py

# Build only Headline; no ttfautohint installation is needed.
python3 sources/build.py --headline-only

# Build all unhinted variable fonts, or only the hinted Sans/Mono outputs.
python3 sources/build.py --unhinted-only
python3 sources/build.py --hinted-only
```

Headline is rebuilt from the vendored `sources/headline/upstream/HubotSansVF-Regular.ttf`; see [sources/headline/README.md](sources/headline/README.md) for its source layout and provenance.

Regression tests use `uharfbuzz` in addition to `fonttools[woff]`:

```sh
python3 sources/test_styles.py
python3 sources/test_tnum.py
python3 sources/test_hinting.py
python3 sources/test_headline.py
python3 sources/test_numeric_colon.py
```
