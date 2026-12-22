# -*- coding: utf-8 -*-
# KODI_PERSONAL build: IMDb, Rotten Tomatoes critics and audience scores, and
# readable dates for the rows (owner, 2026-12-22).
#
# MDBList answers all three for up to 200 titles in one request (free key, 1000
# requests a day). With only an OMDb key: IMDb and critics, one title per
# request, so only the first cards of a row. Scores are kept on disk for a week
# (titles without a score yet: a day). Keys stay on the Xbox and are never logged.
import json
import os
import time
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote, urlencode
from urllib.request import Request, urlopen

import xbmcaddon

ADDON_ID = 'service.kodipersonal.setup'
TMDBH = 'plugin.video.themoviedb.helper'
WEEK, DAY = 7 * 86400, 86400
OMDB_PER_ROW = 8
KEEP = 3000
AGENT = {'User-Agent': 'Kodi personal build', 'Accept': 'application/json'}
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
DAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')


def _setting(addon_id, key):
    try:
        return (xbmcaddon.Addon(addon_id).getSetting(key) or '').strip()
    except Exception:
        return ''


def title_key(f):
    """'movie:603' or 'show:1399' for a row item (episodes: their show), or ''."""
    query = parse_qs((f.get('file') or '').partition('?')[2])
    props = f.get('customproperties') or {}
    ids = f.get('uniqueid') or {}
    kind = f.get('type')
    tmdb_type = (query.get('tmdb_type') or [''])[0] or props.get('tmdb_type') or ''
    if tmdb_type not in ('movie', 'tv'):
        tmdb_type = 'movie' if kind == 'movie' else 'tv' if kind in ('tvshow', 'season', 'episode') else ''
    tmdb_id = ((query.get('tmdb_id') or [''])[0] or props.get('tvshow.tmdb') or props.get('tmdb_id')
               or ids.get('tvshow.tmdb') or ('' if kind in ('season', 'episode') else ids.get('tmdb')) or '')
    if not tmdb_type or not str(tmdb_id).isdigit():
        return ''
    return '{}:{}'.format('movie' if tmdb_type == 'movie' else 'show', tmdb_id)


def date_text(f, today=None):
    """'Airs tomorrow', 'Airs Wed 24 Dec', 'Aired 20 Dec 2026', 'Released ...'."""
    try:
        day = time.strptime(str(f.get('firstaired') or f.get('premiered') or '')[:10], '%Y-%m-%d')
    except ValueError:
        return ''
    now = today or time.localtime()

    def noon(t):
        return time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 12, 0, 0, 0, 0, -1))

    days = int(round((noon(day) - noon(now)) / 86400.0))
    ahead, past = ('Airs', 'Aired') if f.get('type') == 'episode' else ('Out', 'Released')
    date = '{} {}'.format(day.tm_mday, MONTHS[day.tm_mon - 1])
    if days in (0, 1):
        return '{} {}'.format(ahead, ('today', 'tomorrow')[days])
    if days == -1:
        return past + ' yesterday'
    if 1 < days < 7:
        return '{} {} {}'.format(ahead, DAYS[day.tm_wday], date)
    return '{} {} {}'.format(ahead if days > 0 else past, date, day.tm_year)


def _days_away(text):
    """Days from today to an ISO date, or None."""
    try:
        day = time.strptime(str(text or '')[:10], '%Y-%m-%d')
    except ValueError:
        return None
    now = time.localtime()
    noon = [time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 12, 0, 0, 0, 0, -1)) for t in (now, day)]
    return int(round((noon[1] - noon[0]) / 86400.0))


CINEMA_DAYS = 120       # no digital or disc date known: this long after the premiere


def recent_movie(f):
    """A film new enough that it may not have a digital or disc release yet."""
    if not title_key(f).startswith('movie:'):
        return False
    days = _days_away(f.get('premiered'))
    return days is not None and days > -270


def tag_text(f, home=None):
    """'24 Dec', 'Tomorrow', 'Out 18 Mar', 'In cinemas', or '' when it is out.
    home: first digital or disc date ('' when none is known, None: not asked)."""
    def short(text):
        day = time.strptime(text[:10], '%Y-%m-%d')
        if _days_away(text) > 180:
            return str(day.tm_year)
        return '{} {}'.format(day.tm_mday, MONTHS[day.tm_mon - 1])

    if f.get('type') == 'episode':
        date = str(f.get('firstaired') or f.get('premiered') or '')
        days = _days_away(date)
        if not days or days < 0:
            return ''
        return 'Tomorrow' if days == 1 else short(date)
    premiere = str(f.get('premiered') or '')
    days = _days_away(premiere)
    if days is None:
        return ''
    if not title_key(f).startswith('movie:'):
        return 'Out ' + short(premiere) if days > 0 else ''
    if home:
        away = _days_away(home)
        if away is not None and away <= 0:
            return ''
        return 'Out ' + short(premiere) if days > 0 else 'In cinemas'
    if days > 0:
        return 'Out ' + short(premiere)
    return 'In cinemas' if home == '' and days > -CINEMA_DAYS else ''


class Store(object):
    def __init__(self, folder):
        self.path = os.path.join(folder, 'ratings.json')
        try:
            with open(self.path, 'r', encoding='utf-8') as fh:
                self.data = json.load(fh)
        except Exception:
            self.data = {}

    def get(self, key):
        return self.data.get(key) or {}

    def due(self, key):
        entry = self.data.get(key)
        if not entry:
            return True
        known = entry.get('imdb') or entry.get('critics')
        return not 0 <= time.time() - entry.get('t', 0) < (WEEK if known else DAY)

    def put(self, key, scores):
        self.data[key] = dict(scores, t=int(time.time()))

    def save(self):
        if len(self.data) > KEEP:
            self.data = dict(sorted(self.data.items(), key=lambda kv: kv[1].get('t', 0))[-KEEP:])
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(self.data, fh)
        os.replace(tmp, self.path)


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _mdblist_scores(item):
    found = {r.get('source'): _number(r.get('value')) for r in item.get('ratings') or []
             if isinstance(r, dict)}
    out = {}
    if found.get('imdb'):
        out['imdb'] = '{:.1f}'.format(found['imdb'])
    if found.get('tomatoes'):
        out['critics'] = '{:.0f}%'.format(found['tomatoes'])
    audience = found.get('popcorn') or found.get('tomatoesaudience') or found.get('audience')
    if audience:
        out['audience'] = '{:.0f}%'.format(audience)
    return out


def _call(url, body=None):
    data = json.dumps(body).encode('utf-8') if body is not None else None
    headers = dict(AGENT)
    if data:
        headers['Content-Type'] = 'application/json'
    with urlopen(Request(url, data=data, headers=headers), timeout=10) as resp:
        return json.loads(resp.read(8 * 1024 * 1024).decode('utf-8', 'replace'))


class Fetcher(object):
    def __init__(self, folder, log):
        self.store, self.log, self.pause_until = Store(folder), log, 0

    def update(self, files):
        """Look up the titles of one row. True when a score is new."""
        if time.time() < self.pause_until:
            return False
        mdblist, omdb = _setting(ADDON_ID, 'mdblist_apikey'), _setting(TMDBH, 'omdb_apikey')
        if not mdblist and not omdb:
            return False
        wanted = {}
        for f in files if mdblist else files[:OMDB_PER_ROW]:
            key = title_key(f)
            if key and key not in wanted and self.store.due(key):
                wanted[key] = f
        if not wanted:
            return False
        before = {k: self._scores(k) for k in wanted}
        try:
            if mdblist:
                self._mdblist(mdblist, list(wanted))
            else:
                self._omdb(omdb, wanted)
        except HTTPError as exc:
            # 401/403: wrong key. 429: used up for now.
            self.pause_until = time.time() + 3600
            self.log('Ratings: the service answered {}; next try in an hour.'.format(exc.code))
        except Exception as exc:
            self.pause_until = time.time() + 300
            self.log('Ratings: no answer ({}); next try in 5 minutes.'.format(type(exc).__name__))
        self.store.save()
        return any(self._scores(k) != before[k] for k in wanted)

    def _scores(self, key):
        return {k: v for k, v in self.store.get(key).items() if k != 't'}

    def _mdblist(self, api_key, keys):
        for kind in ('movie', 'show'):
            ids = [int(k.split(':')[1]) for k in keys if k.startswith(kind + ':')][:200]
            if not ids:
                continue
            answer = _call('https://api.mdblist.com/tmdb/{}/?{}'.format(
                kind, urlencode({'apikey': api_key})), {'ids': ids})
            if not isinstance(answer, list):
                raise ValueError('unexpected answer')
            seen = set()
            for item in answer:
                tmdb = (item.get('ids') or {}).get('tmdb') or item.get('tmdbid') or item.get('tmdb_id')
                if tmdb:
                    seen.add(int(tmdb))
                    self.store.put('{}:{}'.format(kind, int(tmdb)), _mdblist_scores(item))
            for tmdb in set(ids) - seen:
                self.store.put('{}:{}'.format(kind, tmdb), {})

    def _omdb(self, api_key, wanted):
        for key, f in wanted.items():
            show = key.startswith('show:')
            query = {'apikey': api_key, 'type': 'series' if show else 'movie',
                     't': f.get('showtitle') or f.get('title') or f.get('label') or ''}
            if f.get('year') and not show:
                query['y'] = f['year']
            answer = _call('https://www.omdbapi.com/?' + urlencode(query, quote_via=quote))
            out = {}
            if _number(answer.get('imdbRating')):
                out['imdb'] = answer['imdbRating']
            for r in answer.get('Ratings') or []:
                if r.get('Source') == 'Rotten Tomatoes':
                    out['critics'] = r.get('Value') or ''
            self.store.put(key, out)
