# -*- coding: utf-8 -*-
# Lune: the tick on a picture at the moment something is marked (owner,
# 2026-12-29: "Mark as watched doesnt have an instant feedback").
#
# The lists of TMDb Helper only know what Trakt told them, and that comes minutes
# later. So the skin also asks us: Home properties KP.On.1 to KP.On.12 hold the
# addresses of the cards on screen that were just marked as watched, KP.Off.1 to
# KP.Off.12 those that were just marked as not watched, KP.Marks says that there
# are any (skinpatches/99zzzzzzzzzzzz_marks.json). Our own rows are changed too
# (history.py, _everywhere).
import re
import threading
import time

import xbmc
import xbmcgui

from resources.lib import kstate

SLOTS = 12
VIDEOS = 10025
KEPT = 6 * 3600         # seconds; Trakt's list has long caught up by then
_MARKS = {}             # (key, season, episode) -> [on, address or '', when]
_LOCK = threading.RLock()
_SAID = {}


def put(on, key, season, episode, path=''):
    """Marked by hand, by a phone or by watching it to the end."""
    with _LOCK:
        old = _MARKS.pop((key, season, episode), None)
        _MARKS[(key, season, episode)] = [bool(on), path or (old[1] if old else ''), time.time()]
        for k in [k for k, m in _MARKS.items() if time.time() - m[2] > KEPT]:
            del _MARKS[k]
    show()


def state(path):
    """True or False when this card was just marked, else None."""
    with _LOCK:
        for m in _MARKS.values():
            if path and m[1] == path:
                return m[0]
    return None


def show():
    """Tell the skin, the newest first."""
    with _LOCK:
        now = {}
        for name, on in (('On', True), ('Off', False)):
            there = [m[1] for m in reversed(list(_MARKS.values())) if m[1] and m[0] is on][:SLOTS]
            now.update(('KP.{}.{}'.format(name, n + 1), there[n] if n < len(there) else '') for n in range(SLOTS))
        now['KP.Marks'] = '1' if any(now.values()) else ''
        home = xbmcgui.Window(10000)
        for name, value in now.items():
            if _SAID.get(name, '') != value:
                home.setProperty(name, value) if value else home.clearProperty(name)
        _SAID.clear()
        _SAID.update(now)


_NUMBERS = re.compile(r'[?&](tmdb_id|season|episode|tmdb_type)=([^&]*)')


def key_of(path):
    """What an address of TMDb Helper plays: (key, season, episode), or None."""
    got = dict(_NUMBERS.findall(path))
    if not got.get('tmdb_id', '').isdigit():
        return None
    if got.get('tmdb_type') == 'movie':
        return 'movie:' + got['tmdb_id'], None, None
    if got.get('season', '').isdigit() and got.get('episode', '').isdigit():
        return 'show:' + got['tmdb_id'], int(got['season']), int(got['episode'])
    return None


class Watch(object):
    """Marks from a phone, or made by watching, have no address: look for their
    cards when a list is on screen."""

    def __init__(self, addon=None, log=None, jsonrpc=None):
        self.seen = None

    def tick(self):
        with _LOCK:
            missing = {k for k, m in _MARKS.items() if not m[1]}
        if not missing or kstate.window() != VIDEOS or kstate.dialog_open():
            return
        try:
            count = int(xbmc.getInfoLabel('Container.NumItems') or 0)
        except ValueError:
            return
        now = (xbmc.getInfoLabel('Container.FolderPath'), count, frozenset(missing))
        if now == self.seen or not count:
            return
        self.seen = now
        found = False
        for n in range(1, min(count, 80) + 1):
            path = xbmc.getInfoLabel('Container.ListItemAbsolute({}).FileNameAndPath'.format(n))
            what = key_of(path)
            if what in missing:
                with _LOCK:
                    if what in _MARKS:
                        _MARKS[what][1] = path
                        found = True
        if found:
            show()
