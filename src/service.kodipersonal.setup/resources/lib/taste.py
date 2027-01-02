# -*- coding: utf-8 -*-
# Lune: what to suggest when nobody asked for anything in particular: the row
# "Surprise me" and the card of the same name (owner, 2027-01-02: "the surprise me
# algorithm sucks, use Trakt, use stuff you want").
#
# It used to be a random page of popular titles for the row, and TMDb's "people
# also liked" for the card. Both use the mind behind Match now (match.py), at a
# table with one chair: your whole history on Trakt and what you gave it there,
# what is close to the titles you cared about most, what Trakt would give you; then
# every title weighed by your genres and languages, how good it is and how many of
# your own titles lead to it. Never something you watched, have on the Watchlist,
# or said no to on a phone; and nothing twice within a month.
#
#   <profile>/rows/picks.json  {"movie"|"show": {"time", "files"}, "seen": {key: when}}
import json
import os
import random
import threading
import time

from resources.lib import files as disk

LOCK = threading.RLock()
CHAIR = 'tv'
MOST = 30                       # kept at once, best first
AGAIN = 30 * 86400
DAY = 24 * 3600
ART = 'https://images.metahub.space/{}/medium/{}/img'
_MIND = [None]


def borrow(mind):
    """MIND(): the one the phones use, so there is one history in memory, not two."""
    _MIND[0] = mind


def _mind(log):
    if _MIND[0] is None:
        from resources.lib import match
        one = match.Brain(log)
        _MIND[0] = lambda: one
    return _MIND[0]()


def _file():
    from resources.lib import rows
    return os.path.join(rows.folder(), 'picks.json')


def _load():
    try:
        with open(_file(), 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        return dict({k: {'time': disk.number(v.get('time')), 'files': disk.rows(v.get('files'))}
                     for k, v in disk.dicts(data).items() if k in ('movie', 'show')}, seen=disk.numbers(data.get('seen')))
    except (OSError, ValueError, AttributeError):
        return {}


def _save(data):
    os.makedirs(os.path.dirname(_file()), exist_ok=True)
    disk.write(_file(), json.dumps(data))


def _refused(brain):
    """What any phone said no to, or has seen."""
    from resources.lib import match
    with brain.lock:
        return {key for mine in brain.data['swipes'].values() for key, said in mine.items() if said[0] != match.YES}


def _card(x):
    """A title as the rows keep it."""
    from resources.lib import hearts
    art = {}
    if x.get('im'):
        art = {'poster': ART.format('poster', x['im']), 'fanart': ART.format('background', x['im']),
               'landscape': ART.format('background', x['im']), 'clearlogo': ART.format('logo', x['im'])}
    for name, part in (('poster', 'p'), ('fanart', 'w_'), ('landscape', 'w_')):
        if x.get(part):
            art[name] = x[part]
    names = {'science-fiction': 'Science Fiction'}
    f = hearts.plain(x['key'], x['t'], x['y'], art, x.get('im') or '', x.get('x') or '')
    f.update(rating=x.get('r') or 0, votes=str(x.get('v') or 0), runtime=int(x.get('len') or 0) * 60,
             genre=[names.get(g, g.replace('-', ' ').title()) for g in x['g'][:3]])
    if x.get('out'):
        f['premiered'] = x['out']
    return f


def think(kind, log, most=MOST):
    """The best MOST titles for you, or [] when nothing is known or nobody answers."""
    from resources.lib import match
    brain, began = _mind(log), time.time()
    room = match.Room(brain, kind)
    room.join(CHAIR)
    room.grow(first=True)                       # your best titles, and Trakt's own ideas
    room.grow()                                 # some more of yours
    with LOCK:
        seen = {k: when for k, when in _load().get('seen', {}).items() if 0 <= time.time() - when < AGAIN}
    out, known = _refused(brain), brain.known(room.people, CHAIR)
    good = [k for k, x in room.table.items() if k not in out and room._fits(x, known)]
    new = [k for k in good if k not in seen]
    if len(new) < most:                         # all seen by now: the ones from longest ago come back
        new += sorted((k for k in good if k in seen), key=seen.get)[:most - len(new)]
    for key in set(room.table) - set(new):
        del room.table[key]
    room.spent = match.LONG * .55               # half way: sure enough, and not all alike
    found = []
    while len(found) < most:
        cards = room._next(CHAIR, 5)
        if not cards:
            break
        for card in cards:
            key = '{}:{}'.format(card['k'], card['id'])
            f = _card(room.table[key])
            f['why'] = card.get('why') or ''
            found.append(f)
    log('Surprise me: {} {} picks from {} titles, {} of yours, in {:.1f} s.'.format(
        len(found), kind, len(room.table), len(brain.data['watched']), time.time() - began))
    return found


def picks(kind, log, fresh=False):
    """Today's list for KIND ('movie' or 'show'), best first; asked when it is old."""
    with LOCK:
        mine = _load().get(kind) or {}
    files = mine.get('files') or []
    if files and not fresh and 0 <= time.time() - mine.get('time', 0) < 2 * DAY:
        return files
    found = think(kind, log)
    if found:
        with LOCK:
            data = _load()
            data[kind] = {'time': int(time.time()), 'files': found}
            _save(data)
        return found
    return files


def shown(keys):
    """These were on screen: others next time."""
    with LOCK:
        data, now = _load(), int(time.time())
        seen = {k: when for k, when in (data.get('seen') or {}).items() if 0 <= now - when < AGAIN}
        seen.update({k: now for k in keys})
        data['seen'] = seen
        _save(data)


def one(files, known=()):
    """One of FILES: mostly from the top."""
    from resources.lib import ratings
    left = [(n, f) for n, f in enumerate(files) if ratings.title_key(f) not in known]
    return random.choices(left, [1 / (1 + n * .12) for n, _f in left])[0][1] if left else None


def row(log):
    """The row on Discover: a new one every day."""
    from resources.lib import ratings
    files = picks('movie', log, fresh=True)[:20]
    shown([ratings.title_key(f) for f in files])
    return files
