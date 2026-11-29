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

import time

import xbmc
import xbmcgui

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
        if xbmc.getCondVisibility('PVR.IsPlayingTV') or \
                xbmc.getCondVisibility('VideoPlayer.Content(livetv)'):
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
        full = xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)')
        left = self.was_full and not full
        self.was_full = full
        if not left or not _on(self.addon, 'pause_when_minimised'):
            return
        if xbmc.getCondVisibility('Player.HasVideo') and \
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
        on_home = xbmc.getCondVisibility('Window.IsActive(home)') and \
            not xbmc.getCondVisibility('System.HasActiveModalDialog') and \
            not xbmc.getCondVisibility('Player.HasMedia')
        if not on_home:
            self.home_since = None
            return
        if self.home_since is None:
            self.home_since = time.time()
        if time.time() - self.home_since < 15:  # let Home settle first
            return
        self.done = True
        self.addon.setSetting('new_episode_day', today)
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
            xbmcgui.Dialog().notification('New episodes', ', '.join(new[:2]) + more,
                                          xbmcgui.NOTIFICATION_INFO, 8000)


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
        if not xbmc.getCondVisibility('Player.HasVideo'):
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
        if not _on(self.addon, 'youtube_autoplay', True):
            self.queue, self.active = [], False
            return
        if not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)'):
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
        if xbmcgui.getCurrentWindowId() not in HUBS or xbmc.getCondVisibility('Player.HasVideo'):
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
            return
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


class LiveTVEmptyHint(object):
    """Live TV without a playlist showed loading cards forever (a dead end).
    On the Live TV tab with no channels, say once per start how to add one."""

    def __init__(self, addon, log, jsonrpc):
        self.log, self.shown, self.since = log, False, None

    def tick(self):
        if self.shown or xbmcgui.getCurrentWindowId() != 11106:
            self.since = None
            return
        if xbmc.getCondVisibility('PVR.HasTVChannels'):
            self.shown = True
            return
        self.since = self.since or time.time()
        if time.time() - self.since < 4:   # give the channel list time to load
            return
        self.shown = True
        self.log('Live TV: no channels yet; showed how to add a playlist.')
        xbmcgui.Dialog().notification('Live TV', 'No channels yet. Menu > Setup > Live TV to add your playlist',
                                      xbmcgui.NOTIFICATION_INFO, 8000)


WATCHERS = (PauseWhenMinimised, NewEpisodesNotice, YouTubeAutoplay, PosterGlow, LiveTVEmptyHint)


def build(addon, log, jsonrpc):
    out = []
    for cls in WATCHERS:
        try:
            out.append(cls(addon, log, jsonrpc))
        except Exception as exc:
            log('Watchers: could not start {} ({}).'.format(cls.__name__, exc), xbmc.LOGERROR)
    return out


def tick_all(watchers, log):
    for w in watchers:
        try:
            w.tick()
        except Exception as exc:
            log('Watchers: {} failed: {}'.format(type(w).__name__, exc), xbmc.LOGERROR)
