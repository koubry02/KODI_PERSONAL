# -*- coding: utf-8 -*-
# KODI_PERSONAL build: Match, finding something to watch by swiping on the phone
# (owner, 2026-12-29): alone until one is right, or two people until both say yes.
#
# "It needs to give good suggestions, no random stuff." So nothing here is drawn
# blindly. A title gets on the table because it is close to something you
# watched, because Trakt thinks it is for you, or because it fits what you asked
# for tonight, and never below QUALITY. Then every card is weighed (Room._worth):
#
#   how many of your own titles lead to it, and how much you cared about those
#   what you watch by genre, compared to what everybody watches
#   the language you watch in, how good it is, how long it is late at night
#   what this phone swiped before, and twice as much what it swiped just now
#   for two: the one who likes it less counts most
#
# A yes brings what is close to that title in; a no takes its kind down a little.
# With two, what one refused is not shown to the other (it could never match),
# and what one liked comes up soon for the other, without a word about it.
#
# Any number of phones can sit down (eight at most, as many as can be linked). With
# two, one no is enough to take a card away; with more, about half of them. What one
# has seen and loved can still be for the others; at the end the phone says so:
# "Sara loved it".
#
# Everybody has a switch (films or series) and moods of their own. Nobody's switch
# moves because somebody else touched theirs: when they differ, the table has both.
# Each sees more of what they asked for at first, what gets the yeses takes over,
# and the last three have at least one of each.
#
# It ends (owner: "it shouldn't take more than 1 min, max 2"). Room.heat goes from
# 0 to 1 with every swipe and every second somebody thinks. The first cards are
# wide apart, to learn what tonight is about; then it narrows: what one liked
# comes to the other at once, close to what both liked. At 1 the cards stop and
# the best three lie on the table, the same for everybody: tap one. Two who tap
# different ones get the one that suits both best. The phone shows none of this,
# only a thin line that fills.
#
# Trakt's history is used when Trakt is linked; without it, the rows on Home and
# what TMDb recommends for them.
#
#   <profile>/match.json {"at", "watched": [...], "swipes": {phone: {key: [yes, genres, when]}}}
import json
import math
import os
import random
import threading
import time

import xbmcvfs

from resources.lib import files as disk

DATA = 'special://profile/addon_data/service.kodipersonal.setup/match.json'
ART = 'https://images.metahub.space/{}/medium/{}/img'
FRESH, IDLE = 12 * 3600, 20 * 60        # ask Trakt again; a table nobody touched is closed
QUALITY, HEARD_OF = 6.7, 250            # rating and votes on Trakt
SWIPES = 400
PATIENCE = 20                           # seconds for the others to tap one of the three
NO, YES, SEEN, SEEN_GOOD, SEEN_BAD = 0, 1, 2, 3, 4        # the last three: watched already, and how it was
WATCHED = (SEEN, SEEN_GOOD, SEEN_BAD)
TELLS = {NO: -.13, YES: .22, SEEN: 0, SEEN_GOOD: .34, SEEN_BAD: -.24}       # what one swipe says about its genres
ENOUGH, LONG = 15, 70                 # swipes each, or seconds, until the last three
# How much of what people watch is of each kind, about. Only what you watch more
# (or less) than that says something about you.
USUAL = {'drama': .45, 'comedy': .30, 'thriller': .28, 'action': .27, 'adventure': .22, 'crime': .18, 'science-fiction': .16,
         'romance': .15, 'fantasy': .14, 'mystery': .13, 'horror': .10, 'animation': .11, 'family': .09, 'history': .05,
         'war': .04, 'music': .03, 'documentary': .05, 'western': .02, 'superhero': .07, 'anime': .04, 'reality': .03}
MOODS = {
    'light': {'comedy': 1.0, 'romance': .4, 'family': .4, 'animation': .3, 'horror': -1.2, 'war': -1.0, 'thriller': -.6, 'crime': -.4, 'drama': -.3},
    'tense': {'thriller': 1.0, 'crime': .6, 'mystery': .6, 'horror': .3, 'comedy': -.9, 'family': -1.2, 'romance': -.5, 'animation': -.6},
    'moving': {'drama': .8, 'romance': .5, 'history': .3, 'music': .4, 'action': -.8, 'horror': -1.2, 'superhero': -1.0, 'comedy': -.2},
    'big': {'adventure': .8, 'science-fiction': .7, 'fantasy': .7, 'action': .6, 'romance': -.5, 'documentary': -.8},
    'short': {},
}
ASK_FOR = {'light': 'comedy', 'tense': 'thriller,mystery', 'moving': 'drama,romance', 'big': 'science-fiction,adventure,fantasy'}
SHORT = {'movie': 100, 'show': 35}
MOOD = '*mood'                          # in a taste, next to the genres


def _file():
    return xbmcvfs.translatePath(DATA)


def slugs(names):
    out = []
    for name in names or []:
        for part in str(name).lower().replace('sci-fi', 'science-fiction').split('&'):
            part = part.strip().replace(' ', '-')
            if part and part not in out:
                out.append(part)
    return out


def from_trakt(kind, x):
    """A title of Trakt's as we keep it, or None."""
    ids = x.get('ids') or {}
    if not ids.get('tmdb') or not x.get('title'):
        return None
    imdb = str(ids.get('imdb') or '')
    return {'k': kind, 'key': '{}:{}'.format(kind, ids['tmdb']), 'id': str(ids['tmdb']), 'im': imdb if imdb.startswith('tt') else '',
            't': x['title'], 'y': x.get('year') or 0, 'g': slugs(x.get('genres')), 'r': float(x.get('rating') or 0), 'v': x.get('votes') or 0,
            'len': x.get('runtime') or 0, 'lang': x.get('language') or '', 'x': (x.get('overview') or '')[:420],
            'out': str(x.get('released') or x.get('first_aired') or '')[:10]}


class Brain(object):
    """What is known about your taste, and where new titles come from."""

    def __init__(self, log):
        self.log = log
        self.lock = threading.RLock()
        self.near = {}                      # what is close to a title, kept while Kodi runs
        try:
            with open(_file(), 'r', encoding='utf-8') as fh:
                data = json.load(fh)
            self.data = {'at': disk.number(data.get('at')),
                         'watched': [x for x in disk.rows(data.get('watched')) if {'key', 'k', 'g', 'w', 't'} <= set(x)],
                         'swipes': {phone: {k: v for k, v in mine.items() if isinstance(v, list) and len(v) == 3}
                                    for phone, mine in disk.dicts(data.get('swipes')).items()}}
        except Exception:
            self.data = {'at': 0, 'watched': [], 'swipes': {}}

    def save(self):
        with self.lock:
            path = _file()
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                disk.write(path, json.dumps(self.data))
            except Exception as exc:            # a full disk must not take the evening with it
                self.log('Match: could not keep the swipes ({}).'.format(type(exc).__name__))

    # -- Trakt --

    @staticmethod
    def linked():
        from resources.lib import watching
        return watching.linked()

    def ask(self, path):
        from resources.lib import watching
        try:
            return watching._ask(path) or []
        except Exception as exc:
            self.log('Match: Trakt did not answer {} ({}).'.format(path.split('?')[0], type(exc).__name__))
            return []

    @staticmethod
    def _together(works):
        """Several questions at once; returns when all are answered."""
        threads = [threading.Thread(target=w, daemon=True) for w in works]
        for t in threads:
            t.start()
        for t in threads:
            t.join(15)

    def learn(self):
        """Your history, with how much each title says about you."""
        if self.data['watched'] and 0 <= time.time() - self.data['at'] < FRESH:
            return
        got = {}
        if self.linked():
            def get(name, path):
                got[name] = self.ask(path)
            self._together([lambda n=n, p=p: get(n, p) for n, p in (
                ('movie', 'sync/watched/movies?extended=full'), ('show', 'sync/watched/shows?extended=full,noseasons'),
                ('stars', 'sync/ratings/all'))])
        stars = {}
        for x in got.get('stars') or []:
            kind = x.get('type')
            if kind in ('movie', 'show') and (x.get(kind) or {}).get('ids', {}).get('tmdb'):
                stars['{}:{}'.format(kind, x[kind]['ids']['tmdb'])] = x.get('rating') or 0
        watched = []
        for kind in ('movie', 'show'):
            for x in got.get(kind) or []:
                title = from_trakt(kind, x.get(kind) or {})
                if title:
                    title['w'] = round(self._cared(kind, x, stars.get(title['key'])), 3)
                    for part in ('x', 'v', 'len', 'out'):
                        title.pop(part)
                    watched.append(title)
        if watched:
            with self.lock:
                self.data.update(at=time.time(), watched=watched)
            self.save()
        elif not self.data['watched']:
            with self.lock:                                 # no Trakt: what the rows know
                self.data['watched'] = self._from_rows()

    @staticmethod
    def _cared(kind, x, stars):
        if stars:
            return (stars - 5.5) / 3.0
        try:
            age = (time.time() - time.mktime(time.strptime(str(x.get('last_watched_at'))[:10], '%Y-%m-%d'))) / 86400
        except ValueError:
            age = 700
        new = .25 + 1.0 / (1 + max(0, age) / 240)
        plays = x.get('plays') or 1
        if kind == 'show':
            if plays < 3 and age > 30:
                return -.3                                  # tried and left
            return new * min(1.5, .4 + plays / 12.0)
        return new * (1.3 if plays > 1 else 1)

    @staticmethod
    def _from_rows():
        from resources.lib import ratings, rows
        out = {}
        for row_id, weight in (('for-you-recently-watched', 1.0), ('for-you-continue-watching', .9), ('for-you-watchlist', .5)):
            for place, f in enumerate((rows.load(row_id) or {}).get('files', [])):
                key = ratings.title_key(f)
                title = f.get('showtitle') or f.get('title') or f.get('label')
                if key and title and key not in out:
                    out[key] = {'k': key.partition(':')[0], 'key': key, 'id': key.partition(':')[2], 'im': '', 't': title,
                                'y': f.get('year') or 0, 'g': slugs(f.get('genre') if isinstance(f.get('genre'), list) else []),
                                'r': 0, 'lang': '', 'w': weight / (1 + place * .05)}
                    if weight == .5:
                        out[key]['want'] = 1            # wanted, not seen
        return list(out.values())

    def close_to(self, title):
        """Titles close to one, best first."""
        key = title['key']
        if key not in self.near:
            kind = title['k']
            if self.linked():
                found = [from_trakt(kind, x) for x in self.ask('{}s/{}/related?extended=full&limit=30'.format(
                    kind, title.get('im') or self._number(kind, title['id'])))]
            else:
                found = self._from_tmdb(kind, title['id'])
            if len(self.near) > 250:
                self.near.clear()
            self.near[key] = [f for f in found if f]
        return self.near[key]

    def _number(self, kind, tmdb):
        got = self.ask('search/tmdb/{}?type={}'.format(tmdb, kind))
        return ((got[0].get(kind) or {}).get('ids') or {}).get('trakt') if got else tmdb

    @staticmethod
    def _from_tmdb(kind, tmdb, **more):
        from resources.lib import phone, rows, surprise
        path = surprise._path(info='recommendations', tmdb_type='movie' if kind == 'movie' else 'tv', tmdb_id=tmdb)
        out = []
        for f in rows._directory(path) or []:
            short = phone.short(f)
            if short:
                out.append(Brain._ours(kind, f, short))
        return out

    def anything(self, kind):
        """For a box that knows nothing about you yet: what the rows on Home have."""
        from resources.lib import phone, rows
        out = []
        for row_id in rows.sources():
            for f in (rows.load(row_id) or {}).get('files', []):
                short = phone.short(f)
                if short and short['k'] == kind and f.get('type') != 'episode' and short['id'] not in [x['id'] for x in out]:
                    out.append(self._ours(kind, f, short))
        random.shuffle(out)
        return out

    @staticmethod
    def _ours(kind, f, short):
        return {'k': kind, 'key': '{}:{}'.format(kind, short['id']), 'id': short['id'], 'im': short.get('im', ''), 't': short['t'],
                'y': short.get('y', 0), 'g': slugs(f.get('genre') if isinstance(f.get('genre'), list) else []), 'r': float(f.get('rating') or 7.0),
                'v': 1000, 'len': 0, 'lang': '', 'x': str(f.get('plot') or '')[:420], 'out': '', 'p': short.get('p', ''), 'w_': short.get('w', '')}

    def for_you(self, kind):
        """What Trakt itself would give you."""
        if not self.linked():
            return []
        return [f for f in (from_trakt(kind, x) for x in self.ask(
            'recommendations/{}s?extended=full&limit=60&ignore_collected=false&ignore_watchlisted=true'.format(kind))) if f]

    def for_mood(self, kind, mood):
        if not self.linked():
            return []
        more = '&runtimes=40-{}'.format(SHORT['movie']) if mood == 'short' and kind == 'movie' else '&runtimes=15-{}'.format(SHORT['show']) if mood == 'short' else \
            '&genres=' + ASK_FOR[mood]
        out = []
        for what in ('popular', 'watched/yearly'):
            for x in self.ask('{}s/{}?extended=full&limit=60&ratings=72-100{}'.format(kind, what, more)):
                f = from_trakt(kind, x.get(kind) or x)
                if f:
                    out.append(f)
        return out

    # -- what it all says --

    def likes(self, phone):
        """{genre: from about -1 (never) to 1 (your thing)} for one phone."""
        weight, total = {}, 0.0
        with self.lock:
            swipes = list((self.data['swipes'].get(phone) or {}).values())
        for x in self.data['watched']:
            total += max(0, x['w'])
            for g in x['g']:
                weight[g] = weight.get(g, 0) + x['w']
        out = {}
        for g in set(USUAL) | set(weight):
            if total >= 3:
                share, usual = max(0, weight.get(g, 0)) / total, USUAL.get(g, .04)
                out[g] = max(-1.0, min(1.0, math.log((share + .02) / (usual + .02)) * .8)) * min(1, total / 12)
        now = time.time()
        for yes, genres, when in swipes:
            by = TELLS.get(yes, 0) * (.35 + .65 / (1 + (now - when) / (60 * 86400)))
            for g in genres:
                out[g] = max(-1.6, min(1.6, out.get(g, 0) + by / max(1, len(genres)) * 2))
        return out

    def languages(self):
        count = {}
        for x in self.data['watched']:
            if x.get('lang'):
                count[x['lang']] = count.get(x['lang'], 0) + 1
        total = sum(count.values())
        return {k for k, v in count.items() if v >= max(2, total * .03)}

    def swiped(self, phone, title, yes):
        with self.lock:
            mine = self.data['swipes'].setdefault(phone, {})
            mine[title['key']] = [yes, title['g'][:4], int(time.time())]
            for key in sorted(mine, key=lambda k: mine[k][2])[:-SWIPES]:
                del mine[key]

    def unswiped(self, phone, key):
        with self.lock:
            (self.data['swipes'].get(phone) or {}).pop(key, None)

    def fan(self, phone, key):
        """This one has seen it, and loved it."""
        return ((self.data['swipes'].get(phone) or {}).get(key) or [None])[0] == SEEN_GOOD

    def known(self, phones, viewer=None):
        """Never on the table: watched, on the Watchlist, or swiped away lately.
        What one of several has seen and loved stays, for the others."""
        from resources.lib import hearts, history
        out = {x['key'] for x in self.data['watched']} | set(hearts.listed())
        out |= {m['key'] for m in history.waiting() if m.get('on')}
        now = time.time()
        for phone in list(phones):
            with self.lock:
                swipes = list((self.data['swipes'].get(phone) or {}).items())
            for key, (yes, _g, when) in swipes:
                if yes == SEEN_GOOD and len(phones) > 1 and phone != viewer:
                    continue
                if yes in WATCHED or now - when < (45 if yes == NO else 7) * 86400:
                    out.add(key)
        return out


class Room(object):
    """One table: who sits at it, what they said, and what comes next."""

    def __init__(self, brain, kind='movie', mood='', name=str):
        self.brain, self.kind, self.mood, self.name = brain, kind, mood, name      # as it was opened
        self.people = {}                    # phone: {'votes': {key: 0|1|2}, 'shown': [keys], 'kind', 'mood'}
        self.table = {}                     # key: title
        self.lead = {}                      # key: [how strongly it was brought up, by which of your titles]
        self.used = set()                   # titles that were asked about
        self.lock = threading.RLock()
        self.touched = time.time()
        self.growing = 0
        self.spent = self.swipes = 0.0      # since the start, or since "none of these"
        self.last = []                      # the three at the end
        self.tries, self.tired, self.tired_of = 0, {}, set()        # "try again": what was the wrong idea
        self.watched = {}                   # films swiped as watched already, for Trakt
        self.picks = {}

    def join(self, phone):
        with self.lock:
            return self.people.setdefault(phone, {'votes': {}, 'shown': [], 'kind': self.kind, 'mood': self.mood})

    def leave(self, phone):
        """True when it sat here."""
        with self.lock:
            return self.people.pop(phone, None) is not None

    def kinds(self):
        """What is on the table: films, series, or both when they differ."""
        return sorted({p['kind'] for p in self.people.values()} or {self.kind})

    def heat(self):
        return min(1.0, max(self.swipes / (ENOUGH * max(1, len(self.people))), self.spent / LONG))

    # -- new titles on the table --

    def _put(self, titles, much, why):
        with self.lock:
            for place, x in enumerate(titles):
                self.table.setdefault(x['key'], x)
                lead = self.lead.setdefault(x['key'], [0.0, '', 0.0])
                by = much / (1 + place * .07)
                lead[0] += by
                if why and by > lead[2]:
                    lead[1], lead[2] = why, by

    def _seeds(self, kind, mood, most):
        """Some of your titles, the ones you cared about most of all."""
        mine = [x for x in self.brain.data['watched'] if x['k'] == kind and x['w'] > .15 and x['key'] not in self.used]
        if len(mine) < 3:                   # few of this kind: any help is welcome
            mine = [x for x in self.brain.data['watched'] if x['k'] == kind and x['w'] > 0 and x['key'] not in self.used]
        feel = MOODS.get(mood, {})
        weigh = [max(.02, x['w'] ** 1.6 * (1 + max(-.8, sum(feel.get(g, 0) for g in x['g']) / max(1, len(x['g']))))) for x in mine]
        out = []
        while mine and len(out) < most:
            i = random.choices(range(len(mine)), weigh)[0]
            out.append(mine.pop(i))
            weigh.pop(i)
        self.used.update(x['key'] for x in out)
        return out

    def grow(self, seeds=None, first=False):
        """Ask for more. SEEDS: titles just liked, they lead now."""
        self.brain.learn()
        works = []

        def near(x, much):
            self._put(self.brain.close_to(x), much, x['t'])
        if seeds:
            self.used.update(x['key'] for x in seeds)
            works = [lambda x=x: near(x, 1.5) for x in seeds]
        else:
            with self.lock:
                wishes = sorted({(p['kind'], p['mood']) for p in self.people.values()})
            for kind, mood in wishes:
                works += [lambda x=x: near(x, .5 + x['w']) for x in self._seeds(kind, mood, 6 if len(wishes) == 1 else 4)]
                if first:
                    works.append(lambda k=kind: self._put(self.brain.for_you(k), .6, ''))
                    if mood:
                        works.append(lambda k=kind, m=mood: self._put(self.brain.for_mood(k, m), .8, ''))
        self.brain._together(works)
        if not seeds:
            for kind in self.kinds():
                if sum(x['k'] == kind for x in list(self.table.values())) < 12:
                    self._put(self.brain.anything(kind), .3, '')

    def grow_soon(self, seeds=None):
        def work():
            try:
                self.grow(seeds)
            except Exception as exc:
                self.brain.log('Match: {} {}'.format(type(exc).__name__, str(exc)[:120]))
            finally:
                with self.lock:
                    self.growing -= 1
        with self.lock:
            if self.growing > 1:
                return
            self.growing += 1
        threading.Thread(target=work, name='kodipersonal-match', daemon=True).start()

    # -- what comes next --

    def _tonight(self, person):
        """{genre: how much} from what this person said at this table."""
        out = {}
        for key, yes in person['votes'].items():
            genres = (self.table.get(key) or {}).get('g') or []
            for g in genres:
                out[g] = out.get(g, 0) + 2.2 * TELLS.get(yes, 0) / len(genres)
        return out

    def _tastes(self):
        """What each at the table likes: always, and tonight."""
        out = []
        for phone, person in self.people.items():
            likes, now = self.brain.likes(phone), self._tonight(person)
            taste = {g: likes.get(g, 0) + max(-1, min(1, now.get(g, 0))) for g in set(likes) | set(now)}
            taste[MOOD] = person['mood']
            if len(self.kinds()) > 1:       # they asked for different things: what gets the yeses takes over
                for kind in ('movie', 'show'):
                    said = [TELLS[v] for k, v in person['votes'].items() if k.startswith(kind)]
                    taste[kind] = (.25 if kind == person['kind'] else -.35) + max(-.5, min(.8, 1.2 * sum(said)))
            out.append(taste)
        return out

    def _refused(self):
        """Titles that are out: one no when there are two, about half with more."""
        no = {}
        for p in self.people.values():
            for k, said in p['votes'].items():
                if said not in (YES, SEEN_GOOD):
                    no[k] = no.get(k, 0) + 1
        return {k for k, n in no.items() if n > (len(self.people) - 1) // 2}

    def _wants(self, phone, key):
        return self.people[phone]['votes'].get(key) == YES or self.brain.fan(phone, key)

    def _joint(self, x, tastes, langs, late):
        each = [self._worth(x, likes, langs, late) for likes in tastes]
        return each[0] if len(each) == 1 else .7 * min(each) + .3 * sum(each) / len(each)

    def _worth(self, x, likes, langs, late):
        genres = x['g'] or ['drama']
        worth = 1.5 * (1 - math.exp(-self.lead[x['key']][0]))
        mood = likes.get(MOOD, '')
        worth += likes.get(x['k'], 0)
        worth += (.9 if mood in ('', 'short') else .5) * sum(likes.get(g, 0) for g in genres) / len(genres)
        worth += .4 * (min(9, x['r']) - 7.2)
        worth += .12 * min(2, math.log10(max(10, x['v'])) - 3)
        if self.tries:
            worth -= sum(self.tired.get(g, 0) for g in genres[:3]) + .5 * (self.lead[x['key']][1] in self.tired_of)
            worth += .25 * self.tries * (min(9, x['r']) - 7.4)
        feel = MOODS.get(mood, {})
        if feel:
            worth += 1.9 * max(-1.5, min(1, sum(feel.get(g, 0) for g in genres)))     # what was asked for tonight comes first
        if mood == 'short' and x['len']:
            worth += .6 if x['len'] <= SHORT[x['k']] else -2.5
        if langs and x['lang'] and x['lang'] not in langs:
            worth -= .55
        if late and x['k'] == 'movie' and x['len'] > 125:
            worth -= .3
        return worth

    def _fits(self, x, known):
        if x['key'] in known or x['k'] not in self.kinds() or x['r'] < QUALITY or x['v'] < HEARD_OF:
            return False
        return not x['out'] or x['out'] < time.strftime('%Y-%m-%d', time.localtime(time.time() - 45 * 86400))

    def next(self, phone, n):
        """The best N cards for this phone. Empty only when there is nothing left."""
        for again in range(3):
            with self.lock:
                if phone not in self.people:
                    return []
                cards = self._next(phone, n)
                left = len(self.table) - len(self.people[phone]['shown'])
            if len(cards) >= min(n, 2) or again == 2:
                break
            self.grow(first=again == 0 and not self.table)
        if left < 25:
            self.grow_soon()
        return cards

    def _next(self, phone, n):
        me, others = self.people[phone], [p for q, p in self.people.items() if q != phone]
        known = self.brain.known(self.people, phone)
        for p in self.people.values():      # what was said here counts here, whatever is kept
            known -= {k for k, v in p['votes'].items() if v in (YES, SEEN_GOOD)}
        refused = self._refused()
        done = set(me['shown'])
        tastes, langs, heat = self._tastes(), self.brain.languages(), self.heat()
        hour = time.localtime().tm_hour
        late = hour >= 22 or hour < 4
        found = []
        for key, x in self.table.items():
            if key in done or key in refused or not self._fits(x, known):
                continue
            worth = self._joint(x, tastes, langs, late)
            if x['k'] == me['kind']:
                worth += 1.1 * (1 - heat)   # at first more of what this one asked for
            if any(self.brain.fan(p, key) for p in self.people if p != phone):
                worth += .5 + heat
            if any(p['votes'].get(key) == YES for p in others):
                worth += 1.0 + 2.5 * heat   # somebody here wants it: soon, and silently
            found.append((worth, key, x))
        found.sort(key=lambda f: -f[0])
        found, out = found[:60], []
        last = [self.table[k] for k in me['shown'][-3:] if k in self.table]
        while found and len(out) < n:       # not three of the same in a row
            def fresh(f):
                same = sum(len(set(f[2]['g'][:3]) & set(y['g'][:3])) / 3.0 for y in last[-2:])
                mine = self.lead[f[1]][1]
                led = sum(bool(mine) and mine == self.lead[y['key']][1] for y in last[-2:] if y['key'] in self.lead)
                return f[0] - (.45 - .4 * heat) * same - .3 * led + random.uniform(0, .12)
            best = max(found, key=fresh)
            found.remove(best)
            out.append(best[2])
            last.append(best[2])
            me['shown'].append(best[1])
        return [self.card(x) for x in out]

    def card(self, x, end=False):
        names = {'science-fiction': 'Sci-Fi', 'superhero': 'Superhero'}
        out = {'k': x['k'], 'id': x['id'], 'im': x['im'], 't': x['t'], 'y': x['y'], 'g': [names.get(g, g.replace('-', ' ').title()) for g in x['g'][:2]],
               'r': round(x['r'], 1), 'len': x['len'], 'x': x['x'], 'why': self.lead.get(x['key'], [0, ''])[1],
               'fans': [self.name(p) for p in self.people if len(self.people) > 1 and self.brain.fan(p, x['key'])] if end else 0,
               'p': x.get('p') or (ART.format('poster', x['im']) if x['im'] else ''), 'w': x.get('w_') or (ART.format('background', x['im']) if x['im'] else '')}
        return {k: v for k, v in out.items() if v}

    # -- what was said --

    def vote(self, phone, key, yes):
        """The card when everybody here says yes to it, else None."""
        with self.lock:
            x, me = self.table.get(key), self.people.get(phone)
            if not x or not me or yes not in TELLS:
                return None
            me['votes'].pop(key, None)
            me['votes'][key] = yes
            now = time.time()
            self.spent += min(8, max(0, now - self.touched)) if self.swipes else 0
            self.swipes += 1
            if key not in me['shown']:
                me['shown'].append(key)
            self.touched = time.time()
            self.brain.swiped(phone, x, yes)
            if yes in WATCHED and x['k'] == 'movie':
                self.watched[key] = x
            hit = yes == YES and len(self.people) > 1 and all(self._wants(p, key) for p in self.people)
        if yes in (YES, SEEN_GOOD):         # more like this one
            self.grow_soon([x])
        return self.card(x, True) if hit else None

    # -- the last three --

    def three(self):
        """The best three for everybody here, once it is time. [] before that."""
        with self.lock:
            if self.last:
                return [self.card(x, True) for x in self.last]
            if self.heat() < 1:
                return []
            out = self._refused()
            out |= {k for k in self.table if all(self.brain.fan(p, k) for p in self.people)}
            wanted = {k: sum(self._wants(p, k) for p in self.people) for k in self.table}
            known = self.brain.known(self.people) - {k for k, n in wanted.items() if n}
            tastes, langs = self._tastes(), self.brain.languages()
            left = [(self._joint(x, tastes, langs, False) + 2.6 * wanted[k] / len(self.people) ** .5, x) for k, x in self.table.items()
                    if k not in out and self._fits(x, known)]
            left.sort(key=lambda f: -f[0])
            left = left[:30]
            kinds = self.kinds()
            while left and len(self.last) < 3:
                if len(kinds) > 1 and len(self.last) == 2 and self.last[0]['k'] == self.last[1]['k']:
                    left = [f for f in left if f[1]['k'] != self.last[0]['k']] or left        # one of each at least
                best = max(left, key=lambda f: f[0] - .35 * sum(
                    len(set(f[1]['g'][:3]) & set(y['g'][:3])) / 3.0 for y in self.last))
                left.remove(best)
                self.last.append(best[1])
            self.picks = {}
            return [self.card(x, True) for x in self.last]

    def pick(self, phone, key):
        """One of the three. The card it is going to be when everybody has tapped."""
        with self.lock:
            if phone not in self.people or key not in [x['key'] for x in self.last]:
                return None
            self.picks[phone], self.touched = key, time.time()
            return self.settle()

    def settle(self, now=False):
        """NOW: without those who did not tap (a phone in a pocket)."""
        with self.lock:
            tapped = [self.picks[p] for p in self.people if p in self.picks]
            if not self.last or not tapped or (len(tapped) < len(self.people) and not now):
                return None
            tastes, langs = self._tastes(), self.brain.languages()
            mine = [x for x in self.last if x['key'] in tapped]
            best = max(mine, key=lambda x: (tapped.count(x['key']), self._joint(x, tastes, langs, False)))
            for p in self.people:
                if not self.brain.fan(p, best['key']):
                    self.brain.swiped(p, best, YES)
            return self.card(best, True)

    def try_again(self, none_fit=True):
        """Another go, and a smarter one: nothing that was shown comes back, what
        everybody said still counts, and it ends sooner. When none of the three
        would do, what they had in common was the wrong idea: it turns away from
        those genres and from the titles that led to them, and starts from others
        of yours. Every time it also asks a little more of a title."""
        with self.lock:
            if none_fit and self.last:
                self.tries += 1
                genres = [g for x in self.last for g in x['g'][:3]]
                for g in set(genres):
                    if genres.count(g) > 1:
                        self.tired[g] = self.tired.get(g, 0) + .35 * (genres.count(g) - 1)
                self.tired_of |= {self.lead[x['key']][1] for x in self.last if self.lead[x['key']][1]}
            for x in self.last:
                for p in self.people.values():
                    if x['key'] not in p['shown']:
                        p['shown'].append(x['key'])
                    if none_fit:
                        p['votes'].setdefault(x['key'], NO)
            self.last, self.picks, self.touched = [], {}, time.time()
            much = .45 if self.tries < 2 else .6
            self.spent, self.swipes = LONG * much, ENOUGH * max(1, len(self.people)) * much
        if none_fit:
            self.grow_soon()

    def undo(self, phone):
        with self.lock:
            me = self.people.get(phone)
            if not me or not me['votes']:
                return False
            key = list(me['votes'])[-1]
            del me['votes'][key]
            self.swipes = max(0, self.swipes - 1)
            self.watched.pop(key, None)
            self.brain.unswiped(phone, key)
            return True

    def tell_trakt(self):
        """The films swiped as watched already go into Trakt's history, on the day
        they came out: not as if it was tonight. Series stay here, because Trakt
        would mark every episode."""
        with self.lock:
            films, self.watched = list(self.watched.values()), {}
        if films and self.brain.linked():
            from resources.lib import watching
            try:
                watching.tell('sync/history', {'movies': [
                    {'ids': {'tmdb': int(x['id'])}, 'watched_at': 'released'} for x in films]})
            except Exception as exc:
                self.brain.log('Match: Trakt did not take what was watched ({}).'.format(type(exc).__name__))

    def turn(self, phone, kind, mood):
        """Films or series, or another mood, for this one. The others keep theirs."""
        with self.lock:
            if phone not in self.people:
                return
            me, new = self.people[phone], kind not in self.kinds()
            me['kind'], me['mood'], self.touched = kind, mood, time.time()
            alone = len(self.people) == 1
            if alone:
                self.kind, self.mood = kind, mood
                self.spent, self.swipes, self.tries, self.tired, self.tired_of = 0.0, 0.0, 0, {}, set()
            else:                           # a new wish needs a little time, not all of it
                self.spent, self.swipes = self.spent * .5, self.swipes * .5
            self.last, self.picks = [], {}
            for p in self.people.values() if new else [me]:
                p['shown'] = [k for k in p['shown'] if k in p['votes']]
        if new:
            self.grow(first=True)
        elif mood:
            self._put(self.brain.for_mood(kind, mood), .8, '')


class Match(object):
    """Every table there is: one for everybody, and one for each who looks alone."""

    def __init__(self, log, linked, tell):
        """LINKED(): [(phone, name)]. TELL(make): every phone hears MAKE(phone), if that is anything."""
        self.log, self.linked, self.tell = log, linked, tell
        self.brain = None
        self.came_to = lambda hit: None     # for an end nobody asked for just now
        self.alone = {}
        self.shared = None
        self.lock = threading.RLock()

    def mind(self):
        """The memory: read the first time somebody needs it."""
        with self.lock:
            if self.brain is None:
                self.brain = Brain(self.log)
            return self.brain

    def name(self, phone):
        return dict(self.linked()).get(phone) or 'Phone'

    def _room(self, phone):
        with self.lock:
            if self.shared and phone in self.shared.people:
                return self.shared
            return self.alone.get(phone)

    def live(self, phone=None):
        """Who sits at the shared table, for the others to join."""
        with self.lock:
            room = self.shared
            if room and time.time() - room.touched > IDLE:
                room = self.shared = None
            who = [p for p in list(room.people) if p != phone] if room else []
            return {'who': [self.name(p) for p in who], 'can': [n for p, n in self.linked() if p != phone and p not in who]}

    def _say_live(self):
        from_all = self.shared.people if self.shared else {}
        self.tell(lambda phone: {'match': dict(self.live(phone), here=1 if phone in from_all else 0)})

    def _enough(self, room, three):
        """The others did not tap: it goes on with what was tapped."""
        try:
            hit = room.settle(True) if room.last == three else None
            if hit:
                self._others(room, None, {'hit': hit, 'end': 1})
                room.try_again(False)
                self.came_to(hit)
        except Exception as exc:
            self.log('Match: {} {}'.format(type(exc).__name__, str(exc)[:120]))

    def _others(self, room, phone, what):
        """To the others at this table."""
        self.tell(lambda p: {'match': dict(self.live(p), here=1, **what)} if p in room.people and p != phone else None)

    def do(self, phone, what):
        """What a phone asks. A dict to answer with, or None when it makes no sense."""
        do = what.get('do')
        kind = what.get('k') if what.get('k') in ('movie', 'show') else 'movie'
        mood = what.get('mood') if what.get('mood') in MOODS else ''
        with self.lock:
            self.mind()
        if do == 'in':
            return self._in(phone, kind, mood, bool(what.get('all')))
        if do == 'out':
            self.gone(phone)
            return {}
        room = self._room(phone)
        if room is None:
            return None
        n = max(1, min(8, int(what['n']))) if str(what.get('n', '')).isdigit() else 1
        if do == 'v':
            key = '{}:{}'.format(kind, str(what.get('id'))[:12])
            hit = room.vote(phone, key, what.get('v'))
            if hit:
                self.log('Match: {}.'.format(key))
                self._others(room, phone, {'hit': hit})
                room.try_again(False)           # in case they look on
                return {'hit': hit, 'cards': room.next(phone, n) if n else [], 'heat': int(100 * room.heat())}
            last = room.three()
            if last:
                self.brain.save()
                self._others(room, phone, {'last': last})
                return {'last': last, 'heat': 100}
            return {'cards': room.next(phone, n) if n else [], 'heat': int(100 * room.heat())}
        if do == 'pick':
            hit = room.pick(phone, '{}:{}'.format(kind, str(what.get('id'))[:12]))
            if hit:
                self._others(room, phone, {'hit': hit, 'end': 1})
                room.try_again(False)
                return {'hit': hit, 'end': 1}
            waits = [self.name(p) for p in list(room.people) if p not in room.picks]
            threading.Timer(PATIENCE, self._enough, (room, list(room.last))).start()
            self._others(room, phone, {'tapped': self.name(phone)})
            return {'waits': waits}
        if do == 'none':
            if room.last:
                room.try_again()
                self._others(room, phone, {'again': 1})
            return {'cards': room.next(phone, 4), 'heat': int(100 * room.heat())}
        if do == 'more':
            return {'cards': room.next(phone, n)}
        if do == 'undo':
            return {} if room.undo(phone) else None
        if do == 'set':
            was = len(room.kinds())
            room.turn(phone, kind, mood)
            if room is self.shared:
                self._others(room, phone, dict({'again': 1}, **({'mixed': [self.name(phone), kind]} if len(room.kinds()) > max(1, was) else {})))
            return {'cards': room.next(phone, 4), 'k': kind, 'mood': mood}
        return None

    def _in(self, phone, kind, mood, together):
        with self.lock:
            self.live()
            if together:
                mine, new = self.alone.pop(phone, None), self.shared is None
                if new:                     # whoever joins later starts with what is on the table
                    self.shared = mine if mine and mine.kind == kind else Room(self.brain, kind, mood, self.name)
                room = self.shared
            else:
                if self.shared:
                    self.shared.leave(phone)
                    if not self.shared.people:
                        self.shared = None
                new = phone not in self.alone or self.alone[phone].kind != kind
                room = self.alone[phone] = Room(self.brain, kind, mood, self.name) if new else self.alone[phone]
            seat = room.join(phone)
            with room.lock:                 # cards that were sent but never answered come again
                p = room.people[phone]
                p['shown'] = [k for k in p['shown'] if k in p['votes']]
            room.touched = time.time()
        self._say_live()
        last = room.three()
        return dict(self.live(phone), cards=[] if last else room.next(phone, 5), k=seat['kind'], mood=seat['mood'],
                    all=1 if room is self.shared else 0, heat=int(100 * room.heat()), **({'last': last} if last else {}))

    def gone(self, phone):
        """The phone closed Match, or is not there any more."""
        with self.lock:
            left = self._room(phone)
            here = bool(self.shared and self.shared.leave(phone))
            if self.shared and not self.shared.people:
                self.shared = None
            mine, room = self.alone.pop(phone, None), self.shared
        if here:
            self._say_live()
            hit = room.settle() if room else None       # the other one was all it waited for
            if hit:
                self._others(room, phone, {'hit': hit, 'end': 1})
                room.try_again(False)
                self.came_to(hit)
        if left:
            left.tell_trakt()
            self.brain.save()
