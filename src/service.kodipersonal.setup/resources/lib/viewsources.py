# -*- coding: utf-8 -*-
"""Where the screen saver's views come from, besides Lune's own (owner, 2027-01-02:
"Let me add new sources for the screensaver").

A source is a folder with videos and photos (on the console, a USB drive, or a
place on the network: Windows, NFS, WebDAV; played where it is), a link to one
video or a live stream, or a link to a list: the format of the Aerial screen
savers, a plain list, CSV, or a playlist. What a link leads to is fetched like
Lune's own views (aerials.py).

Two more can be switched on: the views of Apple TV and of Fire TV. Nothing of them
is in this repo. Their lists (addresses and descriptions) are read from the open
project Aerial Views, at one fixed version, and the videos come from Apple's and
Amazon's own servers, to this TV only.

<profile>/view_sources.json   {"lune": true, "apple": false, "amazon": false,
                               "sources": [{"kind", "path", "name", "views"}]}
<profile>/views_<feed>.json   the views of a feed; views_words.json: what Lune's own show"""
import hashlib
import json
import os
import re
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request, urlopen

import xbmcvfs

from resources.lib import files as disk

FILE = 'special://profile/addon_data/service.kodipersonal.setup/view_sources.json'
VIDEO = ('.mov', '.mp4', '.mkv', '.m4v', '.webm', '.ts')
PHOTO = ('.jpg', '.jpeg', '.png', '.webp', '.heic', '.avif')
LISTS = 'https://raw.githubusercontent.com/theothernt/AerialViews/a1687a0f1bd5d5eca025325f39f793ec3521b16e/app/src/main/res/raw/'
FEEDS = (('apple', 'Apple TV', ('tvos27',)), ('amazon', 'Fire TV', ('fireos8',)))
LONGEST = 5 * 1024 * 1024       # a list, not a film
MOST = 500                      # views in one source
# The best that needs no change of the TV's picture.
_BEST = ('url-4K-SDR', 'url-4K-SDR-240FPS', 'url-4K-SDR-120FPS', 'url-1080-SDR', 'url-1080-H264', 'url', 'src', 'video')


def load():
    try:
        with open(xbmcvfs.translatePath(FILE), 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        found = [s for s in data.get('sources') or [] if isinstance(s, dict) and s.get('path')]
        return {'lune': data.get('lune') is not False, 'apple': data.get('apple') is True, 'amazon': data.get('amazon') is True,
                'sources': found}
    except (OSError, ValueError, AttributeError):
        return {'lune': True, 'apple': False, 'amazon': False, 'sources': []}


def save(data):
    path = xbmcvfs.translatePath(FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    disk.write(path, json.dumps(data))


def is_live(link):
    """A stream without an end: it plays from where it is, and is never kept."""
    return str(link).lower().startswith(('rtsp://', 'rtmp://')) or '.m3u8' in str(link).lower()


def is_photo(name):
    return str(name).lower().endswith(PHOTO)


def is_video(name):
    return str(name).lower().endswith(VIDEO)


def named(path):
    """'Cap_Mechant-drone.4k-sdr.mov' gives 'Cap Mechant drone'."""
    name = unquote(re.split(r'[\\/]', str(path).split('?')[0].rstrip('/\\'))[-1])
    name = os.path.splitext(name)[0]
    name = re.sub(r'(?i)[ ._-]*(4k|2160p|1080p|sdr|hdr|hevc|h26[45]|60fps|30fps)\b', '', name)
    name = re.sub(r'[._]+|(?<=\w)-(?=\w)', ' ', name).strip(' -')
    # 'IMG 2034', '20260712 181022': the camera's word, not a name.
    return '' if re.match(r'(?i)^(img|dsc[nf]?|pxl|vid|mvi|gopr|dji|screenshot|photo)?[ \d()]*$', name) else name[:1].upper() + name[1:60]


def _view(url, name='', when='', story=None):
    return {'id': 'own_' + hashlib.sha1(url.encode('utf-8')).hexdigest()[:20], 'url': url, 'name': (name or named(url))[:80],
            'time': when if when in ('day', 'night', 'sunset', 'sunrise') else 'day', 'own': True, 'story': story or {}}


def _from_json(data, base, words=None):
    out = []

    def walk(part, depth=0):
        if depth > 4 or len(out) >= MOST:
            return
        if isinstance(part, str):
            if is_video(urlsplit(part).path):
                out.append(_view(urljoin(base, part)))
        elif isinstance(part, list):
            for one in part:
                walk(one, depth + 1)
        elif isinstance(part, dict):
            url = next((part[k] for k in _BEST if isinstance(part.get(k), str) and is_video(urlsplit(part[k]).path)), '')
            if url:
                name = next((part[k] for k in ('accessibilityLabel', 'name', 'title') if isinstance(part.get(k), str)), '')
                points = part.get('pointsOfInterest')
                story = {k: words[v] for k, v in points.items() if v in words} if isinstance(points, dict) and words else {}
                # "Italy" with the title "Como": the title says more.
                more = part.get('title') if isinstance(part.get('title'), str) and part.get('title') != name else ''
                out.append(_view(urljoin(base, url), ', '.join(x.strip() for x in (more, name) if x and x.strip()),
                                 str(part.get('timeOfDay') or part.get('time') or '').lower(), story))
            else:
                for one in part.values():
                    if isinstance(one, (list, dict)):
                        walk(one, depth + 1)
    walk(data)
    return out


def _from_text(text, base):
    out, name = [], ''
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('#'):
            name = line.partition(',')[2].strip() if line.upper().startswith('#EXTINF') else ''
        elif ',' in line and 'http' in line:        # CSV: the address and the name, either way round
            parts = [p.strip().strip('"') for p in line.split(',')]
            url = next((p for p in parts if p.startswith('http') and is_video(urlsplit(p).path)), '')
            if url:
                out.append(_view(url, next((p for p in parts if p and p != url), '')))
        elif line and is_video(urlsplit(line).path) and ' ' not in line:
            out.append(_view(urljoin(base, line), name))
            name = ''
    return out[:MOST]


def read(link):
    """The source behind LINK, or None when there is nothing to show. Raises what
    the network raises."""
    link = str(link or '').strip()
    if not re.match(r'(?i)[a-z]{3,5}://', link):
        link = 'https://' + link
    if is_live(link):
        return {'kind': 'live', 'path': link, 'name': urlsplit(link).hostname or 'Live'}
    if is_video(urlsplit(link).path):
        return {'kind': 'video', 'path': link, 'name': named(link), 'views': [_view(link)]}
    with urlopen(Request(link, headers={'User-Agent': 'Lune for Kodi'}), timeout=15) as answer:
        if (answer.headers.get('Content-Type') or '').lower().startswith('video/'):
            return {'kind': 'video', 'path': link, 'name': named(link), 'views': [_view(link)]}
        text = answer.read(LONGEST).decode('utf-8', 'replace')
        base = answer.geturl()
    try:
        views = _from_json(json.loads(text), base)
    except ValueError:
        views = _from_text(text, base)
    seen = {}
    for view in views:
        seen.setdefault(view['id'], view)
    if not seen:
        return None
    return {'kind': 'list', 'path': link, 'name': urlsplit(link).hostname or 'List', 'views': list(seen.values())}


def in_folder(path):
    """[(address, name, time, kind)] of what a folder and the folders in it hold."""
    out = []

    def look(at, deeper):
        folders, names = xbmcvfs.listdir(at)
        gap = '' if at.endswith(('/', '\\')) else ('\\' if '\\' in at and '://' not in at else '/')
        for name in sorted(names):
            if (is_video(name) or is_photo(name)) and not name.startswith('.') and len(out) < MOST:
                out.append((at + gap + name, named(name), 'day', 'photo' if is_photo(name) else 'disk'))
        if deeper:
            for name in sorted(folders)[:60]:
                look(at + gap + name + ('\\' if gap == '\\' or ('\\' in at and '://' not in at) else '/'), False)
    try:
        look(path, True)
    except Exception:
        return []
    return out


def add(source):
    """Kept; the same place again takes the place of the one before."""
    data = load()
    data['sources'] = [s for s in data['sources'] if s['path'] != source['path']] + [source]
    save(data)


def remove(path):
    data = load()
    data['sources'] = [s for s in data['sources'] if s['path'] != path]
    save(data)


def links():
    """The views of every link."""
    return [v for s in load()['sources'] if s.get('kind') in ('video', 'list') for v in s.get('views') or []
            if isinstance(v, dict) and v.get('url') and v.get('id')]


def live():
    return [(s['path'], s.get('name') or '') for s in load()['sources'] if s.get('kind') == 'live']


# ---- the lists of others --------------------------------------------------------

def _kept(name):
    return xbmcvfs.translatePath('special://profile/addon_data/service.kodipersonal.setup/views_{}.json'.format(name))


def _ask(name):
    with urlopen(Request(LISTS + name + '.json', headers={'User-Agent': 'Lune for Kodi'}), timeout=15) as answer:
        return json.loads(answer.read(LONGEST).decode('utf-8'))


def _keep(name, data):
    path = _kept(name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    disk.write(path, json.dumps(data))


def _look(name):
    try:
        with open(_kept(name), 'r', encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def fetch_feed(feed):
    """How many views there are. Raises what the network raises."""
    views = []
    for name in next(files for key, _n, files in FEEDS if key == feed):
        views += _from_json(_ask(name), LISTS, _ask(name + '_strings'))
    for view in views:
        view['own'] = False
    _keep(feed, views)
    return len(views)


def feeds(every=False):
    data = load()
    return [v for key, _n, _f in FEEDS if data[key] or every for v in _look(key) or [] if isinstance(v, dict) and v.get('url') and v.get('id')]


def words():
    """{number of a view of Lune: what it shows}; {} until they were fetched."""
    found = _look('words')
    return found if isinstance(found, dict) else {}


def fetch_words():
    if _look('words') is None:
        found = {}
        for name in ('comm1_strings', 'comm2_strings'):
            found.update(_ask(name))
        _keep('words', found)


def folders():
    return [s['path'] for s in load()['sources'] if s.get('kind') == 'folder']


# ---- the page (Options, Screen saver, Your sources) ---------------------------

def page(log, changed):
    import xbmcgui
    from resources.lib import ui
    from resources.lib.note import note
    icon, focus = 'kp/i/{}.png', 0
    while True:
        data = load()
        rows = [{'label': 'Add a link', 'line': 'A video, or a list of them', 'icon': icon.format('add')},
                {'label': 'Add a folder', 'line': 'Videos or photos, on USB or network', 'icon': icon.format('add')},
                {'label': 'Lune', 'line': '38 free views', 'value': 'On' if data['lune'] else 'Off', 'toggle': True, 'icon': icon.format('moon')}]
        for key, name, _files in FEEDS:
            rows.append({'label': name, 'line': {'apple': '158 views, from Apple', 'amazon': '141 views, from Amazon'}[key],
                         'value': 'On' if data[key] else 'Off', 'toggle': True, 'icon': icon.format('tv')})
        head = len(rows)
        for s in data['sources']:
            count = len(in_folder(s['path'])) if s['kind'] == 'folder' else 1 if s['kind'] == 'live' else len(s.get('views') or [])
            rows.append({'label': s.get('name') or s['path'], 'icon': icon.format('picture'),
                         'value': '1 view' if count == 1 else '{} views'.format(count)})
        pick = ui.select('Your sources', rows, layout='side', preselect=min(focus, len(rows) - 1),
                         hints=[('a', 'Open'), ('b', 'Back')])
        if pick < 0:
            return
        focus = pick
        if pick == 0:
            link = xbmcgui.Dialog().input('Link to a video or a list').strip()
            if not link:
                continue
            try:
                source = read(link)
            except Exception as exc:
                log('Views: {!r}'.format(exc))
                note('This link did not open', 'Check it, then try again', 'wifi')
                continue
            if not source:
                note('No videos behind this link', '', 'picture')
                continue
            add(source)
            count = len(source.get('views') or [1])
            note('1 view added' if count == 1 else '{} views added'.format(count), 'They come in while nobody uses the TV', 'picture')
        elif pick == 1:
            path = xbmcgui.Dialog().browse(0, 'Folder with videos or photos', 'files')
            if not path or not isinstance(path, str):
                continue
            count = len(in_folder(path))
            if not count:
                note('No videos or photos in this folder', '', 'picture')
                continue
            add({'kind': 'folder', 'path': path, 'name': named(path.rstrip('/\\')) or path})
            note('1 view added' if count == 1 else '{} views added'.format(count), '', 'picture')
        elif pick == 2:
            data['lune'] = not data['lune']
            save(data)
        elif pick < head:
            key = FEEDS[pick - 3][0]
            if not data[key]:
                try:
                    fetch_feed(key)
                except Exception as exc:
                    log('Views: {!r}'.format(exc))
                    note('The list did not come', 'Check the internet, then try again', 'wifi')
                    continue
            data[key] = not data[key]
            save(data)
        else:
            source = data['sources'][pick - head]
            if ui.select(source.get('name') or source['path'], [{'label': 'Remove', 'icon': icon.format('close')}], layout='side',
                         subtitle=source['path'][:90]) == 0:
                remove(source['path'])
        changed()
