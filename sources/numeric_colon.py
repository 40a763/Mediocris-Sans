"""Center a colon between lining figures, without changing text punctuation."""
from copy import deepcopy
from itertools import product

from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import buildCoverage, buildLookup
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.models import VariationModel


DIGITS = 'zero one two three four five six seven eight nine'.split()


def midpoint(glyphs, name):
    pen = BoundsPen(glyphs)
    glyphs[name].draw(pen)
    return (pen.bounds[1] + pen.bounds[3]) / 2


def locations(font, names):
    # Sample actual normalized master peaks, including the former width default.
    if 'gvar' not in font:
        return [{}]
    peaks = {a.axisTag: {0} for a in font['fvar'].axes if a.axisTag != 'SPAC'}
    for name in names:
        for v in font['gvar'].variations[name]:
            for tag, (_, peak, _) in v.axes.items():
                if tag in peaks:
                    peaks[tag].add(peak)
    return [dict(zip(peaks, coords)) for coords in product(*map(sorted, peaks.values()))]


def centered(font, original, target, reference, model, samples):
    # Reuse the actual dot outlines (including their hints and all variations).
    shifts = [otRound(row[reference] - row[original]) for row in samples]
    deltas = model.getDeltas(shifts, round=otRound)
    pen = TTGlyphPen(font['glyf'])
    pen.addComponent(original, (1, 0, 0, 1, 0, deltas[0]))
    font['glyf'][target] = pen.glyph()
    font['hmtx'][target] = font['hmtx'][original]
    classes = font['GDEF'].table.GlyphClassDef.classDefs
    classes[target] = classes.get(original, 1)
    if 'gvar' not in font:
        return
    # Component shifts and phantom advances are independent: preserve SPAC, too.
    variations = []
    for v in font['gvar'].variations[original]:
        phantom = [p or (0, 0) for p in v.coordinates[-4:]]
        if any(x or y for x, y in phantom):
            variations.append(TupleVariation(v.axes, [(0, 0)] + phantom))
    for support, dy in zip(model.supports[1:], deltas[1:]):
        if dy:
            variations.append(TupleVariation(support, [(0, dy)] + [(0, 0)] * 4))
    font['gvar'].variations[target] = variations


def register_calt(table, index):
    features = table.FeatureList.FeatureRecord
    for rec in features:
        if rec.FeatureTag == 'calt':
            rec.Feature.LookupListIndex.append(index)
            rec.Feature.LookupCount += 1
            return  # Preserve Mono's existing contextual ligatures.
    pos = sum(r.FeatureTag < 'calt' for r in features)
    rec = ot.FeatureRecord()
    rec.FeatureTag = 'calt'
    rec.Feature = ot.Feature()
    rec.Feature.FeatureParams = None
    rec.Feature.LookupListIndex = [index]
    rec.Feature.LookupCount = 1
    features.insert(pos, rec)
    table.FeatureList.FeatureCount = len(features)
    seen = set()
    for script in table.ScriptList.ScriptRecord:
        for lang in [script.Script.DefaultLangSys] + [r.LangSys for r in script.Script.LangSysRecord]:
            if lang is None or id(lang) in seen:
                continue
            seen.add(id(lang))
            lang.FeatureIndex = sorted([j + (j >= pos) for j in lang.FeatureIndex] + [pos])
            lang.FeatureCount = len(lang.FeatureIndex)
            if pos <= lang.ReqFeatureIndex < 65535:
                lang.ReqFeatureIndex += 1
    # Sans has optical-size substitutions referencing the feature list by index.
    fv = getattr(table, 'FeatureVariations', None)
    if fv:
        for record in fv.FeatureVariationRecord:
            for sub in record.FeatureTableSubstitution.SubstitutionRecord:
                if sub.FeatureIndex >= pos:
                    sub.FeatureIndex += 1


def inherit_spacing(font, mapping):
    # New glyph IDs are appended in mapping order. Clone both sides of pairs,
    # including variable device records and the Sans single-position lookup.
    for lookup in font['GPOS'].table.LookupList.Lookup:
        for wrapped in lookup.SubTable:
            sub = getattr(wrapped, 'ExtSubTable', wrapped)
            if not isinstance(sub, (ot.SinglePos, ot.PairPos)):
                continue
            cov = sub.Coverage.glyphs
            if isinstance(sub, ot.PairPos) and sub.Format == 2:
                for cd in (sub.ClassDef1, sub.ClassDef2):
                    for src, dst in mapping.items():
                        if src in cd.classDefs:
                            cd.classDefs[dst] = cd.classDefs[src]
            if hasattr(sub, 'PairSet'):
                seen = set()
                for pair in sub.PairSet:
                    if id(pair) in seen:
                        continue
                    seen.add(id(pair))
                    for rec in list(pair.PairValueRecord):
                        if rec.SecondGlyph in mapping:
                            new = deepcopy(rec)
                            new.SecondGlyph = mapping[rec.SecondGlyph]
                            pair.PairValueRecord.append(new)
                    pair.PairValueRecord.sort(key=lambda r: font.getGlyphID(r.SecondGlyph))
                    pair.PairValueCount = len(pair.PairValueRecord)
            for src, dst in mapping.items():
                if src not in cov:
                    continue
                if hasattr(sub, 'PairSet'):
                    sub.PairSet.append(deepcopy(sub.PairSet[cov.index(src)]))
                    sub.PairSetCount = len(sub.PairSet)
                elif isinstance(sub, ot.SinglePos) and sub.Format == 2:
                    sub.Value.append(deepcopy(sub.Value[cov.index(src)]))
                    sub.ValueCount = len(sub.Value)
                cov.append(dst)


def install_numeric_colon(font):
    if 'colon.numeric' in font.getGlyphOrder():
        return
    names = ['colon', 'colon.ss01', 'eight', 'period', 'period.ss01']
    tabular = 'eight.tf' in font.getGlyphOrder()
    if tabular:
        names.append('eight.tf')
    locs = locations(font, names)
    model = VariationModel(locs)
    samples = []
    for loc in locs:
        glyphs = font.getGlyphSet(location=loc or None, normalized=True)
        samples.append({g: midpoint(glyphs, g) for g in names})
    digits = [g for g in font.getGlyphOrder() if g.split('.')[0] in DIGITS
              and not g.endswith(('.numr', '.dnom'))]
    rules = []
    for suffix in (['.tf', ''] if tabular else ['']):
        mapping = {}
        for base in ('colon', 'colon.ss01'):
            target = base + '.numeric' + ('.tab' if suffix else '')
            centered(font, base, target, 'eight' + suffix, model, samples)
            mapping[base] = target
        rules.append(([g for g in digits if '.tf' in g] if suffix else digits, mapping))
    font.setGlyphOrder(list(font['glyf'].glyphOrder))
    ids = font.getReverseGlyphMap()
    subtables = []
    for context, mapping in rules:
        inherit_spacing(font, mapping)
        # Reverse chaining single substitution: digit :′ digit. No adjacent
        # digits are consumed, so 12:34:56 centers both separators.
        sub = ot.ReverseChainSingleSubst()
        sub.Format = 1
        sub.Coverage = buildCoverage(mapping, ids)
        sub.BacktrackCoverage = [buildCoverage(context, ids)]
        sub.LookAheadCoverage = [buildCoverage(context, ids)]
        sub.BacktrackGlyphCount = sub.LookAheadGlyphCount = 1
        sub.Substitute = [mapping[g] for g in sub.Coverage.glyphs]
        sub.GlyphCount = len(mapping)
        subtables.append(sub)
    table = font['GSUB'].table
    register_calt(table, len(table.LookupList.Lookup))
    table.LookupList.Lookup.append(buildLookup(subtables))
    table.LookupList.LookupCount = len(table.LookupList.Lookup)
