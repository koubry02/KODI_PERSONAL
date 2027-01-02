# -*- coding: utf-8 -*-
# KODI_PERSONAL build: small watchers the service ticks once a second.
#
# Each watcher is a class with tick(); the service builds them with
# build(addon, log, jsonrpc) and calls tick() on each from its idle loop, so a
# new watcher is one class here plus one line in WATCHERS. A failing watcher is
# logged and never stops the others.
#
#   PauseWhenMinimised  movies and series pause when you leave full screen
#                       (switch in Options > Playback; YouTube and Live TV keep
#                       playing)
#   NewEpisodesNotice   once a day, after Home is ready: "New episodes" with
#                       what aired yesterday or today for the shows you follow
#   YouTubeAutoplay     when a YouTube video ends on its own, play the next one
#                       from the list it was started from (switch in Options >
#                       Playback), after a short countdown B can cancel

import re
import time

import xbmc
import xbmcgui

from resources.lib import filefacts, kstate, marks, speed, starting, tvpicture, updates, watching
from resources.lib.note import note


def _blocking():
    from resources.lib.hints import blocking_dialog
    return blocking_dialog()

TMDBH = 'plugin://plugin.video.themoviedb.helper/'
CALENDAR = TMDBH + '?info=trakt_calendar&tmdb_type=tv&startdate=-1&days=2'


def _on(addon, key, default=False):
    value = addon.getSetting(key)
    return default if value == '' else value.lower() == 'true'


class PauseWhenMinimised(object):
    def __init__(self, addon, log, jsonrpc):
        self.addon, self.log = addon, log
        self.was_full = False

    @staticmethod
    def _movie_or_episode():
        if kstate.live_tv():
            return False
        try:
            path = xbmc.Player().getPlayingFile()
        except Exception:
            return False
        if 'youtube' in path:
            return False
        return bool(xbmc.getInfoLabel('VideoPlayer.TVShowTitle')) or \
            xbmc.getCondVisibility('VideoPlayer.Content(movies)') or \
            xbmc.getCondVisibility('VideoPlayer.Content(episodes)') or \
            'jacktook' in path or 'real-debrid' in path or 'torbox' in path

    def tick(self):
        full = kstate.fullscreen_video()
        left = self.was_full and not full
        self.was_full = full
        if not left or not _on(self.addon, 'pause_when_minimised'):
            return
        if kstate.has_video() and \
                not xbmc.getCondVisibility('Player.Paused') and self._movie_or_episode():
            xbmc.executebuiltin('PlayerControl(Play)')
            self.log('Pause when minimised: paused.')


def _trakt_linked():
    try:
        import xbmcaddon
        return bool(xbmcaddon.Addon('script.module.tmdbhelper.sync.trakt').getSetting('token'))
    except Exception:
        return False


class NewEpisodesNotice(object):
    def __init__(self, addon, log, jsonrpc):
        self.addon, self.log, self.jsonrpc = addon, log, jsonrpc
        self.done = False
        self.home_since = None

    def tick(self):
        if self.done:
            return
        if not _on(self.addon, 'new_episode_notice', True):
            self.done = True
            return
        today = time.strftime('%Y-%m-%d')
        if self.addon.getSetting('new_episode_day') == today:
            self.done = True
            return
        # Only once Setup is done and Trakt is linked: asking the calendar
        # without a Trakt sign-in pops up a sign-in error (found in testing).
        if self.addon.getSetting('setup_done') != 'true' or not _trakt_linked():
            return
        on_home = kstate.on_home() and \
            not _blocking() and \
            not kstate.has_media()
        if not on_home:
            self.home_since = None
            return
        if self.home_since is None:
            self.home_since = time.time()
        if time.time() - self.home_since < 15:  # let Home settle first
            return
        self.done = True
        self.addon.setSetting('new_episode_day', today)
        import threading
        threading.Thread(target=self._ask, args=(today,), name='kodipersonal-newepisodes',
                         daemon=True).start()      # the list takes seconds; buttons must not wait

    def _ask(self, today):
        resp = self.jsonrpc('Files.GetDirectory', {
            'directory': CALENDAR, 'media': 'video',
            'properties': ['showtitle', 'season', 'episode', 'firstaired']}) or {}
        files = (resp.get('result') or {}).get('files') or []
        yesterday = time.strftime('%Y-%m-%d', time.localtime(time.time() - 86400))
        new = []
        for f in files:
            aired = (f.get('firstaired') or '')[:10]
            if aired in (today, yesterday) and f.get('showtitle'):
                new.append('{} S{:02d}E{:02d}'.format(
                    f['showtitle'], int(f.get('season') or 0), int(f.get('episode') or 0)))
        self.log('New episodes notice: {} new ({}).'.format(len(new), ', '.join(new) or 'none'))
        if new:
            more = ' +{}'.format(len(new) - 2) if len(new) > 2 else ''
            note('New episodes', ', '.join(new[:2]) + more, 'bell', 8000, True)


class YouTubeAutoplay(object):
    """While you browse YouTube rows, remembers the items after the focused
    one. When a YouTube video you start ends on its own, the next item plays
    after a short countdown (B cancels). Stop ends the chain. Kodi's own
    playlists (a whole playlist started at once) are left to Kodi."""

    COUNTDOWN = 8
    FRESH = 90  # seconds a remembered list stays valid after browsing

    def __init__(self, addon, log, jsonrpc):
        self.addon, self.log = addon, log
        self.focused, self.captured, self.captured_at = '', [], 0.0
        self.queue, self.active, self.chain = [], False, False
        self.player = _EndWatcher()

    @staticmethod
    def _youtube_playing():
        if not kstate.has_video():
            return False
        path = xbmc.getInfoLabel('Player.FilenameAndPath')
        return 'youtube' in path or 'googlevideo' in path

    def _capture(self):
        cid = xbmc.getInfoLabel('System.CurrentControlId')
        if not cid:
            return []
        out = []
        for n in range(1, 21):
            p = xbmc.getInfoLabel('Container({}).ListItem({}).FileNameAndPath'.format(cid, n))
            if not p or 'plugin.video.youtube' not in p or '/play/' not in p:
                break
            out.append((p, xbmc.getInfoLabel('Container({}).ListItem({}).Label'.format(cid, n))))
        return out

    def tick(self):
        events, self.player.events = self.player.events, []
        if xbmcgui.Window(10000).getProperty('kodipersonal.trailer'):
            return                  # a film's trailer: back to the film, no next video
        if not _on(self.addon, 'youtube_autoplay', True):
            self.queue, self.active = [], False
            return
        if not kstate.fullscreen_video():
            focused = xbmc.getInfoLabel('ListItem.FileNameAndPath')
            if 'plugin.video.youtube' in focused and focused != self.focused:
                self.focused = focused
                self.captured, self.captured_at = self._capture(), time.time()
        if self._youtube_playing() and not self.active:
            self.active = True
            if self.chain:
                self.chain = False
            elif time.time() - self.captured_at < self.FRESH:
                self.queue = list(self.captured)
            else:
                self.queue = []
        if 'stopped' in events:
            self.queue, self.active, self.chain = [], False, False
            return
        if 'ended' in events and self.active:
            self.active = False
            if not self.queue or xbmc.PlayList(xbmc.PLAYLIST_VIDEO).size() > 1:
                return
            path, label = self.queue.pop(0)
            if self._countdown(label):
                self.chain = True
                self.log('YouTube autoplay: next is {}.'.format(label))
                xbmc.executebuiltin('PlayMedia({})'.format(path))
            else:
                self.queue = []

    def _countdown(self, label):
        dialog = xbmcgui.DialogProgress()
        dialog.create('Up next', label)
        try:
            for left in range(self.COUNTDOWN, 0, -1):
                dialog.update(int(100 * (self.COUNTDOWN - left) / self.COUNTDOWN),
                              '{}[CR]Playing in {} s'.format(label, left))
                for _ in range(4):
                    if dialog.iscanceled() or xbmc.Player().isPlaying():
                        return False
                    xbmc.sleep(250)
            return True
        finally:
            dialog.close()


class _EndWatcher(xbmc.Player):
    def __init__(self):
        super().__init__()
        self.events = []

    def onPlayBackEnded(self):
        self.events.append('ended')

    def onPlayBackStopped(self):
        self.events.append('stopped')


HUBS = frozenset([10000] + list(range(11101, 11110)))
DEFAULT_GLOW = 'E6B0702E'   # warm amber, used until a poster gives its colour


class PosterGlow(object):
    """Colour of the focused poster for the glow behind the hero. Reads the
    image Kodi already cached (special://thumbnails), so no download; work runs
    in a thread and results are kept per image."""

    def __init__(self, addon, log, jsonrpc):
        self.log = log
        self.last, self.cache, self.retry_at = '', {}, 0.0
        self.home = xbmcgui.Window(10000)

    def tick(self):
        if xbmcgui.getCurrentWindowId() not in HUBS or kstate.has_video():
            return
        art = xbmc.getInfoLabel('ListItem.Art(poster)') or xbmc.getInfoLabel('ListItem.Art(thumb)')
        if not art:
            # Nothing focused yet (or a row without art, Live TV): a warm default
            # glow, so the page is never flat black (owner, 2026-11-29).
            if not self.home.getProperty('kodipersonal.glow'):
                self.home.setProperty('kodipersonal.glow', DEFAULT_GLOW)
            return
        if art == self.last and not (self.retry_at and time.time() > self.retry_at):
            return
        self.last, self.retry_at = art, 0.0
        if art in self.cache:
            self.home.setProperty('kodipersonal.glow', self.cache[art])
            return
        import threading
        threading.Thread(target=self._work, args=(art,), name='kodipersonal-glow').start()

    def _work(self, art):
        colour = poster_colour(art)
        if not colour:
            self.retry_at = time.time() + 2  # not cached yet; look again soon
            self.misses = getattr(self, 'misses', 0) + 1
            if self.misses in (1, 10, 100):
                self.log('Poster glow: no cached image yet for {} (miss {}).'.format(
                    art[-60:], self.misses))
            return
        self.misses = 0
        self.cache[art] = colour
        if art == self.last:
            self.home.setProperty('kodipersonal.glow', colour)


def poster_colour(art):
    """'AARRGGBB' for the most vivid colour of a cached image, or ''."""
    import os
    import xbmcvfs
    try:
        from PIL import Image
    except ImportError:
        return ''
    name = xbmc.getCacheThumbName(art)[:-4]
    path = ''
    for ext in ('.jpg', '.png'):
        candidate = xbmcvfs.translatePath('special://thumbnails/{}/{}{}'.format(name[0], name, ext))
        if os.path.isfile(candidate):
            path = candidate
            break
    if not path:
        return ''
    try:
        im = Image.open(path).convert('RGB').resize((24, 36))
    except Exception:
        return ''
    best, total = [0.0, 0.0, 0.0], 0.0
    for r, g, b in im.getdata():
        hi, lo = max(r, g, b), min(r, g, b)
        sat = (hi - lo) / 255.0
        weight = sat * sat * (hi / 255.0) + 0.001
        best[0] += r * weight
        best[1] += g * weight
        best[2] += b * weight
        total += weight
    r, g, b = (int(c / total) for c in best)
    hi = max(r, g, b, 1)
    scale = 255.0 / hi  # full brightness of the poster's main colour
    return 'E6{:02X}{:02X}{:02X}'.format(*(min(255, int(c * scale)) for c in (r, g, b)))


class EmptyTab(object):
    """A tab without content says why, in the middle of the screen (owner,
    2026-12-22; it was a blank page, or a tiny notice for Live TV). The skin
    draws the Home properties KP.Empty.title and KP.Empty.text."""

    WAIT = 5            # rows and the channel list need a moment
    TEXT = {11104: ('Nothing from YouTube yet', 'Sign in under Menu, Accounts, YouTube'),
            11106: ('No channels yet', 'Add your playlist under Menu, Accounts, Live TV'),
            11107: ('Your Watchlist is empty', 'Tap a heart in Lune on your phone')}
    OTHER = ('Nothing to show yet', 'Check the connection, and your accounts under Menu, Accounts')

    def __init__(self, addon, log, jsonrpc):
        self.log, self.home, self.window, self.since = log, xbmcgui.Window(10000), None, 0

    def _show(self, title, text):
        for key, value in (('title', title), ('text', text)):
            if self.home.getProperty('KP.Empty.' + key) != value:
                self.home.setProperty('KP.Empty.' + key, value)

    @staticmethod
    def _filled(window):
        if window == 11106:
            return xbmc.getCondVisibility('PVR.HasTVChannels')
        return any(kstate.items(n) for n in range(501, 510))

    @staticmethod
    def _loading():
        return xbmc.getCondVisibility(' | '.join(
            'Container({}).IsUpdating'.format(n) for n in range(501, 510)))

    def tick(self):
        window = xbmcgui.getCurrentWindowId()
        if window != self.window:
            self.window, self.since = window, time.time()
            self._show('', '')
        if window != 10000 and not 11101 <= window <= 11104 and window not in (11106, 11107):
            return
        if xbmcgui.getCurrentWindowDialogId() in (10138, 10160):
            self.since = time.time()  # a busy circle is in front: the rows cannot be counted
            return
        if kstate.dialog_open() and (_blocking() or xbmc.getCondVisibility('Window.IsActive(1196)')):
            self._show('', '')        # a film's page, a menu or the update is on top
            self.since = time.time()
            return
        if self._filled(window):
            self._show('', '')
            self.since = time.time()
        elif time.time() - self.since >= self.WAIT and not (window != 11106 and self._loading()):
            self._show(*self.TEXT.get(window, self.OTHER))


def _same_text(track):
    """0 for normal subtitles, more for the ones to use only when nothing else
    is there: with sound descriptions, commentary. Forced ones (only the
    foreign parts) are never what somebody who turned subtitles on wants."""
    name = str(track.get('name') or '').lower()
    return (2 if 'comment' in name else 0) + \
        (1 if track.get('isimpaired') or 'sdh' in name else 0)


def subtitle_kinds(tracks, inside):
    """How far each of Kodi's TRACKS takes our look: 0 plain text, 1 text with a
    style of its own, 2 pictures. INSIDE: the subtitle tracks the file says it
    has (filefacts), which come after the ones that were added."""
    added = len(tracks) - len(inside)
    if added < 0 or not inside:
        return {}
    out = {}
    for place, track in enumerate(tracks):
        codec = '' if place < added else inside[place - added]['codec'].upper()
        out[track.get('index')] = 2 if filefacts.is_picture(codec) else \
            1 if codec.endswith(('/ASS', '/SSA')) else 0
    return out


def pick_subtitle(tracks, want, kinds=None):
    """Index of the track in language WANT (two letters), or None."""
    fits = [t for t in tracks if _two_letters(t.get('language')) == want
            and not t.get('isforced') and 'forced' not in str(t.get('name') or '').lower()]
    kinds = kinds or {}
    return min(fits, key=lambda t: (kinds.get(t.get('index'), 0), _same_text(t))).get('index') if fits else None


class SubtitlesAuto(object):
    """Subtitles stay the way you left them (owner, 2026-12-23): turned on in
    one video, on everywhere in that language; turned off, off everywhere.

    The choice lives in Kodi's own setting (locale.subtitlelanguage: a language
    name, or 'none'), so Options, Playback shows the same thing and the online
    search asks for the same language. Every way of choosing counts: our list,
    Kodi's own page, a remote's subtitle key, an online search. A video without
    the language starts the online search when that switch is on."""

    SETTING = 'locale.subtitlelanguage'
    NO_CHOICE = ('', 'original', 'default', 'forced_only')
    SETTLE = 4.0        # seconds: the file and Kodi's own choice are in place

    def __init__(self, addon, log, jsonrpc):
        self.addon, self.log, self.jsonrpc = addon, log, jsonrpc
        self.player = xbmc.Player()
        self.file, self.began, self.started_at, self.done, self.last = None, '', 0.0, True, None
        self.ours = 0
        # Once: turn on "download the first match" (the Options switch can
        # still turn it off afterwards).
        try:
            if addon.getSetting('subs_auto_default_v1') != 'true':
                jsonrpc('Settings.SetSettingValue',
                        {'setting': 'subtitles.downloadfirst', 'value': True})
                addon.setSetting('subs_auto_default_v1', 'true')
        except Exception:
            pass

    def _setting(self, key):
        try:
            return ((self.jsonrpc('Settings.GetSettingValue', {'setting': key}) or {}).get('result') or {}).get('value')
        except Exception:
            return None

    def _look(self):
        """(tracks, state): state is 'off' or the language on screen, two
        letters ('' when the track does not say). None when nothing is known."""
        now = (self.jsonrpc('Player.GetProperties', {'playerid': 1, 'properties': [
            'subtitles', 'currentsubtitle', 'subtitleenabled']}) or {}).get('result')
        if not now:
            return None, None
        tracks = now.get('subtitles') or []
        if not tracks:
            return tracks, None
        if not now.get('subtitleenabled'):
            return tracks, 'off'
        return tracks, _two_letters((now.get('currentsubtitle') or {}).get('language'))

    def _set(self, **what):
        self.jsonrpc('Player.SetSubtitle', dict({'playerid': 1}, **what))

    def _remember(self, state):
        """The user changed the subtitles: that is the rule from now on."""
        now = str(self._setting(self.SETTING) or '')
        spoken = now if now.lower() not in self.NO_CHOICE + ('none',) else ''
        if state == 'off':
            value = 'none'
            if spoken:
                self.addon.setSetting('subs_language', spoken)
        elif state:
            value = (xbmc.convertLanguage(state, xbmc.ENGLISH_NAME) or '').split(';')[0].strip()
        elif spoken:
            return            # on already; this track does not name its language
        else:                 # it does not say, but on is on (owner, 2026-12-25)
            value = self.addon.getSetting('subs_language') or 'English'
        if value and value != now:
            self.jsonrpc('Settings.SetSettingValue', {'setting': self.SETTING, 'value': value})
            kstate.write_settings()
            self.log('Subtitles: "{}" for every video from now on.'.format(value))

    def _start(self, youtube):
        """Once per video: bring back the choice."""
        choice = str(self._setting(self.SETTING) or '')
        tracks, state = self._look()
        tracks = tracks or []
        if choice.lower() in self.NO_CHOICE:
            return
        if choice.lower() == 'none':
            if state not in (None, 'off'):
                self._set(subtitle='off')
                self.log('Subtitles: off, as chosen before.')
            return
        facts = filefacts.of(self.file)
        kinds = subtitle_kinds(tracks, facts.subtitles()) if facts else {}
        index = pick_subtitle(tracks, _two_letters(choice), kinds)
        if index is None and len(tracks) == 1 and not _two_letters(tracks[0].get('language')):
            index = tracks[0].get('index')      # the only one, and it does not say
        if index is not None:
            self._set(subtitle=index, enable=True)
            self.log('Subtitles: {}, as chosen before (track {}, kind {}).'.format(
                choice, index, kinds.get(index, 'unknown')))
            # Our look does not reach pictures nor a style written in the lines:
            # look for a plain text to put in its place (owner, 2026-12-27).
            if kinds.get(index) and not youtube and self._setting('subtitles.downloadfirst'):
                xbmc.executebuiltin('RunScript(special://home/addons/service.kodipersonal.setup/'
                                    'subtitle_search.py,{},better)'.format(choice))
            return
        if state not in (None, 'off'):
            self._set(subtitle='off')     # never another language by itself
        if youtube or not self._setting('subtitles.downloadfirst'):
            self.log('Subtitles: none in {} here.'.format(choice))
            return
        self.log('Subtitles: none in {} inside the file; searching.'.format(choice))
        # Quietly, next to the film: no window and no pause.
        xbmc.executebuiltin('RunScript(special://home/addons/service.kodipersonal.setup/'
                            'subtitle_search.py,{})'.format(choice))

    def tick(self):
        if not kstate.has_video():
            self.file, self.done, self.last = None, True, None
            return
        try:
            current = self.player.getPlayingFile()
        except Exception:
            return
        # The time of the start too (autoplay.py): the same file started again
        # is a new video, and its subtitles being off is nobody's choice.
        began = xbmcgui.Window(10000).getProperty('kodipersonal.played')
        if (current, began) != (self.file, self.began):
            self.file, self.began, self.started_at = current, began, time.time()
            self.done, self.last = False, None
            xbmcgui.Window(10000).clearProperty('kodipersonal.subs_picked')
            return
        if kstate.live_tv():
            return
        # Picked in our list: counts at once, also in the first seconds, when a
        # change could still be Kodi's own.
        home = xbmcgui.Window(10000)
        if home.getProperty('kodipersonal.subs_picked') == '1':
            home.clearProperty('kodipersonal.subs_picked')
            home.setProperty('kodipersonal.subs_mine', current)
            home.clearProperty('kodipersonal.subs_ours')
            state = self._look()[1]
            if state is not None:
                self.done, self.last = True, state
                self._remember(state)
            return
        if not self.done:
            facts = filefacts.of(current)       # which tracks are text; it may take a moment
            waited = time.time() - self.started_at
            if waited >= self.SETTLE and (facts is None or facts.tracks is not None or waited > 8):
                self.done = True
                self._start('youtube' in current or 'googlevideo' in current)
            elif str(self._setting(self.SETTING) or '').lower() == 'none' and \
                    self._look()[1] not in (None, 'off'):
                self._set(subtitle='off')       # off is off from the first second
            return
        state = self._look()[1]
        ours = home.getProperty('kodipersonal.subs_ours') == current
        self.ours = self.ours + 1 if ours else 0
        if self.ours > 5:       # nothing changed by it: the next change is the person's
            home.clearProperty('kodipersonal.subs_ours')
        if state is None or state == self.last:
            return
        before, self.last = self.last, state
        if ours:
            # Our own search put it on. Kodi reads the language of an added file
            # from its name and can be wrong, so it is not taken for a choice.
            home.clearProperty('kodipersonal.subs_ours')
            return
        if state == 'off' and xbmc.getGlobalIdleTime() > 10:
            # Nobody touched anything: an add-on did it, not the person (Jacktook
            # did, a few seconds into each film, and the choice was lost).
            self.log('Subtitles: turned off, but not by a button; the choice stays.')
            return
        if before is not None:
            self._remember(state)


_NOT_THE_FILM = ('comment', 'descri', 'narrat', 'impaired', 'karaoke', 'isolated')
_SOUND = ('atmos', 'truehd', 'dtshd_ma', 'eac3', 'dtshd', 'dca', 'dts', 'ac3', 'flac', 'pcm', 'aac')


def _two_letters(code):
    code = str(code or '').lower().split('-')[0]
    if code in ('cn', 'cmn', 'yue'):
        return 'zh'
    return code if len(code) == 2 else (xbmc.convertLanguage(code, xbmc.ISO_639_1) or '')[:2].lower()


def pick_audio(streams, original):
    """Index of the track to play: the original language, else English, never
    another dub; the best sound of those. None when neither is there."""
    for wanted in (original, 'en'):
        found = [s for s in streams if wanted and _two_letters(s.get('language')) == wanted]
        plain = [s for s in found
                 if not any(w in str(s.get('name', '')).lower() for w in _NOT_THE_FILM)] or found
        if plain:
            def rank(s):
                text = '{} {}'.format(s.get('codec', ''), s.get('name', '')).lower()
                sound = next((i for i, key in enumerate(_SOUND) if key in text), len(_SOUND))
                return (sound, -int(s.get('channels') or 0), int(s.get('index') or 0))
            return min(plain, key=rank)['index']
    return None


class SoundName(object):
    """The name of the sound for the player's line (Home property KP.Sound):
    "Dolby Atmos" when it is, which Kodi 21 cannot tell (owner, 2026-12-27).
    Also starts the one reading of the file (filefacts)."""

    def __init__(self, addon, log, jsonrpc):
        self.log = log
        self.player, self.file, self.said = xbmc.Player(), None, None
        self.home = xbmcgui.Window(10000)

    def tick(self):
        if not kstate.has_video():
            if self.file is not None:
                self.file = None
                filefacts.start('', self.log)
                self._say('')
            return
        try:
            current = self.player.getPlayingFile()
        except Exception:
            return
        if current != self.file:
            self.file = current
            self._say('')
            if not kstate.live_tv() and 'youtube' not in current and 'googlevideo' not in current:
                filefacts.start(current, self.log)
        codec = xbmc.getInfoLabel('VideoPlayer.AudioCodec')
        channels = xbmc.getInfoLabel('VideoPlayer.AudioChannels')
        self._say('Dolby Atmos' if filefacts.is_atmos(
            codec, int(channels) if channels.isdigit() else 0, filefacts.of(current),
            self.home.getProperty('kodipersonal.release')) else '')

    def _say(self, name):
        if name != self.said:
            self.said = name
            self.home.setProperty('KP.Sound', name)


class Credits(object):
    """Where the credits start, for the next episode card (Home property
    kodipersonal.credits, read by our edits of Jacktook's player): a chapter of
    the file; else as long before the end as the show's other episodes, which
    Jacktook reports in kodipersonal.credits_found (owner, 2026-12-27)."""
    KEEP = 5

    def __init__(self, addon, log, jsonrpc):
        self.log = log
        self.player, self.file, self.done = xbmc.Player(), None, True
        self.left = 0
        self.home = xbmcgui.Window(10000)

    @staticmethod
    def _path():
        import xbmcvfs
        return xbmcvfs.translatePath('special://profile/addon_data/service.kodipersonal.setup/credits.json')

    def _load(self):
        import json
        try:
            with open(self._path(), 'r', encoding='utf-8') as fh:
                found = json.load(fh)
            return {k: v for k, v in found.items() if isinstance(v, list)}
        except Exception:
            return {}

    def _learn(self, show, left):
        import json
        from resources.lib import files as disk
        known = self._load()
        known[show] = ([left] + known.get(show, []))[:self.KEEP]
        if len(known) > 200:
            known.pop(next(iter(known)))
        disk.write(self._path(), json.dumps(known).encode('utf-8'))

    def tick(self):
        if not kstate.has_video():
            if self.file is not None:
                self.file, self.done = None, True
                self.left = time.time()
            # Not at once: the player and Continue Watching still ask whether
            # the credits had begun (watching.py, _kp_halfway).
            if self.left and time.time() - self.left > 10:
                self.left = 0
                for key in ('credits', 'credits_found'):
                    self.home.clearProperty('kodipersonal.' + key)
            return
        try:
            current, length = self.player.getPlayingFile(), self.player.getTotalTime()
        except Exception:
            return
        if current != self.file:
            self.file, self.done = current, False
            for key in ('credits', 'credits_found'):
                self.home.clearProperty('kodipersonal.' + key)
            return
        show = xbmc.getInfoLabel('VideoPlayer.TVShowTitle')
        found = self.home.getProperty('kodipersonal.credits_found')
        if found:
            self.home.clearProperty('kodipersonal.credits_found')
            start, _, total = found.partition('|')
            if show and 10 <= int(total) - int(start) <= 600:
                self._learn(show, int(total) - int(start))
        if self.done or length < 60:
            return
        facts = filefacts.of(current)
        if facts is None or facts.chapters is None:
            return
        self.done = True
        start = facts.credits_at(length)
        if start is not None and show:
            self._learn(show, int(length - start))
        elif show:
            left = self._load().get(show)
            if left:                    # the shortest, and a little later still
                start = length - max(12, min(left) - 8)
        if start is not None:
            self.home.setProperty('kodipersonal.credits', '{:.0f}'.format(start))
            self.log('Credits: from {:.0f} s of {:.0f}.'.format(start, length))


class QuietPlayer(object):
    """The player's controls and the page about the film go away by themselves:
    after a while without a button, and at once when play is pressed (owner,
    2026-12-27: "i press play i have to do it manually using b")."""
    CONTROLS, PAGE = 5, 25

    def __init__(self, addon, log, jsonrpc):
        self.log, self.top = log, 0
        self.quiet = kstate.Quiet(self.CONTROLS)

    def tick(self):
        top = xbmcgui.getCurrentWindowDialogId() if kstate.has_video() and (
            kstate.fullscreen_video() or kstate.window() == kstate.FULLSCREEN_LIVETV) else 0
        if top != self.top:
            self.top = top
            self.quiet.reset()
            self.quiet.wait = self.CONTROLS if top == 12901 else self.PAGE
        if top not in (12901, 11193, 12003):
            return
        why = self.quiet.due(xbmc.getInfoLabel('System.CurrentControlID'))
        if not why:
            return
        self.top = 0
        self.log('Player: the controls close, {}.'.format(why))
        for window in ('12003', '1193', 'videoosd'):
            xbmc.executebuiltin('Dialog.Close({},true)'.format(window))


class AudioAuto(object):
    """Files often mark a dub as the default track (a Russian one, owner
    2026-12-22). Once per film or episode, switch to the original language,
    else English. The original language comes from Jacktook's listing (Home
    property kodipersonal.original_language). A track you pick later stays."""

    LOOK = 15           # seconds from the start in which it is put right

    def __init__(self, addon, log, jsonrpc):
        self.log, self.jsonrpc = log, jsonrpc
        self.home = xbmcgui.Window(10000)
        self.player, self.file, self.until = xbmc.Player(), None, 0
        self.right, self.set, self.said = False, 0, ''

    def tick(self):
        if not kstate.has_video():
            self.file = None
            return
        try:
            path = self.player.getPlayingFile()
        except Exception:
            return
        # The same source picked again is a new start too.
        current = (path, self.home.getProperty('kodipersonal.played'))
        now = time.time()
        if current != self.file:
            self.file, self.until = current, now + self.LOOK
            self.right, self.set, self.said = False, 0, ''
            self.home.clearProperty('kodipersonal.audio_picked')
        if now > self.until:
            return
        if kstate.live_tv() or 'youtube' in path or 'googlevideo' in path or \
                self.home.getProperty('kodipersonal.audio_picked'):
            self.until = 0
            return
        result = (self.jsonrpc('Player.GetProperties', {
            'playerid': 1, 'properties': ['audiostreams', 'currentaudiostream']}) or {}).get('result') or {}
        streams = result.get('audiostreams') or []
        if not streams:
            return                       # not opened yet; look again next second
        original = _two_letters(self.home.getProperty('kodipersonal.original_language'))
        index = pick_audio(streams, original)
        have = (result.get('currentaudiostream') or {}).get('index')
        wrong = index is not None and index != have
        if wrong and self.right and xbmc.getGlobalIdleTime() < 4:
            self.until = 0               # it was right, and a button was pressed: a choice
            return
        # Not once only: for a moment after another source was picked Kodi still
        # tells the tracks of the film before, and the new one then began with its
        # first track, plain Dolby Digital next to Atmos (owner, 2027-01-02).
        if wrong and self.set < 3:
            self.set += 1
            self.player.setAudioStream(index)
        self.right = not wrong
        said = 'Audio: track {}{} (original language {}; {}).'.format(
            index if wrong else have, ' instead of {}'.format(have) if wrong else ' stays', original or 'unknown',
            ', '.join('{} {} {}'.format(s.get('index'), s.get('language') or '?', s.get('codec')) for s in streams[:12]))
        if wrong or not self.said:
            self.log(said)
        self.said = said


_EXTENSION = re.compile(r'\.(mkv|mp4|avi|m2ts|ts|mov|wmv|webm|iso)$', re.I)
_RELEASE = re.compile(r'\b(480p|576p|720p|1080[pi]|2160p|4k|uhd|bluray|blu-ray|bdremux|bdrip|brrip|remux|web-?dl'
                      r'|webrip|hdtv|dvdrip|hdrip|x26[45]|h ?26[45]|hevc|avc|xvid|proper|repack|multi)\b', re.I)
_EPISODE = re.compile(r'\bs(\d{1,2}) ?e(\d{1,3})\b', re.I)
_YEAR = re.compile(r'(?<=\S)[ (]+((?:19|20)\d\d)\b\)?(?!.*\b(?:19|20)\d\d\b)')


def clean_title(raw):
    """A readable title for a release or file name, or '' when raw is a normal
    title already. 'Night.Road.2017.BDREMUX.2160p.mkv' gives 'Night Road'."""
    raw = str(raw or '').strip()
    name = _EXTENSION.sub('', raw)
    parts = re.split(r'[._]', name)          # S.W.A.T. is a title
    dotted = ' ' not in name and len(parts) > 2 and any(len(p) > 2 for p in parts)
    if name == raw and not dotted and not _RELEASE.search(raw):
        return ''
    name = re.sub(r'^\s*(\[[^\]]*\]\s*)+', '', name)
    name = re.sub(r'[._]+', ' ', name)
    episode = _EPISODE.search(name)
    cuts = [m.start() for m in (episode, _RELEASE.search(name), _YEAR.search(name)) if m and m.start() > 0]
    title = (name[:min(cuts)] if cuts else name).strip(' -([')
    if episode and title:
        title += ' S{} E{}'.format(int(episode.group(1)), int(episode.group(2)))
    return title if title and title != raw else ''


PLAYER_WIDTH = 1100     # the story in the player's controls


class NoFileNames(object):
    """The player never shows a file name (owner, 2026-12-22). Jacktook is
    edited to pass the real title; this catches everything else that plays."""

    def __init__(self, addon, log, jsonrpc):
        self.log, self.player, self.seen = log, xbmc.Player(), None
        self.told = self.whole = None

    @staticmethod
    def _own():
        from resources.lib import season
        show = xbmcgui.Window(10000).getProperty('KP.Season.Show').partition('.')
        number, episode = xbmc.getInfoLabel('VideoPlayer.Season'), xbmc.getInfoLabel('VideoPlayer.Episode')
        if not show[0] or show[2] != number or not episode.isdigit():
            return ''
        for f in (season.kept(show[0], int(number)) or {}).get('files', ()):
            if f.get('episode') == int(episode):
                return f.get('plot') or ''
        return ''

    def _story(self):
        """The player has room for two lines of the story: cut at a word, with an
        ellipsis, not in the middle of one. An episode tells its own, not the
        show's: the player only knows that one (owner, 2027-01-02)."""
        plot = self._own() or xbmc.getInfoLabel('VideoPlayer.Plot')
        if not plot or plot == self.whole or kstate.live_tv():
            return
        from resources.lib import plottext
        plot, self.whole = ('' if plot == 'No overview' else plot), plot      # Jacktook's word for nothing
        short = self.told = plottext.shorten(plot, 2, PLAYER_WIDTH)
        if short == xbmc.getInfoLabel('VideoPlayer.Plot'):
            return
        xbmcgui.Window(10000).setProperty('kodipersonal.plot', plot)
        item = self.player.getPlayingItem()
        item.getVideoInfoTag().setPlot(short)
        self.player.updateInfoTag(item)

    def tick(self):
        if not kstate.has_video():
            self.seen = None
            if self.told is not None:
                self.told = self.whole = None
                xbmcgui.Window(10000).clearProperty('kodipersonal.plot')
            return
        self._story()
        shown = xbmc.getInfoLabel('VideoPlayer.Title') or xbmc.getInfoLabel('Player.Title')
        if not shown or shown == self.seen:
            return
        self.seen = shown
        title = clean_title(shown)
        if not title or kstate.live_tv() or \
                'youtube' in self.player.getPlayingFile():
            return
        item = self.player.getPlayingItem()
        item.setLabel(title)
        tag = item.getVideoInfoTag()
        tag.setTitle(title)
        self.player.updateInfoTag(item)
        self.seen = title


class _CoverWindow(xbmcgui.WindowXMLDialog):
    """The cover itself. B gives up waiting; everything else is ignored."""

    def onAction(self, action):
        if action.getId() in (9, 10, 92):     # parent folder, previous menu, back
            home = xbmcgui.Window(10000)
            video = kstate.has_video()
            if not video and home.getProperty('kodipersonal.starting_by') == 'early' and \
                    home.getProperty('kodipersonal.starting_scope') != '1':
                # The search has not begun yet: it must not begin any more.
                home.setProperty('kodipersonal.cancelled', str(time.time()))
            if home.getProperty('kodipersonal.trailer'):
                home.setProperty('kodipersonal.trailer', 'stop')    # its download lets go
            home.clearProperty('kodipersonal.starting')
            if not home.getProperty('kodipersonal.cover_clear') and video and \
                    home.getProperty('kodipersonal.starting_by') != 'next':
                xbmc.Player().stop()          # still opening: never mind


class PlayStartCover(object):
    """One dark "Starting playback" screen from the moment Play is pressed
    until the first frame (owner, 2026-12-22). Jacktook runs several steps in a
    row (search, debrid check, resolving), each with its own progress dialog,
    and the page behind showed through every time one closed.

    The cover goes up BEFORE those dialogs (Jacktook waits for cover_up, see
    BRANDING_TEXT in service.py), so they and the source list open on top of it
    and it never has to step aside. Home properties:
      kodipersonal.starting         time of the last sign of progress
      kodipersonal.starting_scope   set while Jacktook's search entry runs; it
                                    clears both itself when it gives up
      kodipersonal.cancelled        when B was pressed before Jacktook had begun
      kodipersonal.played           when the last film began (autoplay.py)
      kodipersonal.cover_ready      this thread is running
      kodipersonal.cover_up         the cover is on screen
      kodipersonal.switching        another source of what plays is being chosen
      kodipersonal.cover_clear      the picture shows through (until one is picked)
      KP.Mini                       what plays may show in the corner of the menus:
                                    not before the player itself was open"""

    LIMIT = 20.0            # a source resolved outside a search
    SCOPE_LIMIT = 90.0      # a whole search, counted while nothing is on top
    FULLSCREEN_WAIT = 6.0   # the picture runs but full screen never opened
    OPEN_LIMIT = 60.0       # a stream that never gets to its first picture

    def __init__(self, addon, log, jsonrpc):
        import threading
        self.log = log
        self.home = xbmcgui.Window(10000)
        self.win, self.own_dialog, self.video_since, self.quiet_since = None, None, None, None
        self.shown_since = None
        self.art, self.key, self.looked = ('', '', ''), '', 0
        self.hold, self.held, self.unhide, self.where = None, False, 0, None
        self.home.clearProperty('kodipersonal.held')
        self.spot = None
        self.old, self.first_stamp, self.mini, self.mini_since = '', 0, '', None
        self.old_played = ''
        self.tv = tvpicture.Picture(addon, log, jsonrpc, self.home)
        self.monitor = xbmc.Monitor()
        threading.Thread(target=self._loop, name='kodipersonal-playcover', daemon=True).start()

    def _look(self):
        """Remember the picture and logo of what is selected: once Play is
        pressed, dialogs are in front and Kodi no longer tells."""
        if time.time() - self.looked < 0.4:
            return
        self.looked = time.time()
        from resources.lib import hints
        if hints.blocking_dialog() not in (0, 12003):       # 12003: the details page
            return

        def first(*names):
            return next((v for v in (xbmc.getInfoLabel('ListItem.' + n) for n in names) if v), '')
        name = first('TVShowTitle', 'Title', 'Label')
        if name:
            self.art = (name, first('Art(fanart)', 'Art(tvshow.fanart)', 'Art(landscape)'),
                        first('Art(clearlogo)', 'Art(tvshow.clearlogo)'))
            self.key = starting.key_of(first('FileNameAndPath'), first('DBTYPE'), first(
                'UniqueID(tvshow.tmdb)', 'Property(tvshow.tmdb_id)', 'Property(tmdb_id)', 'UniqueID(tmdb)'))

    def _dress(self):
        """The picture and the name of what is being started. A phone, or a match
        made on phones, starts something else than what is selected here."""
        what = starting.wanted(self.home)
        if what and self.key and what != self.key:
            for part in ('fanart', 'logo', 'name'):
                self.home.clearProperty('kodipersonal.starting_' + part)
            starting.look_up(self.home, what, self.log)
            return
        if what and what == self.key:
            self.home.setProperty('kodipersonal.starting_fanart', self.art[1])
            self.home.setProperty('kodipersonal.starting_logo', self.art[2])
            self.home.setProperty('kodipersonal.starting_name', self.art[0])
            return
        def plain(text):
            return re.sub(r'[^a-z0-9]+', '', str(text).lower())
        name, fanart, logo = self.art
        wanted, name = plain(self.home.getProperty('kodipersonal.starting_title')), plain(name)
        if wanted and not (name and (name in wanted or wanted in name)):
            fanart = logo = ''              # something else than what was selected
        self.home.clearProperty('kodipersonal.starting_name')
        self.home.setProperty('kodipersonal.starting_fanart', fanart)
        self.home.setProperty('kodipersonal.starting_logo', logo)

    def tick(self):
        pass

    def _loop(self):
        while not self.monitor.abortRequested():
            try:
                if self.home.getProperty('kodipersonal.cover_ready') != '1':
                    self.home.setProperty('kodipersonal.cover_ready', '1')
                self._corner()
                self._step()
                self.tv.step(self.first_stamp if self.win is not None else 0)
                if self.unhide and time.time() > self.unhide:
                    self.unhide = 0
                    self.home.clearProperty('kodipersonal.held')
            except Exception as exc:
                self.log('Play cover: {}'.format(exc), xbmc.LOGWARNING)
                self._end()
            if self.monitor.waitForAbort(0.1):
                break
        self._end()
        self.home.clearProperty('kodipersonal.cover_ready')

    def _corner(self):
        """The small picture on Home belongs to a film that was left, not to one
        that is about to open (owner, 2026-12-23: "it opens it first on the
        homescreen with pip then goes to player")."""
        now = time.time()
        if not kstate.has_video():
            shown, self.mini_since, self.spot = '', None, None
        elif kstate.fullscreen_video() or kstate.window() == kstate.FULLSCREEN_LIVETV:
            shown = '1'
        else:
            self.mini_since = self.mini_since or now
            # Something that started in the background and stays there.
            late = self.win is None and not self.home.getProperty('kodipersonal.starting') and now - self.mini_since > 8 and self._running()
            shown = '1' if late else self.mini
        if shown != self.mini or (shown and not self.home.getProperty('KP.Mini')):
            self.mini = shown
            self.home.setProperty('KP.Mini', shown)

    def _running(self):
        """The picture moves. The length is known long before that, and the time
        stands at the place to go on from while a big file fills up."""
        try:
            now = xbmc.Player().getTime()
        except RuntimeError:
            return False
        if self.spot is None or now < self.spot:
            self.spot = now
        return now > self.spot + 0.1

    @staticmethod
    def _file():
        try:
            return xbmc.Player().getPlayingFile()
        except RuntimeError:
            return ''

    def _step(self):
        now = time.time()
        try:
            stamp = float(self.home.getProperty('kodipersonal.starting') or 0)
        except ValueError:
            stamp = 0
        if not stamp:
            if self.win is not None:
                self._end()
            else:
                self._look()
            return
        scoped = self.home.getProperty('kodipersonal.starting_scope') == '1'
        switching = self.home.getProperty('kodipersonal.switching') == '1'
        video = kstate.has_video()
        if not video:
            self.old = ''
        elif self.win is None:
            if not scoped and not switching:
                self._end()          # a background pre-fetch during playback
                return
            self.old = self._file()  # another source or title while one plays
            self.old_played = self.home.getProperty('kodipersonal.played')
        # The same source picked again has the same address but a start of its own.
        if video and not (self.old and self._file() == self.old and
                          self.home.getProperty('kodipersonal.played') == self.old_played):
            self.old = ''
            self.home.clearProperty('kodipersonal.cover_clear')
            self.video_since = self.video_since or now
            # Held: it stands still because we asked for it.
            running = self.hold is not None or self._running()
            if running and kstate.fullscreen_video():
                if self._settling(now):
                    return
                self._end()
                self.home.clearProperty('kodipersonal.switching')
            elif running:
                self.shown_since = self.shown_since or now
                if now - self.shown_since > self.FULLSCREEN_WAIT:
                    self._end()
                    xbmc.executebuiltin('Dialog.Close(all,true)')       # they would refuse it
                    xbmc.executebuiltin('ActivateWindow(fullscreenvideo)')
            elif now - self.video_since > self.OPEN_LIMIT:
                self._end()
            return
        if self.old and self.win is not None and stamp != self.first_stamp:
            self.home.clearProperty('kodipersonal.cover_clear')     # one was picked
        self.video_since = self.shown_since = self.spot = None
        if self.win is None:
            self.first_stamp = stamp
            # Without a search running, a source was already picked: dark at once.
            self.home.setProperty('kodipersonal.cover_clear',
                                  '1' if self.old and switching and scoped else '')
            self._open()
            self.quiet_since = now
            return
        top = xbmcgui.getCurrentWindowDialogId()
        if self.own_dialog is None and top >= 13000:
            self.own_dialog = top
        if top not in (self.own_dialog, 0, 9999):
            self.quiet_since = now   # a list or a question is waiting for the user
        if now - max(stamp, self.quiet_since) > (self.SCOPE_LIMIT if scoped else self.LIMIT):
            self.log('Play cover: nothing started in time; closed.')
            self._end()

    HDR_SETTLE = 2.5        # seconds the TV is dark when it changes to HDR

    def _settling(self, now):
        """A film in HDR: the TV changes its picture, the soundbar its sound, and
        both are dark and silent for a moment. The film waits for them behind a
        black screen, so nothing of its beginning is missed and nothing flashes
        (owner, 2027-01-02)."""
        if self.hold is None:
            hdr = xbmc.getInfoLabel('VideoPlayer.HdrType')
            if not hdr or kstate.live_tv() or self.win is None:
                return False
            early = self.tv.early(now)
            if early is not None and early > self.HDR_SETTLE:
                return False                # the TV changed while the start screen was up
            self.hold = now + self.HDR_SETTLE
            self.home.setProperty('kodipersonal.cover_calm', '1')
            if not kstate.paused():
                self.home.setProperty('kodipersonal.held', '1')
                self.held, self.unhide = True, 0
                self.where = self._place()
                xbmc.Player().pause()
            self.hold = time.time() + self.HDR_SETTLE   # the pause itself waited for the change
            return True
        if now < self.hold:
            return True
        if self.held:
            self._back_to_the_start()
        return False                    # _end lets it go on

    def _place(self):
        """Where the film began, as far as anybody can tell now."""
        try:
            at = xbmc.Player().getTime()
        except RuntimeError:
            return None
        began = max(0.0, at - (time.time() - (self.video_since or time.time())) - 1)
        # Where it was first seen, unless it went on from a place kept before.
        return self.spot if self.spot is not None and began <= self.spot <= at else began

    def _back_to_the_start(self):
        """While the TV changes, Kodi's picture stands still and its clock runs
        on. The film then jumped ahead, and ran fast until the picture was level
        with the sound again (owner, 2027-01-02: "playback is sped up quickly for
        2 secs"). Going back to where it began lines both up, behind the black."""
        player = xbmc.Player()
        try:
            at = player.getTime()
            if self.where is None or at - self.where > 60 or not xbmc.getCondVisibility('Player.SeekEnabled'):
                return
            player.seekTime(self.where)
            for _ in range(25):                 # from the net it may take a moment
                xbmc.sleep(100)
                if not xbmc.getCondVisibility('Player.Seeking | Player.Caching'):
                    break
            self.log('Play cover: back from {:.1f} to {:.1f} s, picture and sound together.'.format(at, self.where))
        except RuntimeError:
            pass

    def _let_go(self):
        """The film goes on, whatever happened meanwhile."""
        held, self.held, self.hold = self.held, False, None
        if held and kstate.has_video() and kstate.paused():
            kstate.play_on()

    def _open(self):
        self.home.clearProperty('kodipersonal.cover_calm')
        self._dress()
        self.win = _CoverWindow('kp_starting.xml', self._path(), 'Default', '1080i')
        self.win.show()
        xbmc.sleep(50)
        self.home.setProperty('kodipersonal.cover_up', '1')

    @staticmethod
    def _path():
        import xbmcaddon
        return xbmcaddon.Addon('service.kodipersonal.setup').getAddonInfo('path')

    def _end(self):
        self.hold = None
        for key in ('starting', 'starting_scope', 'cover_up', 'cover_clear', 'starting_what', 'starting_name'):
            self.home.clearProperty('kodipersonal.' + key)
        self.video_since = self.shown_since = self.own_dialog = None
        if self.win is not None:
            try:
                self.win.close()
            except Exception:
                pass
            self.win = None
        # cover_calm stays: it fades out black. The next one clears it.
        if self.held:
            # The black goes, then the film starts from its first picture. The
            # player does not say "Paused" meanwhile (kodipersonal.held, in the skin).
            for _ in range(15):
                if not kstate.dialog_open():
                    break
                xbmc.sleep(100)
            self._let_go()
            self.unhide = time.time() + 1


class LostPage(object):
    """A page that could not be opened (no internet, TMDb away): Kodi then shows
    its own list of files and add-ons, a place nobody asked for. Back to where
    you were, with a word about it."""

    VIDEOS = 10025

    def __init__(self, addon, log, jsonrpc):
        self.log, self.since = log, 0

    def tick(self):
        if kstate.window() != self.VIDEOS or xbmc.getInfoLabel('Container.FolderPath') or \
                xbmc.getInfoLabel('Container.NumItems') in ('', '0'):
            self.since = 0
            return
        if time.time() - self.since < 3:        # going back takes a moment
            return
        self.since = time.time()
        self.log('A page could not be opened; back.')
        xbmc.executebuiltin('Action(Back)')
        note('This did not open', 'Check the internet, then try again', 'wifi')


WATCHERS = (PauseWhenMinimised, LostPage, NewEpisodesNotice, YouTubeAutoplay, PosterGlow, EmptyTab,
            SoundName, AudioAuto, NoFileNames, SubtitlesAuto, QuietPlayer, PlayStartCover, Credits, updates.Notice, watching.Watcher,
            marks.Watch, speed.Meter)


def build(addon, log, jsonrpc):
    out = []
    for cls in WATCHERS:
        try:
            out.append(cls(addon, log, jsonrpc))
        except Exception as exc:
            log('Watchers: could not start {} ({}).'.format(cls.__name__, exc), xbmc.LOGERROR)
    try:
        from resources.lib import sounds
        out.append(sounds.Room(log, addon))
    except Exception as exc:
        log('Watchers: could not start the sounds ({}).'.format(exc), xbmc.LOGERROR)
    return out


def tick_all(watchers, log, between=None):
    """BETWEEN: done after every one, so that a press never waits for them all."""
    meter = next((w for w in watchers if isinstance(w, speed.Meter)), None)
    for w in watchers:
        began = time.time()
        try:
            w.tick()
        except Exception as exc:
            log('Watchers: {} failed: {}'.format(type(w).__name__, exc), xbmc.LOGERROR)
        if meter:
            meter.step(type(w).__name__, time.time() - began)
        if between:
            between()
