# -*- coding: utf-8 -*-
# KODI_PERSONAL build: Who's that, the people in what plays, on the phone (owner,
# 2026-12-29): a face, who they play, and what of yours you know them from.
#
# The faces come from TMDb through its add-on, one question for each title. What
# somebody has been in is asked at Trakt when it is linked, which is light enough
# next to a film; without Trakt the same add-on tells. "Yours" is the history that
# Match keeps (match.Brain). Nothing is written to disk.
import re
import threading
from urllib.parse import urlencode

from resources.lib import match

MOST, EACH = 24, 30                     # faces of one title, and titles of one person
ROLE = re.compile(r'^(self|himself|herself|themselves|narrator|host|guest|presenter)\b', re.I)
TALK = ('talk-show', 'news', 'reality', 'game-show', 'talk', 'special-interest', 'documentary')


def face(url):
    from resources.lib import rows
    url = re.sub(r'^http://', 'https://', rows._plain(url or ''))
    if not url.startswith('https://'):
        return ''
    return re.sub(r'(image\.tmdb\.org/t/p/)[^/]+/', r'\1w185/', url)


class People(object):
    def __init__(self, mind, log):
        """MIND(): Match's memory (match.Brain)."""
        self.mind, self.log = mind, log
        self.lock = threading.Lock()
        self.casts, self.been = {}, {}

    @property
    def brain(self):
        return self.mind()

    # -- who is in it --

    def cast(self, kind, tmdb, season='', episode=''):
        """[{'id', 'n': name, 'r': role, 'p': face}], the main ones first."""
        key = (kind, tmdb, season, episode)
        if key in self.casts:
            return self.casts[key]
        found = self._cast(kind, tmdb, season, episode)
        if found:
            if len(self.casts) > 40:
                self.casts.clear()
            self.casts[key] = found
        return found

    def _cast(self, kind, tmdb, season, episode):
        from resources.lib import rows, surprise
        ask = {'info': 'cast', 'tmdb_type': 'movie' if kind == 'movie' else 'tv', 'tmdb_id': tmdb, 'limit': MOST}
        ways = [ask]
        if kind == 'show' and season and episode:
            ways.insert(0, dict(ask, season=season, episode=episode))       # with the guests of tonight
        for way in ways:
            out = []
            for f in rows._directory(surprise.TMDBH + '?' + urlencode(way)) or []:
                more = f.get('customproperties') or {}
                number = str(more.get('tmdb_id') or (f.get('uniqueid') or {}).get('tmdb') or '')
                name = str(f.get('title') or f.get('label') or '')
                if not number.isdigit() or not name or any(x['id'] == number for x in out):
                    continue
                role = str(more.get('character') or more.get('role') or '').split(' / ')[0][:60]
                out.append({k: v for k, v in (('id', number), ('n', name[:60]), ('r', role), ('p', face((f.get('art') or {}).get('thumb')))) if v})
            if out:
                return out[:MOST]
        return []

    # -- what they have been in --

    def films(self, person):
        """Everything worth a card, best known first: Match's own kind of titles."""
        if person not in self.been:
            found = self._from_trakt(person) if self.brain.linked() else []
            found = found or self._from_tmdb(person)
            if not found:
                return []
            if len(self.been) > 120:
                self.been.clear()
            self.been[person] = found
        return self.been[person]

    def _from_trakt(self, person):
        got = self.brain.ask('search/tmdb/{}?type=person'.format(person))
        number = ((got[0].get('person') or {}).get('ids') or {}).get('trakt') if got else None
        if not number:
            return []
        lists = {}
        self.brain._together([lambda k=k: lists.update({k: self.brain.ask('people/{}/{}s?extended=full'.format(number, k))}) for k in ('movie', 'show')])
        out = []
        for kind in ('movie', 'show'):
            for x in (lists.get(kind) or {}).get('cast') or [] if isinstance(lists.get(kind), dict) else []:
                title = match.from_trakt(kind, x.get(kind) or {})
                roles = x.get('characters') or [x.get('character') or '']
                if not title or ROLE.match(str(roles[0] if roles else '')) or any(g in TALK for g in title['g']):
                    continue
                out.append(title)
        return sorted(out, key=lambda x: -x['v'])

    def _from_tmdb(self, person):
        from resources.lib import phone, rows, surprise
        found = []
        for f in rows._directory(surprise._path(info='stars_in_both', tmdb_type='person', tmdb_id=person, limit=60)) or []:
            short = phone.short(f)
            more = f.get('customproperties') or {}
            if short and not ROLE.match(str(more.get('character') or more.get('role') or '')):
                title = match.Brain._ours(short['k'], f, short)
                title['v'] = int(re.sub(r'\D', '', str(f.get('votes') or '')) or 0)
                if not any(g in TALK for g in title['g']):
                    found.append(title)
        return sorted(found, key=lambda x: -x['v'])

    # -- and what of it you know --

    def _yours(self):
        self.brain.learn()
        return {x['key']: x for x in self.brain.data['watched'] if not x.get('want')}

    def known_from(self, people, but=''):
        """{person: ['Low Tide', 'Salt Road']}, without the title that plays now."""
        yours, out = self._yours(), {}

        def one(person):
            out[person] = [x['t'] for x in self._best([x for x in self.films(person) if x['key'] in yours and x['key'] != but], yours)][:2]
        self.brain._together([lambda p=p: one(p) for p in people[:8]])
        return {k: v for k, v in out.items() if v}

    @staticmethod
    def _best(titles, yours):
        return sorted(titles, key=lambda x: (-yours[x['key']].get('w', 0), -x['v']))

    def page(self, person):
        """(what you have seen, the rest) as the phone draws titles."""
        yours, films = self._yours(), self.films(person)
        mine = self._best([x for x in films if x['key'] in yours], yours)
        rest = [x for x in films if x['key'] not in yours]
        return [self._card(x) for x in mine[:EACH]], [self._card(x) for x in rest[:EACH]]

    @staticmethod
    def _card(x):
        out = {'k': x['k'], 'id': x['id'], 't': x['t'], 'y': x['y'], 'im': x.get('im'),
               'p': x.get('p') or (match.ART.format('poster', x['im']) if x.get('im') else ''), 'w': x.get('w_', '')}
        return {k: v for k, v in out.items() if v}
