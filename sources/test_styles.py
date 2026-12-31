from pathlib import Path
from fontTools.ttLib import TTFont
from itertools import product


def check(path):
    font = TTFont(path)
    mono = 'Mono' in path.name
    family = 'Mediocris Sans' + (' Mono' if mono else '')
    if 'Hinted' in path.name:
        family += ' Hinted'
    def name(key):
        return font['name'].getName(key, 3, 1, 0x409).toUnicode()
    assert name(1) == name(16) == family
    assert name(2) == name(17) == 'Regular'
    assert font['OS/2'].usWeightClass == 400
    stat = font['STAT'].table
    axes = stat.DesignAxisRecord.Axis
    tags = [a.AxisTag for a in axes]
    assert tags == (['wdth', 'wght'] if mono else ['opsz', 'wdth', 'wght', 'ital'])
    values = {(tags[v.AxisIndex], v.Value): v for v in stat.AxisValueArray.AxisValue}
    assert values['wght', 400].LinkedValue == 700
    if not mono:
        assert values['ital', 0].LinkedValue == 1
    if 'fvar' not in font:
        assert all(v.Flags & 2 for v in values.values())
        return
    expected = dict(wdth=100, wght=400)
    if not mono:
        expected.update(opsz=20, ital=0)
    assert {a.axisTag: a.defaultValue for a in font['fvar'].axes} == expected
    styles, postscript, coords = set(), set(), set()
    for instance in font['fvar'].instances:
        loc = instance.coordinates
        style = name(instance.subfamilyNameID)
        ps = name(instance.postscriptNameID)
        parts = [values[tag, loc[tag]] for tag in tags]
        computed = ' '.join(name(v.ValueNameID) for v in parts if not v.Flags & 2)
        assert style == (computed or name(stat.ElidedFallbackNameID)), (loc, style, computed)
        assert (style == 'Regular') == (loc == expected)
        assert len(ps) <= 63 and ps.startswith(name(25) + '-')
        if loc == expected:
            assert ps == name(6)
        styles.add(style)
        postscript.add(ps)
        coords.add(tuple(loc[t] for t in tags))
    total = 40 if mono else 160
    assert len(styles) == len(postscript) == len(coords) == len(font['fvar'].instances) == total
    assert coords == set(product(*[[v for t, v in values if t == tag] for tag in tags]))
    print(path.name, total, 'unique styles verified')


if __name__ == '__main__':
    fonts = Path(__file__).resolve().parents[1] / 'fonts'
    # Headline has a different axis and style layout; see test_headline.py.
    for family in ('MediocrisSans', 'MediocrisSansMono'):
        for path in (fonts / family).iterdir():
            if path.suffix in {'.ttf', '.woff2'}:
                check(path)
