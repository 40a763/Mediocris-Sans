"""Low-crossbar figure four. Apply to a Regular-centered VF."""
from copy import deepcopy
from itertools import product
from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import buildLookup,buildSingleSubstSubtable
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.models import VariationModel


def outline(pts,loc):
    w,d=loc['wght'],loc['wdth']
    shear=(pts[10][0]-pts[11][0])/pts[10][1]
    def x(j):return pts[j][0]-shear*pts[j][1]
    h=pts[1][1]; l=x(7);r=x(6)
    narrow=max(-d,0); heavy=max(w,0)
    stem=(x(11)-x(12))*(1-.045*narrow-.026*heavy)
    center=(x(11)+x(12))/2+heavy*(6+4*narrow)
    bottom={-1:162,0:143,1:129}[w]
    bar=(pts[5][1]-pts[6][1])*(.96-.028*narrow-.022*heavy)
    y=bottom+bar
    a=center-stem/2;b=a+stem
    shoulder=y+bar*(.05+.11*max(w,0))
    # Shallow flat at the apex stops the acute join from filling in.
    cap={-1:32,0:68,1:151}[w]
    tip=h-cap;flat=stem*(.06-.025*heavy)
    slope=(a-l-stem*.55)/(h-shoulder)
    diag=stem*(.85-.095*heavy+.04*max(-w,0))
    top=a-flat+slope*cap-diag*(1+slope*slope)**.5
    inner=l+(top-l)*(y-shoulder)/(h-shoulder)+diag*(1+slope*slope)**.5
    outer=[(a,0),(a,bottom),(l,bottom),(l,shoulder),(top,h),(b,h),(b,y),(r,y),(r,bottom),(b,bottom),(b,0)]
    counter=[(inner,y),(a,y),(a,tip),(a-flat,tip)]
    return GlyphCoordinates([(otRound(u+v*shear),otRound(v)) for u,v in outer+counter])


def seven(pts,loc):
    w,d=loc['wght'],loc['wdth']
    h=pts[5][1]; shear=(pts[5][0]-pts[4][0])/(h-pts[4][1])
    def x(j):return pts[j][0]-shear*pts[j][1]
    # Preserve the left bearing and outer corner; share extra diagonal
    # thickness between both edges at the baseline and ease it at the join.
    width=x(8)-x(9)
    narrow=max(-d,0); light=max(-w,0); heavy=max(w,0)
    extra=width*(.058+.048*narrow-.028*heavy-.046*light)
    y=h-(h-pts[1][1])*(1.035+.035*narrow-.025*light)
    shoulder=pts[7][1]+y-pts[1][1]
    join=pts[0][1]+y-pts[1][1]
    points=[(x(0)-extra*.72,join),(x(1)-extra*.72,y),(x(5),y),
            (x(5),h),(x(6),h),(x(7),shoulder),
            (x(8)+extra*.45,0),(x(9)-extra*.55,0)]
    return GlyphCoordinates([(otRound(a+b*shear),otRound(b)) for a,b in points])

def install(f):
    alternate(f,'four','ss05','Open Four',outline)
    alternate(f,'seven','ss06','Seven with Left Stem',seven)

def alternate(f,base,tag,label,draw):
    locations=[dict(wght=w,wdth=d,ital=i) for w,d,i in product([0,-1,1],[0,-1,1],[0,1])]
    model=VariationModel(locations,axisOrder=['wdth','wght','ital'])
    mapping={g:g+'.'+tag for g in (base,base+'.tf')}
    for g,alt in mapping.items():
        samples=[]
        for loc in locations:
            pen=RecordingPen();f.getGlyphSet(location=loc,normalized=True)[g].draw(pen)
            samples.append(draw([pt for _,points in pen.value for pt in points],loc))
        f['glyf'][alt]=deepcopy(f['glyf'][g]); f['hmtx'][alt]=f['hmtx'][g]
        f['gvar'].variations[alt]=deepcopy(f['gvar'].variations[g])
        deltas=model.getDeltas(samples)
        pen=TTGlyphPen(None)
        for contour in ([deltas[0][:11],deltas[0][11:]] if base=='four' else [deltas[0]]):
            pen.moveTo(contour[0])
            for p in contour[1:]:pen.lineTo(p)
            pen.closePath()
        z=f['glyf'][g]=pen.glyph();z.recalcBounds(f['glyf'])
        f['hmtx'][g]=(f['hmtx'][g][0],z.xMin)
        for v in f['gvar'].variations[g]:
            v.coordinates=list(deltas[model.supports.index(v.axes)])+v.coordinates[-4:]
    f.setGlyphOrder(list(f['glyf'].glyphOrder))
    register(f,mapping,tag,label)

def register(f,mapping,tag,label):
    t=f['GSUB'].table;ll=t.LookupList;fl=t.FeatureList
    for base,alt in mapping.items():ll.Lookup[0].SubTable[0].alternates.setdefault(base,[]).insert(0,alt)
    rec=ot.FeatureRecord();rec.FeatureTag=tag;rec.Feature=ot.Feature()
    params=ot.FeatureParamsStylisticSet();params.Version=0
    params.UINameID=f['name'].addMultilingualName({'en':label},mac=False)
    rec.Feature.FeatureParams=params;rec.Feature.LookupListIndex=[len(ll.Lookup)];rec.Feature.LookupCount=1
    ll.Lookup.append(buildLookup([buildSingleSubstSubtable(mapping)]));ll.LookupCount=len(ll.Lookup)
    idx=next(j for j,r in enumerate(fl.FeatureRecord) if r.FeatureTag>tag)
    fl.FeatureRecord.insert(idx,rec);fl.FeatureCount=len(fl.FeatureRecord)
    seen=set()
    for script in t.ScriptList.ScriptRecord:
        for lang in [script.Script.DefaultLangSys]+[r.LangSys for r in script.Script.LangSysRecord]:
            if lang is None or id(lang) in seen:continue
            seen.add(id(lang));lang.FeatureIndex=sorted([j+(j>=idx) for j in lang.FeatureIndex]+[idx])
            if idx<=lang.ReqFeatureIndex<65535:lang.ReqFeatureIndex+=1
            lang.FeatureCount=len(lang.FeatureIndex)
