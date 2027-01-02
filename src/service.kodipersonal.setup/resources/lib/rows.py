# -*- coding: utf-8 -*-
# KODI_PERSONAL build: rows that show at once (owner, 2026-12-22).
#
# Asking TMDb Helper for a row takes seconds: its code has to start, then the
# list, the artwork and Trakt are looked up. The build keeps the last answer of
# every row on disk. plugin.py draws a row from that copy straight away, and one
# background thread in the service refreshes the copies, one at a time.
#
#   resources/config/rows.json   {row id: source path}, from generate_menu.py
#   <profile>/rows/<row id>.json {"time", "reload", "files", "empty"}
#
# Trakt rows (what you are watching) are refreshed when TMDb Helper says your
# history changed and redrawn if they differ. Browse rows only get a newer copy
# for the next visit, so cards never move under the focus.
import json
import marshal
import os
import time
from urllib.error import HTTPError
from urllib.parse import unquote
from urllib.request import Request, urlopen

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import files as disk, kstate, plottext, ratings, rowdraw

ADDON_ID = 'service.kodipersonal.setup'
HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROWS_FILE = os.path.join(HERE, 'resources', 'config', 'rows.json')
PROPS = ['title', 'originaltitle', 'year', 'plot', 'tagline', 'rating', 'votes', 'playcount', 'genre',
         'studio', 'mpaa', 'runtime', 'premiered', 'firstaired', 'showtitle', 'season', 'episode',
         'watchedepisodes', 'trailer', 'resume', 'uniqueid', 'imdbnumber', 'art', 'file',
         'customproperties']
BROWSE_TTL = 6 * 3600
TRAKT_TTL = 30 * 60
SURPRISE_TTL = 24 * 3600
RETRY = 10 * 60          # after a row could not be fetched
LIMIT = 40
POSTERS_AHEAD = 8       # cards visible in a row, roughly


def folder():
    return xbmcvfs.translatePath('special://profile/addon_data/{}/rows/'.format(ADDON_ID))


def sources():
    try:
        with open(ROWS_FILE, 'r', encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return {}


def is_trakt(path):
    return 'info=trakt_' in path


def ttl(path):
    if path.startswith('surprise:'):
        return SURPRISE_TTL
    return TRAKT_TTL if is_trakt(path) else BROWSE_TTL


def load(row_id):
    try:
        with open(os.path.join(folder(), row_id + '.json'), 'r', encoding='utf-8') as fh:
            entry = json.load(fh)
        if not isinstance(entry.get('files'), list):
            return None
        entry.update(files=disk.rows(entry['files']), time=disk.number(entry.get('time')))
        return entry
    except Exception:
        return None


def save(row_id, entry):
    os.makedirs(folder(), exist_ok=True)
    disk.write(os.path.join(folder(), row_id + '.json'), json.dumps(entry))


def being_fetched(row_id):
    try:
        since = float(xbmcgui.Window(10000).getProperty('KP.Fetching.' + row_id))
    except ValueError:
        return False
    return 0 <= time.time() - since < 60


def stale(entry, path, reload_stamp=''):
    if entry is None or (path.startswith('watching:') and not ('source' in entry and 'next' in entry)):
        return True
    if not 0 <= time.time() - entry.get('time', 0) < ttl(path):
        return True
    return is_trakt(path) and bool(reload_stamp) and entry.get('reload') != reload_stamp


def _reload_stamp():
    return xbmcgui.Window(10000).getProperty('TMDbHelper.Widgets.Reload')


def _directory(path, limit=None):
    """The items of a plugin path, or None when the call failed."""
    resp = json.loads(xbmc.executeJSONRPC(json.dumps({
        'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
        'params': {'directory': path, 'media': 'video', 'properties': PROPS,
                   'limits': {'start': 0, 'end': limit or LIMIT}}})))
    if 'result' not in resp:
        return None
    return resp['result'].get('files') or []


def _all_pages(path, files, page=20, most=5):
    """The whole Watchlist, not only its first page."""
    from resources.lib import ratings as r
    out, have = list(files), {r.title_key(f) for f in files}
    for number in range(2, most + 1):
        if len(files) < page:
            break
        files = [f for f in _directory('{}&page={}'.format(path, number)) or []
                 if f.get('file') and r.title_key(f) and r.title_key(f) not in have]
        have.update(r.title_key(f) for f in files)
        out += files
    return out


def _surprise(tmdb_type):
    import random
    found, seen = [], set()
    for page in random.sample(range(1, 16), 2):
        for f in _directory('plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type={}'
                            '&vote_average.gte=7&vote_count.gte=800&sort_by=popularity.desc'
                            '&page={}&labelformatting=false&widget=true'.format(tmdb_type, page)) or []:
            if f.get('playcount') or f.get('file') in seen:
                continue
            seen.add(f.get('file'))
            found.append(f)
    random.shuffle(found)
    return found


def _trakt_answers():
    """Trakt itself can be reached right now (any answer but a server error)."""
    try:
        urlopen(Request('https://api.trakt.tv/', headers={'User-Agent': 'KODI_PERSONAL'}), timeout=6).close()
        return True
    except HTTPError as exc:
        return exc.code < 500
    except Exception:
        return False


def _really_empty(path, old):
    """TMDb Helper answers an empty list, a Trakt that is away and a lost sign-in
    all alike: with an error. Only Trakt can tell (owner's log, 2026-12-23: a
    watchlist that had become empty kept its last title and was asked again all
    the time)."""
    from resources.lib import watching
    if 'info=trakt_watchlist' in path:
        return watching.nothing_on_watchlist()
    return bool(old.get('empty')) and watching.linked() and _trakt_answers()


def refresh(row_id, path):
    """Fetch a row and save it. Returns (entry to show or None, changed)."""
    old = load(row_id)
    stamp = _reload_stamp()
    if path.startswith('surprise:'):
        files = []
        try:
            from resources.lib import taste
            files = taste.row(lambda text, *_: xbmc.log('[KODIPERSONAL] ' + text, xbmc.LOGINFO))
        except Exception as exc:
            xbmc.log('[KODIPERSONAL] Surprise me: {!r}'.format(exc), xbmc.LOGWARNING)
        files = files or _surprise(path.split(':', 1)[1])
    elif path.startswith('watching:'):
        return _watching(row_id, old, stamp)
    else:
        files = _directory(path)
    if files is not None:
        files = [f for f in files if f.get('file') and 'nextpage=' not in f['file'].split('?')[-1]
                 and not str(f.get('label', '')).lower().startswith('next page')]
    if is_trakt(path) and not files:
        files = [] if _really_empty(path, old or {}) else None
    if row_id == 'for-you-recently-watched':
        from resources.lib import history
        files = history.lay(files)          # marks Trakt has not heard yet
    elif files:
        from resources.lib import history
        files = history.ticks(files)
    if 'info=trakt_watchlist' in path:
        from resources.lib import hearts
        if row_id.startswith('watchlist-') and files:
            files = _all_pages(path, files)
        if row_id in hearts.ROWS:           # what a phone just saved or removed
            files = hearts.lay(row_id, files)
    if files is None or (not files and old and old['files'] and not is_trakt(path)):
        # Failed, or suddenly empty: most likely no network. Keep what we have;
        # a Trakt row may really be empty, so believe it the second time, but
        # not while Trakt is away: that wiped Continue Watching until long after.
        if old:
            # Not again for ten minutes, unless the history changes.
            old.update(empty=True, reload=stamp or old.get('reload', ''),
                       time=max(old.get('time', 0), int(time.time()) - ttl(path) + RETRY))
            save(row_id, old)
        return old, False
    entry = {'time': int(time.time()), 'reload': stamp, 'files': files}
    save(row_id, entry)
    return entry, old is None or old['files'] != files


def _watching(row_id, old, stamp):
    """Continue Watching: Trakt's part is kept apart, so what was played here can
    be mixed in again at any moment without asking (watching.py)."""
    from resources.lib import watching
    files, trakt = watching.fetch(_directory)
    nexts, watched = watching.fetch_next(_directory, old or {})
    with watching.LOCK:
        old = load(row_id) or old           # it may have been mixed again meanwhile
        before = old['files'] if old else None
        source = (old or {}).get('source') or []
        # Empty all of a sudden: believe it when Trakt itself says "nothing", or
        # the second time (as in refresh).
        odd = not files and source and watching.linked() and trakt != {} and \
            not (old.get('empty') and _trakt_answers())
        if files is None or odd:
            entry = dict(old or {'files': []}, time=int(time.time()) if files is not None else (old or {}).get('time', 0),
                         empty=files is not None)
        else:
            entry = {'time': int(time.time()), 'reload': stamp, 'source': files,
                     'trakt': trakt if trakt is not None else (old or {}).get('trakt')}
        had = old or {}
        if nexts is None and 'next' not in had:         # up to 1.0.58 they had a row of their own
            had = {'next': (load('for-you-up-next') or {}).get('files') or []}
        entry.update(next=had.get('next') or [] if nexts is None else nexts, next_odd=nexts is None,
                     watched=had.get('watched') if watched is None else watched)
        entry['files'] = watching.again(entry)
        save(row_id, entry)
    return entry, before is None or before != entry['files']


def _plain(url):
    """image://https%3a%2f%2f.../ as JSON-RPC gives it, back to the address."""
    return unquote(url[8:].rstrip('/')) if url.startswith('image://http') else url


def _number(value, kind=int):
    try:
        return kind(value)
    except (TypeError, ValueError):
        return kind(0)


def record(f, scores=None, home=None):
    """A card as plain values (rowdraw.card makes the list item)."""
    props = {str(k): str(v) for k, v in (f.get('customproperties') or {}).items()}
    folder_item = f.get('filetype') == 'directory'
    if not folder_item:
        props.setdefault('isplayable', 'true')
    props['kp.date'] = ratings.date_text(f)
    props['kp.tag'] = ratings.tag_text(f, home)
    props['kp.plot'] = plottext.shorten(f.get('plot'), plottext.plot_lines(f.get('type'), f.get('tagline')))
    for key in ('imdb', 'critics', 'audience'):
        props['kp.' + key] = (scores or {}).get(key, '')
    if props['kp.critics']:
        props['kp.critics_icon'] = 'rtfresh' if int(props['kp.critics'].strip('%') or 0) >= 60 else 'rtrotten'
    if props['kp.audience']:
        props['kp.audience_icon'] = 'popcorn' if int(props['kp.audience'].strip('%') or 0) >= 60 else 'popcorn_spilt'
    kind = f.get('type')
    if kind in (None, '', 'unknown'):
        kind = 'movie' if 'tmdb_type=movie' in f['file'] else 'tvshow' if 'tmdb_type=tv' in f['file'] else 'video'
    calls = [('setMediaType', (kind,))]
    for key, setter in (('title', 'setTitle'), ('originaltitle', 'setOriginalTitle'), ('plot', 'setPlot'),
                        ('tagline', 'setTagLine'), ('mpaa', 'setMpaa'), ('premiered', 'setPremiered'),
                        ('firstaired', 'setFirstAired'), ('showtitle', 'setTvShowTitle'),
                        ('trailer', 'setTrailer')):
        if f.get(key):
            calls.append((setter, (str(f[key]),)))
    for key, setter in (('year', 'setYear'), ('playcount', 'setPlaycount'), ('runtime', 'setDuration')):
        if _number(f.get(key)):
            calls.append((setter, (_number(f[key]),)))
    if kind in ('episode', 'season'):
        if _number(f.get('season', -1)) >= 0:
            calls.append(('setSeason', (_number(f['season']),)))
        if _number(f.get('episode', -1)) >= 0:
            calls.append(('setEpisode', (_number(f['episode']),)))
    if _number(f.get('rating'), float):
        calls.append(('setRating', (_number(f['rating'], float),
                                    _number(str(f.get('votes') or 0).replace(',', '')))))
    for key, setter in (('genre', 'setGenres'), ('studio', 'setStudios')):
        if f.get(key):
            calls.append((setter, ([str(x) for x in (f[key] if isinstance(f[key], list) else [f[key]])],)))
    ids = {str(k): str(v) for k, v in (f.get('uniqueid') or {}).items() if v}
    if ids:
        calls.append(('setUniqueIDs', (ids, 'tmdb' if 'tmdb' in ids else next(iter(ids)))))
    resume = f.get('resume') or {}
    if _number(resume.get('position'), float):
        calls.append(('setResumePoint', (_number(resume['position'], float),
                                         _number(resume.get('total'), float))))
    return (str(f['file']), str(f.get('label') or f.get('title') or ''), props,
            {str(k): _plain(v) for k, v in (f.get('art') or {}).items() if v}, calls, folder_item)


def prepared(row_id):
    """The copy rowdraw.py draws, or None."""
    try:
        with open(os.path.join(folder(), row_id + '.ready'), 'rb') as fh:
            data = fh.read()
        if not data.endswith(rowdraw.END):
            return None
        ready = marshal.loads(data)
        return ready if ready['format'] == rowdraw.FORMAT else None
    except Exception:
        return None


def listitem(f, scores=None, home=None, li=None):
    """(path, card, is folder). li: fill this card instead of a new one."""
    return rowdraw.card(record(f, scores, home), li)


def prepare(row_id, path, entry, many=None, more=None):
    """Write the copy rowdraw.py draws. Returns what it holds. MORE: what a page
    needs besides its cards (season.py)."""
    from resources.lib import season
    store = ratings.Store(folder())
    records = []
    for f in entry.get('files', [])[:many or (LIMIT if not row_id.startswith('watchlist-') else 5 * LIMIT)]:
        try:
            f = f if more else season.told(f)
            key = ratings.title_key(f)
            records.append(record(f, store.get(key), store.get('home:' + key).get('date')))
        except Exception as exc:
            xbmc.log('[KODIPERSONAL] Row {}: item skipped ({}).'.format(row_id, exc), xbmc.LOGWARNING)
    if row_id != 'for-you-continue-watching':
        for r in records:                       # a card copied from there is an ordinary one here
            r[2].pop('kp.watching', None)
    if 'info=trakt_watchlist' in path:
        for r in records:
            r[2]['kp.watchlist'] = '1'          # card_menu.py: "Remove from Watchlist"
    kinds = {r[4][0][1][0] for r in records}
    ready = {'format': rowdraw.FORMAT, 'day': time.strftime('%Y%m%d'), 'time': entry.get('time', 0),
             'ttl': ttl(path), 'trakt': is_trakt(path), 'reload': entry.get('reload') or '', 'records': records,
             'content': {'movie': 'movies', 'tvshow': 'tvshows', 'episode': 'episodes', 'season': 'seasons'}.get(
                 kinds.pop(), 'videos') if len(kinds) == 1 else 'videos'}
    ready.update(more or {})
    try:
        os.makedirs(folder(), exist_ok=True)
        disk.write(os.path.join(folder(), row_id + '.ready'), marshal.dumps(ready) + rowdraw.END)
    except (OSError, ValueError) as exc:
        xbmc.log('[KODIPERSONAL] Row {}: copy not written ({}).'.format(row_id, exc), xbmc.LOGWARNING)
    return ready


def show(handle, row_id, reload_stamp=''):
    """The slow way, when rowdraw.py has no usable copy: draw the row and make one."""
    import xbmcplugin
    path = sources().get(row_id)
    if not path:
        xbmcplugin.endOfDirectory(handle, succeeded=False)
        return
    entry = load(row_id)
    if entry is None:                               # very first time only
        home, mark = xbmcgui.Window(10000), 'KP.Fetching.' + row_id
        home.setProperty(mark, str(int(time.time())))   # the keeper need not do it as well
        try:
            entry, _changed = refresh(row_id, path)
        finally:
            home.clearProperty(mark)
    elif stale(entry, path, reload_stamp):
        xbmc.executebuiltin('NotifyAll({},row.{})'.format(ADDON_ID, row_id))
    ready = prepare(row_id, path, entry) if entry else {'content': 'videos', 'records': []}
    items = [rowdraw.card(r) for r in ready['records']]
    xbmcplugin.setContent(handle, ready['content'])
    xbmcplugin.addDirectoryItems(handle, items, len(items))
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


class Keeper(object):
    """The one background thread that keeps the copies fresh."""

    START_DELAY = 6
    CHECK_EVERY = 300

    def __init__(self, log):
        import queue
        self.log = log
        self.queue = queue.Queue()
        self.monitor = xbmc.Monitor()
        self.ratings = ratings.Fetcher(folder(), log)

    def start(self):
        import threading
        threading.Thread(target=self._loop, name='kodipersonal-rows', daemon=True).start()

    def request(self, row_id):
        self.queue.put(row_id)

    def _wait_for_quiet(self, urgent):
        """'go', 'stop' (Kodi closes) or 'asked' (a row on screen comes first).
        Never during playback. A row somebody waits for gets four seconds of
        patience at most; one that is only for the next visit waits until nobody
        presses anything, because fetching slows the menus on the console."""
        idle, end = (1, 4) if urgent else (3, 180)
        started = time.time()
        while 0 <= time.time() - started < end:
            if self.monitor.waitForAbort(0.2):
                return 'stop'
            if kstate.has_video():
                while kstate.has_video():
                    if self.monitor.waitForAbort(2):
                        return 'stop'
                started = time.time()
            if not urgent and not self.queue.empty():
                return 'asked'
            if xbmc.getGlobalIdleTime() >= idle:
                break
        return 'go'

    def _posters(self, files):
        for f in files[:POSTERS_AHEAD]:
            art = f.get('art') or {}
            url = art.get('poster') or art.get('tvshow.poster') or art.get('thumb') or ''
            if url.startswith('image://http'):
                handle = xbmcvfs.File(url)      # opening it puts it in Kodi's cache
                handle.close()
            if self.monitor.abortRequested():
                return

    def _releases(self, files):
        """First digital or disc date of recent films, asked from Jacktook (it
        has TMDb access; see _kp_releases in service.py). True when one is new."""
        store = self.ratings.store
        ids = []
        for f in files:
            key = ratings.title_key(f)
            if not ratings.recent_movie(f) or key.split(':')[1] in ids:
                continue
            old = store.get('home:' + key)
            days = 7 if old.get('date') else 1
            if not 0 <= time.time() - old.get('t', 0) < days * 86400:
                ids.append(key.split(':')[1])
        if not ids or not xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.jacktook)'):
            return False
        new = False
        for f in _directory('plugin://plugin.video.jacktook/?action=kp_releases&ids=' + ','.join(ids)) or []:
            tmdb_id, _, date = (f.get('label') or '').partition('|')
            if tmdb_id in ids:
                key = 'home:movie:' + tmdb_id
                new = new or store.get(key).get('date') != date
                store.put(key, {'date': date})
        store.save()
        return new

    def _one(self, row_id, path, asked):
        entry = load(row_id)
        if not asked and not stale(entry, path, _reload_stamp()):
            return False
        started = time.time()
        fresh, changed = refresh(row_id, path)
        if fresh:
            scored = self.ratings.update(fresh['files'])
            scored = self._releases(fresh['files']) or scored
            if changed:
                self._posters(fresh['files'])
            prepare(row_id, path, fresh)
            if scored or (changed and entry is not None and is_trakt(path)):
                xbmcgui.Window(10000).setProperty('KP.Row.' + row_id, str(int(time.time())))
        self.log('Rows: {} {} in {:.1f} s ({} titles).'.format(
            row_id, 'updated' if changed else 'checked', time.time() - started,
            len(fresh['files']) if fresh else 0))
        return True

    def _new_day(self, day):
        """Dates such as "Tomorrow" are part of the prepared copies."""
        for row_id, path in sources().items():
            ready, entry = prepared(row_id), load(row_id)
            marked = 'info=trakt_watchlist' not in path or not (ready and ready['records']) or \
                'kp.watchlist' in ready['records'][0][2]
            if not entry or (ready and ready['day'] == day and marked):
                continue
            if prepare(row_id, path, entry)['records'] != (ready or {}).get('records'):
                xbmcgui.Window(10000).setProperty('KP.Row.' + row_id, str(int(time.time())))
            if self.monitor.waitForAbort(0.02):     # let the menus through
                return

    def _sweep(self):
        """Half-written files of a session that was cut off."""
        try:
            for name in os.listdir(folder()):
                if name.endswith('.tmp') or name.startswith('for-you-continue-movies.') or \
                        (name.startswith('for-you-up-next.') and 'next' in (load('for-you-continue-watching') or {})):
                    os.remove(os.path.join(folder(), name))
        except OSError:
            pass

    def _loop(self):
        import queue
        if self.monitor.waitForAbort(self.START_DELAY):
            return
        self._sweep()
        next_check, day = 0, ''
        asked, pending = [], []     # wanted on screen now; only to keep fresh
        while not self.monitor.abortRequested():
            if day != time.strftime('%Y%m%d'):
                day = time.strftime('%Y%m%d')
                self._new_day(day)
            while True:
                try:
                    row_id = self.queue.get_nowait()
                except queue.Empty:
                    break
                if row_id not in asked:
                    asked.append(row_id)
            known = sources()
            if not 0 < next_check - time.time() <= self.CHECK_EVERY:    # also after a clock change
                next_check = time.time() + self.CHECK_EVERY
                from resources.lib import phone
                off = () if phone.linked() else ('watchlist-series', 'watchlist-movies')    # no tab, no work
                pending += [r for r in known if r not in pending and r not in off]
            wanted = bool(asked)
            row_id = asked.pop(0) if asked else pending.pop(0) if pending else None
            if row_id is None:
                if self.monitor.waitForAbort(0.3):
                    return
                continue
            if row_id not in known:
                continue
            if wanted and row_id in pending:
                pending.remove(row_id)
            try:
                entry = load(row_id)
                if not stale(entry, known[row_id], _reload_stamp()) or being_fetched(row_id):
                    continue
                state = self._wait_for_quiet(wanted or entry is None or is_trakt(known[row_id]))
                if state == 'stop':
                    return
                if state == 'asked':
                    pending.insert(0, row_id)
                    continue
                self._one(row_id, known[row_id], wanted)
            except Exception as exc:
                self.log('Rows: {} failed: {}'.format(row_id, exc), xbmc.LOGWARNING)
