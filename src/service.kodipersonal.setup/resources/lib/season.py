# -*- coding: utf-8 -*-
# Lune: the season of the episode that plays (owner, 2027-01-02: "doesn't show
# the episodes when I go down", "I finish an episode, it shows in Continue still").
#
# One list, asked once per season and kept on disk, with two uses:
#   - the row of episodes under the player's controls. It used to ask TMDb Helper
#     when it opened, over the film, and mostly stayed empty.
#   - the episode after this one, so Continue Watching moves on by itself, at once.
#
#   <profile>/rows/player-episodes.json   {"time", "show", "season", "files"}
#   <profile>/rows/player-episodes.ready  the copy rowdraw.py draws
#   Home properties  KP.Row.player-episodes  changes when the row does
#                    KP.Season.At            place of the episode that plays, from 0
#                    KP.Season.Show          whose row it is ("1399.2"); '' while not there
import os
import threading
import time

import xbmc
import xbmcgui

from resources.lib import ratings

ROW = 'player-episodes'
TMDBH = 'plugin://plugin.video.themoviedb.helper/'
FRESH = 12 * 3600
LOCK = threading.RLock()
_ASKED = {}                 # "1399.2" -> when it was asked last


def _name(show, season):
    return '{}.{}'.format(show, season)


def numbers(f):
    return f.get('season') or 0, f.get('episode') or 0


def is_out(f, now=None):
    from resources.lib import watching
    day = watching._out(f)
    return day is None or day <= (now or time.time())


def fetch(show, season):
    """The episodes that are out, in order, or None when nobody could say."""
    from resources.lib import rows
    found = rows._directory(TMDBH + '?info=episodes&tmdb_type=tv&tmdb_id={}&season={}&widget=true'
                                    '&labelformatting=false&nextpage=false'.format(show, season))
    if found is None:
        return None
    key = 'show:{}'.format(show)
    return sorted((f for f in found if f.get('type') == 'episode' and f.get('season') == season
                   and ratings.title_key(f) in (key, None, '')), key=numbers)


def kept(show, season):
    """The season as it is on disk, or None."""
    from resources.lib import rows
    entry = rows.load(ROW)
    if entry and entry.get('show') == str(show) and entry.get('season') == season:
        return entry
    return None


def _lay(entry, episode):
    """The row, drawn from ENTRY, standing at EPISODE."""
    from resources.lib import history, rows
    files = history.ticks([f for f in entry['files'] if is_out(f)])
    rows.prepare(ROW, 'season:', dict(entry, files=files))
    at = next((n for n, f in enumerate(files) if f.get('episode') == episode), 0)
    home = xbmcgui.Window(10000)
    home.setProperty('KP.Season.At', str(at))
    home.setProperty('KP.Season.Show', _name(entry['show'], entry['season']))
    home.setProperty('KP.Row.' + ROW, str(int(time.time() * 10)))


def clear():
    """Another show began: its episodes are not these."""
    from resources.lib import rows
    home = xbmcgui.Window(10000)
    for key in ('KP.Season.Show', 'KP.Season.At'):
        home.clearProperty(key)
    try:
        os.remove(os.path.join(rows.folder(), ROW + '.ready'))
    except OSError:
        pass
    home.setProperty('KP.Row.' + ROW, str(int(time.time() * 10)))


def begin(show, season, episode, log):
    """An episode plays. What is on disk shows at once; else it is asked, once."""
    entry, name = kept(show, season), _name(show, season)
    with LOCK:
        if entry:
            _lay(entry, episode)
            if 0 <= time.time() - entry.get('time', 0) < FRESH:
                return None
        elif xbmcgui.Window(10000).getProperty('KP.Season.Show') != name:
            clear()
        if 0 <= time.time() - _ASKED.get(name, 0) < 600:
            return None
        _ASKED[name] = time.time()
    thread = threading.Thread(target=_ask, args=(show, season, episode, log), name='kodipersonal-season', daemon=True)
    thread.start()
    return thread


def _ask(show, season, episode, log):
    from resources.lib import rows
    if xbmc.Monitor().waitForAbort(2):          # the picture first
        return
    try:
        files = fetch(show, season)
        if not files:
            _ASKED.pop(_name(show, season), None)
            log('Season: no episodes for {} S{}.'.format(show, season))
            return
        entry = {'time': int(time.time()), 'show': str(show), 'season': season, 'files': files}
        with LOCK:
            rows.save(ROW, entry)
            _lay(entry, episode)
        log('Season: {} S{}, {} episodes.'.format(show, season, len(files)))
    except Exception as exc:
        _ASKED.pop(_name(show, season), None)
        log('Season: {} S{} failed ({}).'.format(show, season, exc), xbmc.LOGWARNING)


def after(show, season, episode, ask=False):
    """The next episode that is out: (episode or None, sure). Not SURE: the season
    is not on disk; with ASK it is asked, and the season after it too."""
    entry = kept(show, season)
    files = entry['files'] if entry else fetch(show, season) if ask else None
    if not files:
        return None, False
    later = [f for f in files if (f.get('episode') or 0) > episode]
    if later:
        return (later[0], True) if is_out(later[0]) else (None, True)
    if not ask:
        return None, False                      # the last of its season
    files = [f for f in fetch(show, season + 1) or [] if is_out(f)]
    return (files[0] if files else None), True


def pick(log):
    """A on an episode of the row under the player (Home property KP.Season.Pick,
    "season.episode"): that one, or back to the film when it is the one that plays."""
    from resources.lib import rows, starting
    home = xbmcgui.Window(10000)
    try:
        season, episode = (int(x) for x in home.getProperty('KP.Season.Pick').split('.'))
    except ValueError:
        return
    entry = rows.load(ROW) or {}
    f = next((x for x in entry.get('files') or [] if numbers(x) == (season, episode)), None)
    if not f:
        return
    def now(name):
        return xbmc.getInfoLabel('VideoPlayer.' + name)
    if (now('Season'), now('Episode')) == (str(season), str(episode)):
        for dialog in ('1140', 'videoosd'):
            xbmc.executebuiltin('Dialog.Close({},true)'.format(dialog))
        return
    log('Season: S{} E{} picked.'.format(season, episode))
    if starting.swap(f['file'], f.get('showtitle') or '', log):
        xbmc.executebuiltin('PlayMedia({})'.format(f['file']))
