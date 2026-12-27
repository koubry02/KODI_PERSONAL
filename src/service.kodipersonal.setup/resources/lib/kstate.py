# -*- coding: utf-8 -*-
# KODI_PERSONAL build: what Kodi is doing, asked the cheap way (2026-12-23).
#
# xbmc.getCondVisibility makes Kodi's drawing thread stop and wait for the
# add-on (CApplication::LockFrameMoveGuard): 15 to 25 ms for us, and a pause of
# 2 ms or more in the picture, growing when many come in a row. The calls below
# read the same values without that. Use them for everything that repeats or
# runs on a button press; keep getCondVisibility for the rare rest.
import time

import xbmc
import xbmcgui

NO_DIALOG = (0, 9999)
HOME, FULLSCREEN_VIDEO, FULLSCREEN_LIVETV, MOVIE_INFO = 10000, 12005, 10800, 12003
_PLAYER = []


def _player():
    if not _PLAYER:
        _PLAYER.append(xbmc.Player())
    return _PLAYER[0]


def has_media():
    """Player.HasMedia"""
    return bool(_player().isPlaying())


def has_video():
    """Player.HasVideo"""
    return bool(_player().isPlayingVideo())


def live_tv():
    """PVR.IsPlayingTV, VideoPlayer.Content(livetv)"""
    return bool(xbmc.getInfoLabel('VideoPlayer.ChannelName'))


def window():
    return xbmcgui.getCurrentWindowId()


def on_home():
    """Window.IsActive(home)"""
    return window() == HOME


def fullscreen_video():
    """Window.IsActive(fullscreenvideo)"""
    return window() == FULLSCREEN_VIDEO


def dialog_open():
    """System.HasActiveModalDialog"""
    return xbmcgui.getCurrentWindowDialogId() not in NO_DIALOG


def items(container):
    """How many items a list holds (0 when it is not there)."""
    try:
        return int(xbmc.getInfoLabel('Container({}).NumItems'.format(container)) or 0)
    except ValueError:
        return 0


def write_settings():
    """Kodi's settings to disk, now. Kodi itself does it on a clean exit only,
    which an Xbox rarely gives it; any skin setting makes it write them all."""
    xbmc.executebuiltin('Skin.SetBool(KodiPersonal.Saved)')


class Quiet(object):
    """Says when something over the film can close by itself: play was pressed
    after a pause, or no button for WAIT seconds. KEY: what is selected; it
    also counts as a button, for remotes in an app, which Kodi's own idle time
    does not notice."""

    def __init__(self, wait, resumed=1.0):
        self.wait, self.after = wait, resumed
        self.reset()

    def reset(self):
        self.paused, self.resumed, self.key, self.since = False, 0.0, None, 0.0

    def due(self, key):
        """The reason to close, or ''."""
        now = time.time()
        if key != self.key:
            self.key, self.since = key, now
        if xbmc.getCondVisibility('Player.Paused'):
            self.paused, self.resumed = True, 0.0
            return ''
        if self.paused:
            self.paused, self.resumed = False, now
        if xbmc.getCondVisibility('Player.Seeking | Player.Caching'):
            return ''
        if self.resumed and now - self.resumed >= self.after:
            return 'play was pressed'
        if min(xbmc.getGlobalIdleTime(), now - self.since) >= self.wait:
            return 'no button for a while'
        return ''
