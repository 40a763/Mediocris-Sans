# Mediocris Sans Headline source

Mediocris Sans Headline is a display cut developed from **Hubot Sans** (version 2.000).
The upstream variable font is vendored unchanged as `upstream/HubotSansVF-Regular.ttf`.
The upstream license and reserved-name notice are in `OFL.txt`.

The build applies the following design changes reproducibly:

- `build.py`: redraws the slanted-start `one` and diagonal-bar `zero`, preserves the slanted zero through the `zero` feature, centers the weight axis on the Regular, remaps the width axis so `wdth=100` corresponds to the former 94, adds the `SPEC` spacing axis, and writes named styles and STAT metadata.
- `four.py`: draws the low-crossbar, closed `four`; the original open four stays available as `ss05` (“Open Four”).
- `lowercase.py`: draws the no-stem `seven` (original as `ss06`, “Seven with Left Stem”); replaces the default `y` with a curved-tail design (original as `ss07`, “Square-tail y”, including accented forms and layout data); and refines the upper bowl of the double-storey `a.ss01`.

## Build

From the repository root, install `sources/requirements.txt`, then run:

```sh
python3 sources/build.py --headline-only
```

This writes the variable TTF, variable WOFF2 and static Regular to
`fonts/MediocrisSansHeadline/`. No `ttfautohint` dependency is required.
The standalone command `python3 sources/headline/build.py --output DIR` is also
available for building into a separate directory. Use `--source FILE` to supply
another copy of the upstream variable font.

Run `python3 sources/test_headline.py` after building (requires `fontTools[woff]`
and `uharfbuzz`).
