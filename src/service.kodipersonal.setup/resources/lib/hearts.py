# -*- coding: utf-8 -*-
# KODI_PERSONAL build: what a phone or the TV puts on the Watchlist or takes
# off it, at once here, on the phones, and then on Trakt (2026-12-28). Trakt's list takes minutes to come
# back, and it may be away or not linked, so ours is laid over it:
#
#   <profile>/hearts.json  {"on":  {key: {"t", "ids", "f", "told"}},   first in the row
#                           "off": {key: {"t", "ids", "told"}}}        left out of the row
#   key 'movie:603' or 'show:1399' (ratings.title_key)
import json
import os
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import files as disk, ratings

ADDON_ID = 'service.kodipersonal.setup'
ROWS = {'for-you-watchlist': None, 'watchlist-series': 'show', 'watchlist-movies': 'movie'}   # their kind
PAGE = 20                   # TMDb Helper hands out this many: fewer is the whole list
IN_FRONT = 21 * 86400       # a phone's titles stay first this long
GONE = 2 * 86400            # until Trakt's own copy has surely forgotten it
LOCK = threading.RLock()


def _file():
    return xbmcvfs.translatePath('special://profile/addon_data/{}/hearts.json'.format(ADDON_ID))


def load():
    try:
        with open(_file(), 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        return {'on': disk.dicts(data['on']), 'off': disk.dicts(data['off'])}
    except Exception:
        return {'on': {}, 'off': {}}


def save(data):
    now = time.time()
    data['off'] = {k: v for k, v in data['off'].items() if not v.get('told') or now - v['t'] < GONE}
    os.makedirs(os.path.dirname(_file()), exist_ok=True)
    disk.write(_file(), json.dumps(data))


def merge(files, data=None, now=None, linked=True, kind=None):
    """A Watchlist row: Trakt's titles with ours laid over them. FILES None:
    Trakt could not say. KIND: only 'movie' or 'show'."""
    data, now = data or load(), now or time.time()
    if not data['on'] and not data['off']:
        return files
    theirs, order = {}, []
    for f in files or []:
        key = ratings.title_key(f)
        if key in data['off'] and (now - data['off'][key]['t'] < GONE or not data['off'][key].get('told')):
            continue
        theirs[key or f.get('file')] = f
        order.append(key or f.get('file'))
    front = []
    for key, heart in sorted(data['on'].items(), key=lambda pair: -pair[1]['t']):
        if kind and not key.startswith(kind + ':'):
            continue
        if now - heart['t'] > IN_FRONT and key not in theirs and linked and heart.get('told') and files is not None:
            continue                        # taken off elsewhere since
        if key in theirs and now - heart['t'] > IN_FRONT:
            continue                        # an ordinary one by now, at Trakt's place
        front.append(theirs.pop(key, None) or heart['f'])
    if files is None and not front:
        return None
    return front + [theirs[key] for key in order if key in theirs]


def seen(files):
    """Trakt's whole list (both kinds) as it came: a title it knew and no longer has was taken off
    on another device; do not hold on to it."""
    if len(files) >= PAGE:
        return
    keys = {ratings.title_key(f) for f in files}
    with LOCK:
        data, changed = load(), False
        for key, heart in list(data['on'].items()):
            if key in keys and not heart.get('there'):
                heart['there'] = changed = True
            elif key not in keys and heart.get('there'):
                data['on'].pop(key)
                changed = True
        if changed:
            save(data)


def set_heart(on, key, ids, f):
    with LOCK:
        data = load()
        data['on'].pop(key, None)
        data['off'].pop(key, None)
        data['on' if on else 'off'][key] = dict({'t': time.time(), 'ids': ids, 'told': False}, **({'f': f} if on else {}))
        save(data)


def lay(row_id, files):
    """For rows.refresh: what a fetched Watchlist row shows."""
    from resources.lib import watching
    if files is not None and ROWS[row_id] is None:
        seen(files)
        if any(not heart.get('told') for part in load().values() for heart in part.values()):
            tell(lambda text, level=xbmc.LOGINFO: xbmc.log('[KODIPERSONAL] ' + text, level))
    return merge(files, linked=watching.linked(), kind=ROWS[row_id])


_LISTED = [None, frozenset()]


def listed():
    """The keys of everything on the Watchlist, as the rows show it. Asked often:
    read again only when one of the files changed."""
    from resources.lib import rows
    paths = [_file()] + [os.path.join(rows.folder(), row_id + '.json') for row_id in ROWS]
    stamps = []
    for path in paths:
        try:
            stamps.append(os.stat(path).st_mtime)
        except OSError:
            stamps.append(0)
    if stamps != _LISTED[0]:
        data = load()
        keys = set(data['on'])
        for row_id in ROWS:
            keys.update(ratings.title_key(f) for f in (rows.load(row_id) or {}).get('files', []))
        _LISTED[:] = stamps, frozenset(keys - set(data['off']) - {''})
    return _LISTED[1]


def plain(key, title, year=0, art=None, imdb='', plot=''):
    """A row's title made from the little we know; Trakt's own replaces it later."""
    movie, tmdb = key.startswith('movie:'), key.partition(':')[2]
    kind = 'movie' if movie else 'tv'
    return {'label': title, 'title': title, 'type': 'movie' if movie else 'tvshow',
            'filetype': 'file' if movie else 'directory', 'year': int(year or 0), 'plot': plot,
            'file': 'plugin://plugin.video.themoviedb.helper/?info={}&tmdb_type={}&tmdb_id={}'.format(
                'play' if movie else 'details', kind, tmdb),
            'art': art or {}, 'uniqueid': dict({'tmdb': tmdb}, **({'imdb': imdb} if imdb else {})),
            'customproperties': {'tmdb_type': kind, 'tmdb_id': tmdb}}


def own(f):
    """A copy for a row of ours: without what belonged to the row it came from."""
    f = dict(f, customproperties={k: v for k, v in (f.get('customproperties') or {}).items() if not k.startswith('kp.')})
    f.pop('resume', None)
    return f


def _known(key):
    """The same title in one of the other rows: with everything about it."""
    from resources.lib import rows
    kind = 'movie' if key.startswith('movie:') else 'tvshow'
    for row_id in rows.sources():
        for f in (rows.load(row_id) or {}).get('files', []):
            if f.get('type') == kind and ratings.title_key(f) == key:
                return f
    return None


def _changed(log):
    redraw(log)
    threading.Thread(target=tell, args=(log,), name='kodipersonal-hearts', daemon=True).start()


def add(key, card, log):
    """The TV's own menu and the title's page: on the Watchlist here, on the
    phones and on Trakt. CARD: a function that makes the title, if no row has it."""
    if not key:
        return
    f = own(_known(key) or card())
    ids = {'tmdb': int(key.partition(':')[2])}
    imdb = str((f.get('uniqueid') or {}).get('imdb') or '')
    if imdb.startswith('tt'):
        ids['imdb'] = imdb
    set_heart(True, key, ids, f)
    log('Watchlist: {} added on the TV.'.format(key))
    _changed(log)


def remove(key, log):
    """The same, off the Watchlist."""
    if not key:
        return
    set_heart(False, key, {'tmdb': int(key.partition(':')[2])}, None)
    log('Watchlist: {} removed on the TV.'.format(key))
    _changed(log)


def redraw(log=None):
    """Lay ours over what is on disk and show it, without asking anyone."""
    from resources.lib import rows, watching
    changed, linked = False, watching.linked()
    for row_id, kind in ROWS.items():
        entry = rows.load(row_id)
        fresh = entry is None
        if fresh:
            entry = {'time': 0, 'reload': '', 'files': []}
        files = merge(entry['files'], linked=linked, kind=kind)
        if files == entry['files']:
            continue
        entry['files'], changed = files, True
        rows.save(row_id, entry)
        rows.prepare(row_id, rows.sources().get(row_id, ''), entry)
        xbmcgui.Window(10000).setProperty('KP.Row.' + row_id, str(int(time.time() * 10)))
    if changed and log:
        log('Watchlist: changed.')
    return changed


def tell(log):
    """Trakt gets what it has not heard yet. True when nothing is left to say."""
    from resources.lib import watching
    if not watching.linked():
        return True
    with LOCK:
        todo = [(way, key, heart['t'], heart['ids']) for way, part in load().items()
                for key, heart in part.items() if not heart.get('told')]
    done = 0
    for way, key, when, ids in sorted(todo, key=lambda x: x[2]):
        body = {'movies' if key.startswith('movie:') else 'shows': [{'ids': ids}]}
        try:
            watching.tell('sync/watchlist' if way == 'on' else 'sync/watchlist/remove', body)
        except Exception as exc:
            log('Watchlist: Trakt did not take it, later again ({}).'.format(type(exc).__name__), xbmc.LOGINFO)
            return False
        with LOCK:
            data = load()
            heart = data[way].get(key)
            if heart and heart['t'] == when:
                heart['told'] = True
                save(data)
        done += 1
    if done:
        # Everything of Trakt's is asked again when nobody is busy (rows.Keeper).
        xbmcgui.Window(10000).setProperty('TMDbHelper.Widgets.Reload', str(int(time.time())))
        log('Watchlist: {} told to Trakt.'.format(done))
    return True
