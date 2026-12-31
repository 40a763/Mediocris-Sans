"""Verify automatic numeric colon centering in every release font (uharfbuzz)."""
from io import BytesIO
from itertools import product
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont


def check(path):
    tt = TTFont(path)
    tt.flavor = None
    data = BytesIO()
    tt.save(data)
    font = hb.Font(hb.Face(data.getvalue()))
    names = tt.getGlyphOrder()
    axes = {a.axisTag: a for a in tt['fvar'].axes} if 'fvar' in tt else {}
    values = {'wdth': [80, 100, 120] if 'SPEC' in axes else [75, 100, 125],
              'wght': [200, 400, 650, 900], 'opsz': [0, 20, 72, 100],
              'ital': [0, .5, 1], 'SPEC': [0, 100]}

    def shape(text, features):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf, features)
        return [(names[g.codepoint], p.x_advance) for g, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def center(name):
        e = font.get_glyph_extents(tt.getGlyphID(name))
        return e.y_bearing + e.height / 2

    count = 0
    worst = 0
    for coords in product(*(values[tag] for tag in axes)):
        loc = dict(zip(axes, coords))
        font.set_variations(loc)
        for tab, alt, variants in product([False, True], repeat=3):
            features = dict(tnum=tab, ss01=alt, zero=variants, ss05=variants,
                            ss06=variants, ss11=variants, ss14=variants, ss17=variants)
            colon = 'colon.ss01' if alt else 'colon'
            use_tab = tab and 'eight.tf' in names
            target = colon + '.numeric' + ('.tab' if use_tab else '')
            seq = '0:1:2:3:4:5:6:7:8:9:0'
            result = shape(seq, features)
            assert len(result) == len(seq) and all(g == target for g, _ in result[1::2]), (path, loc, result)
            plain = shape(seq, dict(features, calt=False))
            assert all(g == colon for g, _ in plain[1::2])
            assert [x for _, x in result] == [x for _, x in plain], (path, loc, features, result, plain)
            delta = abs(center(target) - center('eight.tf' if use_tab else 'eight'))
            worst = max(worst, delta)
            assert delta <= 2, (path, loc, features, delta)
            for text in ['Label: 12', 'A:B', '1:a', 'b:2', '1: 2', ':3', '4:', '1::2']:
                assert not any('.numeric' in g for g, _ in shape(text, features))
            count += 1
    print(path.name, count, 'contexts; max center error:', worst)


if __name__ == '__main__':
    for path in sorted((Path(__file__).resolve().parents[1] / 'fonts').glob('*/*')):
        if path.suffix in ('.ttf', '.woff2'):
            check(path)
