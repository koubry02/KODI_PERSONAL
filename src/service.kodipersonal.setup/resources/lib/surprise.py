# -*- coding: utf-8 -*-
# KODI_PERSONAL build: Surprise me.
#
# One title you have not watched, on one card: Play, Another one, Close. It is
# picked from your taste (owner, 2026-12-29): a few titles you watched, or have
# on your Watchlist, are drawn; TMDb says what people who liked them also like;
# what several of them agree on comes up more often. With "No preference"
# ticked, or when nothing is known yet, it is any well rated title, as before.
# Movies play straight away through the normal play path (source rules apply);
# a series opens its seasons. Opened from the Options menu.

import random
import threading
from urllib.parse import urlencode

import xbmc
import xbmcaddon

from resources.lib import ratings
from resources.lib.note import note

TMDBH = 'plugin://plugin.video.themoviedb.helper/'
PROPS = ['title', 'year', 'plot', 'rating', 'playcount', 'genre', 'file', 'uniqueid', 'art']
ANY = 'surprise_any'
WATCHED = ('for-you-recently-watched', 'for-you-continue-watching')
WANTED = ('for-you-watchlist', 'watchlist-movies', 'watchlist-series')
DRAWN = 4               # how many of your titles are asked about at once
GOOD = 6.5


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

    @staticmethod
    def _yours():
        """([(key, title, why, weight)], {keys never to suggest})"""
        from resources.lib import hearts, history, rows
        yours, known = {}, set(hearts.listed())

        def add(f, why, weight):
            key = ratings.title_key(f)
            if key:
                known.add(key)
                title = f.get('showtitle') or f.get('title') or f.get('label') or ''
                if title and key not in yours:
                    yours[key] = (key, title, why, weight)
        for mark in history.waiting():
            if mark.get('on') and mark.get('f'):
                add(mark['f'], 'Because you watched {}', 1.0)
        for names, why, weight in ((WATCHED, 'Because you watched {}', 1.0),
                                   (WANTED, 'Because {} is on your Watchlist', .6)):
            for row_id in names:
                # The newest say most about what you feel like now.
                for place, f in enumerate((rows.load(row_id) or {}).get('files', [])):
                    add(f, why, weight / (1 + place * .06))
        return list(yours.values()), known

    def _alike(self, tmdb_type):
        """[(item, why, how much)] of titles like yours, or [] when nothing is known."""
        yours, known = self._yours()
        kind = 'movie:' if tmdb_type == 'movie' else 'show:'
        mine = [y for y in yours if y[0].startswith(kind)]
        drawn = []
        while mine and len(drawn) < DRAWN:
            one = random.choices(mine, [m[3] for m in mine])[0]
            mine.remove(one)
            drawn.append(one)
        answers = {}

        def ask(one):
            try:
                answers[one[0]] = self._list(_path(info='recommendations', tmdb_type=tmdb_type,
                                                   tmdb_id=one[0].partition(':')[2]))
            except Exception as exc:
                self.log('Surprise me: no answer about {} ({}).'.format(one[1], type(exc).__name__))
        asking = [threading.Thread(target=ask, args=(one,)) for one in drawn]
        for t in asking:
            t.start()
        for t in asking:
            t.join(12)
        found = {}
        for one in drawn:
            for place, item in enumerate(answers.get(one[0]) or []):
                key = ratings.title_key(item)
                number = self._tmdb_id(item)
                if not number or key in known or item.get('playcount') or number in self.seen \
                        or float(item.get('rating') or 0) < GOOD:
                    continue
                much = one[3] / (1 + place * .08)
                if number in found:
                    was = found[number]
                    found[number] = (was[0], was[1], was[2] + much * 1.5)
                else:
                    found[number] = (item, one[2].format(one[1]), much)
        return list(found.values())

    # ---- anything -----------------------------------------------------------

    def _list(self, path):
        resp = self.jsonrpc('Files.GetDirectory', {
            'directory': path, 'media': 'video', 'properties': PROPS}) or {}
        return [f for f in (resp.get('result') or {}).get('files') or [] if f.get('title')]

    def _candidates(self, tmdb_type):
        found = self._list(_path(info='discover', tmdb_type=tmdb_type, **{
            'vote_average.gte': '7', 'vote_count.gte': '800', 'sort_by': 'popularity.desc',
            'page': str(random.randint(1, 10))}))
        return [(f, 'Surprise me', 1) for f in found
                if not f.get('playcount') and self._tmdb_id(f) and self._tmdb_id(f) not in self.seen]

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
            pool = [] if _own(ANY) == 'true' else self._alike(tmdb_type)
            return pool or self._candidates(tmdb_type) or self._candidates(tmdb_type)
        finally:
            xbmc.executebuiltin('Dialog.Close(busydialognocancel,true)')

    # ---- the card -----------------------------------------------------------

    def _menu(self):
        from resources.lib import ui

        def look():
            return [{'label': 'A movie', 'icon': 'kp/i/film.png'},
                    {'label': 'A series', 'icon': 'kp/i/tv.png'},
                    {'label': 'No preference', 'icon': 'kp/i/question.png', 'toggle': True,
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
