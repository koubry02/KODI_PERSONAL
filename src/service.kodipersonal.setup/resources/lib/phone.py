# -*- coding: utf-8 -*-
# KODI_PERSONAL build: Lune, the phone app (owner, 2026-12-28). The TV keeps one
# line open to the relay, always outwards, and the phones meet it there.
# What travels is sealed (phoneseal.py): the relay cannot read or make it.
#
#   <profile>/phone.json  {"room", "pass", "phones": {id: {"key", "name", "added", "seen", "mail"}}}
#                         stays on this TV; never logged
#
# A phone may do what COMMANDS below lists and nothing else.
#   line   a phone's open line. It says hi, gets a fresh number back, and from
#          then on every message carries both numbers and counts up: a copy of an
#          old message is worth nothing.
#   mail   hearts, sealed for whenever the TV is on. Each has a number higher
#          than the last one of that phone.
import json
import os
import queue
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import files as disk, kstate, match, news, people, phoneseal
from resources.lib.note import note

ADDON_ID = 'service.kodipersonal.setup'
DATA = 'special://profile/addon_data/{}/'.format(ADDON_ID)
TMDBH = 'plugin://plugin.video.themoviedb.helper/'
PING, PATIENCE = 25, 15             # seconds between pings; to wait for the answer
LISTS_EVERY, KEEP_EVERY = 3, 45     # look for changed rows; copies for phones that are away
MOST_PHONES = 8
LISTS = (('watching', 'for-you-continue-watching'), ('week', 'for-you-this-week'),
         ('hearts', 'for-you-watchlist'), ('hearts', 'watchlist-series'), ('hearts', 'watchlist-movies'),
         ('series', 'series-trending'), ('films', 'movies-trending'), ('history', 'for-you-recently-watched'))
KEYS = {'up': 'Up', 'down': 'Down', 'left': 'Left', 'right': 'Right', 'ok': 'Select'}
XBOX = {'a': 'ok', 'b': 'back', 'view': 'home'}     # the buttons that have another name here


def _path(name):
    return os.path.join(xbmcvfs.translatePath(DATA), name)


def _rpc(method, **params):
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(
            {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result')
    except ValueError:
        return None


def load():
    try:
        with open(_path('phone.json'), 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        return {'room': str(data['room']), 'pass': str(data['pass']), 'phones': dict(data['phones'])}
    except Exception:
        return {'room': '', 'pass': '', 'phones': {}}


def linked():
    return bool(load()['phones'])


def address():
    for path in (_path('phone_address.json'), os.path.join(os.path.dirname(__file__), '..', 'config', 'phone.json')):
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                return str(json.load(fh)['address']).rstrip('/')
        except Exception:
            continue
    return ''


# ---- what the phone gets to see ------------------------------------------------

def _picture(art, *names):
    from resources.lib import rows
    for name in names:
        url = rows._plain(art.get(name) or '')
        if url.startswith('https://') or url.startswith('http://'):
            url = 'https://' + url.split('://', 1)[1]
            head, mark, tail = url.partition('image.tmdb.org/t/p/')
            if mark:
                url = head + mark + ('w342/' if name.endswith('poster') else 'w780/') + tail.partition('/')[2]
            return url
    return ''


def short(f):
    """A row's title in a few letters, or None."""
    from resources.lib import ratings
    key = ratings.title_key(f)
    if not key:
        return None
    kind, _, tmdb = key.partition(':')
    art, ids, props = f.get('art') or {}, f.get('uniqueid') or {}, f.get('customproperties') or {}
    episode = f.get('type') == 'episode'
    out = {'k': kind, 'id': tmdb, 't': str((f.get('showtitle') if kind == 'show' else '') or f.get('title') or f.get('label') or ''),
           'p': _picture(art, 'tvshow.poster', 'season.poster', 'poster') if episode else _picture(art, 'poster', 'thumb'),
           'w': _picture(art, 'thumb', 'landscape', 'fanart', 'tvshow.landscape', 'tvshow.fanart') if episode else
           _picture(art, 'landscape', 'fanart', 'tvshow.fanart'),
           'y': f.get('year') or 0}
    imdb = str(props.get('tvshow.imdb_id') or ids.get('tvshow.imdb') or '') if episode else \
        str(ids.get('imdb') or props.get('imdb_id') or f.get('imdbnumber') or '')
    if imdb.startswith('tt'):
        out['im'] = imdb
    if episode:
        out.update(s=f.get('season') or 0, e=f.get('episode') or 0, et=str(f.get('title') or ''),
                   d=str(f.get('firstaired') or f.get('premiered') or '')[:10])
    resume = f.get('resume') or {}
    if resume.get('total'):
        out['pc'] = int(100 * resume.get('position', 0) / resume['total'])
    return {k: v for k, v in out.items() if v not in ('', None)}


def lists():
    from resources.lib import rows
    out = {}
    for name, row_id in LISTS:
        part = out.setdefault(name, [])
        have = {(x['k'], x['id']) for x in part}
        for f in (rows.load(row_id) or {}).get('files', [])[:100 if name == 'hearts' else 20]:
            item = short(f)
            if item and (name != 'hearts' or (item['k'], item['id']) not in have):
                part.append(item)
                have.add((item['k'], item['id']))
    return out


def _stamps():
    from resources.lib import rows
    out = []
    for _name, row_id in LISTS:
        try:
            out.append(os.stat(os.path.join(rows.folder(), row_id + '.json')).st_mtime)
        except OSError:
            out.append(0)
    return out


class Playing(object):
    """What plays, asked in one go, and the parts that change rarely only once."""

    def __init__(self, log):
        from resources.lib.player_menu import PlayerMenu
        self.menu, self.file, self.about = PlayerMenu(log), None, {}

    def _about(self, live):
        label = xbmc.getInfoLabel
        if live:
            return {'live': 1, 't': label('VideoPlayer.ChannelName'), 'et': label('VideoPlayer.Title')}
        now = self.menu._now() or {}
        art = {name: label('Player.Art({})'.format(name)) for name in (
            'thumb', 'landscape', 'fanart', 'poster', 'tvshow.landscape', 'tvshow.fanart', 'tvshow.poster')}
        about = {'t': now.get('show') or now.get('title') or label('Player.Title'),
                 'p': _picture(art, 'tvshow.poster', 'poster'),
                 'w': _picture(art, 'landscape', 'fanart', 'tvshow.landscape', 'tvshow.fanart', 'thumb')}
        if now.get('episode'):
            about.update(s=now['season'], e=now['number'], et=now['title'])
        ids = now.get('ids') or {}
        about.update(k='show' if now.get('episode') else 'movie', id=ids.get('tmdb_id'), im=ids.get('imdb_id'),
                     src=1 if now.get('has_source') else None)
        return {k: v for k, v in about.items() if v not in ('', None)}

    def look(self):
        """{} when nothing plays."""
        if not kstate.has_video():
            self.file = None
            return {}
        try:
            path = xbmc.Player().getPlayingFile()
        except RuntimeError:
            return {}
        live = kstate.live_tv()
        title = xbmc.getInfoLabel('VideoPlayer.Title')
        if (path, title) != self.file or not self.about.get('t'):
            self.file, self.about = (path, title), self._about(live)
        now = _rpc('Player.GetProperties', playerid=1, properties=['time', 'totaltime', 'speed']) or {}

        def seconds(t):
            return t.get('hours', 0) * 3600 + t.get('minutes', 0) * 60 + t.get('seconds', 0)
        out = dict(self.about, at=seconds(now.get('time') or {}), of=seconds(now.get('totaltime') or {}),
                   on=1 if now.get('speed') else 0)
        home = xbmcgui.Window(10000)
        if home.getProperty('kodipersonal.trailer'):
            out['trailer'] = 1
        offer = home.getProperty('kodipersonal.skip')
        if offer:
            out['skip'] = home.getProperty('kodipersonal.skip_label') or 'Skip intro'
        return out


# ---- what a phone may do --------------------------------------------------------

def _digits(value, most=8):
    value = str(value)
    return value if value.isdigit() and len(value) <= most else ''


def _imdb(value):
    value = str(value or '')
    return value if value[:2] == 'tt' and _digits(value[2:], 10) else ''


def _identity(what):
    """(movie|tv, 'tmdb_id=603' or 'imdb_id=tt..') of a title, or None. Only
    digits get through: the rest of the address is ours."""
    kind = {'movie': 'movie', 'show': 'tv'}.get(what.get('k'))
    known = _digits(what.get('id') or '')
    imdb = _imdb(what.get('im'))
    if not kind or not (known or imdb):
        return None
    return kind, 'tmdb_id=' + known if known else 'imdb_id=' + imdb


ASKED = ['', 0.0]                       # what was started last, and when


def watch(what, log):
    """Play a title now. What plays is stopped first; the phone has asked."""
    who = _identity(what)
    if not who:
        return False
    url = TMDBH + '?info=play&tmdb_type={}&{}'.format(*who)
    again = '{}.{}.{}'.format(url, what.get('s'), what.get('e'))
    if ASKED[0] == again and 0 <= time.time() - ASKED[1] < 8:
        return True                         # two phones pressed Play, or a phone and the remote
    ASKED[:] = again, time.time()
    if who[0] == 'tv':
        season, episode = _digits(what.get('s', ''), 4), _digits(what.get('e', ''), 5)
        if not season or not episode:
            return False
        url += '&season={}&episode={}'.format(season, episode)
    home = xbmcgui.Window(10000)
    if home.getProperty('kodipersonal.trailer'):
        home.setProperty('kodipersonal.trailer', 'stop')
    elif kstate.has_video():
        from resources.lib import starting
        starting.swap(url, '', log)
    elif kstate.has_media():
        xbmc.Player().stop()
    covered = home.getProperty('kodipersonal.starting_by') == 'next' and home.getProperty('kodipersonal.cover_up') == '1'
    for _ in range(60):
        if not kstate.has_media() and not home.getProperty('kodipersonal.trailer'):
            break
        xbmc.sleep(100)
    if kstate.dialog_open() and not covered:
        xbmc.executebuiltin('Dialog.Close(all,true)')
        xbmc.sleep(200)
    log('Phone: play {}.'.format(url.partition('&')[2]))
    xbmc.executebuiltin('PlayMedia({}{})'.format(url, ',noresume' if what.get('start') else ''))
    return True


def press(key, log):
    """The buttons do what the controller's do (resources/config/keymap.xml)."""
    from resources.lib import keys
    film = kstate.fullscreen_video() and not kstate.dialog_open()
    key = XBOX.get(key, key)
    if key == 'back':
        if film:
            keys.handle('playerback', ADDON_ID, log)
        else:
            _rpc('Input.Back')
    elif key == 'home':
        keys._go_home()
    elif key == 'menu':
        name = 'playermenu' if film else 'menu'
        asked = keys.handle(name, ADDON_ID, log)
        if isinstance(asked, str):
            xbmc.executebuiltin('NotifyAll({},{})'.format(ADDON_ID, asked))
    elif key in ('x', 'y'):
        if key == 'y' and xbmcgui.Window(10000).getProperty('kodipersonal.skip') and kstate.fullscreen_video():
            asked = 'skip_intro'
        elif key == 'y' and (film or xbmcgui.getCurrentWindowDialogId() == 12901):
            asked = 'player_info'
        else:
            asked = keys.handle('more' if key == 'x' else 'y', ADDON_ID, log)
        if isinstance(asked, str):
            xbmc.executebuiltin('NotifyAll({},{})'.format(ADDON_ID, asked))
    elif key in KEYS:
        if film and key in ('ok', 'up', 'down'):
            _rpc('Input.ShowOSD')
        else:
            _rpc('Input.' + KEYS[key])
    else:
        return False
    return True


def player(what):
    """Pause, seek and the like. None when it is not one of these."""
    do = what.get('c')
    if do not in ('pause', 'play', 'seek', 'stop', 'next', 'skip', 'sub', 'aud', 'tracks'):
        return None
    if not kstate.has_video():
        return False
    play = xbmc.Player()
    if do in ('pause', 'play'):
        _rpc('Player.PlayPause', playerid=1, play=do == 'play')
    elif do == 'seek':
        end = play.getTotalTime()
        to = float(what['to']) if 'to' in what else play.getTime() + float(what['by'])
        if not to == to or end <= 0:
            return False
        play.seekTime(max(0.0, min(to, end - 2)))
    elif do == 'stop':
        home = xbmcgui.Window(10000)
        if home.getProperty('kodipersonal.trailer'):
            home.setProperty('kodipersonal.trailer', 'stop')
        else:
            play.stop()
    elif do == 'next':
        xbmc.executebuiltin('Action(SkipNext)')
    elif do == 'skip':
        xbmc.executebuiltin('NotifyAll({},skip_intro)'.format(ADDON_ID))
    elif do == 'sub':
        index = int(what['i'])
        xbmcgui.Window(10000).setProperty('kodipersonal.subs_picked', '1')      # tickers.SubtitlesAuto
        if index < 0:
            _rpc('Player.SetSubtitle', playerid=1, subtitle='off')
        else:
            _rpc('Player.SetSubtitle', playerid=1, subtitle=index, enable=True)
    elif do == 'aud':
        _rpc('Player.SetAudioStream', playerid=1, stream=int(what['i']))
    return True


def tracks(menu):
    """The languages of what plays, as the menus on the TV name them."""
    have = menu._tracks()
    out = {}
    for name, kind, listed, current in (('sub', 'subtitle', 'subtitles', 'currentsubtitle'),
                                        ('aud', 'audio', 'audiostreams', 'currentaudiostream')):
        on = have.get('subtitleenabled') if name == 'sub' else True
        now = (have.get(current) or {}).get('index') if on else -1
        out[name] = [{'i': t.get('index'), 'n': menu._language(t), 'l': menu._track_line(t, kind),
                      'on': 1 if t.get('index') == now else 0} for t in (have.get(listed) or [])[:60]]
        if name == 'sub':
            out[name].insert(0, {'i': -1, 'n': 'Off', 'l': '', 'on': 0 if on else 1})
    return out


PAGES = ('youtube.com', 'youtu.be', 'boxd.it', 'netflix.com', 'primevideo.com', 'tv.apple.com', 'disneyplus.com', 'themoviedb.org')


def title_of(url, log):
    """What a page that was shared with the phone is called, or ''."""
    import re
    from html import unescape
    from urllib.parse import quote, urlsplit
    from urllib.request import Request, urlopen
    url = str(url or '')[:500]
    try:
        parts = urlsplit(url)
        host, port = (parts.hostname or '').lower(), parts.port
    except ValueError:
        return ''
    if parts.scheme != 'https' or port or '@' in parts.netloc or not any(host == p or host.endswith('.' + p) for p in PAGES):
        return ''
    try:
        tube = host.endswith('youtube.com') or host == 'youtu.be'
        ask = 'https://www.youtube.com/oembed?format=json&url=' + quote(url, safe='') if tube else url
        with urlopen(Request(ask, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'en'}), timeout=10) as answer:
            text = answer.read(300000).decode('utf-8', 'replace')
        if tube:
            return str(json.loads(text).get('title') or '')[:200]
        got = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', text) or re.search(r'<title[^>]*>([^<]+)', text)
        return unescape(got.group(1)).strip()[:200] if got else ''
    except Exception as exc:
        log('Phone: the shared page did not answer ({}).'.format(type(exc).__name__))
        return ''


# ---- hearts ------------------------------------------------------------------------

def heart(what, log):
    """A title on or off the Watchlist, from a phone. (done, its name)."""
    from resources.lib import hearts, quicksearch, ratings
    who = _identity(what)
    if not who:
        return True, ''                     # nothing we understand: do not keep it
    kind, imdb = who[0], _imdb(what.get('im'))
    f = None
    if imdb and (what.get('on') or not what.get('id')):
        try:
            meta = quicksearch.CATALOGUE.details(kind, imdb)
            f = quicksearch.card(kind, dict(meta, imdb_id=imdb), meta) if meta else None
        except Exception as exc:
            log('Phone: the catalogue did not answer ({}).'.format(type(exc).__name__))
    key = ratings.title_key(f) if f else ''
    if not key:
        tmdb = _digits(what.get('id') or '')
        if not tmdb:
            return False, ''                # we do not know its number yet: once more later
        key = '{}:{}'.format('movie' if kind == 'movie' else 'show', tmdb)
        poster = str(what.get('p') or '')
        f = hearts.plain(key, str(what.get('t') or '')[:120], _digits(what.get('y') or '', 4),
                         {'poster': poster} if poster.startswith('https://') else {}, imdb)
    ids = {'tmdb': int(key.partition(':')[2])}
    if imdb:
        ids['imdb'] = imdb
    hearts.set_heart(bool(what.get('on')), key, ids, f)
    log('Phone: {} {} the Watchlist.'.format(key, 'on' if what.get('on') else 'off'))
    return True, (f or {}).get('title') or str(what.get('t') or '')


def watched(what, log):
    """Marked as watched, or not, on a phone. (done, its name)."""
    from resources.lib import history
    kind, tmdb, imdb = {'movie': 'movie', 'show': 'show'}.get(what.get('k')), _digits(what.get('id') or ''), _imdb(what.get('im'))
    season, episode = (_digits(what.get(n) if what.get(n) is not None else '', 4) for n in 's e'.split())
    if not kind or not tmdb or (kind == 'show' and not (season and episode)):
        return True, ''
    key, title = '{}:{}'.format(kind, tmdb), str(what.get('t') or '')[:120]
    art = {('tvshow.poster' if kind == 'show' else 'poster'): str(what.get('p') or ''), 'thumb': str(what.get('w') or '')}
    art = {k: v for k, v in art.items() if v.startswith('https://')}
    history.mark(bool(what.get('on')), key, int(season or 0), int(episode or 0), log, lambda: history.plain(
        key, title, int(season or 0), int(episode or 0), str(what.get('et') or '')[:120], art, imdb or '',
        _digits(what.get('y') or '', 4)), imdb or '')
    return True, title


# ---- the line ----------------------------------------------------------------------

class Session(object):
    def __init__(self, phone, keys):
        self.phone, self.keys = phone, keys
        self.up = self.down = ''
        self.heard = self.said = 0
        self.odd = 0
        self.lists = True               # Android's own line only wants what plays
        self.at_table = False           # Match is open on it


class Phones(object):
    def __init__(self, log):
        self.log = log
        self.monitor = xbmc.Monitor()
        self.lock = threading.RLock()       # the sessions and the line
        self.saving = threading.RLock()     # phone.json
        self.data = load()
        self.keys = {}
        self.sessions = {}
        self.line = None
        self.online = False
        self.pending = None                 # (id, Keys) on the pairing page
        self.paired = threading.Event()
        self.wake = threading.Event()
        self.todo = queue.Queue()
        self.changed = False                # a phone came or went: the tabs change
        self.said = None
        self.sent_at = 0.0
        self.new = []                       # titles to announce on the TV
        self.news = news.News(_path('news.json'), short, log)
        self.news_for = None                # the phones and notes the relay has
        self.started = False
        self.match = match.Match(log, lambda: [(k, v.get('name') or 'Phone') for k, v in list(self.data['phones'].items())], self._tell_each)
        self.match.came_to = self._came_to
        from resources.lib import taste
        taste.borrow(self.match.mind)
        self.people = people.People(self.match.mind, log)
        self.tonight = None                 # what Match came to, to show on the TV
        self.tables = {}                    # phone: what Match has to do for it, one after the other

    # -- keeping --

    def _save(self):
        os.makedirs(os.path.dirname(_path('phone.json')), exist_ok=True)
        disk.write(_path('phone.json'), json.dumps(self.data))

    def _keys(self, phone):
        if self.pending and self.pending[0] == phone:
            return self.pending[1]
        entry = self.data['phones'].get(phone)
        if not entry:
            return None
        if phone not in self.keys:
            self.keys[phone] = phoneseal.Keys(phoneseal.unb64(entry['key']))
        return self.keys[phone]

    def _wanted(self):
        return bool(self.data['phones'] or self.pending)

    # -- threads --

    def start(self):
        if self._wanted() and not self.started:
            self.started = True
            for work in (self._run, self._work, self._news):
                threading.Thread(target=work, name='kodipersonal-phone', daemon=True).start()

    def _run(self):
        from resources.lib import wsline
        wait = 1
        while not self.monitor.abortRequested():
            if not self._wanted():
                self.wake.wait(1)
                self.wake.clear()
                continue
            since = time.time()
            try:
                self._talk(wsline)
            except Exception as exc:
                self.log('Phone: the line ended ({}).'.format(exc if isinstance(exc, wsline.Closed) else type(exc).__name__))
            finally:
                with self.lock:
                    line, self.line, self.online, self.sessions = self.line, None, False, {}
                if line:
                    line.close()
            wait = 1 if time.time() - since > 60 else min(wait * 2, 60)
            self.wake.wait(wait) if self.pending else self.monitor.waitForAbort(wait)
            self.wake.clear()

    def _talk(self, wsline):
        line = wsline.Line(address() + '/live', ['lune1', self.data['room'], 'tv', self.data['pass']])
        with self.lock:
            self.line = line
        self._tell_phones()
        self.log('Phone: the line is open.')
        asked = answered = seen = time.time()
        while not self.monitor.abortRequested() and self._wanted():
            now = time.time()
            if not -5 < now - seen < 20:
                raise wsline.Closed(1006, 'the console slept')
            seen = now
            if now - asked >= PING:
                with self.lock:
                    line.send('p')
                asked = now
            if asked > answered and now - asked > PATIENCE:
                raise wsline.Closed(1006, 'no answer')
            if not line.ready(0.5):
                continue
            text = line.read()
            answered = time.time()
            if not text or text == 'o':
                continue
            try:
                self._hear(json.loads(text))
            except wsline.Closed:
                raise
            except Exception as exc:
                self.log('Phone: a message failed: {}'.format(type(exc).__name__), xbmc.LOGWARNING)

    def _relay(self, what):
        with self.lock:
            if self.line:
                self.line.send(json.dumps(what, separators=(',', ':')))
                return True
        return False

    def _tell_phones(self):
        """Who may come in. The relay cuts off everybody else at once."""
        names = {phone: self._keys(phone).pass_hash() for phone in self.data['phones']}
        if self.pending:
            names[self.pending[0]] = self.pending[1].pass_hash()
        return self._relay({'phones': names})

    def _say(self, to, session, what):
        with self.lock:
            session.said += 1
            return self._relay({'to': to, 'm': phoneseal.seal(session.keys, session.down, session.said, what)})

    # -- hearing --

    def _hear(self, msg):
        if 'phones' in msg:
            self.online = True
        elif 'mail' in msg:
            self.todo.put(('mail', msg))
        elif 'from' in msg:
            self._from(str(msg['from']), str(msg.get('phone')), str(msg.get('m')))
        elif 'close' in msg:
            with self.lock:
                left = self.sessions.pop(str(msg['close']), None)
            if left and left.at_table:
                self._at_table(left.phone, (left, None))

    def _from(self, to, phone, text):
        keys = self._keys(phone)
        if not keys:
            return
        session = self.sessions.get(to)
        if session is None:
            got = phoneseal.open_(keys, 'hi', text)
            if not got or not isinstance(got[1].get('a'), str) or not 16 <= len(got[1]['a']) <= 64:
                return
            if self.pending and self.pending[0] == phone:
                self._keep(got[1])
            session = Session(phone, keys)
            session.lists = not got[1].get('quiet')
            mine = phoneseal.b64(os.urandom(16))
            session.up = 'up:{}:{}'.format(got[1]['a'], mine)
            session.down = 'down:{}:{}'.format(got[1]['a'], mine)
            with self.lock:
                self.sessions[to] = session
                self._relay({'to': to, 'm': phoneseal.seal(keys, 'hello:' + got[1]['a'], 0, {'b': mine, 'v': 1})})
            self.todo.put(('welcome', (to, session)))
            return
        got = phoneseal.open_(keys, session.up, text)
        if not got or got[0] <= session.heard or not isinstance(got[1], dict):
            session.odd += 1
            if session.odd > 5:
                self._relay({'drop': to})
            return
        session.heard = got[0]
        what = got[1]
        if what.get('c') == 'key':          # at once, nothing in between
            self._answer(to, session, what, press(str(what.get('k')), self.log))
        else:
            self.todo.put(('do', (to, session, what)))

    def _answer(self, to, session, what, done, **more):
        if 'i' in what or 'r' in what:
            self._say(to, session, dict({'r': what.get('r'), 'ok': 1 if done else 0}, **more))

    # -- doing --

    def _work(self):
        playing = Playing(self.log)
        looked, stamps, kept_at, kept, trakt_at = 0, None, 0, None, time.time() + 20
        while not self.monitor.abortRequested():
            quiet = not self.sessions
            try:
                job, what = self.todo.get(timeout=2 if quiet else 0.7)
            except queue.Empty:
                job, what = '', None
            try:
                if job == 'mail':
                    self._mail(what)
                    trakt_at = 0
                elif job == 'do':
                    self._do(playing, *what)
                elif job == 'welcome':
                    self._say(what[0], what[1], dict({'play': playing.look(), 'tv': self._name()},
                                                     **({'lists': lists(), 'match': self.match.live(what[1].phone)} if what[1].lists else {})))
                    self.said = None
                if self.sessions:
                    self._state(playing)
                now = time.time()
                if now - looked >= LISTS_EVERY or job == 'mail':
                    looked, before = now, stamps
                    stamps = _stamps()
                    if stamps != before and before is not None and self.sessions:
                        self._all({'lists': lists()})
                if stamps != kept and self.online and self.data['phones'] and now - kept_at >= KEEP_EVERY:
                    kept, kept_at = stamps, now
                    self._keep_copies()
                if now >= trakt_at:
                    from resources.lib import hearts, history
                    trakt_at = now + (3600 if all([hearts.tell(self.log), history.tell(self.log)]) else 300)
                self._announce()
            except Exception as exc:
                self.log('Phone: {} failed: {}'.format(job or 'work', type(exc).__name__ + ' ' + str(exc)[:120]),
                         xbmc.LOGWARNING)

    def _news(self):
        """New episodes, for the phones' notifications: worked out here, sealed,
        and kept on the relay until their hour (news.py)."""
        if self.monitor.waitForAbort(40):               # the start belongs to the rows
            return
        while not self.monitor.waitForAbort(3):
            if not self.data['phones'] or not self.online:
                self.news_for = None
                continue
            try:
                if self.news.due():
                    self.news.look(self.monitor.waitForAbort)
                now, phones = time.time(), sorted(self.data['phones'])
                ahead = [n for n in self.news.notes if n['at'] > now + 30]
                if self.news_for != (phones, self.news.at):
                    for phone in phones:
                        keys = self._keys(phone)
                        if keys and not self._relay({'news': phone, 'list': [
                                [n['at'] * 1000, phoneseal.seal(keys, 'news', n['at'], n)] for n in ahead]}):
                            break
                    else:
                        self.news_for = (phones, self.news.at)
            except Exception as exc:
                self.log('Phone: news failed: {}'.format(type(exc).__name__ + ' ' + str(exc)[:120]), xbmc.LOGWARNING)
                if self.monitor.waitForAbort(300):
                    return

    def _came_to(self, hit):
        """For tonight(), in the service's own loop."""
        self.tonight = dict(hit, both=len(self.match.live()['who']) > 1, at=time.time())

    def _at_table(self, phone, job):
        """Match thinks and asks Trakt: not in the way of the buttons, nor of the
        other phone at the table. One thread for each phone keeps its own order."""
        with self.lock:
            line = self.tables.get(phone)
            if line is None:
                line = self.tables[phone] = queue.Queue()
                threading.Thread(target=self._match, args=(phone, line), name='kodipersonal-match', daemon=True).start()
            line.put(job)

    def _match(self, phone, line):
        while not self.monitor.abortRequested():
            try:
                to, session, what = (tuple(line.get(timeout=30)) + (None,))[:3]
            except queue.Empty:
                with self.lock:
                    if line.empty():
                        self.tables.pop(phone, None)
                        return
                continue
            try:
                if session is None:                     # a phone went away: it may be back in a moment
                    threading.Timer(25, self._left_table, (to.phone,)).start()
                    continue
                session.at_table = what.get('do') != 'out'
                got = self.match.do(session.phone, what)
                self._answer(to, session, what, got is not None, **(got or {}))
                if (got or {}).get('hit'):
                    self._came_to(got['hit'])
                elif what.get('do') in ('more', 'none', 'set', 'in'):
                    self.tonight = None                 # they look on
            except Exception as exc:
                self.log('Phone: Match failed: {} {}'.format(type(exc).__name__, str(exc)[:160]), xbmc.LOGWARNING)
                if session is not None:
                    self._answer(to, session, what, False)

    def _left_table(self, phone):
        if not any(s.phone == phone and s.at_table for s in list(self.sessions.values())):
            self.match.gone(phone)

    def _tell_each(self, make):
        """MAKE(phone): what this phone should hear, or None."""
        for to, session in list(self.sessions.items()):
            if session.lists:
                what = make(session.phone)
                if what:
                    self._say(to, session, what)

    @staticmethod
    def _name():
        return xbmc.getInfoLabel('System.FriendlyName') or 'TV'

    def _all(self, what):
        for to, session in list(self.sessions.items()):
            if session.lists or 'lists' not in what:
                self._say(to, session, what)

    def _state(self, playing):
        """What plays, when it is not what the phones already think."""
        now = playing.look()
        kb = 1 if xbmcgui.getCurrentWindowDialogId() == 10103 or self._searching() else 0
        from resources.lib import hints
        bar = hints.for_phones(now.get('skip') or '')
        steady = {k: v for k, v in now.items() if k != 'at'}
        old, at, when, kb_old, bar_old = self.said or (None, 0, 0, 0, None)
        guess = at + (time.time() - when if (old or {}).get('on') else 0)
        if steady == old and kb == kb_old and bar == bar_old and abs(now.get('at', 0) - guess) < 2.5:
            return
        self.said = (steady, now.get('at', 0), time.time(), kb, bar)
        self._all({'play': now, 'kb': kb, 'bar': bar})

    @staticmethod
    def _searching():
        """Our search is on screen (quicksearch.py): it takes text from a phone too."""
        return bool(xbmcgui.Window(10000).getProperty('KP.Search')) and xbmcgui.getCurrentWindowId() >= 13000 and \
            xbmcgui.getCurrentWindowDialogId() in kstate.NO_DIALOG

    def _do(self, playing, to, session, what):
        do, more = what.get('c'), {}
        done = player(what)
        if do == 'tracks' and done:
            more = tracks(playing.menu)
        if done is None:
            if do == 'watch':
                done = watch(what, self.log)
            elif do == 'unwatch':
                from resources.lib import watching
                kind, number = what.get('k'), _digits(what.get('id') or '')
                done = kind in ('movie', 'show') and bool(number)
                if done:
                    watching.remove('{}:{}'.format(kind, number), self.log)
            elif do == 'match':
                self._at_table(session.phone, (to, session, what))
                return
            elif do == 'seen':                  # asks Trakt: not in the way of the buttons
                threading.Thread(target=self._seen, args=(to, session, what), name='kodipersonal-seen', daemon=True).start()
                return
            elif do in ('cast', 'known', 'person'):         # Who's that
                threading.Thread(target=self._people, args=(to, session, what), name='kodipersonal-people', daemon=True).start()
                return
            elif do == 'page':                  # the name of a shared video or film
                threading.Thread(target=lambda: self._answer(to, session, what, True, t=title_of(what.get('u'), self.log)),
                                 name='kodipersonal-page', daemon=True).start()
                return
            elif do == 'text':
                done = xbmcgui.getCurrentWindowDialogId() == 10103
                if done:
                    _rpc('Input.SendText', text=str(what.get('t') or '')[:200], done=bool(what.get('done')))
                elif self._searching():
                    done = True
                    _rpc('JSONRPC.NotifyAll', sender='service.kodipersonal.setup', message='search.text',
                         data=str(what.get('t') or '')[:200])
            elif do == 'name':
                done = self.rename(session.phone, str(what.get('t') or ''))
            elif do == 'bye':
                done = True
        self._answer(to, session, what, done, **more)
        if do == 'bye':
            self.unlink(session.phone)
            return
        if do in ('pause', 'play', 'seek', 'skip', 'next', 'stop'):
            xbmc.sleep(60)
            self.said = None

    def _people(self, to, session, what):
        do, kind, more = what['c'], what.get('k'), {}
        number = _digits(what.get('id') or '')
        try:
            if do == 'known':
                who = [p for p in (_digits(x) for x in (what.get('ids') or [])[:8]) if p]
                with self.people.lock:              # one after the other: a film may be playing
                    more = {'known': self.people.known_from(who, '{}:{}'.format(kind, number))}
            elif do == 'person' and number:
                with self.people.lock:
                    mine, rest = self.people.page(number)
                more = {'mine': mine, 'rest': rest}
            elif do == 'cast' and number and kind in ('movie', 'show'):
                more = {'cast': self.people.cast(kind, number, *(_digits(what.get(n) if what.get(n) is not None else '', 4) for n in 'se'))}
        except Exception as exc:
            self.log('Phone: who is that failed: {} {}'.format(type(exc).__name__, str(exc)[:120]), xbmc.LOGWARNING)
        self._answer(to, session, what, bool(more), **more)

    def _seen(self, to, session, what):
        from resources.lib import history
        kind = what.get('k') if what.get('k') in ('movie', 'show') else None
        got = kind and history.seen(kind, _digits(what.get('id') or ''), _imdb(what.get('im')) or '')
        self._answer(to, session, what, got is not None, **({'seen': got} if got is not None else {}))

    def _mail(self, msg):
        phone, number = str(msg.get('phone')), msg['mail']
        entry, keys = self.data['phones'].get(phone), self._keys(phone)
        got = phoneseal.open_(keys, 'mail', str(msg.get('m'))) if entry and keys else None
        if got and got[0] > entry.get('mail', 0) and isinstance(got[1], dict):
            done, title = (True, '')
            if got[1].get('c') == 'heart':
                done, title = heart(got[1], self.log)
            elif got[1].get('c') == 'watched':
                watched(got[1], self.log)
            tries = msg['tries'] = msg.get('tries', 0) + 1
            if not done and tries < 6:
                threading.Timer(20 * tries, self.todo.put, (('mail', msg),)).start()
                return
            with self.saving:
                entry['mail'] = max(entry.get('mail', 0), got[0])
                self._save()
            if done and title and got[1].get('on') and not got[1].get('m'):      # m: Match said it already
                self.new.append((title, entry.get('name') or '', str(got[1].get('p') or '')))
            from resources.lib import hearts
            hearts.redraw(self.log)
        self._relay({'done': number})

    def _keep_copies(self):
        """The rows as they are now, for a phone that looks while the TV is off."""
        what, now = {'lists': lists()}, int(time.time())
        for phone in list(self.data['phones']):
            self._relay({'keep': phone, 'm': phoneseal.seal(self._keys(phone), 'keep', now, what)})

    def _announce(self):
        """On the TV: what a phone just saved. Never over a film."""
        if not self.new or kstate.has_video() or kstate.dialog_open() or not kstate.window():
            return
        titles, self.new = self.new, []
        title, who, poster = titles[-1]
        icon = poster if poster.startswith('https://') else xbmcaddon.Addon(ADDON_ID).getAddonInfo('icon')
        note('New from {}'.format(who) if who else 'New from your phone',
             title if len(titles) == 1 else '{} titles are on your Watchlist'.format(len(titles)),
             icon or 'phone', 6000)

    # -- linking --

    def _keep(self, hi):
        """The phone on the pairing page proved it has the key: it is linked."""
        phone, keys = self.pending
        with self.saving:
            self.data['phones'][phone] = {'key': phoneseal.b64(keys.raw), 'name': _clean(hi.get('name')) or 'Phone',
                                          'added': int(time.time()), 'mail': 0}
            self._save()
        self.keys[phone], self.pending, self.changed = keys, None, True
        self.log('Phone: linked ({} now).'.format(len(self.data['phones'])))
        self.paired.set()

    def rename(self, phone, name):
        name = _clean(name)
        if not name or phone not in self.data['phones']:
            return False
        with self.saving:
            self.data['phones'][phone]['name'] = name
            self._save()
        return True

    def unlink(self, phone):
        with self.saving:
            self.data['phones'].pop(phone, None)
            self.keys.pop(phone, None)
            self._save()
        with self.lock:
            self.sessions = {to: s for to, s in self.sessions.items() if s.phone != phone}
        try:
            self._tell_phones()
        except OSError:
            pass                            # said again when the line is back
        self.changed = True
        self.log('Phone: unlinked ({} left).'.format(len(self.data['phones'])))

    def invite(self):
        """A code for one new phone: the text for the picture."""
        with self.saving:
            if not self.data['room']:
                self.data['room'], self.data['pass'] = (phoneseal.b64(os.urandom(16)) for _ in range(2))
                self._save()
        while True:
            phone = phoneseal.b64(os.urandom(6))[:6]
            if phone not in self.data['phones']:
                break
        key = os.urandom(32)
        self.paired.clear()
        self.pending = (phone, phoneseal.Keys(key))
        self.start()
        self.wake.set()
        try:
            self._tell_phones()
        except OSError:
            pass
        return '{}/#p={}.{}.{}'.format(address(), self.data['room'], phone, phoneseal.b64(key))

    def uninvite(self):
        if self.pending:
            self.pending = None
            try:
                self._tell_phones()
            except OSError:
                pass


def _clean(name):
    return ' '.join(''.join(c if c.isprintable() and c not in '[]$' else ' ' for c in str(name or '')).split())[:30]


# ---- the pages on the TV --------------------------------------------------------------

def add_page(phones):
    """The code to scan. Closes by itself when the phone is there."""
    from resources.lib import qr, ui
    if len(phones.data['phones']) >= MOST_PHONES:
        ui.card('Too many phones', ['OK'], text='Unlink one first.')
        return False
    text = phones.invite()
    folder = xbmcvfs.translatePath(DATA)
    picture = os.path.join(folder, 'link_{}.png'.format(int(time.time())))
    try:
        disk.write(picture, qr.png(text, 480, 720))
        place = address().partition('://')[2]
        ui.card('Add a phone', ['Cancel'], poster=picture, glow='FF3A4670', text=(
            '1.  On the phone, open [B]{}[/B]\n\n'
            '2.  Install Lune as it shows, then open it\n\n'
            '3.  Tap Scan').format(place),
            hints=[('b', 'Back')], until=phones.paired.is_set)
    finally:
        phones.uninvite()
        for name in os.listdir(folder):
            if name.startswith('link_'):
                try:
                    os.remove(os.path.join(folder, name))
                except OSError:
                    pass
    if not phones.paired.is_set():
        return False
    newest = max(phones.data['phones'].values(), key=lambda p: p.get('added', 0), default={})
    note('Lune', '{} is linked'.format(newest.get('name') or 'The phone'), 'phone', 4000)
    return True


def tonight(phones):
    """What Match came to, on the TV: Play or later. Not over anything: while a
    film plays the TV stays out of it, and the phone asks before it replaces it."""
    it = phones.tonight
    if not it or time.time() - it['at'] > 20:
        phones.tonight = None
        return
    if kstate.has_media() or not kstate.window():
        return                                          # perhaps in a moment
    head = 'It is a match' if it['both'] else 'Tonight'
    if kstate.dialog_open():                            # somebody is in a menu: only a word
        phones.tonight = None
        note(head, it['t'], it.get('p') or 'heart', 7000, True)
        return
    if xbmc.getCondVisibility('System.ScreenSaverActive'):
        _rpc('Input.ExecuteAction', action='noop')      # it goes away, the page can be seen
        xbmc.sleep(400)
    from resources.lib import ui
    fans = it.get('fans') or []
    facts = [str(it.get('y') or ''), '{} min'.format(it['len']) if it.get('len') and it['k'] == 'movie' else '',
             str(it.get('r') or ''), ', '.join(it.get('g') or [])]
    until = time.time() + 120
    pick = ui.card(it['t'], ['Play', 'Later'], kicker='{} loved it'.format(' and '.join(fans)) if fans else head,
                   meta='  ·  '.join(f for f in facts if f), text=it.get('x') or '', poster=it.get('p') or '', fanart=it.get('w') or '',
                   until=lambda: phones.tonight is not it or kstate.has_media() or time.time() > until)
    if phones.tonight is it:
        phones.tonight = None
        if pick == 0 and not kstate.has_media():
            watch(dict(it, **({'s': 1, 'e': 1} if it['k'] == 'show' else {})), phones.log)


def page(phones):
    """Options, Phones."""
    from resources.lib import ui
    icon = 'kp/i/{}.png'
    spot = 0
    while True:
        listed = sorted(phones.data['phones'].items(), key=lambda p: p[1].get('added', 0))
        here = {s.phone for s in list(phones.sessions.values())}
        rows = [{'label': 'Add a phone', 'icon': icon.format('add')}]
        rows += [{'label': p.get('name') or 'Phone', 'icon': icon.format('phone'),
                  'value': 'Unlink',
                  'detail': ('Here now. ' if phone in here else '') + 'Linked on {}'.format(time.strftime('%d %b %Y', time.localtime(p.get('added', 0))))}
                 for phone, p in listed]
        rows.append({'label': 'Other remote apps', 'icon': icon.format('wifi')})
        pick = ui.select('Phones', rows, preselect=spot, subtitle='Choose a phone to unlink it' if listed else '')
        if pick < 0:
            return
        spot = pick
        if pick == 0:
            if add_page(phones):
                return                      # Home, where the Watchlist tab appears
        elif pick == len(rows) - 1:
            xbmc.executebuiltin('NotifyAll({},options.remote)'.format(ADDON_ID))
            return
        else:
            phone, entry = listed[pick - 1]
            if ui.card('Unlink {}?'.format(entry.get('name') or 'this phone'), ['Unlink', 'Keep'],
                       text='It can no longer see or control this TV.') == 0:
                phones.unlink(phone)
                spot = 0
        if ui.CLOSED_OUTSIDE:
            return
