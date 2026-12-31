"""Regression test for tnum advances. Requires uharfbuzz and fonttools[woff]."""

from io import BytesIO
from itertools import product
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont


DIGITS = '0123456789'
ALTERNATES = ('zero', 'ss08', 'ss11', 'ss12', 'ss13', 'ss14', 'ss17')


def verify(path):
    tt = TTFont(path)
    tt.flavor = None  # HarfBuzz requires an unpacked SFNT.
    data = BytesIO()
    tt.save(data)
    font = hb.Font(hb.Face(data.getvalue()))
    ids = {tt.getGlyphID(g) for g in tt.getGlyphOrder() if '.tf' in g}
    locations = product(
        [0, 8, 12, 20, 40, 60, 72, 85, 96, 100],
        [200, 300, 400, 500, 600, 700, 800, 900],
        [75, 87.5, 100, 112.5, 125],
        [0, 0.5, 1],
    ) if 'fvar' in tt else [None]
    runs = 0
    for loc in locations:
        if loc:
            font.set_variations(dict(zip(('opsz', 'wght', 'wdth', 'ital'), loc)))
        widths = {font.get_glyph_h_advance(g) for g in ids}
        assert len(widths) == 1, (path, loc, widths)
        for kern in (False, True):
            advances = set()
            for styles in ((), ALTERNATES, ('ss11', 'ss17'), ('zero',)):
                buf = hb.Buffer()
                buf.add_str(DIGITS + DIGITS[::-1])
                buf.guess_segment_properties()
                features = dict.fromkeys(styles, True)
                hb.shape(font, buf, dict(features, tnum=True, kern=kern))
                assert len(buf.glyph_infos) == 20
                assert all(g.codepoint in ids for g in buf.glyph_infos), (loc, styles)
                advances.update(p.x_advance for p in buf.glyph_positions)
                assert len(advances) == 1, (path, loc, kern, styles, advances)
                runs += 1
    print(path.name, runs, 'tabular shaping checks passed')


if __name__ == '__main__':
    folder = Path(__file__).resolve().parents[1] / 'fonts' / 'MediocrisSans'
    for suffix in ('Regular.ttf', 'VF.ttf', 'VF.woff2', 'Hinted-VF.ttf', 'Hinted-VF.woff2'):
        verify(folder / ('MediocrisSans-' + suffix))
