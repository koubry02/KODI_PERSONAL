# -*- coding: utf-8 -*-
# Lune: subtitles from the net (owner, 2027-01-02: "reduce bloat to the max").
#
# Two open sites, no account and no key: OpenSubtitles through the address that
# Stremio uses, and Podnapisi when that has nothing. This takes the place of
# a4kSubtitles (63,000 lines, and a service that ran all the time).
#
#   about()                       what plays: {'imdb', 'season', 'episode', 'name', 'title', 'year', 'fps'}
#   search(film, ['French'])      [{'lang', 'name', 'url', 'score', 'impaired', 'site'}], the best first
#   download(row)                 path of the file, plain UTF-8 where the site can
#
# The score says how well a subtitle fits this very file: made for the same
# release, the same kind of source (Blu-ray, web, TV), the same speed.
import gzip
import io
import json
import os
import re
import time
import zipfile
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import Request, urlopen

import xbmc
import xbmcgui
import xbmcvfs

OPEN = 'https://opensubtitles-v3.strem.io/subtitles/{}/{}{}.json'
PODNAPISI = 'https://www.podnapisi.net'
HOSTS = ('strem.io', 'podnapisi.net')       # a subtitle comes from nowhere else
TIMEOUT = 8
MOST = 2 * 1024 * 1024
# Kodi and the sites do not always use the same one of a language's two codes.
SAME = {'fre': 'fra', 'ger': 'deu', 'dut': 'nld', 'gre': 'ell', 'cze': 'ces', 'chi': 'zho', 'per': 'fas', 'rum': 'ron',
        'slo': 'slk', 'alb': 'sqi', 'arm': 'hye', 'baq': 'eus', 'bur': 'mya', 'geo': 'kat', 'ice': 'isl', 'mac': 'mkd',
        'may': 'msa', 'tib': 'bod', 'wel': 'cym', 'pob': 'por'}
KINDS = (('bluray', r'blu-?ray|bd-?rip|br-?rip|remux|bd(?:25|50)'), ('web', r'web-?dl|web-?rip|\bweb\b|amzn|\bnf\b|dsnp|hmax|atvp'),
         ('tv', r'hdtv|pdtv|dsr|tv-?rip'), ('dvd', r'dvd'))
NOISE = re.compile(r'[^a-z0-9]+')


def log(text, level=xbmc.LOGINFO):
    xbmc.log('[KODIPERSONAL] Subtitles: ' + text, level)


def _get(url, accept='application/json'):
    answer = urlopen(Request(url, headers={'User-Agent': 'Lune', 'Accept': accept, 'Accept-Encoding': 'gzip'}), timeout=TIMEOUT)
    try:
        data = answer.read(MOST)
        packed = answer.headers.get('Content-Encoding') == 'gzip'
    finally:
        answer.close()
    return gzip.decompress(data) if packed else data


def _code(language, form=None):
    return (xbmc.convertLanguage(language, xbmc.ISO_639_2 if form is None else form) or '').lower()


def _three(code):
    code = str(code or '').lower()
    return SAME.get(code, code)


def about():
    """What plays now."""
    home, label = xbmcgui.Window(10000), xbmc.getInfoLabel
    try:
        ids = json.loads(home.getProperty('script.trakt.ids') or '{}')
    except ValueError:
        ids = {}
    imdb = next((str(x) for x in (ids.get('imdb'), label('VideoPlayer.UniqueID(imdb)'), label('VideoPlayer.IMDBNumber'))
                 if str(x or '').startswith('tt')), '')
    show, season, episode = label('VideoPlayer.TVShowTitle'), label('VideoPlayer.Season'), label('VideoPlayer.Episode')
    one = bool(show) and season.isdigit() and episode.isdigit()
    try:
        name = unquote(urlsplit(xbmc.Player().getPlayingFile()).path.rpartition('/')[2])
    except RuntimeError:
        name = ''
    # The one that says more: a debrid address can end in a number, the name the
    # source list knew can be a title only.
    name = max((name, home.getProperty('kodipersonal.release')), key=lambda n: len(_words(n)))
    try:
        fps = float(label('Player.Process(videofps)') or 0)
    except ValueError:
        fps = 0
    return {'imdb': imdb, 'season': int(season) if one else None, 'episode': int(episode) if one else None, 'name': name,
            'title': show if one else label('VideoPlayer.Title'), 'year': label('VideoPlayer.Year'), 'fps': fps}


# ---- how well it fits --------------------------------------------------------

def _words(text):
    return [w for w in NOISE.split(str(text).lower()) if w]


def _kind(text):
    return next((kind for kind, like in KINDS if re.search(like, str(text).lower())), '')


def _group(name):
    """'RARBG' of 'Film.2020.1080p.BluRay.x265-RARBG.mkv'."""
    found = re.search(r'-\s*([A-Za-z0-9]{2,20})(?:\[[^\]]*\])?(?:\.[a-z0-9]{2,4})?$', str(name).strip())
    return found.group(1).lower() if found else ''


def score(film, name, fps=0):
    mine, theirs = _words(film['name']), _words(name)
    points = 30.0 * len(set(mine) & set(theirs)) / max(1, len(set(mine)))
    group, kind = _group(film['name']), _kind(film['name'])
    if group and group in theirs:
        points += 40
    if kind and _kind(name):
        points += 20 if _kind(name) == kind else -10
    title = [w for w in _words(film['title']) if len(w) > 2]
    if title and not set(title) & set(theirs):
        points -= 8                         # often only a number; sometimes another film
    if film['season'] is not None:
        said = re.search(r's(\d{1,2})[ ._-]?e(\d{1,3})|\b(\d{1,2})x(\d{2,3})\b', str(name).lower())
        if said:
            numbers = [int(x) for x in said.groups() if x]
            points += 6 if numbers == [film['season'], film['episode']] else -200
    if fps and film['fps']:                 # made for another speed: it drifts away from the sound
        points += 4 if abs(fps - film['fps']) < 0.1 else -25 if min(fps, film['fps']) > 20 and max(fps, film['fps']) < 26 else 0
    if re.search(r'forced|foreign.?parts|only.?signs', str(name).lower()):
        points -= 300
    return points


def _impaired(name):
    return bool(re.search(r'\b(hi|sdh|cc)\b', ' '.join(_words(name)))) and 'nonhi' not in _words(name)


# ---- the sites ------------------------------------------------------------------

def _open(film, languages):
    if not film['imdb']:
        return []
    episode = film['season'] is not None
    which = '{}:{}:{}'.format(film['imdb'], film['season'], film['episode']) if episode else film['imdb']
    extra = '/' + urlencode({'filename': film['name']}, quote_via=quote, safe='') if film['name'] else ''
    found = json.loads(_get(OPEN.format('series' if episode else 'movie', which, extra)).decode('utf-8')).get('subtitles') or []
    wanted = {_three(_code(name)): name for name in languages}
    out = []
    for s in found:
        language = wanted.get(_three(s.get('lang')))
        name = s.get('subtitleFileName') or s.get('movieReleaseName') or ''
        if not language or not s.get('url'):
            continue
        fps = (s.get('fpsMilli') or 0) / 1000.0
        full = max((name, s.get('movieReleaseName') or ''), key=lambda n: score(film, n, fps))
        out.append({'lang': language, 'name': name or language, 'url': s['url'], 'score': score(film, full, fps),
                    'impaired': _impaired(full), 'site': 'OpenSubtitles'})
    return out


def _podnapisi(film, languages):
    if not film['title']:
        return []
    short = {_code(name, xbmc.ISO_639_1): name for name in languages}
    params = [('keywords', film['title'])] + [('language', code) for code in short if code]
    if film['season'] is not None:
        params += [('seasons', film['season']), ('episodes', film['episode']), ('movie_type', 'tv-series'), ('movie_type', 'mini-series')]
    else:
        params += [('movie_type', 'movie'), ('year', film['year'])]
    found = json.loads(_get(PODNAPISI + '/subtitles/search/advanced?' + urlencode(params)).decode('utf-8')).get('data') or []
    out = []
    for s in found:
        language = short.get(str(s.get('language') or '').lower())
        if not language or not s.get('publish_id'):
            continue
        names = s.get('custom_releases') or [film['title']]
        name = max(names, key=lambda n: score(film, n))
        out.append({'lang': language, 'name': str(name), 'site': 'Podnapisi', 'score': score(film, name),
                    'url': '{}/subtitles/{}/download'.format(PODNAPISI, quote(str(s['publish_id']))),
                    'impaired': 'hearing_impaired' in (s.get('flags') or [])})
    return out


def search(film, languages):
    """All of them, the best first; the second site only when the first has nothing."""
    rows = []
    for site in (_open, _podnapisi):
        began = time.time()
        try:
            rows = site(film, languages)
        except Exception as exc:
            log('{}: {!r}'.format(site.__name__[1:], exc), xbmc.LOGWARNING)
            continue
        log('{}: {} in {:.1f} s.'.format(site.__name__[1:], len(rows), time.time() - began))
        if rows:
            break
    order = {name: n for n, name in enumerate(languages)}
    return sorted(rows, key=lambda r: (order.get(r['lang'], 99), -r['score'] + (2 if r['impaired'] else 0)))


def _unpacked(data):
    """(bytes, ending) of the subtitle in a zip, or of the file itself."""
    if data[:2] != b'PK':
        return data, '.ass' if b'[Script Info]' in data[:200] else '.srt'
    with zipfile.ZipFile(io.BytesIO(data)) as box:
        names = [i for i in box.infolist() if i.filename.lower().endswith(('.srt', '.ass', '.ssa', '.sub')) and i.file_size < MOST]
        if not names:
            return b'', ''
        best = max(names, key=lambda i: i.file_size)
        return box.read(best), os.path.splitext(best.filename)[1].lower()


def download(row):
    """Path of the subtitle, or ''."""
    host = urlsplit(row['url']).hostname or ''
    if not row['url'].startswith('https://') or not any(host == h or host.endswith('.' + h) for h in HOSTS):
        return ''
    data, ending = _unpacked(_get(row['url'], '*/*'))
    if len(data) < 60 or data.lstrip()[:1] == b'<':     # a page that says sorry
        return ''
    folder = xbmcvfs.translatePath('special://temp/lune_subtitles/')
    os.makedirs(folder, exist_ok=True)
    for name in os.listdir(folder):
        try:
            if time.time() - os.path.getmtime(os.path.join(folder, name)) > 86400:
                os.remove(os.path.join(folder, name))
        except OSError:
            pass
    code = _code(row['lang'], xbmc.ISO_639_1) or 'xx'       # Kodi reads the language from the name
    path = os.path.join(folder, '{}.{}{}'.format(int(time.time() * 100), code, ending))
    with open(path, 'wb') as fh:
        fh.write(data)
    return path
