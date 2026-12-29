# -*- coding: utf-8 -*-
"""Buttons whose meaning depends on what is playing (docs/ai/CONTROLS.md).

The keymap (resources/config/keymap.xml) sends these with
NotifyAll(service.kodipersonal.setup,key.NAME). ServiceMonitor.onNotification
calls handle() straight away, so there is no wait for the idle loop.
"""

import time

import xbmc
import xbmcgui

from resources.lib import kstate
from resources.lib.note import note

SEARCH_WINDOW = 'ActivateWindow(1105)'   # Arctic Fuse 3 search (Custom_1105_Search.xml)
# Y in YouTube and Live TV searches there; everywhere else the search above
# (films, series and people while typing, resources/lib/quicksearch.py).
SCOPED_SEARCH = {
    11104: 'youtube_search',   # our search with filters (resources/lib/youtube_search.py)
    11106: 'ActivateWindow(tvsearch)',
}


STOP_SECONDS = 3.0      # B twice within this time stops playback


def _in_fullscreen():
    return (kstate.fullscreen_video()
            or (kstate.window() == kstate.FULLSCREEN_LIVETV))


def background_playing():
    """Something plays while the user browses (the mini player is showing)."""
    return kstate.has_media() and not _in_fullscreen()


def _stop_with_notice(log):
    title = (xbmc.getInfoLabel('VideoPlayer.TVShowTitle')
             or xbmc.getInfoLabel('Player.Title') or 'It')
    position = xbmc.getInfoLabel('Player.Time')
    xbmc.executebuiltin('PlayerControl(Stop)')
    log('Keys: View stopped background playback ({}).'.format(title))
    message = '{} is in Continue Watching'.format(title)
    if position:
        message += ', at {}'.format(position)
    note('Stopped', message, 'stop', 4000)


def _go_home():
    home = xbmcgui.Window(10000)
    if home.getProperty('KP.Top'):
        home.clearProperty('KP.Top')
    if kstate.dialog_open():
        xbmc.executebuiltin('Dialog.Close(all,true)')
    if not kstate.on_home():
        xbmc.executebuiltin('ActivateWindow(home)', True)
    xbmc.executebuiltin('SetFocus(300)')


def tab_windows():
    """Kodi window ids of the main tabs in menu order (resources/menu/slots.json).
    'home' is Home (10000); skin custom windows add 10000 to their id."""
    import json
    import os
    import xbmcvfs
    import xbmcaddon
    path = os.path.join(xbmcvfs.translatePath(
        xbmcaddon.Addon('service.kodipersonal.setup').getAddonInfo('path')),
        'resources', 'menu', 'slots.json')
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            slots = json.load(fh).get('active_slots', [])
    except Exception:
        return [10000]
    from resources.lib import tabs
    away = tabs.hidden()
    ids = []
    for entry in slots:
        slot = str(entry.get('slot', ''))
        if slot in away:
            continue
        if slot == 'home':
            ids.append(10000)
        elif slot.isdigit():
            ids.append(10000 + int(slot))
    return ids or [10000]


def _switch_tab(step, log):
    windows = tab_windows()
    current = xbmcgui.getCurrentWindowId()
    from resources.lib.hints import blocking_dialog
    if current not in windows or blocking_dialog():
        xbmc.executebuiltin('Action(ScrollUp)' if step < 0 else 'Action(ScrollDown)')
        return
    target = windows.index(current) + step
    if 0 <= target < len(windows):
        wid = windows[target]
        xbmc.executebuiltin('ActivateWindow(home)' if wid == 10000
                            else 'ReplaceWindow({})'.format(wid - 10000))


def handle(name, addon_id, log):
    """Run the action for key NAME. Returns True when NAME was a key, or the
    name of a request for the service idle loop (str)."""
    if xbmcgui.Window(10000).getProperty('kodipersonal.buttontest') == 'true':
        return True   # the button test page is open: buttons only get ticked off
    playing_behind = background_playing()
    try:  # every press we handle gets a visible reaction on the button bar
        from resources.lib import hints
        hints.flash({'menu': 'menu', 'playermenu': 'menu', 'more': 'x'}.get(name, name))
    except Exception:
        pass
    if name in ('y', 'more', 'menu', 'playermenu') and xbmcgui.getCurrentWindowDialogId() >= 13000:
        # One of our menus is open. Menu closes it again; the others wait, or a
        # second menu came up behind it or right after it.
        if name in ('menu', 'playermenu'):
            xbmc.executebuiltin('Action(Back)')
        return True
    if not kstate.has_media():      # Kodi has no sound for these: they are ours
        heard = {'y': 'select', 'more': 'menu', 'menu': 'menu', 'view': 'back',
                 'tabprev': 'left', 'tabnext': 'right'}.get(name)
        if heard:
            from resources.lib import sounds
            sounds.play(heard)
    if name == 'y':
        # Y: back to what is playing, otherwise search.
        target = SCOPED_SEARCH.get(xbmcgui.getCurrentWindowId(), SEARCH_WINDOW)
        if playing_behind:
            xbmc.executebuiltin('Action(FullScreen)')
        elif target == 'youtube_search':
            return 'youtube_search'   # runs in the service idle loop (it opens dialogs)
        else:
            xbmc.executebuiltin(target)
    elif name == 'view':
        # View (two squares) is the Home button (owner, 2026-12-23): For You, on
        # the tabs, from anywhere; a film goes on in the corner. Pressed on Home
        # while something plays there: stop it.
        if playing_behind and kstate.on_home() and not kstate.dialog_open():
            _stop_with_notice(log)
        else:
            _go_home()
    elif name == 'play':
        # Play/Pause: pause or resume what is playing, otherwise play the selected title.
        if kstate.has_media():
            xbmc.executebuiltin('PlayerControl(Play)')
        else:
            xbmc.executebuiltin('Action(Play)')
    elif name in ('tabprev', 'tabnext'):
        # LB / RB: previous / next main tab, in menu order; lists elsewhere scroll.
        _switch_tab(-1 if name == 'tabprev' else 1, log)
    elif name == 'playerback':
        # B while watching: ask first, a second press within three seconds stops.
        if not kstate.has_media():
            return True
        home = xbmcgui.Window(10000)
        if home.getProperty('kodipersonal.trailer'):
            home.setProperty('kodipersonal.trailer', 'stop')    # trailer.py stops it, behind the start screen
            return True
        try:
            asked = float(home.getProperty('kodipersonal.stop_asked') or 0)
        except ValueError:
            asked = 0
        if 0 <= time.time() - asked < STOP_SECONDS:
            home.clearProperty('kodipersonal.stop_asked')
            xbmc.executebuiltin('PlayerControl(Stop)')
        else:
            home.setProperty('kodipersonal.stop_asked', str(time.time()))
            note('Press B again to stop', 'Your place is saved', 'stop', int(STOP_SECONDS * 1000))
    elif name == 'playermenu':
        # Menu while watching: the playback menu (Change source, Subtitles,
        # Audio, Stop after this episode, Sleep timer), run by the idle loop.
        return 'player_menu'
    elif name == 'more':
        # X: a short menu for films and episodes, Kodi's own for everything else.
        if _in_fullscreen() or xbmcgui.getCurrentWindowDialogId() == 12901:
            return 'player_subtitles'           # the player's controls are open
        return 'card_menu'
    elif name == 'menu':
        # Menu: the Options menu, same as the sliders icon in the top bar; over
        # the player's controls the playback menu.
        return 'player_menu' if xbmcgui.getCurrentWindowDialogId() == 12901 else 'options.menu'
    else:
        return False
    return True
