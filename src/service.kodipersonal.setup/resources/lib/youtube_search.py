# -*- coding: utf-8 -*-
# KODI_PERSONAL build: YouTube search with filters (Y on the YouTube tab).
#
# Type what to look for, pick what kind (Videos, Live now, Channels,
# Playlists), and for videos how recent. Opens the YouTube add-on's own result
# list (7.x search route with search_type / event_type / publishedAfter), in
# the build's list look. B at any step backs out.

import json
from urllib.parse import urlencode

import xbmc
import xbmcgui

BASE = 'plugin://plugin.video.youtube/kodion/search/query/'
KINDS = (
    ('Videos', 'Everything that matches', {'search_type': 'video'}),
    ('Live now', 'Streams on air right now', {'search_type': 'video', 'event_type': 'live'}),
    ('Channels', 'Creators and channels', {'search_type': 'channel'}),
    ('Playlists', 'Collections and series', {'search_type': 'playlist'}),
)
WHEN = (
    ('Any time', None),
    ('Today', 1),
    ('This week', 7),
    ('This month', 30),
    ('This year', 365),
)


def run(log):
    from resources.lib import ui
    query = xbmcgui.Dialog().input('Search YouTube').strip()
    if not query:
        return
    pick = ui.select('Search YouTube', [{'label': k[0], 'line': k[1]} for k in KINDS],
                     subtitle='"{}"'.format(query), hints=[('a', 'Search'), ('b', 'Back')])
    if pick < 0:
        return
    label, _line, params = KINDS[pick]
    params = dict(params, q=query)
    if pick == 0:
        when = ui.select('How recent', [{'label': w[0]} for w in WHEN],
                         subtitle='{}: "{}"'.format(label, query), hints=[('a', 'Search'), ('b', 'Back')])
        if when < 0:
            return
        days = WHEN[when][1]
        if days:
            params['publishedAfter'] = json.dumps({'days': days})
    path = BASE + '?' + urlencode(params)
    log('YouTube search: {} ({})'.format(label, 'filtered' if 'publishedAfter' in params else 'any time'))
    xbmc.executebuiltin('ActivateWindow(videos,{},return)'.format(path))
