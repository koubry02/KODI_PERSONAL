# -*- coding: utf-8 -*-
# KODI_PERSONAL build: one calm screen while an update is put in place (owner,
# 2026-12-28: "kodi dont updates gracefully with a proper screen").
#
# The moon of the start screen, "Updating Lune", one line and a thin bar. It is
# part of the skin's own start screen (service.py, AF3_LOADING_CONTROLS), because
# that one is there before and after the skin loads again, and it is switched by
# skin settings, because Home's properties do not outlive that. The window below
# it takes the buttons: B hides the screen, the update goes on.
#
# It can not stay: the service takes it away when it is done and when it starts,
# and the skin itself after four minutes.
import time

import xbmc
import xbmcgui

from resources.lib import kstate

SETTING, TEXT, STEP = 'KP.Updating', 'KP.UpdateText', 'KP.UpdateStep'
STEPS = {1: 'Looking for it', 2: 'Downloading', 3: 'Putting it in place', 4: 'Almost there'}
WINDOW = 1196           # resources/skinassets/1080i/Custom_1196_KP_Updating.xml
LOADED = 'kodipersonal.loading'
SPLASH = 11198          # AF3's start screen; Kodi adds 10000
REBUILT = 'Shortcuts.RebuildDateTime'
_BUILD = 'special://skin/shortcuts/skinvariables-build-templates.json'


def shown():
    return bool(xbmc.getCondVisibility('Skin.HasSetting({})'.format(SETTING)))


def show(step=3, first=True):
    """FIRST: bring it up. Otherwise only move on, if it was not hidden with B."""
    if kstate.has_media():
        return
    if not first and not shown():
        return
    xbmc.executebuiltin('Skin.SetString({},{})'.format(TEXT, STEPS[step]))
    xbmc.executebuiltin('Skin.SetString({},{})'.format(STEP, step))
    if first and not shown():
        xbmc.executebuiltin('Skin.SetBool({})'.format(SETTING))
        # Only a skin that has our window (it comes with the first skin load).
        if xbmc.getCondVisibility('Skin.HasSetting(KP.HasUpdating)'):
            xbmc.executebuiltin('ActivateWindow({})'.format(WINDOW))


def hide():
    let_go(True)
    if shown():
        xbmc.executebuiltin('Skin.Reset({})'.format(SETTING))


def let_go(now=False):
    """Close the window that takes the buttons. The skin takes the picture away by
    itself after four minutes, and that window stayed: every press made its sound
    and did nothing (owner, 2027-01-02)."""
    if xbmc.getCondVisibility('Window.IsActive({})'.format(WINDOW)) and (now or not shown()):
        xbmc.executebuiltin('Dialog.Close({},true)'.format(WINDOW))


def expect_reload():
    """Before something that loads the skin again; wait_for_reload() then knows."""
    try:
        xbmcgui.Window(SPLASH).setProperty(LOADED, '1')     # goes with the skin's own windows
    except RuntimeError:                    # no such window in this skin version
        pass


def _still_old():
    try:
        return bool(xbmcgui.Window(SPLASH).getProperty(LOADED))
    except RuntimeError:                    # between the old skin and the new one
        return False


def build_menu():
    """Have the menu built, the way the skin's own editor asks for it: with a new
    time, which it compares when Home opens. Forced, it did not know, built the
    same menu again and loaded the skin a second time."""
    import xbmcvfs
    if not xbmcvfs.exists(_BUILD):          # another skin version
        xbmc.executebuiltin('RunScript(script.skinvariables,action=buildtemplate,force=1)')
        return
    xbmc.executebuiltin('Skin.SetString({},{})'.format(REBUILT, time.strftime('%Y-%m-%d_%H:%M:%S')))
    xbmc.executebuiltin('RunScript(script.skinvariables,"run_executebuiltin={}",use_rules)'.format(_BUILD))


def reload(build):
    """BUILD() makes Kodi load the skin again; under our screen."""
    show()
    expect_reload()
    build()


def wait_for_reload(monitor, limit=150, settle=20):
    """Until the skin is back and Home has its rows. False on shutdown."""
    until = time.time() + limit
    while _still_old() and time.time() < until:
        if monitor.waitForAbort(0.5):
            return False
    show(4, first=False)
    if shown() and xbmc.getCondVisibility('Skin.HasSetting(KP.HasUpdating)') and \
            not xbmc.getCondVisibility('Window.IsActive({})'.format(WINDOW)):
        xbmc.executebuiltin('ActivateWindow({})'.format(WINDOW))    # it went with the old skin; B needs it
    until = time.time() + settle
    if monitor.waitForAbort(4):             # the skin's own first steps
        return False
    while time.time() < until:
        try:
            if not xbmcgui.Window(SPLASH).getProperty('SplashIsVisible'):
                break
        except RuntimeError:                # no such window in this skin version
            break
        if monitor.waitForAbort(0.5):
            return False
    return True
