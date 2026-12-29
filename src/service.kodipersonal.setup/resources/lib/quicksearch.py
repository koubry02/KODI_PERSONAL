# -*- coding: utf-8 -*-
# KODI_PERSONAL build: fast search with suggestions (owner, 2026-12-22).
#
# The skin's search (script.skinvariables) starts one add-on per source for each
# pause while typing. Films and series are asked here directly instead, over a
# connection that stays open, from the public catalogue Stremio uses (no key).
# Plot, scores and dates follow for the shown titles. People still come from
# TMDb Helper, and so does everything else when the catalogue does not answer.
#
# This file is loaded by one line in script.skinvariables (see BRANDING_TEXT in
# service.py) and changes its classes in memory. install() first checks that all
# it touches is there: after an unknown update the normal search is used.
import gzip
import http.client
import importlib.util
import json
import os
import re
import ssl
import sys
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlsplit

import xbmc
import xbmcgui
import xbmcvfs

BASE = 'https://v3-cinemeta.strem.io'
KINDS = {'movie': ('movie', 'movie'), 'tv': ('series', 'tvshow')}   # tmdb type: (catalogue, Kodi type)
QUICK_DELAY, SLOW_DELAY = 0.06, 0.9     # seconds without typing before a lookup
DETAILS_DELAY = 0.35
TIMEOUT = 5
SUGGEST_IDS = tuple(range(121, 127))
SUGGEST_GROUP_PROPERTY = 'KP.Suggest'
RECENT_MAX = 12
DATA = 'special://profile/addon_data/service.kodipersonal.setup/'
HERE = os.path.dirname(os.path.abspath(__file__))


def log(text, level=xbmc.LOGINFO):
    xbmc.log('[KODI_PERSONAL search] ' + text, level)


def _load(name):
    """A module of this add-on, also visible as resources.lib.<name> because
    here "resources.lib" is script.skinvariables."""
    full = 'resources.lib.' + name
    if full not in sys.modules:
        spec = importlib.util.spec_from_file_location(full, os.path.join(HERE, name + '.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules[full] = module
        setattr(sys.modules['resources.lib'], name, module)
    return sys.modules[full]


# Ours, each after the ones it needs itself. One missing here, and the whole
# fast search stayed off from 1.0.52 to 1.0.63 (_tools/stub/tests/search_load.py).
OURS = ('files', 'kstate', 'plottext', 'rowdraw', 'ratings', 'rows')


# --- catalogue -------------------------------------------------------------

# What install() relies on in script.skinvariables, also read by
# _tools/check_updates.py to test new versions before they reach the Xbox.
NEEDED = {
    'filters.UnairedFilter': ('matches',),
    'sources.SearchSource': ('get_source_results', 'get_results', 'template'),
    'results.SearchResult': ('listitem', 'get_listitem', 'builtin', 'get_builtin'),
    'workers.SourceWorker': ('delay_settle', '__init__'),
    'window.MultiSearchWindow': ('run_search', 'show_results', 'set_text', 'press_key', 'open_result',
                                 'start_update', 'fill_list', 'onInit', 'stop', 'reset_options', 'is_browsing'),
    'controller.MultiSearchController': ('get_progress', 'get_sources', 'get_opening_query', 'window_class'),
}


class Catalogue(object):
    """GET over connections that stay open, with everything kept in memory."""

    def __init__(self, base=BASE):
        self.base = base
        self.idle = {}
        self.lock = threading.Lock()
        self.answers = {}

    def _take(self, key):
        with self.lock:
            waiting = self.idle.get(key)
            return waiting.pop() if waiting else None

    def _give(self, key, connection):
        with self.lock:
            waiting = self.idle.setdefault(key, [])
            if len(waiting) < 6:
                waiting.append(connection)
                return
        connection.close()

    def _open(self, parts):
        if parts.scheme == 'http':
            return http.client.HTTPConnection(parts.netloc, timeout=TIMEOUT)
        return http.client.HTTPSConnection(parts.netloc, timeout=TIMEOUT, context=_tls())

    def _fetch(self, url):
        parts = urlsplit(url)
        key = (parts.scheme, parts.netloc)
        while True:
            kept = self._take(key)
            connection = kept or self._open(parts)
            try:
                connection.request('GET', parts.path, headers={
                    'User-Agent': 'Kodi personal build', 'Accept-Encoding': 'gzip'})
                answer = connection.getresponse()
                found = (answer.status, answer.getheader('Location'), answer.getheader('Content-Encoding'),
                         answer.read())
                self._give(key, connection)
                return found
            except (http.client.HTTPException, OSError):
                connection.close()
                if not kept:        # an old connection may have been closed: once more with a new one
                    raise

    def get(self, path):
        if path in self.answers:
            return self.answers[path]
        url = self.base + path
        for _hop in range(4):
            status, location, encoding, body = self._fetch(url)
            if status in (301, 302, 303, 307, 308) and location:
                if location.startswith('/'):
                    location = '{0.scheme}://{0.netloc}'.format(urlsplit(url)) + location
                url = location
                continue
            break
        if status != 200:
            raise OSError('answer {}'.format(status))
        data = json.loads(gzip.decompress(body) if encoding == 'gzip' else body)
        self.answers[path] = data
        return data

    def search(self, tmdb_type, text):
        return self.get('/catalog/{}/top/search={}.json'.format(
            KINDS[tmdb_type][0], quote(text, safe=''))).get('metas') or []

    def details(self, tmdb_type, imdb_id):
        return self.get('/meta/{}/{}.json'.format(KINDS[tmdb_type][0], imdb_id)).get('meta') or {}


_TLS = []


def _tls():
    if not _TLS:
        _TLS.append(ssl.create_default_context())
    return _TLS[0]


CATALOGUE = Catalogue()


# --- text ------------------------------------------------------------------

def plain(text):
    text = unicodedata.normalize('NFKD', str(text or '').lower())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return re.sub(r'[^\w]+', ' ', text).strip()


def suggest(query, *sources, **options):
    """Titles that complete the text: those that start with it first, then those
    with a word that starts with it. sources: lists of titles, best list first."""
    limit = options.get('limit', len(SUGGEST_IDS))
    wanted = plain(query)
    found, seen = ([], []), set()
    for titles in sources:
        for title in titles:
            key = plain(title)
            if not key or key in seen or (wanted and key == wanted):
                continue
            if not wanted or key.startswith(wanted):
                rank = 0
            elif (' ' + key).find(' ' + wanted) >= 0:
                rank = 1
            else:
                continue
            seen.add(key)
            found[rank].append(title)
    return (found[0] + found[1])[:limit]


# --- titles from the disk ----------------------------------------------------

def _data(name):
    return os.path.join(xbmcvfs.translatePath(DATA), name)


def recent():
    try:
        with open(_data('recent_searches.json'), 'r', encoding='utf-8') as fh:
            return [str(t) for t in json.load(fh)][:RECENT_MAX]
    except Exception:
        return []


def remember(text):
    text = ' '.join(str(text or '').split())
    if len(text) < 2:
        return
    titles = [text] + [t for t in recent() if plain(t) != plain(text)]
    try:
        path = _data('recent_searches.json')
        with open(path + '.tmp', 'w', encoding='utf-8') as fh:
            json.dump(titles[:RECENT_MAX], fh)
        os.replace(path + '.tmp', path)
    except OSError as exc:
        log('recent searches not saved: {}'.format(exc))


def saved_titles():
    """Titles of the saved rows (rows.py): there before the first letter."""
    titles = []
    folder = _data('rows')
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith('.json'))
    except OSError:
        return titles
    for name in names:
        try:
            with open(os.path.join(folder, name), 'r', encoding='utf-8') as fh:
                files = json.load(fh).get('files') or []
        except Exception:
            continue
        titles.extend(f.get('showtitle') or f.get('title') or f.get('label') or '' for f in files)
    return [t for t in titles if t]


# --- result cards ------------------------------------------------------------

def _year(value):
    found = re.match(r'\d{4}', str(value or ''))
    return int(found.group()) if found else 0


def card(tmdb_type, meta, details=None):
    """The catalogue's answer in the form of a saved row item (rows.py)."""
    imdb_id = str(meta.get('imdb_id') or meta.get('id') or '')
    more = details or {}
    tmdb_id = str(more.get('moviedb_id') or '')
    known = 'tmdb_id=' + tmdb_id if tmdb_id else 'imdb_id=' + imdb_id
    info = 'play' if tmdb_type == 'movie' else 'details'
    art = {'poster': meta.get('poster'), 'thumb': meta.get('poster'), 'fanart': meta.get('background'),
           'clearlogo': more.get('logo')}
    minutes = re.match(r'(?:(\d+)\s*h\w*\s*)?(?:(\d+)\s*m)?', str(more.get('runtime') or ''))
    minutes = int(minutes.group(1) or 0) * 60 + int(minutes.group(2) or 0) if minutes else 0
    ids = {'imdb': imdb_id}
    if tmdb_id:
        ids['tmdb'] = tmdb_id
    out = {
        'label': str(meta.get('name') or ''), 'title': str(meta.get('name') or ''),
        'type': KINDS[tmdb_type][1],
        'filetype': 'file' if tmdb_type == 'movie' else 'directory',
        'file': 'plugin://plugin.video.themoviedb.helper/?info={}&tmdb_type={}&{}'.format(info, tmdb_type, known),
        'year': _year(meta.get('releaseInfo') or more.get('releaseInfo') or more.get('year')),
        'art': {k: v for k, v in art.items() if v},
        'uniqueid': ids,
        'customproperties': dict({'tmdb_type': tmdb_type, 'imdb_id': imdb_id}, **({'tmdb_id': tmdb_id} if tmdb_id else {})),
    }
    if more:
        out.update({
            'plot': str(more.get('description') or ''),
            'genre': [str(g) for g in more.get('genres') or more.get('genre') or []],
            'runtime': minutes * 60,
            'premiered': str(more.get('released') or '')[:10],
        })
        try:
            out['rating'] = float(more.get('imdbRating') or 0)
        except ValueError:
            pass
    return out


def install():
    """Change the search classes. Raises when something is not as expected."""
    from resources.lib.filterdir.items import FilterDirItem
    from resources.lib.multisearch import controller, filters, keyboard, results, sources, window, workers

    for name in OURS:
        _load(name)
    ratings, rows = _load('ratings'), _load('rows')
    store = ratings.Store(xbmcvfs.translatePath(DATA))
    clock = threading.Lock()

    modules = {'controller': controller, 'filters': filters, 'results': results, 'sources': sources,
               'window': window, 'workers': workers}
    for place, names in NEEDED.items():
        module, _, owner = place.partition('.')
        for name in names:
            if not hasattr(getattr(modules[module], owner), name):
                raise AttributeError('{}.{}'.format(place, name))
    window.KEYBOARD_KEYS, keyboard.SpaceKey, keyboard.BackspaceKey      # noqa: B018
    window.MULTISEARCH_CONTROLS, window.MultiSearchControl.control_id, workers.SettleTimer      # noqa: B018

    def quick_type(source):
        """'movie' or 'tv' for a source that can be asked directly, else ''."""
        template = str(source.template)
        if 'plugin.video.themoviedb.helper' not in template or 'info=search' not in template:
            return ''
        found = re.search(r'tmdb_type=(movie|tv)(?:&|$)', template)
        return found.group(1) if found else ''

    class QuickResult(results.SearchResult):
        """A film or series from the catalogue. Its details arrive later and are
        written into the card that is already on screen."""

        def __init__(self, source, rank, tmdb_type, meta):
            self.source = source
            self.tmdb_type, self.meta, self.detailed, self.shown = tmdb_type, meta, False, None
            self.asking = threading.Lock()
            super().__init__(source, rank, self._item(None))

        def _item(self, details):
            self.row = card(self.tmdb_type, self.meta, details)
            return FilterDirItem(self.row, self.source.label, library=self.source.library, dbtype=self.row['type'])

        def _listitem(self, li=None):
            if not self.detailed and self.row['year'] > time.localtime().tm_year:
                self.row['premiered'] = '{}-12-31'.format(self.row['year'])
            key = ratings.title_key(self.row)
            scores = store.get(key) if key else {}
            home = store.get('home:' + key).get('date') if key else None
            return rows.listitem(self.row, scores, home, li=li)[1]

        def get_listitem(self):
            # Not "offscreen": it is changed later, while it is on screen.
            self.shown = self._listitem(xbmcgui.ListItem(self.row['label']))
            self.shown.setProperties(self.properties)
            return self.shown

        def get_builtin(self):
            self.detail()
            if self.item.is_folder:
                return 'ActivateWindow({},"{}",return)'.format(self.source.target, self.row['file'])
            return 'PlayMedia("{}")'.format(self.row['file'])

        def detail(self):
            """Ask for plot, score, date and the TMDb id, once."""
            with self.asking:
                if self.detailed:
                    return
                try:
                    details = CATALOGUE.details(self.tmdb_type, self.row['uniqueid']['imdb'])
                except Exception as exc:
                    log('no details for {}: {}'.format(self.row['uniqueid'].get('imdb'), exc), xbmc.LOGDEBUG)
                    return
                self.detailed = True
                self.item = self._item(details)
                if self.shown is not None:
                    self._listitem(self.shown)

    class QuickResults(object):
        def __init__(self, items):
            self.items = items

    slow_results, all_results = sources.SearchSource.get_source_results, sources.SearchSource.get_results

    found = set()       # texts the catalogue has titles for

    class Replaced(Exception):
        """The text changed while a lookup waited."""

    def get_results(self, query, options):
        try:
            return all_results(self, query, options)
        except Replaced:
            return []       # not kept, so the same text is looked up again later

    def get_source_results(self, query, options):
        tmdb_type = quick_type(self)
        if tmdb_type:
            self.kp_latest = query.raw
            started = time.time()
            try:
                metas = CATALOGUE.search(tmdb_type, query.raw)
                if metas:
                    found.add(query.raw)
                    log('{} for {} letters in {:.0f} ms'.format(
                        self.label, len(query.raw), (time.time() - started) * 1000), xbmc.LOGDEBUG)
                    return QuickResults([QuickResult(self, n, tmdb_type, m) for n, m in enumerate(metas)])
            except Exception as exc:
                log('catalogue not used: {}'.format(exc))
            # Nothing found: often a word that is not finished. The slow search
            # only starts when the text stays as it is.
            time.sleep(SLOW_DELAY)
            if self.kp_latest != query.raw:
                raise Replaced()
            if query.raw in found:      # films found, no series, or the other way round
                return QuickResults([])
        return slow_results(self, query, options)

    sources.SearchSource.get_source_results = get_source_results
    sources.SearchSource.get_results = get_results

    # Quick sources start almost at once, also while moving over the letters.
    worker_init, worker_delay = workers.SourceWorker.__init__, workers.SourceWorker.delay_settle

    def init(self, source, *args, **kwargs):
        worker_init(self, source, *args, **kwargs)
        self.kp_quick = bool(quick_type(source))
        self.timer.delay = QUICK_DELAY if self.kp_quick else SLOW_DELAY

    def delay_settle(self):
        if not self.kp_quick:
            worker_delay(self)

    workers.SourceWorker.__init__ = init
    workers.SourceWorker.delay_settle = delay_settle
    controller.MultiSearchController.get_progress = lambda self: controller.NO_PROGRESS

    def named(key, name, label):
        class Key(key):
            def get_listitem(self):
                item = xbmcgui.ListItem(label=label, offscreen=True)
                item.setProperties({'key': name, 'wide': '1'})
                return item
        Key.name = property(lambda self: name)
        Key.label = property(lambda self: label)
        return Key()

    # Three rows of 13: A to M, N to Z, digits and the three wide keys.
    KEYS = tuple(keyboard.CharacterKey(c) for c in 'abcdefghijklmnopqrstuvwxyz1234567890') + (
        named(keyboard.SpaceKey, 'space', 'Space'), named(keyboard.BackspaceKey, 'backspace', 'Delete'),
        named(keyboard.BackspaceKey, 'clear', 'Clear'))
    try:
        with open(xbmcvfs.translatePath('special://skin/1080i/Includes_Search.xml'), 'r', encoding='utf-8') as fh:
            large = 'KODIPERSONAL search keys v1' in fh.read()
    except OSError:
        large = False
    if large:
        window.KEYBOARD_KEYS = KEYS
    else:       # the skin has its own small letters: 14 in a row
        KEYS = window.KEYBOARD_KEYS

    class Typed(xbmc.Monitor):
        """Text typed on a phone (phone.py), while Search is open."""
        def __init__(self, search_window):
            super().__init__()
            self.window = search_window

        def onNotification(self, sender, method, data):
            if sender != 'service.kodipersonal.setup' or not method.endswith('search.text'):
                return
            try:
                text = json.loads(data)
                self.window.kp_jump = False
                self.window.set_text(str(text))
            except Exception as exc:
                log('typed text not taken: {!r}'.format(exc))

    class Window(window.MultiSearchWindow):
        kp_names, kp_saved, kp_shown, kp_typed = (), None, (), None
        kp_timer, kp_pool, kp_jump = None, None, False

        @property
        def is_browsing(self):
            return self.kp_focus() in (window.SOURCE_LIST_ID, *self.results_controls)

        # The list on screen stays until the new results are there.
        def start_update(self):
            self.lists.set_updating(True)

        def onInit(self):
            first = self.kp_pool is None
            if first:
                self.kp_pool = ThreadPoolExecutor(max_workers=5)
                self.kp_typed = Typed(self)
                xbmcgui.Window(10000).setProperty('KP.Search', '1')
                self.kp_pool.submit(self._warm)
            super().onInit()
            if first:       # ready to type at once
                self.setFocusId(window.KEYBOARD_ID)

        def _warm(self):
            """Open the connection and read the titles before the first letter."""
            self.kp_saved = list(dict.fromkeys(saved_titles()))
            self.kp_suggest()
            for tmdb_type in KINDS:
                self.kp_pool.submit(self._reach, tmdb_type)

        @staticmethod
        def _reach(tmdb_type):
            try:
                CATALOGUE.search(tmdb_type, 'a')
            except Exception as exc:
                log('catalogue not reachable: {}'.format(exc))

        def kp_suggest(self):
            with clock:
                if self.kp_focus() in SUGGEST_IDS:    # never change a title under the finger
                    return
                titles = suggest(self.text, recent(), self.kp_names if self.text.strip() else (), self.kp_saved or ())
                if titles == self.kp_shown:
                    return
                self.kp_shown = titles
                for n, control_id in enumerate(SUGGEST_IDS):
                    self.setProperty('{}.{}'.format(SUGGEST_GROUP_PROPERTY, control_id),
                                     titles[n] if n < len(titles) else '')
                self.setProperty(SUGGEST_GROUP_PROPERTY, '1' if titles else '')

        def press_key(self):
            self.kp_jump = False
            if KEYS[self.getControl(window.KEYBOARD_ID).getSelectedPosition()].name == 'clear':
                self.reset_options()
                return
            super().press_key()

        def run_search(self, query):
            super().run_search(query)
            self.kp_suggest()

        def show_results(self, snapshot):
            super().show_results(snapshot)
            if not self.search.is_current(snapshot.request):
                return
            groups = [[r for r in items if isinstance(r, QuickResult)]
                      for items in snapshot.results_by_source.values()]
            mixed = [r for n in range(max([len(g) for g in groups] or [0])) for g in groups for r in g[n:n + 1]]
            self.kp_names = [r.row['title'] for r in mixed]
            self.kp_suggest()
            if self.kp_timer:
                self.kp_timer.cancel()
            if self.kp_jump and self.kp_pool:
                self.kp_pool.submit(self._jump)
            self.kp_timer = threading.Timer(DETAILS_DELAY, self._details, (snapshot.request, mixed))
            self.kp_timer.daemon = True
            self.kp_timer.start()

        def _details(self, request, wanted):
            def one(result):
                if self.kp_pool and self.search.is_current(request):
                    try:
                        result.detail()
                    except Exception as exc:
                        log('details not shown: {!r}'.format(exc))
            try:
                for result in wanted:
                    self.kp_pool.submit(one, result)
            except (RuntimeError, AttributeError):      # closed meanwhile
                pass

        def kp_choose(self, control_id):
            title = self.getProperty('{}.{}'.format(SUGGEST_GROUP_PROPERTY, control_id))
            if title:
                remember(title)
                self.setFocusId(window.KEYBOARD_ID)
                self.set_text(title)
                self.kp_jump = True

        def _jump(self):
            """After a suggestion: straight to its results, unless the user moved on."""
            if not self.kp_jump or not self.lists.top_list.results:
                return
            self.kp_jump = False
            monitor = xbmc.Monitor()
            ready = 0
            for _ in range(40):
                focus, target = self.kp_focus(), self.lists.top_list
                if self.kp_pool is None or focus not in (window.KEYBOARD_ID, window.EDIT_ID, 0):
                    return
                # Kodi refuses focus while a row is being filled, and then
                # falls back to the text field: only ask for it when it is there.
                shown = xbmc.getCondVisibility(
                    'Control.IsVisible({0}) + Integer.IsGreater(Container({0}).NumItems,0)'.format(target.control_id))
                ready = ready + 1 if shown else 0
                if ready >= 3:
                    self.setFocusId(target.control_id)
                    ready = 0
                if monitor.waitForAbort(0.04):
                    return

        def kp_focus(self):
            try:
                return self.getFocusId()
            except RuntimeError:        # nothing has focus
                return 0

        def fill_list(self, results_list):
            """Only new cards are added to a row: focus and the selected card stay."""
            before, control_id = results_list.results, results_list.control_id
            results_list.set_results(self.view)
            now, control = results_list.results, self.getControl(control_id)
            if (before and control_id == results_list.control_id and len(before) <= len(now)
                    and all(x is y for x, y in zip(before, now)) and control.size() == len(before)):
                if len(now) > len(before):
                    control.addItems([result.listitem for result in now[len(before):]])
                self.set_properties(results_list.properties)
                return
            super().fill_list(results_list)

        def open_result(self, control_id):
            try:
                result = self.get_selected_result(control_id)
                remember(result.row['title'] if isinstance(result, QuickResult) else self.text)
            except Exception:
                pass
            super().open_result(control_id)

        def stop(self):
            xbmcgui.Window(10000).clearProperty('KP.Search')
            pool, self.kp_pool, self.kp_typed = self.kp_pool, None, None
            if self.kp_timer:
                self.kp_timer.cancel()
            if pool:
                try:
                    pool.shutdown(wait=False, cancel_futures=True)
                except TypeError:         # Kodi 21 has Python 3.8
                    pool.shutdown(wait=False)
            super().stop()

    class SuggestButton(window.MultiSearchControl):
        def __init__(self, control_id):
            self.control_id = control_id

        def onclick(self, search_window):
            search_window.kp_choose(self.control_id)

    for control_id in SUGGEST_IDS:
        window.MULTISEARCH_CONTROLS[control_id] = SuggestButton(control_id)
    controller.MultiSearchController.window_class = Window
    # "Discover" sources start two more add-ons per pause and only repeat films
    # and series.
    controller.MultiSearchController.get_sources = lambda self: sources.SearchSources(
        self.menu, self.skin, self.paths_file)
    # Titles that are not out are shown, with a tag (owner, 2026-12-22). Hiding
    # them also hid every title until its date arrived.
    filters.UnairedFilter.matches = lambda self, result: True
    # An empty field: the last searches are the first suggestions.
    controller.MultiSearchController.get_opening_query = lambda self: (
        self.query if isinstance(self.query, str) else '')
