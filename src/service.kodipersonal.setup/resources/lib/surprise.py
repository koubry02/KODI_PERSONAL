# -*- coding: utf-8 -*-
# KODI_PERSONAL build: Surprise me.
#
# Picks a random well-rated title you have not watched (IMDb/TMDb 7+, enough
# votes to be trusted) and shows it on one card: Play, Another one, Close.
# Movies play straight away through the normal play path (source rules apply);
# a series opens its seasons. Opened from the Options menu.

import random
from urllib.parse import urlencode

import xbmc
import xbmcgui

TMDBH = 'plugin://plugin.video.themoviedb.helper/'
PROPS = ['title', 'year', 'plot', 'rating', 'playcount', 'genre', 'file', 'uniqueid', 'art']


def _path(**params):
    return TMDBH + '?' + urlencode(params)


class Surprise(object):
    def __init__(self, log, jsonrpc):
        self.log, self.jsonrpc = log, jsonrpc
        self.seen = set()

    def _candidates(self, tmdb_type):
        page = random.randint(1, 10)
        path = _path(info='discover', tmdb_type=tmdb_type, **{
            'vote_average.gte': '7', 'vote_count.gte': '800', 'sort_by': 'popularity.desc',
            'page': str(page)})
        resp = self.jsonrpc('Files.GetDirectory', {
            'directory': path, 'media': 'video', 'properties': PROPS}) or {}
        files = (resp.get('result') or {}).get('files') or []
        return [f for f in files if not f.get('playcount') and f.get('title')
                and self._tmdb_id(f) and self._tmdb_id(f) not in self.seen]

    @staticmethod
    def _tmdb_id(item):
        uid = item.get('uniqueid') or {}
        if uid.get('tmdb'):
            return str(uid['tmdb'])
        file = item.get('file') or ''
        if 'tmdb_id=' in file:
            return file.split('tmdb_id=')[1].split('&')[0]
        return ''

    def open(self):
        kinds = [('movie', 'A movie'), ('tv', 'A series')]
        from resources.lib import ui
        pick = ui.select('Surprise me', [
            {'label': 'A movie', 'line': 'Well rated, not seen yet', 'icon': 'special://skin/extras/icons/film.png'},
            {'label': 'A series', 'line': 'Well rated, not started yet', 'icon': 'special://skin/extras/icons/tv.png'},
        ], layout='side')
        if pick < 0:
            return
        tmdb_type = kinds[pick][0]
        while True:
            items = self._candidates(tmdb_type)
            if not items:
                items = self._candidates(tmdb_type)
            if not items:
                xbmcgui.Dialog().notification('Surprise me', 'Nothing found right now, try again',
                                              xbmcgui.NOTIFICATION_INFO, 3000)
                return
            item = random.choice(items)
            tmdb_id = self._tmdb_id(item)
            self.seen.add(tmdb_id)
            genre = item.get('genre') or []
            meta = '  ·  '.join(x for x in (
                str(item.get('year') or ''),
                '{:.1f}'.format(float(item['rating'])) if item.get('rating') else '',
                ', '.join(genre[:2]) if isinstance(genre, list) else str(genre)) if x)
            from resources.lib import ui
            art = item.get('art') or {}
            pick = ui.card(item['title'], ['Play' if tmdb_type == 'movie' else 'Open', 'Another one', 'Close'],
                           kicker='Surprise me', meta=meta, text=item.get('plot') or '',
                           poster=art.get('poster', ''), fanart=art.get('fanart', ''))
            if pick == 1:
                continue
            if pick == 0:
                self.log('Surprise me: {} ({} {}).'.format(item['title'], tmdb_type, tmdb_id))
                if tmdb_type == 'movie':
                    xbmc.executebuiltin('RunPlugin({})'.format(
                        _path(info='play', tmdb_type='movie', tmdb_id=tmdb_id)))
                else:
                    xbmc.executebuiltin('ActivateWindow(videos,{},return)'.format(
                        _path(info='seasons', tmdb_type='tv', tmdb_id=tmdb_id)))
            return
