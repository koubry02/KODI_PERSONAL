# -*- coding: utf-8 -*-
# KODI_PERSONAL build: the playback menu (Menu button while watching).
#
# One short list, only what makes sense for what is playing:
#   Change source           movies and episodes from the sources add-on: the
#                           source list for this title, best first (source rules)
#   Subtitles               Off, each language in the video, search online, timing
#   Audio                   each language in the video, timing
#   Stop after this episode episodes: no next-episode countdown, playback ends
#                           with this one (press again to undo)
#   Sleep timer             15, 30, 60 or 90 minutes, or Off when one is set
#
# Opened by the service idle loop (request 'player_menu' from keys.py), never
# from a monitor callback, so the dialog cannot block Kodi's notifications.

import json
import time
from urllib.parse import urlencode

import xbmc
import xbmcgui

from resources.lib import filefacts, kstate

JACKTOOK = 'plugin://plugin.video.jacktook/'
SLEEP_ALARM = 'kodipersonal_sleep'
STOP_AFTER_PROPERTY = 'kodipersonal.stop_after'
SLEEP_PROPERTY = 'kodipersonal.sleep_until'
AFTER_EPISODE = 30          # seconds; the end of the episode is dealt with by then
BETWEEN_EPISODES = 300      # seconds without a video before the timer is dropped
# The sources add-on's next-episode card (its window file name).
NEXT_CARD = 'playing_next.xml'
_IC = 'special://skin/extras/icons/{}.png'
ICONS = {'source': _IC.format('bars-staggered'), 'subtitles': _IC.format('closed-captioning'),
         'audio': _IC.format('volume'), 'stopafter': _IC.format('circle-stop'),
         'sleep': _IC.format('moon'), 'listen': _IC.format('headphones'),
         'screenoff': _IC.format('eye-slash'), 'picture': _IC.format('display'),
         'stream': _IC.format('film')}


def _info(label):
    return xbmc.getInfoLabel(label) or ''


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return -1


class PlayerMenu(object):
    def __init__(self, log):
        self.log = log
        self.home = xbmcgui.Window(10000)
        self.quiet_since = None     # nothing plays since then

    # ---- what is playing ----------------------------------------------------

    def _now(self):
        """Describe what is playing, or None for nothing / Live TV."""
        if not kstate.has_video():
            return None
        if kstate.live_tv():
            return None
        try:
            path = xbmc.Player().getPlayingFile()
        except Exception:
            path = ''
        season, episode = _int(_info('VideoPlayer.Season')), _int(_info('VideoPlayer.Episode'))
        show = _info('VideoPlayer.TVShowTitle')
        is_episode = bool(show) and season >= 0 and episode > 0
        ids = {}
        try:
            trakt = json.loads(self.home.getProperty('script.trakt.ids') or '{}')
        except ValueError:
            trakt = {}
        tmdb = trakt.get('tmdb') or (_info('VideoPlayer.UniqueID(tmdb)') if not is_episode else '')
        imdb = trakt.get('imdb') or _info('VideoPlayer.IMDBNumber')
        if tmdb:
            ids['tmdb_id'] = str(tmdb)
        if imdb and str(imdb).startswith('tt'):
            ids['imdb_id'] = str(imdb)
        if trakt.get('tvdb'):
            ids['tvdb_id'] = str(trakt['tvdb'])
        youtube = 'plugin.video.youtube' in path or 'youtube.com' in path
        return {
            'episode': is_episode, 'show': show, 'season': season, 'number': episode,
            'title': _info('VideoPlayer.Title'), 'ids': ids,
            'has_source': bool(ids) and not youtube, 'youtube': youtube,
        }

    # ---- the menu -----------------------------------------------------------

    def open(self):
        now = self._now()
        if now is None:
            xbmc.executebuiltin('Action(OSD)')
            return
        entries = []
        if now['has_source']:
            entries.append(('source', 'Change source', ''))
        tracks = self._tracks()
        entries.append(('subtitles', 'Subtitles', self._current(tracks, 'subtitle')))
        entries.append(('audio', 'Audio', self._current(tracks, 'audio')))
        if now['episode']:
            on = self.home.getProperty(STOP_AFTER_PROPERTY) == self._episode_key(now)
            entries.append(('stopafter', 'Stop after this episode',
                            'On' if on else 'Off'))
        sleep = self.home.getProperty(SLEEP_PROPERTY)
        entries.append(('sleep', 'Sleep timer', 'Stops at {}'.format(sleep) if sleep else 'Off'))
        if now['youtube']:
            entries.append(('listen', 'Listen only', 'On' if self._listen_on() else 'Off'))
        entries.append(('screenoff', 'Screen off', ''))
        entries.append(('stream', 'Picture and sound', ''))
        entries.append(('picture', 'Picture settings', ''))
        from resources.lib import ui
        rows = [{'label': label, 'value': label2, 'icon': ICONS.get(key, '')}
                for key, label, label2 in entries]
        choice = ui.select('Playback', rows, subtitle=now['show'] or now['title'], layout='side', away=True,
                           hints=[('a', 'Select'), ('b', 'Back')])
        if choice < 0:
            return
        key = entries[choice][0]
        self.log('Playback menu: {}'.format(key))
        if key == 'source':
            self._change_source(now)
        elif key == 'subtitles':
            self.tracks('subtitle')
        elif key == 'audio':
            self.tracks('audio')
        elif key == 'stopafter':
            self._toggle_stop_after(now)
        elif key == 'sleep':
            self._sleep_timer()
        elif key == 'listen':
            self._toggle_listen()
        elif key == 'stream':
            self.info()
        elif key == 'picture':
            xbmc.executebuiltin('ActivateWindow(osdvideosettings)')
        elif key == 'screenoff':
            from resources.lib import ui
            ui.screen_off(now['show'] or now['title'])

    # ---- subtitles and audio: one short list each ---------------------------

    @staticmethod
    def _rpc(method, **params):
        try:
            return json.loads(xbmc.executeJSONRPC(json.dumps(
                {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result')
        except ValueError:
            return None

    def _tracks(self):
        return self._rpc('Player.GetProperties', playerid=1, properties=[
            'subtitles', 'currentsubtitle', 'subtitleenabled',
            'audiostreams', 'currentaudiostream']) or {}

    @staticmethod
    def _language(track):
        code = (track.get('language') or '').strip()
        name = xbmc.convertLanguage(code, xbmc.ENGLISH_NAME) if code and code != 'und' else ''
        return (name or '').split(';')[0].strip() or 'Unknown language'

    def _current(self, tracks, kind):
        if kind == 'subtitle' and not tracks.get('subtitleenabled'):
            return 'Off'
        track = tracks.get('currentsubtitle' if kind == 'subtitle' else 'currentaudiostream') or {}
        return self._language(track) if track else 'Off' if kind == 'subtitle' else ''

    @staticmethod
    def _sound(track):
        codec = (track.get('codec') or '').lower()
        try:
            facts = filefacts.of(xbmc.Player().getPlayingFile())
        except RuntimeError:
            facts = None
        if filefacts.is_atmos(codec, track.get('channels') or 0, facts,
                              xbmcgui.Window(10000).getProperty('kodipersonal.release'), track.get('name')):
            codec = 'truehd_atmos'
        names = (('truehd_atmos', 'Dolby Atmos'), ('eac3_ddp_atmos', 'Dolby Atmos'), ('truehd', 'Dolby TrueHD'),
                 ('eac3', 'Dolby Digital Plus'), ('ac3', 'Dolby Digital'), ('dtshd_ma', 'DTS-HD'),
                 ('dts', 'DTS'), ('aac', 'AAC'), ('opus', 'Opus'), ('flac', 'FLAC'))
        name = next((n for key, n in names if codec.startswith(key)), codec.upper())
        layout = {1: 'Mono', 2: 'Stereo', 6: '5.1', 8: '7.1'}.get(track.get('channels'), '')
        return ' '.join(x for x in (name, layout) if x)

    def _track_line(self, track, kind):
        words = [self._sound(track)] if kind == 'audio' else []
        if track.get('isforced'):
            words.append('Only foreign parts')
        if track.get('isimpaired'):
            words.append('With sound descriptions')
        name = (track.get('name') or '').lower()
        if 'commentary' in name:
            words.append('Commentary')
        elif kind == 'subtitle' and 'sdh' in name and not track.get('isimpaired'):
            words.append('With sound descriptions')
        return ', '.join(w for w in words if w)

    def tracks(self, kind):
        """The languages of this video. A picks and closes, B closes."""
        if not kstate.has_video():
            return
        from resources.lib import ui
        have = self._tracks()
        subs = kind == 'subtitle'
        streams = have.get('subtitles' if subs else 'audiostreams') or []
        on = bool(have.get('subtitleenabled')) if subs else True
        current = (have.get('currentsubtitle' if subs else 'currentaudiostream') or {}).get('index')
        # What can be done comes first, then the languages: at the end of a long
        # list nobody found it (owner, 2026-12-23).
        rows, todo = [], []
        delay = _info('Player.SubtitleDelay' if subs else 'Player.AudioDelay')
        if subs:
            rows.append({'label': 'Look', 'icon': _IC.format('font')})
            todo.append(('look', None))
            rows.append({'label': 'Search online', 'icon': _IC.format('magnifying-glass')})
            todo.append(('search', None))
        else:
            rows.append({'label': 'All audio settings', 'icon': _IC.format('sliders')})
            todo.append(('more', None))
        rows.append({'label': 'Timing', 'icon': _IC.format('clock'),
                     'value': '' if delay.strip('+-0. s') == '' else delay})
        todo.append(('timing', None))
        first = len(rows)
        if subs:
            rows.append({'label': 'Off', 'status': '' if on and streams else 'ready'})
            todo.append(('off', None))
        for track in streams:
            rows.append({'label': self._language(track), 'line': self._track_line(track, kind),
                         'status': 'ready' if on and track.get('index') == current else ''})
            todo.append(('track', track.get('index')))
        preselect = next((i for i, row in enumerate(rows) if row.get('status')), min(first, len(rows) - 1))
        pick = ui.select('Subtitles' if subs else 'Audio', rows, layout='side', away=True, preselect=preselect,
                         subtitle=_info('VideoPlayer.TVShowTitle') or _info('VideoPlayer.Title'))
        if pick < 0:
            return
        what, index = todo[pick]
        self.log('Playback menu: {} {}'.format(kind, what))
        if what == 'off' or (what == 'track' and subs):
            xbmcgui.Window(10000).setProperty('kodipersonal.subs_picked', '1')  # tickers.SubtitlesAuto
        if what == 'off':
            self._rpc('Player.SetSubtitle', playerid=1, subtitle='off')
        elif what == 'track' and subs:
            self._rpc('Player.SetSubtitle', playerid=1, subtitle=index, enable=True)
        elif what == 'track':
            self._rpc('Player.SetAudioStream', playerid=1, stream=index)
        elif what == 'search':
            xbmc.executebuiltin('ActivateWindow(subtitlesearch)')
        elif what == 'look':
            xbmc.executebuiltin('NotifyAll(service.kodipersonal.setup,options.subtitle_look)')
        elif what == 'timing':
            xbmc.executebuiltin('Action({})'.format('SubtitleDelay' if subs else 'AudioDelay'))
        else:
            xbmc.executebuiltin('ActivateWindow(osdaudiosettings)')

    # ---- what is playing, in plain words ------------------------------------

    def info(self):
        """Picture and sound, in the playback menu (owner, 2026-12-23: the "i"
        button is for what is being watched)."""
        if not kstate.has_video():
            return
        from resources.lib import ui
        have = self._tracks()
        picture = {'4K': '4K', '2160': '4K', '8K': '8K'}.get(_info('VideoPlayer.VideoResolution')) or (
            _info('VideoPlayer.VideoResolution') and _info('VideoPlayer.VideoResolution') + 'p')
        # The console shows the HDR10 layer of a Dolby Vision film.
        hdr = {'hdr10': 'HDR10', 'dolbyvision': 'HDR10', 'hlg': 'HLG'}.get(_info('VideoPlayer.HdrType').lower(), '')
        rows = [{'label': 'Picture', 'icon': _IC.format('film'), 'line': '  \u00b7  '.join(
            x for x in (picture, hdr) if x) or 'Standard'}]
        track = have.get('currentaudiostream') or {}
        # A Dolby or DTS sound that goes out untouched is unpacked by the soundbar.
        straight = _info('Player.Process(audiodecoder)').startswith('pt-')
        rows.append({'label': 'Audio', 'icon': _IC.format('volume'), 'line': '  \u00b7  '.join(
            x for x in (self._sound(track), self._language(track) if track else '') if x) or 'None'})
        if track:
            rows.append({'label': 'Audio output', 'icon': _IC.format('headphones'),
                         'line': 'Original sound, straight to your TV or soundbar' if straight
                         else 'Unpacked by the console'})
        rows.append({'label': 'Subtitles', 'icon': _IC.format('closed-captioning'),
                     'line': self._current(have, 'subtitle')})
        end, left = _info('Player.FinishTime'), _info('Player.TimeRemaining')
        if end:
            rows.append({'label': 'Ends at {}'.format(end), 'icon': _IC.format('clock'),
                         'line': '{} left'.format(left) if left else ''})
        pick = ui.select('Picture and sound', rows, layout='side', away=True,
                         subtitle=_info('VideoPlayer.TVShowTitle') or _info('VideoPlayer.Title'))
        if pick >= 0 and rows[pick]['label'] in ('Audio', 'Subtitles'):
            self.tracks('audio' if rows[pick]['label'] == 'Audio' else 'subtitle')

    # ---- actions ------------------------------------------------------------

    def _change_source(self, now):
        params = {'rescrape': 'True', 'force_select': 'True', 'kp_switch': '1', 'ids': json.dumps(now['ids'])}
        if now['episode']:
            params.update({
                'mode': 'tv', 'media_type': 'tv', 'query': now['show'],
                'tv_data': json.dumps({'name': now['title'], 'season': now['season'],
                                       'episode': now['number']})})
        else:
            params.update({'mode': 'movies', 'media_type': 'movie', 'query': now['title']})
        url = JACKTOOK + '?' + urlencode(dict(action='search', **params))
        self.log('Playback menu: change source for {} {}'.format(
            now['show'] or now['title'], now['ids']))
        # The list opens over the picture; picking a source goes on at the same
        # moment, B on the list keeps watching. RunPlugin: PlayMedia keeps Kodi's
        # drawing thread waiting until a source is picked, over a running film.
        xbmc.executebuiltin('RunPlugin({})'.format(url))

    @staticmethod
    def _listen_on():
        try:
            import xbmcaddon
            yt = xbmcaddon.Addon('plugin.video.youtube')
            return 'true' in (yt.getSetting('audio_only'), yt.getSetting('kodion.audio_only'))
        except Exception:
            return False

    def _toggle_listen(self):
        import xbmcaddon
        value = 'false' if self._listen_on() else 'true'
        try:
            yt = xbmcaddon.Addon('plugin.video.youtube')
            for key in ('audio_only', 'kodion.audio_only'):
                yt.setSetting(key, value)
        except Exception as exc:
            self.log('Playback menu: listen only failed: {}'.format(exc))
            return
        xbmcgui.Dialog().notification('YouTube', 'Listen only on: the next video plays as audio'
                                      if value == 'true' else 'Listen only off', xbmcgui.NOTIFICATION_INFO, 3000)

    @staticmethod
    def _episode_key(now):
        return '{}|{}|{}'.format(now['show'], now['season'], now['number'])

    def _toggle_stop_after(self, now):
        key = self._episode_key(now)
        if self.home.getProperty(STOP_AFTER_PROPERTY) == key:
            self.home.clearProperty(STOP_AFTER_PROPERTY)
            xbmcgui.Dialog().notification('Playback', 'The next episode will play',
                                          xbmcgui.NOTIFICATION_INFO, 2500)
        else:
            self.home.setProperty(STOP_AFTER_PROPERTY, key)
            xbmcgui.Dialog().notification('Playback', 'Stops after this episode',
                                          xbmcgui.NOTIFICATION_INFO, 2500)

    def _sleep_timer(self):
        minutes = [15, 30, 60, 90]
        labels = ['{} minutes'.format(m) for m in minutes]
        if self.home.getProperty(SLEEP_PROPERTY):
            labels.append('Off')
        from resources.lib import ui
        choice = ui.select('Sleep timer', [{'label': x} for x in labels], layout='side', away=True)
        if choice < 0:
            return
        xbmc.executebuiltin('CancelAlarm({},true)'.format(SLEEP_ALARM))
        if choice >= len(minutes):
            self.home.clearProperty(SLEEP_PROPERTY)
            xbmcgui.Dialog().notification('Sleep timer', 'Off', xbmcgui.NOTIFICATION_INFO, 2500)
            return
        mins = minutes[choice]
        xbmc.executebuiltin('AlarmClock({},PlayerControl(Stop),{},true)'.format(SLEEP_ALARM, mins))
        until = time.strftime('%H:%M', time.localtime(time.time() + mins * 60))
        self.home.setProperty(SLEEP_PROPERTY, until)
        xbmcgui.Dialog().notification('Sleep timer', 'Stops at {}'.format(until),
                                      xbmcgui.NOTIFICATION_INFO, 2500)

    # ---- every second from the idle loop -----------------------------------

    def tick(self):
        """Stop after this episode: close the next-episode card as it opens
        (same as B on it), and forget the choice with the next episode. The
        sleep timer runs on from one episode to the next: it ends when nothing
        has played for a while."""
        stop_after = self.home.getProperty(STOP_AFTER_PROPERTY)
        sleep = self.home.getProperty(SLEEP_PROPERTY)
        if not stop_after and not sleep:
            self.quiet_since = None
            return
        if not kstate.has_video():
            self.quiet_since = self.quiet_since or time.time()
            quiet = time.time() - self.quiet_since
            if stop_after and quiet > AFTER_EPISODE:
                self.home.clearProperty(STOP_AFTER_PROPERTY)
            if sleep and quiet > BETWEEN_EPISODES:
                xbmc.executebuiltin('CancelAlarm({},true)'.format(SLEEP_ALARM))
                self.home.clearProperty(SLEEP_PROPERTY)
            return
        self.quiet_since = None
        if not stop_after:
            return
        now = self._now()
        if now and now['episode'] and self._episode_key(now) != stop_after:
            self.home.clearProperty(STOP_AFTER_PROPERTY)     # another episode: a new choice
            return
        if xbmc.getCondVisibility('Window.IsActive({})'.format(NEXT_CARD)):
            self.log('Playback menu: stop after this episode; closing the next-episode card.')
            xbmc.executebuiltin('Action(Back)')
