# -*- coding: utf-8 -*-
# KODI_PERSONAL build: Continue Watching, kept by the build itself (owner,
# 2026-12-23: "I started a movie, came back, it doesn't show in continue
# watching. Also add option to remove stuff").
#
# The row used to be Trakt's list of episodes, so a film was never in it (films
# had a row further down) and an episode came minutes later. Now it is one row
# for both. What plays here is noted while it plays (which title, how far) and
# is in the row the moment you leave it; what Trakt knows from elsewhere is
# mixed in, last watched first. The next episode of a show you are up to date
# with is in it as well (owner, 2026-12-28: "merge up next and continue
# watching"): one card per show, what you are in the middle of or what comes next.
#
#   <profile>/watching.json  {"items":  {key: {"t", "position", "total", "f", "seen"}},
#                             "hidden": {key: time}, "done": {key: [time, season, episode]},
#                             "follow": {key: row item}}
#   key    'movie:603' or 'show:1399' (one card per show), as in ratings.py
#   hidden removed by hand or watched to the end: Trakt's copy stays out until it
#          is played again after that time
#   done   watched to the end, so the next episode may show (removed by hand: not)
#   follow the episode after that one (season.py): it takes the place at once,
#          Trakt's own answer comes minutes later (owner, 2027-01-02)
import calendar
import json
import os
import threading
import time
from urllib.request import Request, urlopen

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import files as disk, kstate, ratings

ADDON_ID = 'service.kodipersonal.setup'
SOURCE = 'watching:info=trakt_ondeck'       # rows.json: a Trakt row, made here
ROW = 'for-you-continue-watching'
TMDBH = 'plugin://plugin.video.themoviedb.helper/'
TRAKT_ADDON = 'script.module.tmdbhelper.sync.trakt'
NEXT = TMDBH + '?info=trakt_nextepisodes&tmdb_type=tv&widget=true&labelformatting=false'
LISTS = tuple(TMDBH + '?info=trakt_ondeck&tmdb_type={}&widget=true&labelformatting=false'.format(t)
              for t in ('movie', 'tv'))
FIRST_NOTE, EVERY = 60, 60  # seconds of playing before a title counts; between notes
FINISHED = 0.90             # the rest is credits, when nobody knows where they start
TRAKT_DONE = 0.80           # what Trakt itself calls watched
KEEP = 45 * 86400
FORGOTTEN = 3 * 365 * 86400 # what was removed by hand comes back when watched, not by itself
ELSEWHERE = 86400           # gone from Trakt after this long: finished on another device
GRACE = 900                 # the player tells Trakt a little after us
LOCK = threading.RLock()


# ---- the notes -------------------------------------------------------------

def _file():
    return xbmcvfs.translatePath('special://profile/addon_data/{}/watching.json'.format(ADDON_ID))


def load():
    try:
        with open(_file(), 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        if 'done' not in data:              # up to 1.0.58: nearly all of these were watched, not removed
            data['done'] = {k: [t, -1, -1] for k, t in data['hidden'].items() if k.startswith('show:')}
        return {'items': {k: v for k, v in disk.dicts(data['items']).items() if isinstance(v.get('f'), dict)},
                'hidden': disk.numbers(data['hidden']),
                'done': {k: v for k, v in dict(data['done']).items() if isinstance(v, list) and len(v) == 3},
                'follow': disk.dicts(data.get('follow'))}
    except Exception:
        return {'items': {}, 'hidden': {}, 'done': {}, 'follow': {}}


def save(data):
    now = time.time()
    data['items'] = {k: v for k, v in data['items'].items() if v.get('t', 0) > now - KEEP}
    data['hidden'] = {k: t for k, t in data['hidden'].items() if t > now - FORGOTTEN}
    data['done'] = {k: v for k, v in data.get('done', {}).items() if v[0] > now - KEEP}
    data['follow'] = {k: f for k, f in data.get('follow', {}).items() if k in data['done']}
    os.makedirs(os.path.dirname(_file()), exist_ok=True)
    disk.write(_file(), json.dumps(data))
    tell_places(data)


def tell_places(data=None):
    """Home property kodipersonal.places, {key: [season, episode, percent]}: our
    edit of Jacktook's player goes on from there when Trakt does not know."""
    places = {}
    for key, item in (data or load())['items'].items():
        f, total = item.get('f') or {}, item.get('total') or 0
        if total:
            places[key] = [f.get('season') or 0, f.get('episode') or 0,
                           round(100.0 * item.get('position', 0) / total, 2)]
    xbmcgui.Window(10000).setProperty('kodipersonal.places', json.dumps(places))


def over(position, total, credits=0):
    """Watched: the credits roll, or what is left can only be credits."""
    if not total:
        return False
    if credits and credits > total * 0.5 and position >= credits - 5:
        return True
    return position / float(total) >= FINISHED


def note(key, f, position, total, credits=0):
    """Where a title stands. Watched to the end takes it out of the row. True when it was."""
    done = over(position, total, credits)
    with LOCK:
        data = load()
        if done:
            _finished(data, key, f.get('season'), f.get('episode'))
        else:
            data['items'][key] = {'t': time.time(), 'position': position, 'total': total, 'f': f}
            for part in ('hidden', 'done', 'follow'):
                data[part].pop(key, None)
        save(data)
    if done:
        from resources.lib import history
        try:
            history.played(key, {k: v for k, v in f.items() if not k.startswith('_')})
        except Exception as exc:
            xbmc.log('[KODIPERSONAL] History: not shown yet ({}).'.format(type(exc).__name__), xbmc.LOGINFO)
    return done


def _finished(data, key, season, episode):
    data['items'].pop(key, None)
    data['follow'].pop(key, None)
    data['hidden'][key] = now = time.time()
    data['done'][key] = [now, season or 0, episode or 0]
    if key.startswith('show:') and season is not None and episode:
        from resources.lib import season as seasons
        try:
            f, sure = seasons.after(key[5:], int(season), int(episode))
        except Exception as exc:
            xbmc.log('[KODIPERSONAL] Season: nothing after this one ({}).'.format(exc), xbmc.LOGINFO)
            f, sure = None, True
        if f:
            data['follow'][key] = f
        elif not sure:
            threading.Thread(target=_ask_after, args=(key, int(season), int(episode)),
                             name='kodipersonal-after', daemon=True).start()


def _ask_after(key, season, episode):
    """The season was not on disk, or that was its last one."""
    from resources.lib import season as seasons
    try:
        f = seasons.after(key[5:], season, episode, ask=True)[0]
        if not f:
            return
        with LOCK:
            data = load()
            if data['done'].get(key, [0, 0, 0])[1:] != [season, episode]:
                return                          # something else was watched meanwhile
            data['follow'][key] = f
            save(data)
        redraw()
    except Exception as exc:
        xbmc.log('[KODIPERSONAL] Season: nothing after this one ({}).'.format(exc), xbmc.LOGINFO)


def finish(key, season, episode, log):
    """Marked as watched on the menu: out, and what comes next may show."""
    with LOCK:
        data = load()
        _finished(data, key, season, episode)
        save(data)
    redraw(log)
    threading.Thread(target=forget_on_trakt, args=(key,), name='kodipersonal-forget', daemon=True).start()


def hide(key):
    with LOCK:
        data = load()
        data['items'].pop(key, None)
        data['done'].pop(key, None)
        data['follow'].pop(key, None)
        data['hidden'][key] = time.time()
        save(data)


# ---- Trakt -------------------------------------------------------------------

def _token():
    try:
        return json.loads(xbmcaddon.Addon(TRAKT_ADDON).getSetting('token') or '{}').get('access_token') or ''
    except Exception:
        return ''


def linked():
    return bool(_token())


def _client():
    path = os.path.join(xbmcaddon.Addon(TRAKT_ADDON).getAddonInfo('path'),
                        'resources', 'lib', 'tmdbhelper_sync_trakt', 'api', 'keys.py')
    with open(path, 'r', encoding='utf-8') as fh:
        return fh.read().split('CLIENT_ID', 1)[1].split("'")[1]


def _ask(path, method='GET', body=None):
    request = Request('https://api.trakt.tv/' + path, method=method, data=body and json.dumps(body).encode('utf-8'), headers={
        'Content-Type': 'application/json', 'trakt-api-version': '2', 'trakt-api-key': _client(),
        'User-Agent': 'Kodi', 'Authorization': 'Bearer ' + _token()})
    answer = urlopen(request, timeout=10)
    try:
        body = answer.read()
        return json.loads(body.decode('utf-8')) if body else None
    finally:
        answer.close()


def nothing_on_watchlist():
    """Trakt says the watchlist is empty. False when it could not say."""
    try:
        return linked() and _ask('sync/watchlist?limit=1') == []
    except Exception:
        return False


def tell(path, body):
    return _ask(path, 'POST', body)


def progress():
    """{key: {'t': when it was last played, 'ids': [Trakt's numbers]}}, or None
    when Trakt could not say."""
    if not linked():
        return None
    try:
        found = {}
        for item in _ask('sync/playback?limit=200') or []:
            movie = item.get('type') == 'movie'
            tmdb = ((item.get('movie' if movie else 'show') or {}).get('ids') or {}).get('tmdb')
            if not tmdb:
                continue
            when = calendar.timegm(time.strptime(item['paused_at'][:19], '%Y-%m-%dT%H:%M:%S'))
            entry = found.setdefault('{}:{}'.format('movie' if movie else 'show', tmdb), {'t': 0, 'ids': []})
            entry['t'] = max(entry['t'], when)
            entry['ids'].append(item['id'])
        return found
    except Exception as exc:
        xbmc.log('[KODIPERSONAL] Continue Watching: Trakt did not say ({}).'.format(type(exc).__name__),
                 xbmc.LOGINFO)
        return None


def watched_shows():
    """{key: when an episode of it was last watched}, or None when Trakt could not say."""
    if not linked():
        return None
    try:
        found = {}
        for item in _ask('sync/watched/shows?extended=noseasons') or []:
            tmdb = ((item.get('show') or {}).get('ids') or {}).get('tmdb')
            if tmdb and item.get('last_watched_at'):
                found['show:{}'.format(tmdb)] = calendar.timegm(time.strptime(item['last_watched_at'][:19], '%Y-%m-%dT%H:%M:%S'))
        return found
    except Exception as exc:
        xbmc.log('[KODIPERSONAL] Continue Watching: Trakt did not say what was watched ({}).'.format(
            type(exc).__name__), xbmc.LOGINFO)
        return None


def forget_on_trakt(key):
    """Take the title out of Trakt's own list too, so it does not come back on
    another device. Quiet when that fails: it stays hidden here."""
    done = 0
    for number in ((progress() or {}).get(key) or {}).get('ids', []):
        try:
            _ask('sync/playback/{}'.format(int(number)), 'DELETE')
            done += 1
        except Exception as exc:
            xbmc.log('[KODIPERSONAL] Continue Watching: Trakt kept one ({}).'.format(type(exc).__name__),
                     xbmc.LOGINFO)
    return done


# ---- the row -----------------------------------------------------------------

def _same_episode(a, b):
    return (a.get('type') == 'movie') or (a.get('season'), a.get('episode')) == (b.get('season'), b.get('episode'))


def _out(f):
    """When the episode came out (its day), or None when nobody knows."""
    try:
        day = time.strptime(str(f.get('firstaired') or f.get('premiered') or '')[:10], '%Y-%m-%d')
        return time.mktime(day[:3] + (0, 0, 0, 0, 0, -1))
    except (ValueError, OverflowError):
        return None


def _numbers(f):
    return [f.get('season') or 0, f.get('episode') or 0]


def _with_follow(nexts, watched, data):
    """Trakt's next episodes, with ours where it has not moved on yet."""
    out, ours = [], dict(data.get('follow') or {})
    for f in nexts:
        key = ratings.title_key(f)
        mine = ours.pop(key, None)
        out.append(mine if mine and _numbers(mine) > _numbers(f) else f)
    for key, f in ours.items():
        done = data['done'].get(key)
        # Seen further somewhere else since, and nothing is left there.
        if done and not ((watched or {}).get(key) or 0) > done[0] + GRACE:
            out.append(f)
    return out


def _add_next(row, nexts, watched, data, now):
    """The next episodes, one card per show, among what is in ROW already."""
    nexts = _with_follow(nexts, watched, data)
    for i, f in enumerate(nexts):
        key = ratings.title_key(f)
        if not key:
            continue
        seen, there = (watched or {}).get(key) or 0, row.get(key)
        done, hidden = data['done'].get(key), data['hidden'].get(key)
        if done:
            if _numbers(f) == done[1:]:
                continue                    # just watched: Trakt has not moved on yet
            seen = max(seen, done[0])
        elif hidden and seen <= hidden:
            continue                        # removed by hand
        if there and not seen > max(there[0], 0) + 120:
            continue                        # in the middle of an episode
        out = _out(f)
        if out and out > now:
            continue                        # not out yet: that is what This Week is for
        # A new episode of a show you follow counts from the day it came out.
        when = max(seen, out) if seen and out else seen
        row[key] = (when or -1000 - i, f)


def merge(files, trakt, data=None, now=None, nexts=(), watched=None):
    """The row: Trakt's items, what was played here and what comes next, last watched first."""
    now = now or time.time()
    data = data if data is not None else load()
    row = {}
    for i, f in enumerate(files):
        key = ratings.title_key(f)
        if not key:
            continue
        when = ((trakt or {}).get(key) or {}).get('t') or 0
        done = data['done'].get(key)
        late = GRACE if done and (f.get('type') == 'movie' or _numbers(f) == done[1:]) else 0
        if key in data['hidden'] and when <= data['hidden'][key] + late:
            continue
        if key not in row:                  # one card per show, the latest episode
            row[key] = (when or -i, f)
    for key, item in data['items'].items():
        if trakt is not None and item.get('seen') and key not in trakt and now - item['t'] > ELSEWHERE:
            continue
        if item.get('total') and item.get('position', 0) >= TRAKT_DONE * item['total'] and \
                ((watched or {}).get(key) or 0) >= item['t'] - GRACE:
            row.pop(key, None)              # left near the end, and Trakt calls it watched
            continue
        there = row.get(key)
        if there and there[0] > item['t'] + 120:
            continue                        # played further on another device
        f = dict(there[1] if there and _same_episode(there[1], item['f']) else item['f'])
        f['resume'] = {'position': item['position'], 'total': item['total']}
        row[key] = (item['t'], f)
    row = {key: (when, dict(f, playcount=0) if f.get('playcount') else f)   # being watched, so no tick
           for key, (when, f) in row.items()}
    _add_next(row, nexts, watched, data, now)
    out = []
    for _when, f in sorted(row.values(), key=lambda pair: -pair[0]):
        f = dict(f)
        f['customproperties'] = dict(f.get('customproperties') or {}, **{'kp.watching': '1'})
        out.append(f)
    return out


def mark_seen(trakt):
    """Remember which of ours Trakt knows, to notice later that one is gone."""
    with LOCK:
        data, changed = load(), False
        for key, item in data['items'].items():
            if key in trakt and not item.get('seen'):
                item['seen'] = changed = True
        if changed:
            save(data)


def fetch(directory):
    """(Trakt's items or None, progress or None), for rows.refresh."""
    if not linked():
        return [], None
    files = []
    for path in LISTS:
        part = directory(path)
        if part is None:
            return None, None
        files += part
    trakt = progress()
    if trakt:
        mark_seen(trakt)
    return files, trakt


def fetch_next(directory, old):
    """(next episodes, {show: last watched}), for rows.refresh. OLD: the row as it is on disk."""
    if not linked():
        return [], None
    files = directory(NEXT)
    if files is None:                       # an error, or nothing left to watch: both look the same
        from resources.lib import rows
        files = [] if old.get('next_odd') and rows._trakt_answers() else None
    return files, watched_shows()


def again(entry):
    """The row's titles from what is kept in ENTRY."""
    return merge(entry.get('source', entry.get('files')) or [], entry.get('trakt'),
                 nexts=entry.get('next') or [], watched=entry.get('watched'))


def redraw(log=None):
    """Mix again with what is on disk, at once, and show it."""
    from resources.lib import rows
    with LOCK:
        entry = rows.load(ROW) or {'time': 0, 'reload': '', 'source': [], 'trakt': None, 'files': []}
        files = again(entry)
        if files == entry['files']:
            return False
        entry['files'] = files
        rows.save(ROW, entry)
        rows.prepare(ROW, SOURCE, entry)
    xbmcgui.Window(10000).setProperty('KP.Row.' + ROW, str(int(time.time() * 10)))
    if log:
        log('Continue Watching: {} titles.'.format(len(files)))
    return True


# ---- what plays now ------------------------------------------------------------

def _known(key, season=None, episode=None):
    """The same title in any row we have on disk: it has the texts and pictures."""
    from resources.lib import rows, season as seasons
    spare = None
    own = (seasons.kept(key[5:], season) or {}) if season is not None else {}
    for files in [own.get('files', [])] + [(rows.load(row_id) or {}).get('files', []) for row_id in rows.sources()]:
        for f in files:
            if ratings.title_key(f) != key:
                continue
            if season is None:
                if f.get('type') == 'movie':
                    return f
            elif (f.get('season'), f.get('episode')) == (season, episode):
                return f
            spare = spare or f
    return spare


def _playing_url(key, season=None, episode=None):
    kind, _, tmdb = key.partition(':')
    if kind == 'movie':
        return TMDBH + '?info=play&tmdb_type=movie&tmdb_id=' + tmdb
    return TMDBH + '?info=play&tmdb_type=tv&tmdb_id={}&season={}&episode={}'.format(tmdb, season, episode)


def describe(now):
    """(key, row item) of what plays, from player_menu's description of it."""
    tmdb = str(now['ids'].get('tmdb_id') or '')
    if not tmdb.isdigit():
        return '', None
    label = xbmc.getInfoLabel
    if now['episode']:
        key, season, episode = 'show:' + tmdb, now['season'], now['number']
    else:
        key, season, episode = 'movie:' + tmdb, None, None
    known = _known(key, season, episode)
    same = known and (season is None or (known.get('season'), known.get('episode')) == (season, episode))
    if same:
        f = dict(known)
    else:
        art = {}
        for name in ('poster', 'fanart', 'landscape', 'clearlogo', 'thumb'):
            value = label('Player.Art({})'.format(name)) or label('Player.Art(tvshow.{})'.format(name))
            if value and not value.startswith('Default'):
                art[('tvshow.' + name) if now['episode'] and name != 'thumb' else name] = value
        if known:                                   # another episode of the show: its show pictures
            art.update({k: v for k, v in (known.get('art') or {}).items()
                        if k.startswith('tvshow.') or k in ('poster', 'fanart', 'landscape', 'clearlogo')})
        f = {'type': 'episode' if now['episode'] else 'movie', 'title': now['title'], 'label': now['title'],
             'plot': (xbmcgui.Window(10000).getProperty('kodipersonal.plot') or label('VideoPlayer.Plot')).replace('No overview', ''),
             'art': art,
             'year': int(label('VideoPlayer.Year') or 0) if label('VideoPlayer.Year').isdigit() else 0,
             'genre': [g.strip() for g in label('VideoPlayer.Genre').split('/') if g.strip()],
             'uniqueid': {'tmdb': tmdb}, 'customproperties': {'tmdb_id': tmdb, 'tmdb_type': 'movie'}}
        if now['ids'].get('imdb_id'):
            f['uniqueid']['imdb'] = now['ids']['imdb_id']
        if now['episode']:
            f.update({'showtitle': now['show'], 'season': season, 'episode': episode,
                      'uniqueid': {'tvshow.tmdb': tmdb},
                      'customproperties': {'tvshow.tmdb_id': tmdb, 'tmdb_id': tmdb, 'tmdb_type': 'tv'}})
    f['file'], f['filetype'] = _playing_url(key, season, episode), 'file'
    f.pop('playcount', None)
    f['_same'] = bool(same)
    return key, f


class Watcher(object):
    """Notes what plays, every minute and when it stops (tickers.WATCHERS)."""

    def __init__(self, addon, log, jsonrpc):
        self.log = log
        self.player = xbmc.Player()
        self.now = None         # (file, key, row item)
        self.credits = 0        # where they start, when somebody knows
        self.over = False       # noted as watched, while it still plays
        self.before = None      # (key, row item, position, total) of the one before
        self.position = self.total = 0
        self.noted = 0
        self.tried = ''
        self.rewind = False     # the row has a new first card; show it from there
        self.described_at = 0
        tell_places()

    def _describe(self, path):
        from resources.lib.player_menu import PlayerMenu
        now = PlayerMenu(self.log)._now()
        if now is None or not now['has_source']:
            return None
        key, f = describe(now)
        return (path, key, f) if key else None

    def tick(self):
        if self.rewind and kstate.on_home() and not kstate.dialog_open():
            self._to_the_start()
        if not kstate.has_video():
            if self.now:
                self._stopped()
            self.tried, self.described_at = '', 0
            return
        try:
            path = self.player.getPlayingFile()
            position, total = self.player.getTime(), self.player.getTotalTime()
        except RuntimeError:
            return                              # it stopped just now; next time
        if self.now and self.now[0] != path:
            self._stopped()                     # the next episode came straight after
        if self.now is None:
            if self.tried != path:
                self.tried, self.described_at = path, time.time()
            waited = time.time() - self.described_at
            # Titles and numbers arrive a moment after the picture: ask again for a while.
            if total < 300 or position <= 0 or waited > 120 or int(waited) % 5:
                return
            if xbmcgui.Window(10000).getProperty('kodipersonal.trailer'):
                return
            self.now = self._describe(path)
            self.noted, self.credits, self.over = 0, 0, False
            if self.now is None:
                return
            self._began()
        self.position, self.total = position, total
        self.credits = self._credits() or self.credits
        if self.over and not over(position, total, self.credits):
            self.over = False                   # wound back
        if position >= FIRST_NOTE and not self.over and not 0 <= time.time() - self.noted < EVERY:
            first = not self.noted
            self.noted = time.time()
            self.over = note(self.now[1], self.now[2], int(position), int(total), self.credits)
            if first or self.over:
                self.rewind = redraw(self.log) or self.rewind

    @staticmethod
    def _credits():
        try:
            return float(xbmcgui.Window(10000).getProperty('kodipersonal.credits') or 0)
        except ValueError:
            return 0

    def _began(self):
        """An episode began: its season is wanted for the player's row, and the
        one before it was over, whatever was left of it."""
        key, f = self.now[1:]
        before, self.before = self.before, None
        if not key.startswith('show:'):
            return
        if before and before[0] == key and _numbers(f) > _numbers(before[1]) and \
                before[2] >= TRAKT_DONE * before[3] and not over(before[2], before[3]):
            note(key, before[1], int(before[3]), int(before[3]))
            self.rewind = redraw(self.log) or self.rewind
        from resources.lib import season
        season.begin(key[5:], int(f['season']), int(f['episode']), self.log)

    def _to_the_start(self):
        """Back on Home after watching: what you just left is the first card, so
        the row starts there. Kodi would stay on the same place in the row, which
        is another title now."""
        self.rewind = False
        try:
            at = int(xbmc.getInfoLabel('Container(501).CurrentItem') or 1)
        except ValueError:
            return
        if at > 1:
            xbmc.executebuiltin('Control.Move(501,{})'.format(1 - at))

    def _stopped(self):
        (_path, key, f), self.now = self.now, None
        if self.position < FIRST_NOTE or self.over:     # hardly begun, or wound back: what was noted stands
            self.before = None
            return
        self.before = (key, f, self.position, self.total)
        done = note(key, f, int(self.position), int(self.total), self.credits)
        self.rewind = redraw(self.log) or self.rewind
        if not done and not f.get('_same'):                  # a card made from the player's texts: get the real one
            threading.Thread(target=self._complete, args=(key, f), name='kodipersonal-watching',
                             daemon=True).start()

    def _complete(self, key, f):
        from resources.lib import rows
        try:
            found = rows._directory(f['file'].replace('?info=play', '?info=details') + '&widget=true') or []
            better = next((x for x in found[:1] if x.get('art') and x.get('title')), None)
            if not better:
                return
            better.update({k: f[k] for k in ('file', 'filetype', 'type', 'title', 'label', 'uniqueid', 'showtitle',
                                               'season', 'episode') if f.get(k) not in (None, '')})
            better['customproperties'] = dict(better.get('customproperties') or {}, **f['customproperties'])
            better['_same'] = True
            with LOCK:
                data = load()
                if key not in data['items']:
                    return
                data['items'][key]['f'] = better
                save(data)
            redraw(self.log)
        except Exception as exc:
            self.log('Continue Watching: no details for {} ({}).'.format(key, exc), xbmc.LOGWARNING)


def remove(key, log):
    """The menu's "Remove from Continue Watching"."""
    if not key:
        return
    hide(key)
    redraw(log)
    threading.Thread(target=forget_on_trakt, args=(key,), name='kodipersonal-forget', daemon=True).start()
    log('Continue Watching: {} removed.'.format(key))
