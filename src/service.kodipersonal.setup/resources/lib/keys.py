# -*- coding: utf-8 -*-
"""Buttons whose meaning depends on what is playing (docs/CONTROLS.md).

The keymap (resources/config/keymap.xml) sends these with
NotifyAll(service.kodipersonal.setup,key.NAME). ServiceMonitor.onNotification
calls handle() straight away, so there is no wait for the idle loop.
"""

import xbmc
import xbmcgui

SEARCH_WINDOW = 'ActivateWindow(1105)'   # Arctic Fuse 3 search (Custom_1105_Search.xml)


def _in_fullscreen():
    return (xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)')
            or xbmc.getCondVisibility('Window.IsActive(fullscreenlivetv)'))


def background_playing():
    """Something plays while the user browses (the mini player is showing)."""
    return bool(xbmc.getCondVisibility('Player.HasMedia')) and not _in_fullscreen()


def _stop_with_notice(log):
    title = (xbmc.getInfoLabel('VideoPlayer.TVShowTitle')
             or xbmc.getInfoLabel('Player.Title') or 'It')
    position = xbmc.getInfoLabel('Player.Time')
    xbmc.executebuiltin('PlayerControl(Stop)')
    log('Keys: View stopped background playback ({}).'.format(title))
    message = '{} is in Continue Watching'.format(title)
    if position:
        message += ', at {}'.format(position)
    xbmcgui.Dialog().notification('Stopped', message + '.', xbmcgui.NOTIFICATION_INFO, 4000)


def handle(name, addon_id, log):
    """Run the action for key NAME. Returns True when NAME was a key, or the
    name of a request for the service idle loop (str)."""
    if xbmcgui.Window(10000).getProperty('kodipersonal.buttontest') == 'true':
        return True   # the button test page is open: buttons only get ticked off
    playing_behind = background_playing()
    if name == 'y':
        # Y: back to what is playing, otherwise search.
        xbmc.executebuiltin('Action(FullScreen)' if playing_behind else SEARCH_WINDOW)
    elif name == 'view':
        # View: stop what plays behind the menus, otherwise start Aerial.
        if playing_behind:
            _stop_with_notice(log)
        elif not xbmc.getCondVisibility('Player.HasMedia'):
            xbmc.executebuiltin('ActivateScreensaver')
    elif name == 'play':
        # Play/Pause: pause or resume what is playing, otherwise play the selected title.
        if xbmc.getCondVisibility('Player.HasMedia'):
            xbmc.executebuiltin('PlayerControl(Play)')
        else:
            xbmc.executebuiltin('Action(Play)')
    elif name == 'menu':
        # Menu: Options. For now the setup page (opened by the service's idle loop).
        return 'open_setup'
    else:
        return False
    return True
