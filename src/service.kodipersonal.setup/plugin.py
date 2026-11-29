# -*- coding: utf-8 -*-
# KODI_PERSONAL build: list source for rows the build makes itself.
#
#   ?row=surprise&type=movie|tv   20 well-rated titles you have not watched,
#                                 drawn at random each time the row loads
#                                 (the "Surprise me" row on Discover). Items
#                                 are TMDb Helper's own, so A opens the usual
#                                 details page and Play uses the source rules.

import random
import sys
from urllib.parse import parse_qsl, urlencode

import xbmc
import xbmcgui
import xbmcplugin

HANDLE = int(sys.argv[1]) if len(sys.argv) > 1 else -1
PARAMS = dict(parse_qsl(sys.argv[2][1:])) if len(sys.argv) > 2 else {}
TMDBH = 'plugin://plugin.video.themoviedb.helper/'
PROPS = ['title', 'year', 'plot', 'rating', 'playcount', 'genre', 'file', 'art', 'uniqueid',
         'mpaa', 'runtime', 'premiered', 'tagline']


def _rpc(method, params):
    import json
    req = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(req)))
    except Exception:
        return {}


def surprise_row(tmdb_type):
    pages = random.sample(range(1, 16), 2)
    files = []
    for page in pages:
        path = TMDBH + '?' + urlencode({
            'info': 'discover', 'tmdb_type': tmdb_type, 'vote_average.gte': '7',
            'vote_count.gte': '800', 'sort_by': 'popularity.desc', 'page': str(page),
            'labelformatting': 'false', 'widget': 'true'})
        resp = _rpc('Files.GetDirectory', {'directory': path, 'media': 'video', 'properties': PROPS})
        files += (resp.get('result') or {}).get('files') or []
    seen, items = set(), []
    for f in files:
        if f.get('playcount') or not f.get('title') or f.get('file') in seen:
            continue
        if 'nextpage' in (f.get('file') or '') or f.get('label', '').lower().startswith('next'):
            continue
        seen.add(f['file'])
        items.append(f)
    random.shuffle(items)
    for f in items[:20]:
        li = xbmcgui.ListItem(f['title'])
        tag = li.getVideoInfoTag()
        tag.setMediaType('movie' if tmdb_type == 'movie' else 'tvshow')
        tag.setTitle(f['title'])
        tag.setPlot(f.get('plot') or '')
        if f.get('tagline'):
            tag.setTagLine(f['tagline'])
        if f.get('year'):
            tag.setYear(int(f['year']))
        if f.get('rating'):
            tag.setRating(float(f['rating']))
        if f.get('mpaa'):
            tag.setMpaa(f['mpaa'])
        if f.get('premiered'):
            tag.setPremiered(f['premiered'])
        if f.get('genre'):
            tag.setGenres(f['genre'] if isinstance(f['genre'], list) else [f['genre']])
        if f.get('uniqueid'):
            tag.setUniqueIDs({k: str(v) for k, v in f['uniqueid'].items()}, 'tmdb')
        li.setArt(f.get('art') or {})
        is_folder = f.get('filetype') == 'directory'
        xbmcplugin.addDirectoryItem(HANDLE, f['file'], li, isFolder=is_folder)
    xbmcplugin.setContent(HANDLE, 'movies' if tmdb_type == 'movie' else 'tvshows')
    xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)


if __name__ == '__main__':
    if PARAMS.get('row') == 'surprise':
        surprise_row('tv' if PARAMS.get('type') == 'tv' else 'movie')
    else:
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
