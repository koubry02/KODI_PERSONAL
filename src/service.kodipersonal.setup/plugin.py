# -*- coding: utf-8 -*-
# KODI_PERSONAL build: list source for the rows on every tab.
#
#   ?row=saved&id=<row id>   a row from its copy on disk (resources/lib/rows.py)

import os
import sys
from urllib.parse import parse_qsl

import xbmcplugin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == '__main__':
    HANDLE = int(sys.argv[1]) if len(sys.argv) > 1 else -1
    PARAMS = dict(parse_qsl(sys.argv[2][1:])) if len(sys.argv) > 2 else {}
    if PARAMS.get('row') == 'saved':
        from resources.lib import rows
        rows.show(HANDLE, PARAMS.get('id', ''), PARAMS.get('reload', ''))
    else:
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
