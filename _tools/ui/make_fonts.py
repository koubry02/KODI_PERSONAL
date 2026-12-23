# Cuts the three weights of the interface typeface from Inter (OFL): put the variable font next to this file as I.ttf.
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools import subset
import os; D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','')+'src/service.kodipersonal.setup/resources/skinassets/fonts/'
for n,w,o in (('Light',380,26),('Regular',460,22),('Bold',610,26)):
    f=instancer.instantiateVariableFont(TTFont('I.ttf'),{'wght':w,'opsz':o})
    for r in list(f['name'].names):
        v={1:'Cinema Sans '+n,16:'Cinema Sans',17:n,4:'Cinema Sans '+n,6:'CinemaSans-'+n}.get(r.nameID)
        if v: f['name'].setName(v,r.nameID,r.platformID,r.platEncID,r.langID)
    op=subset.Options(); op.layout_features=['kern','mark','mkmk','ccmp']; op.name_IDs=['*']; op.hinting=False; op.notdef_outline=True
    s=subset.Subsetter(op); s.populate(unicodes=f.getBestCmap().keys()); s.subset(f); f.save(D+'CinemaSans-%s.ttf'%n)
