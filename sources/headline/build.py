"""Build the Mediocris Sans Headline fonts from the vendored Hubot Sans VF.

Run from the repository root with ``python sources/build.py --headline-only``,
or directly as ``python sources/headline/build.py``. Requires fonttools[woff].
"""

from pathlib import Path
from itertools import product
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.varLib.models import VariationModel
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.otlLib.builder import buildStatTable
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.misc.roundTools import otRound

if not __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from numeric_colon import install_numeric_colon

try:
    from .four import install
    from .lowercase import install_y, refine_a
except ImportError:  # Allow running this file directly.
    from four import install
    from lowercase import install_y, refine_a


def balance_fives(f):
    # Level the upper lip about its midpoint, retaining the aperture height.
    # Expand IUP before moving any points so adjacent curves stay unchanged.
    for name, upper in [('five', 18), ('five.tf', 18), ('five.dnom', 16)]:
        base, controls = f['glyf']._getCoordinatesAndControls(name, f['hmtx'].metrics)
        vectors = [f['glyf'][name].coordinates]
        for variation in f['gvar'].variations[name]:
            variation.calcInferredDeltas(base, controls.endPts)
            vectors.append(variation.coordinates)
        for points in vectors:
            y = otRound((points[upper][1] + points[upper + 1][1]) / 2)
            for i in (upper, upper + 1):
                points[i] = (points[i][0], y)


def build(destination=None, source=None):
    root = (Path(destination) if destination is not None
            else Path(__file__).resolve().parents[2] / 'fonts' / 'MediocrisSansHeadline')
    root.mkdir(parents=True, exist_ok=True)
    if source is None:
        source = Path(__file__).resolve().parent / 'upstream' / 'HubotSansVF-Regular.ttf'
    f = TTFont(source, recalcTimestamp=False)
    prefix='MediocrisSansHeadline'
    family='Mediocris Sans Headline'
    # Original master grid, in post-avar space. Keep the original advance deltas.
    peak=f['gvar'].variations['one'][0].axes['wght'][1]
    locs=[dict(wdth=d,wght=w,ital=i) for d,w,i in product([0,1],[0,peak,1],[0,1])]
    model=VariationModel(locs,axisOrder=['wdth','wght','ital'])
    masters={'one':[],'one.tf':[]}
    for loc in locs:
        glyphs=f.getGlyphSet(location=loc,normalized=True)
        pen=RecordingPen();glyphs['one'].draw(pen)
        pts=[p for op,points in pen.value for p in points]
        left,y=pts[-1]; right,_=pts[-2]; top,h=pts[-3]
        slant=(top-right)/h; stem=right-left
        d=loc['wdth']; w=loc['wght']
        # Vertical cut parallel to the stem. Narrow designs need a steeper flag.
        reach=left-(pts[1][0]-pts[1][1]*slant)
        reach+= (9+5*w)*(1-d)-5*d
        drop=reach*(.805-.146*d)
        thick=stem*(1.035-.042*w)
        for g in masters:
            base=f['hmtx'][g][0]
            advance=base+sum((v.coordinates[-3] or (0,0))[0] for v in f['gvar'].variations[g] if all(loc[k]==a[1] for k,a in v.axes.items()))
            x=left; length=reach
            if g=='one.tf':
                length+=22+10*d
                x=(advance-stem)/2+.245*length-slant*h*.5
            fall=drop*length/reach
            coords=[(x,h-thick),(x-length,h-thick-fall),(x-length,h-fall),(x,h),(x+stem,h),(x+stem,0),(x,0)]
            masters[g].append(GlyphCoordinates([(otRound(a+b*slant),otRound(b)) for a,b in coords]+[(0,0),(advance,0),(0,0),(0,0)]))
    for g,values in masters.items():
        deltas=model.getDeltas(values)
        p=TTGlyphPen(None);p.moveTo(deltas[0][0]);
        for point in deltas[0][1:-4]: p.lineTo(point)
        p.closePath();f['glyf'][g]=p.glyph();f['glyf'][g].recalcBounds(f['glyf'])
        f['hmtx'][g]=(f['hmtx'][g][0],f['glyf'][g].xMin)
        f['gvar'].variations[g]=[TupleVariation(s,list(v)) for s,v in zip(model.supports[1:],deltas[1:])]
    # Fit the slash ends between the inner and outer curves of each zero.
    from fontTools.pens.basePen import BasePen
    class Sample(BasePen):
        def __init__(self):
            super().__init__(None); self.paths=[]
        def _moveTo(self,p): self.paths.append([p])
        def _lineTo(self,p): self.paths[-1].append(p)
        def _qCurveToOne(self,c,b):
            a=self.paths[-1][-1]
            for j in range(1,33):
                t=j/32
                self._lineTo(tuple((1-t)**2*x+2*t*(1-t)*y+t*t*z for x,y,z in zip(a,c,b)))

    def crossing(path,slope,intercept):
        xs=[]
        for (x,y),(u,v) in zip(path,path[1:]+path[:1]):
            a=y-slope*x-intercept; b=v-slope*u-intercept
            if (a>0)!=(b>0): xs.append(x+(u-x)*a/(a-b))
        assert len(xs)==2
        return sorted(xs)

    for g in ('zero','zero.tf'):
        bars=[]
        for loc in locs:
            pen=Sample(); f.getGlyphSet(location=loc,normalized=True)[g].draw(pen)
            outer,inner,bar=pen.paths
            shear=.21*loc['ital']
            def unslant(path): return [(x-shear*y,y) for x,y in path]
            outer,inner=unslant(outer),unslant(inner)
            cx,cy=[(min(a)+max(a))/2 for a in zip(*inner)]
            width=max(x for x,y in inner)-min(x for x,y in inner)
            height=max(y for x,y in inner)-min(y for x,y in inner)
            slope=min(1.65,.77*height/width)
            half=(bar[0][1]-bar[3][1])*(.48-.135*loc['wght'])*(1+slope*slope)**.5
            points=[]
            for sign in (1,-1):
                intercept=cy-slope*cx+sign*half
                edges=list(zip(crossing(inner,slope,intercept),crossing(outer,slope,intercept)))
                for a,b in edges[::sign]:
                    x=a+.38*(b-a);y=slope*x+intercept
                    points.append((otRound(x+shear*y),otRound(y)))
            bars.append(GlyphCoordinates(points))
        delta=model.getDeltas(bars)
        z=f['glyf'][g];assert list(z.endPtsOfContours)==[17,33,37]
        for j,p in enumerate(delta[0]): z.coordinates[34+j]=p
        variations=f['gvar'].variations[g]
        for v in variations:
            assert len(v.coordinates)==42
            v.coordinates[34:38]=list(delta[model.supports.index(v.axes)])
    # Rebase both axes to the actual Regular rather than relabeling ExtraLight Condensed.
    instantiateVariableFont(f,{'wght':(200,400,900),'wdth':(80,100,120)},inplace=True,optimize=False)
    # Preserve the slash as an opt-in variant, after pnum/tnum selection.
    from copy import deepcopy
    from fontTools.otlLib.builder import buildLookup, buildSingleSubstSubtable
    from fontTools.ttLib.tables import otTables as ot
    mapping={'zero':'zero.zero','zero.tf':'zero.tf.zero'}
    for base,alt in mapping.items():
        z=f['glyf'][base]; assert z.endPtsOfContours[-2:]==[33,37]
        f['glyf'][alt]=deepcopy(z)
        f['hmtx'][alt]=f['hmtx'][base]
        f['gvar'].variations[alt]=deepcopy(f['gvar'].variations[base])
        for v in f['gvar'].variations[base]:
            assert len(v.coordinates)==42
            del v.coordinates[34:38]  # retain all four phantom points
        z.numberOfContours=2;z.endPtsOfContours.pop()
        z.coordinates=GlyphCoordinates(z.coordinates[:34]);z.flags=z.flags[:34]
        z.recalcBounds(f['glyf'])
    f.setGlyphOrder(list(f['glyf'].glyphOrder))
    t=f['GSUB'].table
    record=ot.FeatureRecord();record.FeatureTag='zero';record.Feature=ot.Feature()
    record.Feature.FeatureParams=None;record.Feature.LookupListIndex=[len(t.LookupList.Lookup)];record.Feature.LookupCount=1
    t.LookupList.Lookup.append(buildLookup([buildSingleSubstSubtable(mapping)]))
    t.LookupList.LookupCount=len(t.LookupList.Lookup)
    assert t.FeatureList.FeatureRecord[-1].FeatureTag<'zero'
    idx=len(t.FeatureList.FeatureRecord);t.FeatureList.FeatureRecord.append(record);t.FeatureList.FeatureCount=idx+1
    for script in t.ScriptList.ScriptRecord:
        for lang in [script.Script.DefaultLangSys]+[r.LangSys for r in script.Script.LangSysRecord]:
            if lang is not None and idx not in lang.FeatureIndex:
                lang.FeatureIndex.append(idx);lang.FeatureCount=len(lang.FeatureIndex)
    install(f)
    install_y(f)
    refine_a(f)
    # Move the design default first, then relabel the normalized width axis.
    # 80 / 100 / 120 now select the previous 80 / 94 / 120 respectively.
    instantiateVariableFont(f,{'wdth':(80,94,120)},inplace=True,optimize=False)
    next(axis for axis in f['fvar'].axes if axis.axisTag=='wdth').defaultValue=100
    f['OS/2'].usWidthClass=5; f['OS/2'].usWeightClass=400
    n=f['name'];n.names=[r for r in n.names if 'hubotsans' not in r.toUnicode().lower().replace(' ','')]
    balance_fives(f)
    for key,value in {1:family,2:'Regular',3:'2.013;UKWN;'+prefix+'-Regular',4:family,5:'Version 2.013',6:prefix+'-Regular',13:'Licensed under the SIL Open Font License, Version 1.1.',14:'https://openfontlicense.org/',16:family,17:'Regular',25:prefix}.items(): n.setName(value,key,3,1,1033)
    f['head'].fontRevision=2.013
    # Right phantom only: keep outlines, component offsets and mark anchors fixed.
    from fontTools.ttLib.tables._f_v_a_r import Axis
    spacing=Axis();spacing.axisTag='SPAC';spacing.minValue=spacing.defaultValue=0;spacing.maxValue=100
    spacing.axisNameID=n.addMultilingualName({'en':'Spacing'},mac=False)
    f['fvar'].axes.append(spacing)
    f['avar'].segments['SPAC']={-1.0:-1.0,0.0:0.0,1.0:1.0}
    for inst in f['fvar'].instances:inst.coordinates['SPAC']=0
    regions=f['GDEF'].table.VarStore.VarRegionList
    for region in regions.Region:
        neutral=ot.VarRegionAxis();neutral.StartCoord=neutral.PeakCoord=neutral.EndCoord=0
        region.VarRegionAxis.append(neutral)
    regions.RegionAxisCount+=1
    for g in f.getGlyphOrder():
        if not f['hmtx'][g][0]:continue
        z=f['glyf'][g]
        count=len(z.components) if z.isComposite() else len(getattr(z,'coordinates',()))
        delta=[None]*count+[(0,0),(100,0),(0,0),(0,0)]
        f['gvar'].variations[g].append(TupleVariation({'SPAC':(0,1,1)},delta))
    widths={80:'Condensed',100:'Normal',120:'Expanded'}
    weights=dict(zip(range(200,901,100),'ExtraLight Light Regular Medium SemiBold Bold ExtraBold Black'.split()))
    for inst in f['fvar'].instances:
        c=inst.coordinates;d=c['wdth'];w=c['wght']
        label=' '.join(filter(None,[widths[d] if d!=100 else '',weights[w] if w!=400 else '','Italic' if c['ital'] else ''])) or 'Regular'
        inst.subfamilyNameID=n.addMultilingualName({'en':label},mac=False) if label!='Regular' else 2
        inst.postscriptNameID=n.addMultilingualName({'en':prefix+'-'+label.replace(' ','')},mac=False) if label!='Regular' else 6
    axes=[]
    for tag,name,labels,default,link in [('wdth','Width',widths,100,None),('wght','Weight',weights,400,700),('ital','Italic',{0:'Roman',1:'Italic'},0,1)]:
        entries=[]
        for value,label in labels.items():
            entry=dict(value=value,name=label,flags=2 if value==default else 0)
            if link and value==default:entry['linkedValue']=link
            entries.append(entry)
        axes.append(dict(tag=tag,name=name,values=entries))
    axes.append(dict(tag='SPAC',name='Spacing',values=[dict(value=0,name='Default',flags=2),dict(value=100,name='Loose')]))
    buildStatTable(f,axes,elidedFallbackName=2,macNames=False)
    n.removeUnusedNames(f)
    install_numeric_colon(f)
    f.save(root/(prefix+'-VF.ttf'))
    f.flavor='woff2'; f.save(root/(prefix+'-VF.woff2'));f.flavor=None
    f=TTFont(root/(prefix+'-VF.ttf'),recalcTimestamp=False)
    regular=instantiateVariableFont(f,dict(wght=400,wdth=100,ital=0,SPAC=0))
    regular['name'].removeNames(nameID=25)
    regular.save(root/(prefix+'-Regular.ttf'))


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Output directory (default: fonts/MediocrisSansHeadline).')
    parser.add_argument('--source', type=Path, help='Alternative HubotSansVF-Regular.ttf input.')
    args = parser.parse_args()
    build(args.output, args.source)


if __name__ == '__main__':
    main()
