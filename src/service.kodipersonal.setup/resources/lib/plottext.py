# -*- coding: utf-8 -*-
# KODI_PERSONAL build: plots that end with an ellipsis (owner, 2026-12-22).
#
# Kodi cuts a wrapped label at the bottom of its box, mid-sentence, without
# "...". This measures the text in the interface font and cuts it at a word.
# Used by rows.py and, loaded by path, by the TMDb Helper edit in service.py.
# No Kodi imports here.

SIZE, WIDTH = 28, 800           # font_main_plot and the info block, in skin pixels
SAFETY = 1.02
# Letter widths of PlusJakartaSans-Medium in thousandths of the font size.
_ADVANCE = {c: k for k, chars in {
    173: ' \xa0',
    209: '\xec\xed\xee\xef\u0129\u012b\u012d\u012f\u0131',
    237: 'ijl\u0135\u013a\u013c',
    264: 'I\xcc\xcd\xce\xcf\u0128\u012a\u012c\u012e\u0130',
    267: "'",
    299: ',\u2018\u2019',
    306: '\xb9',
    312: '!\xa1',
    317: '.:\xb7',
    323: '()',
    332: '|\xa6',
    337: ';',
    344: '{}\u0142',
    349: '[]',
    350: 'r\u0155\u0157\u0159',
    362: '`\xb4',
    382: '1\xb8',
    384: '\u013e',
    386: 'J\u0134',
    393: '\u0140',
    396: 't\u0163\u0167',
    397: 'f',
    417: '\u0165',
    421: '\xb2',
    429: '"',
    432: '\xb3',
    445: '\xaf',
    452: '\xaa',
    453: '\xb6',
    455: '/\\',
    460: 'z\u017a\u017c\u017e',
    467: '\u201c\u201d',
    469: '\xa8',
    474: '\u0133',
    498: '\xba',
    499: '*',
    500: '\xb0',
    511: 'sx\u015b\u015d\u015f\u0161',
    522: 'T\u0162\u0164\u0166',
    527: '?\xbf',
    531: '\xa7',
    532: '-',
    533: 'v',
    535: 'L\u0139\u013b\u013d\u013f',
    548: '7',
    553: 'y\xfd\xff\u0177',
    558: 'k\u0137\u0138',
    575: 'a\xe0\xe1\xe2\xe3\xe4\xe5\u0101\u0103\u0105',
    580: 'Zhnu\xb5\xf1\xf9\xfa\xfb\xfc\u0125\u0127\u0144\u0146\u0148\u0169\u016b\u016d\u016f\u0171\u0173\u0179\u017b\u017d',
    583: 'F',
    585: '\xab\xbb',
    590: '\xa4',
    597: '\u2013',
    599: '269',
    600: '\u014b',
    603: 'c\xa2\xe7\u0107\u0109\u010b\u010d',
    606: 'E\xc8\xc9\xca\xcb\u0112\u0114\u0116\u0118\u011a',
    610: '3\u0141',
    614: 'e\xe8\xe9\xea\xeb\u0113\u0115\u0117\u0119\u011b',
    616: '5\xdf',
    618: 'X',
    620: '_',
    624: '+<=>^~\xac\xb1\xd7\xf7',
    629: '8',
    635: 'Y\xa5\xdd\u0176\u0178',
    638: '4',
    640: '\xde',
    645: 'P',
    646: '$S\u015a\u015c\u015e\u0160',
    648: 'R\u0154\u0156\u0158',
    650: '\xa3\u0132',
    653: '\xae',
    654: 'o\xf0\xf2\xf3\xf4\xf5\xf6\xf8\u014d\u014f\u0151',
    659: 'g\u011d\u011f\u0121\u0123',
    662: 'K\u0136',
    667: 'V',
    669: 'bdpq\xfe\u0111',
    672: 'A\xc0\xc1\xc2\xc3\xc4\xc5\u0100\u0102\u0104',
    692: 'B',
    706: 'U\xd9\xda\xdb\xdc\u0168\u016a\u016c\u016e\u0170\u0172',
    717: '\u2026',
    724: '0',
    735: 'H\u0124\u0126',
    738: 'N\xd1\u0143\u0145\u0147\u014a',
    741: 'D\xd0\u010e\u0110',
    754: '&',
    779: 'C\xc7\u0106\u0108\u010a\u010c',
    816: '\u010f',
    817: 'G\u011c\u011e\u0120\u0122',
    826: 'w\u0175',
    832: '#',
    843: '\xbd',
    855: 'M',
    878: 'OQ\xd2\xd3\xd4\xd5\xd6\xd8\u014c\u014e\u0150',
    888: '\xbc',
    909: '\xa9',
    913: 'm',
    927: '\u2014',
    928: '@',
    972: '\xbe',
    978: '\xe6',
    987: '\xc6',
    996: 'W\u0174',
    998: '%',
    1075: '\u0153',
    1248: '\u0152'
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


def plot_lines(kind, tagline):
    """The info block gives a plot two lines, one when a line stands above it."""
    return 1 if kind == 'episode' or tagline else 2
