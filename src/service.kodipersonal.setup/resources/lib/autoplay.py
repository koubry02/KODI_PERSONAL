# -*- coding: utf-8 -*-
# KODI_PERSONAL build: next show when a show is caught up.
#
# One next-episode flow (HANDOFF phase 1d)
#   Jacktook owns the next episode of the SAME show: its countdown card near the
#   end, the source found while you watch, and "Still watching?" after a few
#   in a row. This module never plays or prompts for that case, so there is
#   only ever one countdown and one "Still watching?".
#   It acts only when an episode finishes on its own (not when you press stop)
#   and the show is caught up (no next episode has aired): then it plays the
#   next show in the For You Up Next row, in the order the row had when the
#   episode started. It uses Jacktook's countdown length and shares Jacktook's
#   in-a-row counter and limit. Auto next is on only while both this module and
#   Jacktook's next-episode card are on, so one switch turns the whole flow off.
#
# Why the Up Next row is copied when an episode STARTS
#   Once an episode finishes, Jacktook marks it watched on Trakt and the Up Next
#   row reorders or drops the show. The copy taken at start keeps "the show after
#   this one" stable.
#
# Threading
#   Kodi delivers xbmc.Player callbacks while the service waits in its idle loop.
#   The callbacks only record events; all JSON-RPC and dialog work happens in
#   tick(), which the service calls from that loop once a second.
#
# Freeze fix (0.9.6)
#   0.9.5 froze Kodi at the end of the first episode. Two things in it could
#   block the whole app:
#     - It started the next episode with PlayMedia() on TMDb Helper's play path.
#       A builtin runs on Kodi's GUI thread, and PlayMedia() on a plugin path
#       makes that thread wait for the plugin to hand back a playable file.
#       TMDb Helper instead hands off to Jacktook, which also needs the GUI
#       thread, so both wait on each other and the app hangs.
#     - It listed Up Next through TMDb Helper at the moment playback started,
#       while TMDb Helper and Jacktook were still passing the stream along.
#   Now: playback starts with RunPlugin(), which returns at once and lets TMDb
#   Helper drive the hand-off exactly like its own "Play" context menu. The Up
#   Next copy is refreshed in the background only while nothing is playing,
#   and frozen when an episode starts. Every JSON-RPC call runs in a helper
#   thread with a timeout, so a stuck add-on can never stall this service.
#   Watchdog: if a play we start has not begun within 90 seconds, autoplay
#   switches itself off on this device and says so, so a new failure can
#   never repeat episode after episode.
#
# Logging is verbose by design: every decision lands in kodipersonal.log with
# the prefix "Autoplay:".

import threading
import time
from urllib.parse import urlencode, parse_qsl, urlsplit

import xbmc
import xbmcgui

TMDBH_BASE = 'plugin://plugin.video.themoviedb.helper/'
UP_NEXT_PATH = TMDBH_BASE + '?info=trakt_nextepisodes&tmdb_type=tv'

# Quiet period after a natural end before we act, so Jacktook can start the
# next episode itself. While a busy or progress dialog is open (Jacktook
# scraping sources) the wait is extended, up to the hard cap.
QUIET_SECONDS = 8
MAX_WAIT_SECONDS = 60
# An AV start this soon after we fired a play counts as our autoplay, so the
# chain counter keeps counting instead of resetting.
OUR_PLAY_WINDOW_SECONDS = 180
# How long the "Still watching?" prompt waits before giving up (no autoplay).
STILL_WATCHING_TIMEOUT_MS = 60000
# Background refresh of the Up Next copy, only while nothing is playing.
SNAPSHOT_REFRESH_SECONDS = 900
# Jacktook's shared settings and counter (Home window property).
JACKTOOK_ID = 'plugin.video.jacktook'
JACKTOOK_CHAIN_PROPERTY = 'jacktook_consecutive_autoplays'

# JSON-RPC time limits: quick player queries, slower plugin listings.
RPC_TIMEOUT_QUICK = 5
RPC_TIMEOUT_LISTING = 25
# A play we start must begin within this many seconds, or autoplay turns off.
START_WATCHDOG_SECONDS = 90

DIRECTORY_PROPS = ['showtitle', 'season', 'episode', 'uniqueid', 'title',
                   'firstaired', 'file']
PLAYER_PROPS = ['showtitle', 'season', 'episode', 'uniqueid', 'title', 'file']


def _norm(title):
    return ''.join(ch for ch in (title or '').lower() if ch.isalnum())


def _query(path):
    try:
        return dict(parse_qsl(urlsplit(path or '').query))
    except Exception:  # noqa: BLE001
        return {}


def _as_int(value, default=-1):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class _Player(xbmc.Player):
    # Records events only. No JSON-RPC or dialogs here.
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def onAVStarted(self):
        # Also when the same address starts again: the start screen and Jacktook
        # tell a new start from the film before by this (owner's log, 2026-12-23).
        xbmcgui.Window(10000).setProperty('kodipersonal.played', str(time.time()))
        self.owner.events.append(('started', time.time()))

    def onPlayBackEnded(self):
        self.owner.events.append(('ended', time.time()))

    def onPlayBackStopped(self):
        self.owner.events.append(('stopped', time.time()))

    def onPlayBackError(self):
        self.owner.events.append(('stopped', time.time()))


class UpNextAutoplay(object):
    def __init__(self, addon, log, jsonrpc, monitor):
        self.addon = addon
        self.log = log
        self.jsonrpc = jsonrpc
        self.monitor = monitor
        self.events = []
        self.current = None        # episode now playing (dict) or None
        self.snapshot = []         # Up Next copy taken when it started
        self.pending_end = None    # time of a natural end we are waiting on
        self.chain = 0             # automatic plays in a row
        self.visited = set()       # shows already played in this chain
        self.last_fired = 0.0
        self.latest = []           # newest background copy of Up Next
        self.latest_at = 0.0
        self.awaiting_start = None  # time we fired a play that has not begun
        self.failed_starts = 0      # plays of ours in a row that never began
        self._same_show_unknown = False
        self.player = _Player(self)
        self.log('Autoplay: monitor ready (enabled={}, countdown={}s, '
                 'still-watching after {}, wrap={}).'.format(
                     self._enabled(), self._countdown(), self._chain_limit(),
                     self._wrap()))

    # ---- settings ---------------------------------------------------------

    def _jacktook(self, key, default):
        try:
            import xbmcaddon
            value = xbmcaddon.Addon(JACKTOOK_ID).getSetting(key)
            return value if value != '' else default
        except Exception:  # noqa: BLE001
            return default

    def _enabled(self):
        try:
            own = self.addon.getSettingBool('autoplay_enabled')
        except Exception:  # noqa: BLE001
            own = True
        return own and str(self._jacktook('playnext_dialog_enabled', 'true')).lower() == 'true'

    def _countdown(self):
        return max(3, min(60, _as_int(self._jacktook('playnext_auto_timeout', '10'), 10)))

    def _chain_limit(self):
        # Jacktook's "Still watching?" limit; 0 there means never ask.
        limit = _as_int(self._jacktook('playnext_threshold', '3'), 3)
        return limit if limit > 0 else 0

    def _shared_chain(self):
        value = _as_int(xbmcgui.Window(10000).getProperty(JACKTOOK_CHAIN_PROPERTY), 0)
        return max(self.chain, value)

    def _set_shared_chain(self, count):
        xbmcgui.Window(10000).setProperty(JACKTOOK_CHAIN_PROPERTY, str(max(1, count)))

    def _wrap(self):
        try:
            return self.addon.getSettingBool('autoplay_wrap')
        except Exception:  # noqa: BLE001
            return False

    # ---- main loop hook ---------------------------------------------------

    def tick(self):
        while self.events:
            kind, stamp = self.events.pop(0)
            if kind == 'started':
                self._on_started(stamp)
            elif kind == 'ended':
                self._on_ended(stamp)
            else:
                self._on_stopped()
        if self.pending_end is not None:
            self._check_pending()
        if self.awaiting_start is not None:
            self._check_watchdog()
        elif self.pending_end is None:
            self._maybe_refresh_snapshot()

    def _maybe_refresh_snapshot(self):
        if not self._enabled():
            return
        if time.time() - self.latest_at < SNAPSHOT_REFRESH_SECONDS:
            return
        if xbmc.Player().isPlaying():
            return
        self.latest_at = time.time()

        def work():
            # In its own thread: a slow listing held up every button before.
            items = self._read_up_next()
            if items:
                self.latest = items
            self.log('Autoplay: refreshed Up Next in the background ({} shows): {}'.format(
                len(items), ', '.join(i['showtitle'] for i in items[:12]) or 'empty'))
        thread = threading.Thread(target=work, name='kodipersonal-upnext')
        thread.daemon = True
        thread.start()

    def _check_watchdog(self):
        if time.time() - self.awaiting_start < START_WATCHDOG_SECONDS:
            return
        self.awaiting_start = None
        self.failed_starts += 1
        self.chain = 0
        self.visited = set()
        if self.failed_starts < 3:
            # Once can be a slow search, or B on the source list.
            self.log('Autoplay: the play started {}s ago never began ({} in a row); '
                     'run stopped.'.format(START_WATCHDOG_SECONDS, self.failed_starts),
                     xbmc.LOGWARNING)
            return
        self.log('Autoplay: the play started {}s ago never began. Turning autoplay '
                 'off on this device so it cannot repeat; turn it back on in the '
                 'service settings > Autoplay once fixed.'.format(START_WATCHDOG_SECONDS),
                 xbmc.LOGERROR)
        try:
            self.addon.setSettingBool('autoplay_enabled', False)
        except Exception as exc:  # noqa: BLE001
            self.log('Autoplay: could not switch the setting off: {}'.format(exc),
                     xbmc.LOGERROR)
        xbmcgui.Dialog().notification('Playback',
                                      'Autoplay could not start the next episode and is now off.',
                                      xbmcgui.NOTIFICATION_WARNING, 8000)

    # ---- event handlers ---------------------------------------------------

    def _on_started(self, stamp):
        if self.awaiting_start is not None:
            self.log('Autoplay: the play we started began after {}s.'.format(
                int(stamp - self.awaiting_start)))
            self.awaiting_start = None
            self.failed_starts = 0
        if self.pending_end is not None:
            self.log('Autoplay: playback started during the quiet period '
                     '(Jacktook or you picked the next item); standing down.')
            self.pending_end = None
        ours = (stamp - self.last_fired) <= OUR_PLAY_WINDOW_SECONDS
        if not ours and (self.chain or self.visited):
            self.log('Autoplay: manual start; chain counter reset.')
            self.chain = 0
            self.visited = set()
        self.current = self._playing_episode()
        if not self.current:
            self.snapshot = []
            return
        self.log('Autoplay: watching {} S{:02d}E{:02d} (tmdb {}).'.format(
            self.current['showtitle'], self.current['season'],
            self.current['episode'], self.current.get('tmdb_id') or 'unknown'))
        if not self._enabled():
            self.log('Autoplay: disabled in settings; not reading Up Next.')
            self.snapshot = []
            return
        if ours and self.snapshot:
            self.log('Autoplay: continuing a run; keeping the Up Next order from its start.')
            return
        # Never list TMDb Helper here: it and Jacktook are still handing off
        # the stream. Freeze the newest background copy instead.
        self.snapshot = list(self.latest)
        self.log('Autoplay: saved Up Next order ({} shows): {}'.format(
            len(self.snapshot),
            ', '.join(item['showtitle'] for item in self.snapshot[:12]) or 'empty'))

    def _on_ended(self, stamp):
        if not self.current:
            self.log('Autoplay: playback ended, but it was not an episode; nothing to do.')
            return
        if not self._enabled():
            self.log('Autoplay: episode ended; autoplay is off in settings.')
            return
        if xbmcgui.Window(10000).getProperty('kodipersonal.stop_after') == '{}|{}|{}'.format(
                self.current['showtitle'], self.current['season'], self.current['episode']):
            self.log('Autoplay: "Stop after this episode" was on; stopping.')
            return
        self.log('Autoplay: {} S{:02d}E{:02d} ended on its own; waiting for Jacktook.'.format(
            self.current['showtitle'], self.current['season'], self.current['episode']))
        self.pending_end = stamp

    def _on_stopped(self):
        if self.current:
            self.log('Autoplay: playback stopped by the user or an error; no autoplay.')
        self.pending_end = None
        self.current = None

    # ---- the quiet period -------------------------------------------------

    def _busy(self):
        return (xbmc.getCondVisibility('Window.IsActive(busydialog)') or
                xbmc.getCondVisibility('Window.IsActive(busydialognocancel)') or
                xbmc.getCondVisibility('Window.IsActive(progressdialog)') or
                xbmc.getCondVisibility('Window.IsActive(extendedprogressdialog)'))

    def _check_pending(self):
        now = time.time()
        waited = now - self.pending_end
        if xbmc.Player().isPlaying():
            self.log('Autoplay: something is playing again; standing down.')
            self.pending_end = None
            return
        if waited > MAX_WAIT_SECONDS:
            self.log('Autoplay: waited {}s with a dialog open and nothing started; '
                     'giving up.'.format(MAX_WAIT_SECONDS))
            self.pending_end = None
            return
        if self._busy():
            return  # Jacktook may be finding sources; keep waiting
        if waited < QUIET_SECONDS:
            return
        self.pending_end = None
        self._fallback()

    # ---- deciding what to play --------------------------------------------

    def _fallback(self):
        ended = self.current
        self.current = None
        if not ended:
            return
        self.log('Autoplay: nothing started {}s after the end; choosing what is next.'.format(
            QUIET_SECONDS))
        self.visited.add(_norm(ended['showtitle']))

        same = self._same_show_next(ended)
        if same:
            # Jacktook owns this case, whether it played, is finding a source,
            # or you cancelled its card. Never a second countdown.
            self.log('Autoplay: {} has an aired next episode (S{:02d}E{:02d}); that is '
                     "Jacktook's next-episode card, not this module. Standing down.".format(
                         ended['showtitle'], same['season'], same['episode']))
            return
        if same is None and self._same_show_unknown:
            self.log('Autoplay: could not tell whether {} is caught up; not jumping to '
                     'another show.'.format(ended['showtitle']))
            return
        target = self._next_show(ended)
        if not target:
            self.log('Autoplay: nothing left to play in Up Next; stopping.')
            return

        limit = self._chain_limit()
        if limit and self._shared_chain() >= limit:
            if not self._still_watching(target):
                self.log('Autoplay: "Still watching?" not confirmed; stopping.')
                self.chain = 0
                self.visited = set()
                self._set_shared_chain(1)
                return
            self.chain = 0
            self._set_shared_chain(1)
        elif not self._countdown_dialog(target):
            self.log('Autoplay: countdown cancelled; stopping.')
            return
        self._play(target)

    def _show_tmdb_id(self, ended):
        # The Up Next row's id comes from TMDb Helper's play path and is always
        # the show id, so it wins. Jacktook's own id is the fallback.
        key = _norm(ended['showtitle'])
        for item in self.snapshot:
            if _norm(item['showtitle']) == key and item.get('tmdb_id'):
                return item['tmdb_id']
        return ended.get('tmdb_id') or ''

    def _aired(self, firstaired):
        if not firstaired:
            return False
        return firstaired[:10] <= time.strftime('%Y-%m-%d')

    def _season_episodes(self, tmdb_id, season):
        path = TMDBH_BASE + '?' + urlencode({
            'info': 'episodes', 'tmdb_type': 'tv', 'tmdb_id': tmdb_id, 'season': season})
        return self._directory(path)

    def _same_show_next(self, ended):
        # Returns the next aired episode, or None when the show is caught up.
        # Sets _same_show_unknown when it could not tell (no id, bad listing).
        self._same_show_unknown = False
        tmdb_id = self._show_tmdb_id(ended)
        if not tmdb_id:
            self._same_show_unknown = True
            self.log('Autoplay: no TMDb id for {}; cannot check for its next episode, '
                     'moving on in Up Next.'.format(ended['showtitle']))
            return None
        season, episode = ended['season'], ended['episode']
        for check_season, after in ((season, episode), (season + 1, 0)):
            items = self._season_episodes(tmdb_id, check_season)
            wrong = [i for i in items if i['showtitle'] and
                     _norm(i['showtitle']) != _norm(ended['showtitle'])]
            if wrong:
                self.log('Autoplay: TMDb id {} lists episodes of {}, not {}; '
                         'skipping the same-show check.'.format(
                             tmdb_id, wrong[0]['showtitle'], ended['showtitle']),
                         xbmc.LOGWARNING)
                self._same_show_unknown = True
                return None
            later = sorted((i for i in items
                            if i['season'] == check_season and i['episode'] > after),
                           key=lambda i: i['episode'])
            if later:
                nxt = later[0]
                if self._aired(nxt.get('firstaired')):
                    return {'showtitle': ended['showtitle'], 'tmdb_id': tmdb_id,
                            'season': nxt['season'], 'episode': nxt['episode'], 'file': ''}
                self.log('Autoplay: {} next episode S{:02d}E{:02d} airs {}; show is caught up.'.format(
                    ended['showtitle'], nxt['season'], nxt['episode'],
                    nxt.get('firstaired') or 'on an unknown date'))
                return None
        self.log('Autoplay: {} has no later episodes listed; show is caught up.'.format(
            ended['showtitle']))
        return None

    def _next_show(self, ended):
        if not self.snapshot:
            self.log('Autoplay: the saved Up Next copy is empty.')
            return None
        key = _norm(ended['showtitle'])
        index = next((n for n, item in enumerate(self.snapshot)
                      if _norm(item['showtitle']) == key), None)
        if index is None:
            self.log('Autoplay: {} was not in Up Next; starting from the top of the row.'.format(
                ended['showtitle']))
            candidates = list(self.snapshot)
        else:
            candidates = self.snapshot[index + 1:]
            if self._wrap():
                candidates += self.snapshot[:index]
        for item in candidates:
            if _norm(item['showtitle']) in self.visited:
                self.log('Autoplay: skipping {} (already played in this run).'.format(
                    item['showtitle']))
                continue
            self.log('Autoplay: next show in Up Next is {} S{:02d}E{:02d}.'.format(
                item['showtitle'], item['season'], item['episode']))
            return item
        return None

    # ---- dialogs ----------------------------------------------------------

    def _label(self, target):
        return '{}  S{:02d}E{:02d}'.format(target['showtitle'], target['season'],
                                           target['episode'])

    def _countdown_dialog(self, target):
        seconds = self._countdown()
        dialog = xbmcgui.DialogProgress()
        dialog.create('Up next', self._label(target))
        try:
            for remaining in range(seconds, 0, -1):
                dialog.update(int(100 * (seconds - remaining) / seconds),
                              '{}[CR]Playing in {}s. Cancel to stop.'.format(
                                  self._label(target), remaining))
                for _ in range(4):
                    if dialog.iscanceled():
                        return False
                    if xbmc.Player().isPlaying():
                        self.log('Autoplay: something started during the countdown; '
                                 'standing down.')
                        return False
                    if self.monitor.waitForAbort(0.25):
                        return False
            return True
        finally:
            dialog.close()

    def _still_watching(self, target):
        self.log('Autoplay: {} automatic plays in a row; asking "Still watching?".'.format(
            self.chain))
        return xbmcgui.Dialog().yesno(
            'Still watching?',
            'Up next: {}'.format(self._label(target)),
            nolabel='Stop', yeslabel='Keep watching',
            autoclose=STILL_WATCHING_TIMEOUT_MS)

    # ---- playing ----------------------------------------------------------

    def _play_url(self, target):
        params = _query(target.get('file'))
        tmdb_id = target.get('tmdb_id') or params.get('tmdb_id')
        if tmdb_id:
            return TMDBH_BASE + '?' + urlencode({
                'info': 'play', 'tmdb_type': 'tv', 'tmdb_id': tmdb_id,
                'season': target['season'], 'episode': target['episode']})
        return target.get('file') or ''

    def _play(self, target):
        url = self._play_url(target)
        if not url:
            self.log('Autoplay: no playable path for {}; stopping.'.format(
                self._label(target)), xbmc.LOGWARNING)
            return
        self.chain = self._shared_chain() + 1
        self._set_shared_chain(self.chain)
        self.visited.add(_norm(target['showtitle']))
        self.last_fired = time.time()
        self.awaiting_start = self.last_fired
        self.log('Autoplay: playing {} (automatic play {} in a row) via RunPlugin({})'.format(
            self._label(target), self.chain, url))
        # RunPlugin, not PlayMedia: see "Freeze fix" at the top of this file.
        xbmc.executebuiltin('RunPlugin({})'.format(url))

    # ---- reading Kodi -----------------------------------------------------

    def _ids(self, item):
        # Show-level TMDb id: from the item's play path first, then uniqueids.
        params = _query(item.get('file'))
        uid = item.get('uniqueid') or {}
        return (params.get('tmdb_id') or uid.get('tvshow.tmdb') or
                uid.get('tmdb_tvshow') or '')

    def _rpc(self, method, params, timeout):
        # Runs JSON-RPC in a helper thread so a stuck add-on cannot stall the
        # service loop. On timeout the thread is left to finish on its own.
        box = {}

        def worker():
            box['result'] = self.jsonrpc(method, params)

        thread = threading.Thread(target=worker, name='kodipersonal-autoplay-rpc')
        thread.daemon = True
        started = time.time()
        thread.start()
        thread.join(timeout)
        if thread.is_alive():
            self.log('Autoplay: {} did not answer within {}s; skipping it.'.format(
                method, timeout), xbmc.LOGWARNING)
            return {'error': 'timeout'}
        took = time.time() - started
        if took > 3:
            self.log('Autoplay: {} took {:.1f}s.'.format(method, took))
        return box.get('result') or {}

    def _directory(self, path):
        response = self._rpc('Files.GetDirectory', {
            'directory': path, 'media': 'video', 'properties': DIRECTORY_PROPS},
            RPC_TIMEOUT_LISTING)
        if 'error' in response:
            self.log('Autoplay: could not list {}: {}'.format(
                path, response['error']), xbmc.LOGWARNING)
            return []
        items = []
        for raw in (response.get('result') or {}).get('files') or []:
            season = _as_int(raw.get('season'))
            episode = _as_int(raw.get('episode'))
            if season < 0 or episode < 0:
                continue
            items.append({
                'showtitle': raw.get('showtitle') or raw.get('label') or '',
                'season': season, 'episode': episode,
                'firstaired': raw.get('firstaired') or '',
                'file': raw.get('file') or '',
                'tmdb_id': self._ids(raw)})
        return items

    def _read_up_next(self):
        items = [i for i in self._directory(UP_NEXT_PATH) if i['showtitle']]
        seen, ordered = set(), []
        for item in items:  # one entry per show, row order kept
            key = _norm(item['showtitle'])
            if key not in seen:
                seen.add(key)
                ordered.append(item)
        return ordered

    def _playing_episode(self):
        players = (self._rpc('Player.GetActivePlayers', {}, RPC_TIMEOUT_QUICK)
                   .get('result') or [])
        video = next((p for p in players if p.get('type') == 'video'), None)
        if not video:
            return None
        item = (self._rpc('Player.GetItem', {
            'playerid': video.get('playerid', 1),
            'properties': PLAYER_PROPS}, RPC_TIMEOUT_QUICK).get('result') or {}).get('item') or {}
        season = _as_int(item.get('season'))
        episode = _as_int(item.get('episode'))
        showtitle = item.get('showtitle') or ''
        if not showtitle or season < 0 or episode < 1:
            self.log('Autoplay: now playing is not a TV episode (type {}); ignoring.'.format(
                item.get('type') or 'unknown'))
            return None
        uid = item.get('uniqueid') or {}
        # Jacktook episode items usually carry the show's TMDb id as "tmdb";
        # prefer an explicit show id when one is present.
        tmdb_id = uid.get('tvshow.tmdb') or uid.get('tmdb_tvshow') or uid.get('tmdb') or ''
        return {'showtitle': showtitle, 'season': season, 'episode': episode,
                'tmdb_id': str(tmdb_id) if tmdb_id else ''}
