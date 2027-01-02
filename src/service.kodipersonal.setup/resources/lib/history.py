# -*- coding: utf-8 -*-
# KODI_PERSONAL build: what was watched, the same on the TV, the phones and Trakt
# (owner, 2026-12-28: "Watchlist should be synched between the two same for watch
# history"). Trakt keeps the history. A mark made here or on a phone shows at once
# in the row "Recently Watched", and is told to Trakt when it can be reached:
#
#   <profile>/history.json   [{"on", "key", "s", "e", "ids", "at", "f", "told"}]
#   key 'movie:603' or 'show:1399' (ratings.title_key); s, e: the episode
import json
import os
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import files as disk, ratings

ADDON_ID = 'service.kodipersonal.setup'
ROW = 'for-you-recently-watched'
MOST = 200                  # marks kept while Trakt is away
SETTLED = 900               # seconds a told one still counts: Trakt's list comes back late
LOCK = threading.RLock()


def _file():
    return xbmcvfs.translatePath('special://profile/addon_data/{}/history.json'.format(ADDON_ID))


def waiting():
    try:
        with open(_file(), 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        return [m for m in disk.rows(data) if m.get('key') and {'s', 'e', 'on'} <= set(m)]
    except Exception:
        return []


def _save(data):
    now = time.time()
    data = [m for m in data if not m.get('told') or now - m['told'] < SETTLED]
    os.makedirs(os.path.dirname(_file()), exist_ok=True)
    disk.write(_file(), json.dumps(data[-MOST:]))


def _is(f, key, season, episode):
    if ratings.title_key(f) != key:
        return False
    return key.startswith('movie:') or (f.get('season'), f.get('episode')) == (season, episode)


def lay(files):
    """For rows.refresh: Trakt's history with what it has not heard yet over it."""
    if files is None:
        return None
    for mark in waiting():
        files = [f for f in files if not _is(f, mark['key'], mark['s'], mark['e'])]
        if mark['on'] and mark.get('f'):
            files.insert(0, mark['f'])
    return files


def plain(key, title, season=None, episode=None, name='', art=None, imdb='', year=0):
    """A row's title from the little a phone tells."""
    if key.startswith('movie:'):
        from resources.lib import hearts
        return hearts.plain(key, title, year, art, imdb)
    tmdb = key.partition(':')[2]
    return {'label': name or title, 'title': name, 'showtitle': title, 'type': 'episode', 'filetype': 'file',
            'season': season, 'episode': episode, 'year': 0, 'art': art or {}, 'uniqueid': {'tvshow.tmdb': tmdb},
            'customproperties': {'tmdb_type': 'tv', 'tmdb_id': tmdb, 'tvshow.tmdb_id': tmdb},
            'file': 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id={}&season={}&episode={}'.format(
                tmdb, season, episode)}


def _known(key, season, episode):
    """The same title or episode in one of the rows: with everything about it."""
    from resources.lib import rows
    for row_id in rows.sources():
        for f in (rows.load(row_id) or {}).get('files', []):
            if (f.get('type') in ('movie', 'episode')) and _is(f, key, season, episode):
                return f
    return None


def _draw(on, key, season, episode, f):
    """The row, at once."""
    from resources.lib import rows
    entry = rows.load(ROW)
    fresh = entry is None
    entry = entry or {'time': 0, 'reload': '', 'files': []}
    files = [x for x in entry['files'] if not _is(x, key, season, episode)]
    if on:
        files.insert(0, f)
    if files == entry['files'] and not fresh:
        return
    entry['files'] = files
    rows.save(ROW, entry)
    rows.prepare(ROW, rows.sources().get(ROW, ''), entry)
    xbmcgui.Window(10000).setProperty('KP.Row.' + ROW, str(int(time.time() * 10)))


def _everywhere(on, key, season, episode):
    """The tick on its card in every other row too, and on its season's page."""
    from resources.lib import marks, rows, season as seasons
    if key.startswith('show:'):
        seasons.marked(key, xbmc.log)
    for row_id, path in rows.sources().items():
        if row_id == ROW:
            continue
        entry = rows.load(row_id)
        there = [f for f in (entry or {}).get('files', []) if f.get('type') in ('movie', 'episode')
                 and _is(f, key, season, episode) and bool(f.get('playcount')) != bool(on)]
        if not there:
            continue
        for f in there:
            f['playcount'] = 1 if on else 0
            f.pop('resume', None)
        rows.save(row_id, entry)
        rows.prepare(row_id, path, entry)
        if any(marks.state(f.get('file')) is None for f in there):     # else the tick is there already: no blink
            xbmcgui.Window(10000).setProperty('KP.Row.' + row_id, str(int(time.time() * 10)))


def ticks(files):
    """For rows.refresh: Trakt's own list may not know the newest marks yet."""
    fresh = waiting()
    for f in files or []:
        if f.get('type') in ('movie', 'episode'):
            for m in fresh:
                if _is(f, m['key'], m['s'], m['e']):
                    f['playcount'] = 1 if m['on'] else 0
    return files


def _keep(m):
    with LOCK:
        _save([x for x in waiting() if (x['key'], x['s'], x['e']) != (m['key'], m['s'], m['e'])] + [m])


def played(key, f):
    """Watched to the end here: in the row now. Trakt hears it from the player."""
    from resources.lib import hearts, marks
    f, now = dict(hearts.own(f), playcount=1), int(time.time())
    season, episode = (None, None) if key.startswith('movie:') else (f.get('season'), f.get('episode'))
    _keep({'on': True, 'key': key, 's': season, 'e': episode, 'ids': {}, 'at': now, 'f': f, 'told': now})
    marks.put(True, key, season, episode)
    _draw(True, key, season, episode, f)
    _everywhere(True, key, season, episode)


def _finish(key, season, episode, log):
    """Out of Continue Watching, but not when another episode is the one going on there."""
    from resources.lib import rows, watching
    there = [f for f in (rows.load(watching.ROW) or {}).get('files', []) if ratings.title_key(f) == key]
    if not there or _is(there[0], key, season, episode):
        watching.finish(key, season, episode, log)


def mark(on, key, season, episode, log, f=None, imdb=''):
    """Watched or not, by hand. F: makes the title when no row has it."""
    movie = key.startswith('movie:')
    season, episode = (None, None) if movie else (int(season), int(episode))
    from resources.lib import hearts, marks
    marks.put(on, key, season, episode)
    title = hearts.own(_known(key, season, episode) or (f() if f else {}))
    title['playcount'] = 1 if on else 0
    ids = {'tmdb': int(key.partition(':')[2])}
    if imdb.startswith('tt'):
        ids['imdb'] = imdb
    _keep({'on': bool(on), 'key': key, 's': season, 'e': episode, 'ids': ids, 'at': int(time.time()),
           'f': title if on and title.get('file') else None})
    if title.get('file') or not on:
        _draw(on, key, season, episode, title)
    _everywhere(on, key, season, episode)
    if on:
        _finish(key, season, episode, log)
    log('History: {} {}.'.format(key if movie else '{} S{} E{}'.format(key, season, episode), 'watched' if on else 'not watched'))
    threading.Thread(target=tell, args=(log,), name='kodipersonal-history', daemon=True).start()


def _body(m, on):
    what = {'ids': m['ids']}
    when = {'watched_at': time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime(m['at']))} if on else {}
    if m['s'] is None:
        return {'movies': [dict(what, **when)]}
    return {'shows': [dict(what, seasons=[{'number': m['s'], 'episodes': [dict({'number': m['e']}, **when)]}])]}


def tell(log):
    """Trakt gets what it has not heard yet. True when nothing is left to say."""
    from resources.lib import watching
    if not watching.linked():
        return True
    done = 0
    for m in waiting():
        if m.get('told'):
            continue
        try:
            watching.tell('sync/history' if m['on'] else 'sync/history/remove', _body(m, m['on']))
        except Exception as exc:
            log('History: Trakt did not take it, later again ({}).'.format(type(exc).__name__))
            return False
        with LOCK:
            _save([dict(x, told=int(time.time())) if x == m else x for x in waiting()])
        done += 1
    if done:
        xbmcgui.Window(10000).setProperty('TMDbHelper.Widgets.Reload', str(int(time.time())))
        log('History: {} told to Trakt.'.format(done))
    return True


def _number(kind, tmdb, imdb):
    """Trakt's own number of a title."""
    from resources.lib import watching
    way, number = ('imdb', imdb) if imdb else ('tmdb', tmdb)
    for found in watching._ask('search/{}/{}?type={}'.format(way, number, kind)) or []:
        if found.get('type') == kind:
            return found[kind]['ids']['trakt']
    return None


def seen(kind, tmdb, imdb=''):
    """What was watched of a title: 0 or 1 for a film, {season: [episodes]} for a
    series. None: Trakt could not say."""
    from resources.lib import watching
    if not watching.linked() or not (tmdb or imdb):
        return None
    try:
        number = _number(kind, tmdb, imdb)
        if not number:
            return None
        if kind == 'movie':
            out = 1 if watching._ask('sync/history/movies/{}?limit=1'.format(int(number))) else 0
        else:
            out = {}
            for season in (watching._ask('shows/{}/progress/watched?hidden=false&specials=false'.format(int(number))) or {}).get('seasons', []):
                there = [e['number'] for e in season.get('episodes', []) if e.get('completed')]
                if there:
                    out[str(season['number'])] = there
    except Exception as exc:
        xbmc.log('[KODIPERSONAL] History: Trakt did not say ({}).'.format(type(exc).__name__), xbmc.LOGINFO)
        return None
    for m in waiting():
        if m['key'] != '{}:{}'.format(kind, tmdb):
            continue
        if kind == 'movie':
            out = 1 if m['on'] else 0
        else:
            part = [e for e in out.get(str(m['s']), []) if e != m['e']]
            out[str(m['s'])] = sorted(part + [m['e']]) if m['on'] else part
    return out if kind == 'movie' else {season: there for season, there in out.items() if there}
