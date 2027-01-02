# -*- coding: utf-8 -*-
# Lune: the season of the episode that plays (owner, 2027-01-02: "doesn't show
# the episodes when I go down", "I finish an episode, it shows in Continue still").
#
# One list, asked once per season and kept on disk, with these uses:
#   - the row of episodes under the player's controls. It used to ask TMDb Helper
#     when it opened, over the film, and mostly stayed empty.
#   - the episode after this one, so Continue Watching moves on by itself, at once.
#   - the pages with a show's seasons and episodes open from it (kp_direct.page),
#     and are asked again behind your back.
#   - the episode's own description, wherever only the show's was known.
#
#   <profile>/rows/seasons/<show>.<season>.json   {"time", "show", "season", "files", "reload"}
#   <profile>/rows/seasons/<show>.json            the same for its list of seasons
#   ... .ready, and <profile>/rows/player-episodes.ready   the copies rowdraw.py draws
#   Home properties  KP.Row.player-episodes  changes when the row does
#                    KP.Season.At            place of the episode that plays, from 0
#                    KP.Season.Show          whose row it is ("1399.2"); '' while not there
import json
import os
import queue
import threading
import time

import xbmc
import xbmcgui

from resources.lib import files as disk, kstate, ratings

ROW = 'player-episodes'
TMDBH = 'plugin://plugin.video.themoviedb.helper/'
FRESH = 12 * 3600
AHEAD = 24 * 3600           # the seasons you are in, asked before you open them
KEPT = 80                   # files; the ones not opened for longest go
FROM_SOURCE = '&kp_fresh=1'     # not the copy kp_direct.page would give
MANY = 500                  # episodes in one season
LOCK = threading.RLock()
_ASKED = {}                 # "1399.2" -> when it was asked last
_MEMORY = {}                # "1399.2" -> (time of the file, what is in it)


def _name(show, season=None):
    return str(show) if season is None else '{}.{}'.format(show, season)


def folder():
    from resources.lib import rows
    return os.path.join(rows.folder(), 'seasons')


def numbers(f):
    return f.get('season') or 0, f.get('episode') or 0


def is_out(f, now=None):
    from resources.lib import watching
    day = watching._out(f)
    return day is None or day <= (now or time.time())


def fetch(show, season):
    """The episodes that are out, in order, or None when nobody could say."""
    from resources.lib import rows
    found = rows._directory((TMDBH + '?info=episodes&tmdb_type=tv&tmdb_id={}&season={}&widget=true'
                                    '&labelformatting=false&nextpage=false' + FROM_SOURCE).format(show, season), MANY)
    if found is None:
        return None
    key = 'show:{}'.format(show)
    return sorted((f for f in found if f.get('type') == 'episode' and f.get('season') == season
                   and ratings.title_key(f) in (key, None, '')), key=numbers)


def fetch_list(show):
    """The show's seasons, or None."""
    from resources.lib import rows
    found = rows._directory((TMDBH + '?info=seasons&tmdb_type=tv&tmdb_id={}' + FROM_SOURCE).format(show), MANY)
    return [f for f in found if f.get('file')] if found is not None else None


def kept(show, season=None):
    """The season as it is on disk, or None."""
    name = _name(show, season)
    path = os.path.join(folder(), name + '.json')
    try:
        stamp = os.stat(path).st_mtime_ns
        if _MEMORY.get(name, (0,))[0] == stamp:
            return _MEMORY[name][1]
        with open(path, 'r', encoding='utf-8') as fh:
            entry = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(entry, dict) or not isinstance(entry.get('files'), list) or \
            (entry.get('show'), entry.get('season')) != (str(show), season):
        return None
    entry.update(files=disk.rows(entry['files']), time=disk.number(entry.get('time')))
    if len(_MEMORY) > 12:
        _MEMORY.clear()
    _MEMORY[name] = (stamp, entry)
    return entry


def keep(show, season, files):
    """FILES on disk, and the copy the page draws. True when they are new."""
    from resources.lib import rows
    name, old = _name(show, season), kept(show, season)
    entry = {'time': int(time.time()), 'show': str(show), 'season': season, 'files': files,
             'reload': rows._reload_stamp()}
    with LOCK:
        fresh = not os.path.isdir(folder())
        os.makedirs(folder(), exist_ok=True)
        disk.write(os.path.join(folder(), name + '.json'), json.dumps(entry))
        _ready(entry)
        if fresh or not int(entry['time']) % 7:
            _tidy()
    return old is None or old['files'] != files


def _ready(entry):
    from resources.lib import history, rows
    show, season, files = entry['show'], entry['season'], entry['files']
    first = files[0] if files else {}
    asked = {'info': 'seasons', 'tmdb_type': 'tv', 'tmdb_id': show}
    if season is not None:
        asked.update(info='episodes', season=season)
        files = history.ticks([dict(f) for f in files])
    rows.prepare(os.path.join('seasons', _name(show, season)), 'season:', dict(entry, files=files), many=MANY, more={
        'content': 'seasons' if season is None else 'episodes',
        'category': str(first.get('showtitle') or '') if season is None else
        '{} {}'.format(xbmc.getLocalizedString(20373), season),
        'params': {'param.' + k: str(v) for k, v in asked.items()}})


def _tidy():
    """Only so many stay; those not touched for longest go."""
    try:
        there = sorted((os.stat(os.path.join(folder(), n)).st_mtime, n) for n in os.listdir(folder()))
        for _age, name in there[:-2 * KEPT]:
            os.remove(os.path.join(folder(), name))
    except OSError:
        pass


def marked(key, log):
    """Something of this show was marked watched or not: its pages show it at once."""
    try:
        show = key.partition(':')[2] + '.'
        for name in os.listdir(folder()):
            if name.startswith(show) and name.endswith('.json') and name != show + 'json':
                entry = kept(key.partition(':')[2], int(name.split('.')[1]))
                if entry:
                    with LOCK:
                        _ready(entry)
    except (OSError, ValueError) as exc:
        log('Season: marks of {} not shown ({}).'.format(key, exc), xbmc.LOGWARNING)


def told(f):
    """The episode F with the description of its own, when its season is known."""
    if f.get('type') != 'episode':
        return f
    kind, _, show = ratings.title_key(f).partition(':')
    entry = kept(show, f.get('season')) if kind == 'show' and f.get('season') is not None else None
    for own in (entry or {}).get('files', ()):
        if own.get('episode') == f.get('episode') and own.get('plot') and own['plot'] != f.get('plot'):
            return dict(f, plot=own['plot'])
    return f


def _lay(entry, episode):
    """The row, drawn from ENTRY, standing at EPISODE."""
    from resources.lib import history, rows
    files = history.ticks([dict(f) for f in entry['files'] if is_out(f)])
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
    if xbmc.Monitor().waitForAbort(2):          # the picture first
        return
    try:
        files = fetch(show, season)
        if not files:
            _ASKED.pop(_name(show, season), None)
            log('Season: no episodes for {} S{}.'.format(show, season))
            return
        keep(show, season, files)
        with LOCK:
            _lay(kept(show, season), episode)
        log('Season: {} S{}, {} episodes.'.format(show, season, len(files)))
    except Exception as exc:
        _ASKED.pop(_name(show, season), None)
        log('Season: {} S{} failed ({}).'.format(show, season, exc), xbmc.LOGWARNING)


def _get(show, season):
    files = fetch(show, season)
    if files:
        keep(show, season, files)
    return files


def after(show, season, episode, ask=False):
    """The next episode that is out: (episode or None, sure). Not SURE: the season
    is not on disk; with ASK it is asked, and the season after it too."""
    entry = kept(show, season)
    files = entry['files'] if entry else _get(show, season) if ask else None
    if not files:
        return None, False
    later = [f for f in files if (f.get('episode') or 0) > episode]
    if later:
        return (later[0], True) if is_out(later[0]) else (None, True)
    if not ask:
        return None, False                      # the last of its season
    files = [f for f in (kept(show, season + 1) or {}).get('files') or _get(show, season + 1) or [] if is_out(f)]
    return (files[0] if files else None), True


def pick(log):
    """A on an episode of the row under the player (Home property KP.Season.Pick,
    "season.episode"): that one, or back to the film when it is the one that plays."""
    from resources.lib import starting
    home = xbmcgui.Window(10000)
    try:
        season, episode = (int(x) for x in home.getProperty('KP.Season.Pick').split('.'))
    except ValueError:
        return
    show = home.getProperty('KP.Season.Show').partition('.')[0]
    entry = kept(show, season) or {}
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


class Shelf(object):
    """Keeps the pages ready: what you open now first, then the seasons you are in.
    One thread; never while a film plays, and never while somebody presses buttons."""

    def __init__(self, log):
        self.log, self.queue, self.monitor = log, queue.Queue(), xbmc.Monitor()

    def start(self):
        xbmcgui.Window(10000).setProperty('kodipersonal.shelf', '1')
        threading.Thread(target=self._loop, name='kodipersonal-seasons', daemon=True).start()

    def opened(self, name):
        """A page of NAME ("1399" or "1399.2") is on screen (kp_direct.page)."""
        self.queue.put(name)

    def _quiet(self, seconds, patience):
        """True once nobody presses anything; None when something newer was opened."""
        end = time.time() + patience
        while not self.monitor.waitForAbort(0.2):
            if not self.queue.empty():
                return None
            if kstate.has_video():
                end = time.time() + patience
            elif xbmc.getGlobalIdleTime() >= seconds or time.time() > end:
                return True
        return False

    @staticmethod
    def _due(name, age):
        show, _, season = name.partition('.')
        entry = kept(show, int(season) if season else None)
        from resources.lib import rows
        return not entry or not 0 <= time.time() - entry.get('time', 0) < age or \
            entry.get('reload') != rows._reload_stamp()

    def _renew(self, name, on_screen):
        show, _, season = name.partition('.')
        season = int(season) if season else None
        began, had = time.time(), kept(show, season) is not None
        files = fetch_list(show) if season is None else fetch(show, season)
        if not files:
            return []
        changed = keep(show, season, files)
        self.log('Season: {} {} in {:.1f} s ({}).'.format(
            name, 'new' if not had else 'changed' if changed else 'the same', time.time() - began, len(files)))
        if changed and had and on_screen and self._shown(show, season) and not kstate.dialog_open():
            xbmc.executebuiltin('Container.Refresh')
        return files

    @staticmethod
    def _shown(show, season):
        prop = xbmc.getInfoLabel
        return prop('Container.Property(param.tmdb_id)') == show and \
            prop('Container.Property(param.info)') == ('seasons' if season is None else 'episodes') and \
            prop('Container.Property(param.season)') == ('' if season is None else str(season))

    def _mine(self):
        """The seasons of what you are watching."""
        from resources.lib import rows
        out = []
        for row in ('for-you-continue-watching', 'for-you-this-week'):
            for f in (rows.load(row) or {}).get('files', [])[:10]:
                kind, _, show = ratings.title_key(f).partition(':')
                if f.get('type') == 'episode' and kind == 'show' and f.get('season') is not None:
                    name = _name(show, f['season'])
                    if name not in out:
                        out.append(name)
        return out

    def _loop(self):
        if self.monitor.waitForAbort(25):       # the rows of Home first
            return
        ahead, looked = [], 0
        while not self.monitor.abortRequested():
            try:
                name, opened = self.queue.get_nowait(), True
            except queue.Empty:
                name, opened = ahead.pop(0) if ahead else None, False
            if name is None:
                if not 0 <= time.time() - looked < 600:
                    looked = time.time()
                    ahead = [n for n in self._mine() if self._due(n, AHEAD)]
                if self.monitor.waitForAbort(0.5):
                    return
                continue
            try:
                if not self._due(name, 600 if opened else AHEAD):
                    continue
                quiet = self._quiet(1 if opened else 4, 5 if opened else 600)
                if quiet is False:
                    return
                if quiet is None:
                    (ahead.insert if not opened else lambda _at, n: self.queue.put(n))(0, name)
                    if self.monitor.waitForAbort(0.1):
                        return
                    continue
                files = self._renew(name, opened)
                if opened and '.' not in name:      # its seasons are what you open next
                    ahead = [n for n in (_name(name, f.get('season')) for f in files[:6] if f.get('season'))
                             if self._due(n, AHEAD)] + ahead
                elif not opened and files:
                    self._retell(name)
            except Exception as exc:
                self.log('Season: {} failed ({}).'.format(name, exc), xbmc.LOGWARNING)

    def _retell(self, name):
        """Cards on Home that had the show's description get the episode's."""
        from resources.lib import rows
        show = name.partition('.')[0]
        for row, path in rows.sources().items():
            if not row.startswith('for-you-'):
                continue
            entry = rows.load(row) or {}
            if any(ratings.title_key(f) == 'show:' + show and told(f) is not f for f in entry.get('files', [])):
                rows.prepare(row, path, entry)
                xbmcgui.Window(10000).setProperty('KP.Row.' + row, str(int(time.time() * 10)))
