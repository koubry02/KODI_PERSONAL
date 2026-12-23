# Cuts the three weights of the interface typeface "Cinema Sans" from Figtree
# (OFL). Letters it does not have (Cyrillic, Greek...) come from Inter (OFL).
# Run with the two variable fonts as arguments: make_fonts.py Figtree.ttf Inter.ttf
import os
import sys
from fontTools import subset
from fontTools.merge import Merger
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.varLib import instancer

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..',
                 'src/service.kodipersonal.setup/resources/skinassets/fonts/')


def cut(path, axes, chars=None):
    f = instancer.instantiateVariableFont(TTFont(path), axes)
    op = subset.Options()
    op.layout_features = ['kern', 'mark', 'mkmk', 'ccmp'] if chars is None else []
    op.name_IDs, op.hinting, op.notdef_outline = ['*'], False, True
    s = subset.Subsetter(op)
    s.populate(unicodes=chars if chars is not None else f.getBestCmap().keys())
    s.subset(f)
    return f


def main(figtree, inter):
    for name, weight, spare in (('Light', 410, 400), ('Regular', 500, 460), ('Bold', 640, 610)):
        f = cut(figtree, {'wght': weight})
        have = set(f.getBestCmap())
        g = cut(inter, {'wght': spare, 'opsz': 24}, [c for c in TTFont(inter).getBestCmap() if c not in have])
        scale_upem(g, f['head'].unitsPerEm)
        parts = []
        for i, font in enumerate((f, g)):
            for tag in ('DSIG', 'STAT', 'meta', 'gasp', 'prep', 'GDEF') if i else ('DSIG', 'STAT', 'meta', 'gasp', 'prep'):
                if tag in font:
                    del font[tag]
            parts.append('/tmp/_cinema_%d.ttf' % i)
            font.save(parts[-1])
        ascent, descent, gap = f['hhea'].ascent, f['hhea'].descent, f['hhea'].lineGap
        m = Merger().merge(parts)
        m['hhea'].ascent, m['hhea'].descent, m['hhea'].lineGap = ascent, descent, gap
        os2 = TTFont(parts[0])['OS/2']
        for key in ('sTypoAscender', 'sTypoDescender', 'sTypoLineGap', 'usWinAscent', 'usWinDescent', 'usWeightClass'):
            setattr(m['OS/2'], key, getattr(os2, key))
        for r in list(m['name'].names):
            v = {1: 'Cinema Sans ' + name, 16: 'Cinema Sans', 17: name, 4: 'Cinema Sans ' + name,
                 6: 'CinemaSans-' + name}.get(r.nameID)
            if v:
                m['name'].setName(v, r.nameID, r.platformID, r.platEncID, r.langID)
        # Another typeface needs other file names: Kodi has the old ones open while
        # an update runs, and crashes when they change under it.
        m.save(D + 'CinemaSoft-%s.ttf' % name)
        print(name, len(have), 'letters +', len(g.getBestCmap()), 'from Inter')


if __name__ == '__main__':
    main(*sys.argv[1:3])
