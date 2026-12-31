"""Conventional descending y and original square-tail alternates."""
from copy import deepcopy
from itertools import product
from fontTools.misc.roundTools import otRound
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.varLib.models import VariationModel
try:
    from .four import register
except ImportError:  # Allow running this file directly.
    from four import register


def refine_a(f):
    # Contract the left shoulder about its crown, in unslanted space.
    # Move each terminal handle with its endpoint; leave right stem tangents fixed.
    g='a.ss01';z=f['glyf'][g];variations=f['gvar'].variations[g]
    assert list(z.endPtsOfContours)==[40]
    locs=[dict(wght=w,wdth=d,ital=i) for w,d,i in product([0,-1,1],[0,-1,1],[0,1])]
    model=VariationModel(locs,axisOrder=['wdth','wght','ital']);samples=[]
    for loc in locs:
        w,d=loc['wght'],loc['wdth']
        shift={-1:(9,11,9),0:(15,18,18),1:(18,22,23)}[d][w+1]
        crown=round(shift*.36)
        offsets={21:.18*crown,22:crown,23:.68*shift,24:shift,25:shift,
                 26:shift,27:shift,28:.64*shift,29:crown,30:.62*crown,31:.16*crown}
        samples.append(GlyphCoordinates([(otRound(offsets.get(j,0)),0) for j in range(41)]))
    deltas=model.getDeltas(samples);z.coordinates+=deltas[0]
    for v in variations:
        delta=deltas[model.supports.index(v.axes)]
        for j,(dx,_) in enumerate(delta):
            if dx:
                x,y=v.coordinates[j];v.coordinates[j]=(x+dx,y)
    z.recalcBounds(f['glyf']);f['hmtx'][g]=(f['hmtx'][g][0],z.xMin)
    for name in f.getGlyphOrder():
        comp=f['glyf'][name]
        if comp.isComposite() and g in comp.getComponentNames(f['glyf']):
            comp.recalcBounds(f['glyf'])
            f['hmtx'][name]=(f['hmtx'][name][0],comp.xMin)


def outline(p,loc):
    shear=.21*loc['ital']
    def x(j):return p[j][0]-shear*p[j][1]
    h=p[3][1]; bottom=p[16][1]; top=p[0][1]
    left=x(3);right=x(10);center=(left+right)/2
    stem=x(10)-x(9);w=loc['wght'];d=loc['wdth']
    # The right stroke runs through the baseline and into a tangent curve.
    join={-1:12,0:10,1:48}[w]+max(d,0)*max(w,0)*13
    apex=p[6][1]+max(w,0)*13-max(-w,0)*(31-12*max(-d,0))
    mid=center+.016*(right-left)+max(w,0)*.012*(right-left)
    gap=max(4,x(7)-x(6))
    meet=center-.49*stem+.012*(right-left)
    slope=(right-meet-stem)/(h-join)
    end={-1:-65,0:-43,1:0}[w]
    outer=right-slope*(h-end)
    turn=x(0);start=turn+.32*(meet-turn)
    finish=turn+.36*(outer-turn)
    inner=[(turn,top),(start,top),(start+.51*(meet-start),top),(meet-slope*.48*(join-top),join-.48*(join-top)),(meet,join)]
    arms=[(left,h),(x(4),h),(mid-gap,apex),(mid,apex),(x(9),h),(right,h)]
    tail=[(outer,end),(outer-slope*.42*(end-bottom),end-.42*(end-bottom)),(finish+.68*(outer-finish),bottom+.16*(end-bottom)),(finish+.32*(outer-finish),bottom),(finish,bottom),(turn,bottom)]
    return GlyphCoordinates([(otRound(a+shear*b),otRound(b)) for a,b in inner+arms+tail])


def copy_layout(f,mapping):
    for table in ['GlyphClassDef','MarkAttachClassDef']:
        cd=getattr(f['GDEF'].table,table,None)
        if cd:cd.classDefs.update({v:cd.classDefs[k] for k,v in mapping.items() if k in cd.classDefs})
    for lookup in f['GPOS'].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            s=getattr(sub,'ExtSubTable',sub)
            if hasattr(s,'BaseCoverage'):
                cov=s.BaseCoverage.glyphs;arr=s.BaseArray
                for src,dst in mapping.items():
                    if src in cov:
                        arr.BaseRecord.append(deepcopy(arr.BaseRecord[cov.index(src)]));cov.append(dst)
                arr.BaseCount=len(cov)
            if not hasattr(s,'PairSet') and not hasattr(s,'ClassDef1'):continue
            cov=s.Coverage.glyphs
            if s.Format==2:
                for cd in [s.ClassDef1,s.ClassDef2]:
                    cd.classDefs.update({v:cd.classDefs[k] for k,v in mapping.items() if k in cd.classDefs})
                cov.extend(v for k,v in mapping.items() if k in cov)
            else:
                for pair in s.PairSet:
                    for rec in list(pair.PairValueRecord):
                        if rec.SecondGlyph in mapping:
                            new=deepcopy(rec);new.SecondGlyph=mapping[rec.SecondGlyph];pair.PairValueRecord.append(new)
                    pair.PairValueRecord.sort(key=lambda r:f.getGlyphID(r.SecondGlyph));pair.PairValueCount=len(pair.PairValueRecord)
                for src,dst in mapping.items():
                    if src in cov:s.PairSet.append(deepcopy(s.PairSet[cov.index(src)]));cov.append(dst)
                s.PairSetCount=len(s.PairSet)


def install_y(f):
    glyf=f['glyf'];var=f['gvar'].variations
    bases=['y']+[g for g in f.getGlyphOrder() if glyf[g].isComposite() and 'y' in glyf[g].getComponentNames(glyf)]
    mapping={g:g+'.ss07' for g in bases}
    for g,alt in mapping.items():
        glyf[alt]=deepcopy(glyf[g]);var[alt]=deepcopy(var[g]);f['hmtx'][alt]=f['hmtx'][g]
        for c in getattr(glyf[alt],'components',[]):
            if c.glyphName=='y':c.glyphName=mapping['y']
    f.setGlyphOrder(list(glyf.glyphOrder))
    locs=[dict(wght=w,wdth=d,ital=i) for w,d,i in product([0,-1,1],[0,-1,1],[0,1])]
    model=VariationModel(locs,axisOrder=['wdth','wght','ital']);samples=[]
    for loc in locs:
        pen=RecordingPen();f.getGlyphSet(location=loc,normalized=True)['y'].draw(pen)
        samples.append(outline([pt for _,points in pen.value for pt in points],loc))
    deltas=model.getDeltas(samples);pts=deltas[0]
    pen=TTGlyphPen(None);pen.moveTo(pts[0]);pen.lineTo(pts[1]);pen.qCurveTo(*pts[2:5])
    for pt in pts[5:12]:pen.lineTo(pt)
    pen.qCurveTo(*pts[12:16]);pen.lineTo(pts[16]);pen.closePath()
    z=glyf['y']=pen.glyph();z.recalcBounds(glyf);f['hmtx']['y']=(f['hmtx']['y'][0],z.xMin)
    for v in var['y']:v.coordinates=list(deltas[model.supports.index(v.axes)])+v.coordinates[-4:]
    copy_layout(f,mapping);register(f,mapping,'ss07','Square-tail y')
