# Gives the interface typeface Arabic and Hebrew letters, which neither Figtree nor
# Inter has: they showed as empty boxes (found 2027-01-02). Arabic is IBM Plex Sans
# Arabic, Hebrew is Noto Sans Hebrew, both OFL, from npm (@fontsource/...).
#   add_scripts.py <folder with the .woff2 files>     CinemaSoft-* -> CinemaWorld-*
# A changed typeface needs new file names (make_fonts.py says why). Japanese, Chinese
# and Korean are left out: they would add 10 MB, and titles are asked in English.
import os
import sys
from fontTools.merge import Merger
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import scale_upem

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..',
                 'src/service.kodipersonal.setup/resources/skinassets/fonts/')


def main(folder):
    for name, weight in (('Light', 400), ('Regular', 500), ('Bold', 600)):
        base = TTFont(D + 'CinemaSoft-%s.ttf' % name)
        have, parts = set(base.getBestCmap()), [D + 'CinemaSoft-%s.ttf' % name]
        for file in ('ibm-plex-sans-arabic-arabic-%d-normal.woff2', 'noto-sans-hebrew-hebrew-%d-normal.woff2'):
            font = TTFont(os.path.join(folder, file % weight))
            font.flavor = None
            for table in font['cmap'].tables:
                table.cmap = {c: g for c, g in table.cmap.items() if c not in have}
            have |= set(font.getBestCmap())
            scale_upem(font, base['head'].unitsPerEm)
            for tag in ('DSIG', 'STAT', 'meta', 'gasp', 'prep', 'cvt ', 'fpgm', 'hdmx', 'VDMX', 'LTSH', 'kern'):
                if tag in font:
                    del font[tag]
            parts.append('/tmp/_part_%s_%s.ttf' % (name, file[:5]))
            font.save(parts[-1])
        m = Merger().merge(parts)
        for table in ('hhea', 'OS/2', 'name', 'post'):      # lines stay as high as they were
            if table == 'hhea':
                for key in ('ascent', 'descent', 'lineGap'):
                    setattr(m['hhea'], key, getattr(base['hhea'], key))
            elif table == 'OS/2':
                for key in ('sTypoAscender', 'sTypoDescender', 'sTypoLineGap', 'usWinAscent', 'usWinDescent', 'usWeightClass'):
                    setattr(m['OS/2'], key, getattr(base['OS/2'], key))
            elif table == 'name':
                m['name'] = base['name']
        m.save(D + 'CinemaWorld-%s.ttf' % name)
        # Kodi places text by the tallest and deepest letter of the whole font: keep the old ones.
        m = TTFont(D + 'CinemaWorld-%s.ttf' % name, recalcBBoxes=False)
        m['head'].yMax, m['head'].yMin = base['head'].yMax, base['head'].yMin
        m.save(D + 'CinemaWorld-%s.ttf' % name)
        print(name, len(have), 'letters,', os.path.getsize(D + 'CinemaWorld-%s.ttf' % name) // 1024, 'kB')


if __name__ == '__main__':
    main(sys.argv[1])
