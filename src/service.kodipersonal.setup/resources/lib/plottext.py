# -*- coding: utf-8 -*-
# KODI_PERSONAL build: plots that end with an ellipsis (owner, 2026-12-22).
#
# Kodi cuts a wrapped label at the bottom of its box, mid-sentence, without
# "...". This measures the text in the interface font and cuts it at a word.
# Used by rows.py and, loaded by path, by the TMDb Helper edit in service.py.
# No Kodi imports here.

SIZE, WIDTH = 28, 800           # font_main_plot and the info block, in skin pixels
SAFETY = 1.02
# Letter widths of CinemaSoft-Regular in thousandths of the font size.
_ADVANCE = {c: k for k, chars in {
    191: '\u2018\u2019',
    212: "'",
    219: '.',
    220: '\xb8',
    227: 'l\u013a\u013c\u013e',
    229: '\u0129\u012d',
    233: '`\xb4',
    235: ',',
    240: 'i\xec\xed\xee\xef\u012b\u012f\u0131',
    244: ' \xa0',
    252: '\u0128\u012c',
    256: '\xb7',
    257: '|',
    264: '\u0135',
    266: ':',
    271: ';',
    275: 'j',
    276: 'I\xcc\xcd\xce\u012a\u012e\u0130',
    280: '\xa6',
    281: '\xb9',
    283: '\xcf\u0142',
    296: '\xa1',
    300: '\xaf',
    302: '!',
    328: '\u0163\u0167',
    329: '[]',
    333: '\xaa',
    345: '"',
    349: 'r\u0155\u0157\u0159',
    353: '\u201c\u201d',
    354: '\xb3',
    360: '()\u0140',
    363: '\xb2',
    364: '\xba',
    371: '\xb0',
    376: 'f',
    384: 't',
    388: '{}',
    393: '\u0165',
    401: '/\\',
    414: '-',
    416: '1',
    437: '_',
    452: '\xa8',
    465: '\xbf',
    466: 's',
    473: '\u015b\u015d\u015f\u0161',
    483: '*',
    488: 'z\u017a\u017c\u017e',
    492: 'x',
    500: 'k\u0137',
    506: '?',
    514: '\xe0\xe1\xe2\xe3\xe4\xe5\u0101\u0103\u0105',
    515: '\u0133',
    516: 'a',
    517: '\u0138',
    524: 'L\u0139\u013b\u013d\u0141',
    525: 'J\u0134',
    530: 'v',
    537: '\xa2',
    540: 'y\xfd\xff\u0177',
    542: '7c\xe7\u0107\u0109\u010b\u010d',
    546: 'F',
    547: '3',
    548: 'e',
    549: '\u013f',
    550: '\xe8\xe9\xea\xeb\u0113\u0117\u0119\u011b\u2013',
    557: '\xb6',
    558: '\xa5\xa7',
    559: '^',
    561: '$Thnu\xb5\xf1\xf9\xfa\xfb\xfc\u0115\u0125\u0127\u0144\u0146\u0148\u014b\u0164\u016b\u016d\u016f\u0171\u0173',
    564: '2',
    567: '\xa4',
    569: '69',
    570: '\xdf',
    573: '\xab\xbb',
    574: '\u0169',
    576: '5\u014f',
    579: '\xf8',
    580: 'o\xf2\xf3\xf4\xf5\xf6\u014d\u0151',
    581: 'q\xf0',
    582: '\xa3',
    586: 'P',
    588: 'd\u010f\u0111',
    589: 'b\xfe',
    591: 'Eg\xc8\xc9\xca\xcb\u0112\u0116\u0118\u011a\u011d\u011f\u0121\u0123',
    592: '\xde',
    593: '\u0114',
    594: 'p',
    595: '~',
    611: 'B',
    612: 'S\u015a\u015c\u015e\u0160',
    614: '8',
    616: 'Y\xdd\u0176\u0178',
    621: '\xae',
    624: '4',
    625: 'K\u0136',
    626: '+<=>\xac\xb1\xd7\xf7',
    629: '#',
    631: 'R\u0154\u0156\u0158\u0162\u0166',
    632: 'X',
    638: 'Z\u0179\u017b\u017d',
    640: '\u2026',
    643: '0',
    645: '&',
    687: 'A\xc0\xc1\xc2\xc3\xc4\xc5\u0100\u0102\u0104',
    691: 'D\u010e',
    701: 'V',
    706: 'U\xd9\xda\xdb\xdc\u016a\u016c\u016e\u0170\u0172',
    720: '\u0168',
    722: 'C\xc7\u0106\u0108\u010a\u010c',
    750: '\xd0\u0110',
    751: 'H\u0124\u0126',
    756: 'G\u011c\u011e\u0120\u0122\u014e',
    774: 'N\xd1\u0143\u0145\u0147\u014a',
    779: 'O\xd2\xd3\xd4\xd5\xd6\u014c\u0150',
    782: 'Q',
    785: '\xd8',
    793: '%',
    798: 'w\u0175',
    801: '\u0132',
    809: '\xa9',
    831: '\xbc',
    849: 'M',
    857: 'm',
    863: '\xbd',
    877: '\xe6',
    904: '\xbe',
    967: 'W\u0174',
    989: '\u0153',
    990: '@',
    1006: '\xc6',
    1100: '\u2014',
    1127: '\u0152'
}.items() for c in chars}


def width(text):
    return sum(_ADVANCE.get(c, 650) for c in text) * SIZE / 1000.0 * SAFETY


def shorten(text, lines, room=None):
    """The text as it fits in LINES lines, with an ellipsis when it is cut."""
    room = room or WIDTH
    words = str(text or '').split()
    done, line = [], ''
    for i, word in enumerate(words):
        longer = (line + ' ' + word).strip()
        if width(longer) <= room:
            line = longer
            continue
        if len(done) + 1 < lines:
            done.append(line)
            line = word
            continue
        while line and width(line + '\u2026') > room:
            line = line.rpartition(' ')[0]
        done.append(line.rstrip(' ,;:.-') + '\u2026')
        return ' '.join(done)
    return ' '.join(done + [line]).strip()


def plot_lines(_kind, _tagline):
    """The info block gives every plot two lines, under one line of facts."""
    return 2
