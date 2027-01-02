# -*- coding: utf-8 -*-
# KODI_PERSONAL build: Surprise me.
#
# One title you have not watched, on one card: Play, Another one, Close. It comes
# from today's picks (taste.py: your history on Trakt, weighed). With "Anything
# goes" ticked, or when nothing is known yet, it is any well rated title.
# Movies play straight away through the normal play path (source rules apply);
# a series opens its seasons. Opened from the Options menu.

import random
from urllib.parse import urlencode

import xbmc
import xbmcaddon

from resources.lib import ratings
from resources.lib.note import note

TMDBH = 'plugin://plugin.video.themoviedb.helper/'
PROPS = ['title', 'year', 'plot', 'rating', 'playcount', 'genre', 'file', 'uniqueid', 'art']
ANY = 'surprise_any'


def _path(**params):
    return TMDBH + '?' + urlencode(params)


def _own(name, value=None):
    addon = xbmcaddon.Addon('service.kodipersonal.setup')
    if value is None:
        return addon.getSetting(name)
    addon.setSetting(name, value)


class Surprise(object):
    def __init__(self, log, jsonrpc):
        self.log, self.jsonrpc = log, jsonrpc
        self.seen = set()

    # ---- your taste ---------------------------------------------------------

    def _yours(self, tmdb_type):
        """[(item, why, how much)] of today's picks, best first."""
        from resources.lib import taste
        for again in (False, True):             # all of them seen just now: think again
            try:
                files = taste.picks('movie' if tmdb_type == 'movie' else 'show', self.log, fresh=again)
            except Exception as exc:
                self.log('Surprise me: no picks ({!r}).'.format(exc), xbmc.LOGWARNING)
                return []
            known = self._known()
            left = [(f, 'Because you watched {}'.format(f['why']) if f.get('why') else 'Picked for you', 1 / (1 + n * .12))
                    for n, f in enumerate(files)
                    if ratings.title_key(f) not in known and self._tmdb_id(f) not in self.seen]
            if left or not files:
                break
        return left

    @staticmethod
    def _known():
        """Watched or saved since the picks were made."""
        from resources.lib import hearts, history
        return set(hearts.listed()) | {m.get('key') for m in history.waiting() if m.get('on')}

    # ---- anything -----------------------------------------------------------

    def _list(self, path):
        resp = self.jsonrpc('Files.GetDirectory', {
            'directory': path, 'media': 'video', 'properties': PROPS}) or {}
        return [f for f in (resp.get('result') or {}).get('files') or [] if f.get('title')]

    def _candidates(self, tmdb_type):
        found = self._list(_path(info='discover', tmdb_type=tmdb_type, **{
            'vote_average.gte': '7.3', 'vote_count.gte': '2500', 'sort_by': 'popularity.desc',
            'page': str(random.randint(1, 15))}))
        known = self._known()
        return [(f, 'Surprise me', 1) for f in found
                if not f.get('playcount') and self._tmdb_id(f) and self._tmdb_id(f) not in self.seen
                and ratings.title_key(f) not in known]

    @staticmethod
    def _tmdb_id(item):
        uid = item.get('uniqueid') or {}
        if uid.get('tmdb'):
            return str(uid['tmdb'])
        file = item.get('file') or ''
        if 'tmdb_id=' in file:
            return file.split('tmdb_id=')[1].split('&')[0]
        return ''

    def _pool(self, tmdb_type):
        xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
        try:
            pool = [] if _own(ANY) == 'true' else self._yours(tmdb_type)
            return pool or self._candidates(tmdb_type) or self._candidates(tmdb_type)
        finally:
            xbmc.executebuiltin('Dialog.Close(busydialognocancel,true)')

    def _told(self, item):
        from resources.lib import taste
        try:
            taste.shown([ratings.title_key(item)])
        except OSError as exc:
            self.log('Surprise me: not remembered ({}).'.format(exc), xbmc.LOGWARNING)

    # ---- the card -----------------------------------------------------------

    def _menu(self):
        from resources.lib import ui

        def look():
            return [{'label': 'A movie', 'icon': 'kp/i/film.png'},
                    {'label': 'A series', 'icon': 'kp/i/tv.png'},
                    {'label': 'Anything goes', 'icon': 'kp/i/question.png', 'toggle': True,
                     'value': 'On' if _own(ANY) == 'true' else 'Off'}]

        def stay(pick):
            if pick != 2:
                return None
            _own(ANY, 'false' if _own(ANY) == 'true' else 'true')
            return look()
        pick = ui.select('Surprise me', look(), layout='side', stay=stay)
        return {0: 'movie', 1: 'tv'}.get(pick)

    def open(self):
        from resources.lib import ui
        tmdb_type = self._menu()
        if not tmdb_type:
            return
        pool = []
        while True:
            pool = [p for p in pool if self._tmdb_id(p[0]) not in self.seen] or self._pool(tmdb_type)
            if not pool:
                note('Nothing found right now', 'Try again in a moment', 'surprise', 3000)
                return
            item, why, _much = random.choices(pool, [p[2] for p in pool])[0]
            tmdb_id = self._tmdb_id(item)
            self.seen.add(tmdb_id)
            self._told(item)
            genre = item.get('genre') or []
            meta = '  ·  '.join(x for x in (
                str(item.get('year') or ''),
                '{:.1f}'.format(float(item['rating'])) if item.get('rating') else '',
                ', '.join(genre[:2]) if isinstance(genre, list) else str(genre)) if x)
            art = item.get('art') or {}
            pick = ui.card(item['title'], ['Play' if tmdb_type == 'movie' else 'Open', 'Another one', 'Close'],
                           kicker=why, meta=meta, text=item.get('plot') or '',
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
