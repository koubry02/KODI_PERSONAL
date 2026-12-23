# -*- coding: utf-8 -*-
# KODI_PERSONAL build: what Kodi is doing, asked the cheap way (2026-12-23).
#
# xbmc.getCondVisibility makes Kodi's drawing thread stop and wait for the
# add-on (CApplication::LockFrameMoveGuard): 15 to 25 ms for us, and a pause of
# 2 ms or more in the picture, growing when many come in a row. The calls below
# read the same values without that. Use them for everything that repeats or
# runs on a button press; keep getCondVisibility for the rare rest.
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
