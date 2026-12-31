"""Headline metadata, variable axes, alternates and spacing checks.

Requires fontTools[woff] and uharfbuzz.
Run from the repository root: python sources/test_headline.py
"""

from io import BytesIO
from itertools import product
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont


ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'fonts' / 'MediocrisSansHeadline'
PREFIX = 'MediocrisSansHeadline'
FAMILY = 'Mediocris Sans Headline'
AXES = {
    'wdth': (80, 100, 120),
    'wght': (200, 400, 900),
    'ital': (0, 0, 1),
    'SPEC': (0, 0, 100),
}
AXIS_NAMES = {
    'wdth': 'Width', 'wght': 'Weight', 'ital': 'Italic', 'SPEC': 'Spacing',
}
STYLES = {
    'ss05': 'Open Four',
    'ss06': 'Seven with Left Stem',
    'ss07': 'Square-tail y',
}
OUTPUTS = (
    'MediocrisSansHeadline-VF.ttf',
    'MediocrisSansHeadline-VF.woff2',
    'MediocrisSansHeadline-Regular.ttf',
)


def harfbuzz_font(tt):
    tt.flavor = None  # HarfBuzz requires an unpacked SFNT.
    data = BytesIO()
    tt.save(data)
    return hb.Font(hb.Face(data.getvalue()))


def shape(font, text, loc=None, **features):
    if loc is not None:
        font.set_variations(loc)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, features)
    return buf.glyph_infos, buf.glyph_positions


def check_features(tt, face):
    records = {
        r.FeatureTag: r.Feature
        for r in tt['GSUB'].table.FeatureList.FeatureRecord
    }
    for tag, label in STYLES.items():
        params = records[tag].FeatureParams
        assert tt['name'].getDebugName(params.UINameID) == label
    assert face.get_nominal_glyph(ord('0')) == tt.getGlyphID('zero')
    assert face.get_nominal_glyph(ord('4')) == tt.getGlyphID('four')
    assert face.get_nominal_glyph(ord('7')) == tt.getGlyphID('seven')
    assert face.get_nominal_glyph(ord('y')) == tt.getGlyphID('y')
    assert len(tt['glyf']['zero'].endPtsOfContours) == 2
    assert len(tt['glyf']['zero.zero'].endPtsOfContours) == 3
    assert len(tt['glyf']['seven'].endPtsOfContours) == 1
    assert len(tt['glyf']['seven.ss06'].endPtsOfContours) == 1

    cases = (
        ('zero', ['zero.zero', 'four', 'seven', 'y']),
        ('zero+tnum', ['zero.tf.zero', 'four.tf', 'seven.tf', 'y']),
        ('ss05', ['zero', 'four.ss05', 'seven', 'y']),
        ('tnum+ss05', ['zero.tf', 'four.tf.ss05', 'seven.tf', 'y']),
        ('ss06', ['zero', 'four', 'seven.ss06', 'y']),
        ('tnum+ss06', ['zero.tf', 'four.tf', 'seven.tf.ss06', 'y']),
        ('ss07', ['zero', 'four', 'seven', 'y.ss07']),
    )
    locations = product(
        (200, 400, 900), (80, 100, 120), (0, 1), (0, 100),
    ) if 'fvar' in tt else (None,)
    checked = 0
    for loc in locations:
        if loc:
            loc = dict(zip(('wght', 'wdth', 'ital', 'SPEC'), loc))
        for feature, expected in cases:
            infos, _ = shape(face, '047y', loc,
                             **{name: True for name in feature.split('+')})
            names = [tt.getGlyphName(g.codepoint) for g in infos]
            assert names == expected, (loc, feature, names, expected)
            checked += 1
        # Every numeric alternate remains strictly tabular.
        infos, positions = shape(face, '0123456789', loc, tnum=True)
        assert len(infos) == 10
        assert len({p.x_advance for p in positions}) == 1
        # Accented y alternates use the original square-tail base.
        infos, _ = shape(face, 'ýỳÿỵỷỹŷ', loc, ss07=True)
        names = [tt.getGlyphName(g.codepoint) for g in infos]
        assert all(name.endswith('.ss07') for name in names), (loc, names)
        checked += 1
    print('Headline', 'variable' if 'fvar' in tt else 'static',
          checked, 'numeral and y shaping checks passed')


def check(path):
    tt = TTFont(path)
    name = tt['name']
    assert name.getDebugName(1) == name.getDebugName(4) == name.getDebugName(16) == FAMILY
    assert name.getDebugName(2) == name.getDebugName(17) == 'Regular'
    assert name.getDebugName(6) == PREFIX + '-Regular'
    assert not any('hubot' in r.toUnicode().lower() for r in name.names)
    assert abs(tt['head'].fontRevision - 2.012) < 1e-4
    for glyph, lower, upper in [('five', 3, 18), ('five.tf', 3, 18), ('five.dnom', 2, 16)]:
        base, controls = tt['glyf']._getCoordinatesAndControls(glyph, tt['hmtx'].metrics)
        vectors = [base]
        if 'gvar' in tt:
            for variation in tt['gvar'].variations[glyph]:
                variation.calcInferredDeltas(base, controls.endPts)
                vectors.append(variation.coordinates)
        for points in vectors:
            for i in (lower, upper):
                assert points[i][1] == points[i + 1][1], (glyph, i)
    assert tt['OS/2'].usWeightClass == 400
    assert tt['OS/2'].usWidthClass == 5
    face = harfbuzz_font(tt)
    check_features(tt, face)

    if 'fvar' not in tt:
        assert 'gvar' not in tt and name.getDebugName(25) is None
        print(path.name, 'static Regular verified')
        return
    axes = {a.axisTag: a for a in tt['fvar'].axes}
    assert list(axes) == list(AXES)
    for tag, (low, default, high) in AXES.items():
        axis = axes[tag]
        assert (axis.minValue, axis.defaultValue, axis.maxValue) == (low, default, high)
        assert name.getDebugName(axis.axisNameID) == AXIS_NAMES[tag]
    assert name.getDebugName(25) == PREFIX
    instances = tt['fvar'].instances
    assert len(instances) == 48
    styles, postscript, coordinates = set(), set(), set()
    for inst in instances:
        assert inst.coordinates['SPEC'] == 0
        styles.add(name.getDebugName(inst.subfamilyNameID))
        postscript.add(name.getDebugName(inst.postscriptNameID))
        coordinates.add(tuple(inst.coordinates[tag] for tag in AXES))
    assert len(styles) == len(postscript) == len(coordinates) == 48
    assert coordinates == set(product(
        (80, 100, 120), range(200, 901, 100), (0, 1), (0,)
    ))
    # SPEC adjusts the right phantom only: loose spacing adds exactly 0.1em.
    for wght, wdth, ital in product((200, 700), (80, 120), (0, 1)):
        base = dict(wght=wght, wdth=wdth, ital=ital, SPEC=0)
        for cp in (ord('A'), ord('0'), ord('y'), ord(' ')):
            gid = face.get_nominal_glyph(cp)
            face.set_variations(base)
            at_zero = face.get_glyph_h_advance(gid)
            face.set_variations(dict(base, SPEC=100))
            assert face.get_glyph_h_advance(gid) - at_zero == 100
        mark = face.get_nominal_glyph(0x301)
        face.set_variations(base)
        at_zero = face.get_glyph_h_advance(mark)
        face.set_variations(dict(base, SPEC=100))
        assert face.get_glyph_h_advance(mark) == at_zero == 0
    print(path.name, len(instances), 'unique styles and SPEC advances verified')
    # Static Regular is the default-location cut of the variable font.
    other = TTFont(FOLDER / (PREFIX + '-Regular.ttf'))
    assert tt.getGlyphOrder() == other.getGlyphOrder()
    assert all(tt['hmtx'][g] == other['hmtx'][g] for g in tt.getGlyphOrder())


if __name__ == '__main__':
    for filename in OUTPUTS:
        check(FOLDER / filename)
