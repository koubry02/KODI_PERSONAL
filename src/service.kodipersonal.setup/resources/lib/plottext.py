# -*- coding: utf-8 -*-
# KODI_PERSONAL build: plots that end with an ellipsis (owner, 2026-12-22).
#
# Kodi cuts a wrapped label at the bottom of its box, mid-sentence, without
# "...". This measures the text in the interface font and cuts it at a word.
# Used by rows.py and, loaded by path, by the TMDb Helper edit in service.py.
# No Kodi imports here.

SIZE, WIDTH = 28, 800           # font_main_plot and the info block, in skin pixels
SAFETY = 1.02
# Letter widths of CinemaSans-Regular in thousandths of the font size.
_ADVANCE = {c: k for k, chars in {
    233: 'ijl\xec\xed\xee\xef\u0129\u012b\u012d\u012f\u0131\u0135\u013a\u013c\u0142',
    238: '\u2018\u2019',
    256: 'I\xcc\xcd\xce\xcf\u0128\u012a\u012c\u012e\u0130',
    259: ' \xa0',
    265: ',.:\xb7',
    266: '!',
    268: '\xa1',
    269: '\xa6',
    273: ';\xb8',
    285: "'",
    289: '\xb9',
    296: '`\xb4',
    325: '|',
    330: 't\u0163\u0167',
    336: '\u013e',
    340: '()[]',
    351: '/\\f',
    360: 'r\u0155\u0157\u0159',
    363: '\u0140',
    384: '\u0165',
    392: '1',
    414: '\u201d',
    415: '\u201c',
    417: '{}',
    420: '\xb2',
    430: '\xb3',
    440: '\xaf',
    442: '\xaa',
    443: '\xb0',
    448: '-',
    454: '"',
    459: '_',
    460: '^',
    466: '\u0133',
    469: '\xba',
    499: '*',
    500: '\u2013',
    512: 's\u015b\u015d\u015f\u0161',
    521: '\u0138',
    526: '?z\xbf\u017a\u017c\u017e',
    535: 'x',
    538: 'k\u0137',
    540: '\xa5',
    547: 'av\xe0\xe1\xe2\xe3\xe4\xe5\u0101\u0103\u0105',
    548: '7y\xfd\xff\u0177',
    552: '\u013f',
    554: 'L\u0139\u013b\u013d',
    555: 'c\xa2\xa7\xe7\u0107\u0109\u010b\u010d',
    559: 'J\u0134',
    566: 'e\xe8\xe9\xea\xeb\u0113\u0115\u0117\u0119\u011b',
    571: '\xf0',
    573: '\xab\xbb',
    576: 'F',
    578: 'n\xa8\xf1\u0144\u0146\u0148\u014b',
    579: 'hu\xf9\xfa\xfb\xfc\u0125\u0127\u0169\u016b\u016d\u016f\u0171\u0173',
    580: '\xb5',
    582: 'o\xf2\xf3\xf4\xf5\xf6\xf8\u014d\u014f\u0151',
    585: '\xb6\u0141',
    591: '5',
    594: '2',
    595: 'E\xc8\xc9\xca\xcb\u0112\u0114\u0116\u0118\u011a',
    596: 'bdpq\xfe\u0111',
    597: 'g\u011d\u011f\u0121\u0123',
    604: '\xa3',
    608: '\xdf',
    609: '8',
    610: '69',
    614: '3',
    622: '#',
    627: '\xde',
    628: 'Z\u0179\u017b\u017d',
    629: 'P',
    631: '0',
    634: '$S\u015a\u015c\u015e\u0160',
    635: '&T\u0162\u0164\u0166',
    640: '4',
    642: 'R\u0154\u0156\u0158',
    648: 'B',
    650: '\xae',
    651: '+<=>~\xac\xb1\xd7\xf7',
    665: 'K\u0136',
    673: 'Y\xdd\u0176\u0178',
    677: 'X',
    685: 'AV\xc0\xc1\xc2\xc3\xc4\xc5\u0100\u0102\u0104',
    699: '\u010f',
    708: 'D\u010e',
    718: '\xa4',
    725: 'U\xd9\xda\xdb\xdc\u0168\u016a\u016c\u016e\u0170\u0172',
    728: 'C\xc7\u0106\u0108\u010a\u010c',
    729: 'H\u0124',
    735: '\xd0\u0110',
    736: 'N\xd1\u0143\u0145\u0147\u014a',
    740: 'G\u011c\u011e\u0120\u0122',
    758: 'O\xd2\xd3\xd4\xd5\xd6\xd8\u014c\u014e\u0150',
    759: 'Q',
    763: '\u0126',
    778: '\xbc',
    795: '\u2026',
    798: 'w\u0175',
    815: '\u0132',
    816: '\xbd',
    858: '\xbe',
    868: 'm',
    889: 'M',
    897: '\xe6',
    901: '\xa9',
    933: '%',
    969: '\u0153',
    978: '@',
    979: 'W\u0174',
    990: '\xc6',
    1000: '\u2014',
    1002: '\u0152'
}.items() for c in chars}


def width(text):
    return sum(_ADVANCE.get(c, 650) for c in text) * SIZE / 1000.0 * SAFETY


def shorten(text, lines):
    """The text as it fits in LINES lines, with an ellipsis when it is cut."""
    words = str(text or '').split()
    done, line = [], ''
    for i, word in enumerate(words):
        longer = (line + ' ' + word).strip()
        if width(longer) <= WIDTH:
            line = longer
            continue
        if len(done) + 1 < lines:
            done.append(line)
            line = word
            continue
        while line and width(line + '\u2026') > WIDTH:
            line = line.rpartition(' ')[0]
        done.append(line.rstrip(' ,;:.-') + '\u2026')
        return ' '.join(done)
    return ' '.join(done + [line]).strip()


def plot_lines(_kind, _tagline):
    """The info block gives every plot two lines, under one line of facts."""
    return 2
