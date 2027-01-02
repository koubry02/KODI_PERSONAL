# -*- coding: utf-8 -*-
# Lune: Play goes straight to the player (owner, 2027-01-02: "do them all").
#
# Every card's address is TMDb Helper's (?info=play&tmdb_id=...). To play it, that
# add-on loads itself, looks the title up, goes through its list of players, and
# waits two full seconds before it hands over. Our edit at its door (plugin.py,
# BRANDING_TEXT in service.py) asks go() first: the address is answered with
# Jacktook's own, which looks up the names itself (_kp_ask) with what it needs to
# load for the player anyway.
#
# Anything unusual goes the old way: no number, no episode, a player asked for by
# name, the setup service not running (Home property kodipersonal.straight), or
# kp_way=old, which Jacktook adds when it could not find the title.
#
# Runs inside TMDb Helper's own Python, before anything of it: keep it small.
import json
from urllib.parse import parse_qsl, urlencode

JACKTOOK = 'plugin://plugin.video.jacktook/?'
UNUSUAL = ('kp_way', 'player', 'mode', 'ignore_default', 'islocal', 'virtual_season', 'virtual_episode', 'strm_folder')


def address(query):
    """Jacktook's address for a ?info=play&... one, or None."""
    asked = dict(parse_qsl(query.lstrip('?').split('&&')[0]))
    if asked.get('info') != 'play' or any(asked.get(k) for k in UNUSUAL):
        return None
    number, kind = asked.get('tmdb_id', ''), asked.get('tmdb_type')
    if not number.isdigit() or kind not in ('movie', 'tv'):
        return None
    out = {'action': 'search', 'mode': 'movies' if kind == 'movie' else 'tv', 'rescrape': 'True', 'kp_ask': '1',
           'query': '', 'ids': json.dumps({'tmdb_id': number})}
    if kind == 'tv':
        season, episode = asked.get('season', ''), asked.get('episode', '')
        if not season.isdigit() or not episode.isdigit():
            return None
        out['tv_data'] = json.dumps({'name': '', 'episode': episode, 'season': season})
    return JACKTOOK + urlencode(out)


def go(argv):
    """True when the title is on its way."""
    handle = int(argv[1])
    if handle < 0:
        return False
    url = address(argv[2])
    if not url:
        return False
    from xbmcgui import ListItem, Window
    if Window(10000).getProperty('kodipersonal.straight') != '1':
        return False
    from xbmcplugin import setResolvedUrl
    setResolvedUrl(handle, True, ListItem(path=url, offscreen=True))
    return True
