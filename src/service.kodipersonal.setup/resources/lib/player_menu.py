# -*- coding: utf-8 -*-
# KODI_PERSONAL build: the playback menu (Menu button while watching).
#
# One short list, only what makes sense for what is playing:
#   Change source           movies and episodes from the sources add-on: the
#                           source list for this title, best first (source rules)
#   Subtitles               Kodi's subtitle panel
#   Audio                   Kodi's audio panel
#   Stop after this episode episodes: no next-episode countdown, playback ends
#                           with this one (press again to undo)
#   Sleep timer             15, 30, 60 or 90 minutes, or Off when one is set
#
# Opened by the service idle loop (request 'player_menu' from keys.py), never
# from a monitor callback, so the dialog cannot block Kodi's notifications.

import json
from urllib.parse import urlencode

import xbmc
import xbmcgui

JACKTOOK = 'plugin://plugin.video.jacktook/'
SLEEP_ALARM = 'kodipersonal_sleep'
STOP_AFTER_PROPERTY = 'kodipersonal.stop_after'
SLEEP_PROPERTY = 'kodipersonal.sleep_until'
# The sources add-on's next-episode card (its window file name).
NEXT_CARD = 'playing_next.xml'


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

    # ---- what is playing ----------------------------------------------------

    def _now(self):
        """Describe what is playing, or None for nothing / Live TV."""
        if not xbmc.getCondVisibility('Player.HasVideo'):
            return None
        if xbmc.getCondVisibility('VideoPlayer.Content(livetv)') or \
                xbmc.getCondVisibility('PVR.IsPlayingTV'):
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
            entries.append(('source', 'Change source', 'Pick another copy of this {}'.format(
                'episode' if now['episode'] else 'movie')))
        entries.append(('subtitles', 'Subtitles', 'Language, size, timing'))
        entries.append(('audio', 'Audio', 'Track and language'))
        if now['episode']:
            on = self.home.getProperty(STOP_AFTER_PROPERTY) == self._episode_key(now)
            entries.append(('stopafter', 'Stop after this episode',
                            'On: no next episode' if on else 'Off'))
        sleep = self.home.getProperty(SLEEP_PROPERTY)
        entries.append(('sleep', 'Sleep timer', 'Stops at {}'.format(sleep) if sleep else 'Off'))
        if now['youtube']:
            entries.append(('listen', 'Listen only', 'On: next videos play as audio' if self._listen_on()
                            else 'Off: video and sound'))
        entries.append(('screenoff', 'Screen off', 'Keeps playing; any button wakes the screen'))
        from resources.lib import ui
        rows = [{'label': label, 'line': label2} for _key, label, label2 in entries]
        choice = ui.select('Playback', rows, subtitle=now['show'] or now['title'], layout='side',
                           hints=[('a', 'Select'), ('b', 'Back')])
        if choice < 0:
            return
        key = entries[choice][0]
        self.log('Playback menu: {}'.format(key))
        if key == 'source':
            self._change_source(now)
        elif key == 'subtitles':
            xbmc.executebuiltin('ActivateWindow(osdsubtitlesettings)')
        elif key == 'audio':
            xbmc.executebuiltin('ActivateWindow(osdaudiosettings)')
        elif key == 'stopafter':
            self._toggle_stop_after(now)
        elif key == 'sleep':
            self._sleep_timer()
        elif key == 'listen':
            self._toggle_listen()
        elif key == 'screenoff':
            from resources.lib import ui
            ui.screen_off(now['show'] or now['title'])

    # ---- actions ------------------------------------------------------------

    def _change_source(self, now):
        params = {'rescrape': 'True', 'force_select': 'True', 'ids': json.dumps(now['ids'])}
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
        # The list opens over the picture; picking a source replaces what plays,
        # B on the list keeps watching.
        xbmc.executebuiltin('PlayMedia({})'.format(url))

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
        choice = xbmcgui.Dialog().select('Sleep timer', labels)
        if choice < 0:
            return
        xbmc.executebuiltin('CancelAlarm({},true)'.format(SLEEP_ALARM))
        if choice >= len(minutes):
            self.home.clearProperty(SLEEP_PROPERTY)
            xbmcgui.Dialog().notification('Sleep timer', 'Off', xbmcgui.NOTIFICATION_INFO, 2500)
            return
        mins = minutes[choice]
        xbmc.executebuiltin('AlarmClock({},PlayerControl(Stop),{},true)'.format(SLEEP_ALARM, mins))
        import time
        until = time.strftime('%H:%M', time.localtime(time.time() + mins * 60))
        self.home.setProperty(SLEEP_PROPERTY, until)
        xbmcgui.Dialog().notification('Sleep timer', 'Stops at {}'.format(until),
                                      xbmcgui.NOTIFICATION_INFO, 2500)

    # ---- every second from the idle loop -----------------------------------

    def tick(self):
        """Stop after this episode: close the next-episode card as it opens
        (same as B on it), and forget the choice once nothing plays. The sleep
        label clears itself when playback stops."""
        stop_after = self.home.getProperty(STOP_AFTER_PROPERTY)
        playing = xbmc.getCondVisibility('Player.HasVideo')
        if self.home.getProperty(SLEEP_PROPERTY) and not playing:
            xbmc.executebuiltin('CancelAlarm({},true)'.format(SLEEP_ALARM))
            self.home.clearProperty(SLEEP_PROPERTY)
        if not stop_after:
            return
        if not playing:
            self.home.clearProperty(STOP_AFTER_PROPERTY)
            return
        if xbmc.getCondVisibility('Window.IsActive({})'.format(NEXT_CARD)):
            self.log('Playback menu: stop after this episode; closing the next-episode card.')
            xbmc.executebuiltin('Action(Back)')
