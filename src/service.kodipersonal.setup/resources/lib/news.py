# -*- coding: utf-8 -*-
# KODI_PERSONAL build: "a new episode is out" on the phones (owner, 2026-12-28).
#
# The TV works out what comes out in the next weeks and hands each phone's relay
# box a sealed note with an hour on it (phone.py sends them). The relay only
# knows when to pass one on, so it also works while the TV is off, for as long
# as AHEAD. Every time the TV is on, the list is made again.
#
# Which shows: on the Watchlist, in Continue Watching or in This Week. Which
# hour: one after it came out, and never at night.
#
#   <profile>/news.json  {"t", "shows": {key: imdb}, "notes": [note]}
#   note   {"at": seconds, "k": "show", "id", "im", "t", "s", "e", "et", "n", "p"}
import calendar
import json
import os
import time

import xbmc

from resources.lib import files as disk, kstate

ROWS = ('for-you-watchlist', 'watchlist-series', 'for-you-continue-watching', 'for-you-this-week')
AHEAD = 42 * 86400
EVERY = 6 * 3600            # look again; sooner when a show was added
MOST_SHOWS, MOST_NOTES = 80, 60
AFTER = 3600                # the file is there about then
MORNING, NIGHT = 9, 23


def followed(rows, short):
    """{key: a title in short} of the shows to watch out for."""
    found = {}
    for row_id in ROWS:
        for f in (rows.load(row_id) or {}).get('files', []):
            item = short(f)
            if item and item['k'] == 'show' and len(found) < MOST_SHOWS:
                old = found.setdefault('show:' + item['id'], item)
                if item.get('im') and not old.get('im'):
                    old['im'] = item['im']
    return found


def _when(text):
    try:
        return calendar.timegm(time.strptime(str(text)[:19], '%Y-%m-%dT%H:%M:%S'))
    except ValueError:
        return None


def hour(out):
    """When to say it: an hour after it came out, or in the morning."""
    at = out + AFTER
    day = time.localtime(at)
    if MORNING <= day.tm_hour < NIGHT:
        return int(at)
    return int(time.mktime((day.tm_year, day.tm_mon, day.tm_mday + (day.tm_hour >= NIGHT), MORNING, 0, 0, 0, 0, -1)))


def notes(show, videos, now, seen=(0, 0)):
    """What to say about SHOW, from the catalogue's episodes. SEEN: (season,
    episode) already watched. Several on one day are one note."""
    days = {}
    for v in videos:
        season, episode, out = v.get('season') or 0, v.get('episode') or v.get('number') or 0, _when(v.get('released') or v.get('firstAired'))
        if not season or not episode or out is None or (season, episode) <= seen:
            continue
        at = hour(out)
        if now < at < now + AHEAD:
            days.setdefault((time.strftime('%Y%m%d', time.localtime(at)), season), []).append((episode, at, str(v.get('name') or v.get('title') or '')))
    out = []
    for (_day, season), listed in sorted(days.items()):
        listed.sort()
        episode, at, title = listed[0]
        note = {k: show[k] for k in ('k', 'id', 'im', 't', 'p') if show.get(k)}
        out.append(dict(note, at=min(x[1] for x in listed), s=season, e=episode, et=title[:120], n=len(listed)))
    return out


def _imdb(show, catalogue):
    """The catalogue knows shows by another number: look it up by name."""
    for near in catalogue.search('tv', show.get('t') or '')[:4]:
        im = str(near.get('imdb_id') or near.get('id') or '')
        if im.startswith('tt') and str((catalogue.details('tv', im) or {}).get('moviedb_id') or '') == show['id']:
            return im
    return ''


def seen_of(rows):
    """{key: (season, episode)} up to where a show was watched, from Continue Watching."""
    out = {}
    from resources.lib import ratings
    for f in (rows.load('for-you-continue-watching') or {}).get('files', []):
        key = ratings.title_key(f)
        if key.startswith('show:') and f.get('season') and f.get('episode'):
            out[key] = (f['season'], f['episode'] if (f.get('resume') or {}).get('position') else f['episode'] - 1)
    return out


class News(object):
    def __init__(self, path, short, log):
        self.path, self.short, self.log = path, short, log
        self.shows, self.notes, self.at = {}, [], 0
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                data = json.load(fh)
            self.shows = {str(k): v for k, v in data['shows'].items() if isinstance(v, str)}
            self.notes, self.at = disk.rows(data['notes']), float(data['t'])
        except Exception:
            pass

    def due(self):
        """Is it time to look again? Not during a film."""
        if kstate.has_video():
            return False
        from resources.lib import rows
        age = time.time() - self.at
        return not 0 <= age < EVERY or (age > 60 and set(followed(rows, self.short)) != set(self.shows))

    def look(self, wait):
        """Ask the catalogue about every show. WAIT(seconds) is true when Kodi
        closes. True when the notes are other ones now."""
        from resources.lib import quicksearch, rows
        catalogue = quicksearch.Catalogue()     # one of our own: its answers are not kept
        shows, seen, now = followed(rows, self.short), seen_of(rows), time.time()
        known, found, missed = {}, [], 0
        for key, show in shows.items():
            while kstate.has_video():
                if wait(5):
                    return False
            if wait(0.3):
                return False
            try:
                im = show.get('im') or self.shows.get(key) or _imdb(show, catalogue)
                known[key] = im
                if im:
                    found += notes(dict(show, im=im), catalogue.details('tv', im).get('videos') or [], now, seen.get(key, (0, 0)))
            except Exception:
                missed += 1
                known[key] = self.shows.get(key, '')
                found += [n for n in self.notes if 'show:{}'.format(n.get('id')) == key and n['at'] > now]
                if missed > 3 and missed == len(known):
                    self.log('News: the catalogue does not answer.')
                    self.at = now - EVERY + 900         # in a quarter of an hour again
                    return False
            catalogue.answers.clear()
        found.sort(key=lambda n: n['at'])
        for a, b in zip(found, found[1:]):              # the relay keeps one note per moment
            b['at'] = max(b['at'], a['at'] + 1)
        found = found[:MOST_NOTES]
        changed, self.shows, self.notes, self.at = found != self.notes, known, found, now
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        disk.write(self.path, json.dumps({'t': now, 'shows': known, 'notes': found}))
        self.log('News: {} coming up from {} shows.'.format(len(found), len(shows)), xbmc.LOGINFO)
        return changed
