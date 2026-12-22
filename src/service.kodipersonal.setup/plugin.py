# -*- coding: utf-8 -*-
# KODI_PERSONAL build: list source for the rows on every tab.
#
#   ?row=saved&id=<row id>   a row from its copy on disk (resources/lib/rowdraw.py,
#                            the copies are made by resources/lib/rows.py)
#
# Runs once per row: import nothing here that is not needed to draw.
import sys

import xbmcplugin

sys.path.insert(0, __file__.replace('\\', '/').rpartition('/')[0])

if __name__ == '__main__':
    HANDLE = int(sys.argv[1]) if len(sys.argv) > 1 else -1
    PARAMS = dict(p.partition('=')[::2] for p in sys.argv[2][1:].split('&')) if len(sys.argv) > 2 else {}
    if PARAMS.get('row') == 'saved':
        from resources.lib import rowdraw
        ROW, RELOAD = PARAMS.get('id', ''), PARAMS.get('reload', '')
        if '%' in RELOAD or '+' in RELOAD:
            from urllib.parse import unquote_plus
            RELOAD = unquote_plus(RELOAD)
        if not rowdraw.show(HANDLE, ROW, RELOAD):
            from resources.lib import rows
            rows.show(HANDLE, ROW, RELOAD)
    else:
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
