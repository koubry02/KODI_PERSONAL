# -*- coding: utf-8 -*-
# KODI_PERSONAL build: the page behind the word at the top right of Home
# (resources/lib/updates.py): what an update brings, and what it is doing.
# RunScript, not part of the service: the service is replaced by the update.
import time

import xbmc
import xbmcgui

from resources.lib import ui, updates, updating

LIMIT, AGAIN = 150, 45  # seconds before it gives up, and before it asks again


def news_rows(news):
    return [{'label': title, 'line': '', 'detail': more} for title, more in news]


def install(version):
    """Under one screen from here to the new Home. The service is replaced on the
    way; the new one takes the screen over (LaterPass, full_pass)."""
    monitor, started = xbmc.Monitor(), time.time()
    updating.show(1)
    _allow(True)        # and off again by the new service, when it starts
    xbmc.executebuiltin('UpdateAddonRepos')
    if monitor.waitForAbort(4):
        return
    updating.show(2, first=False)
    asked = time.time()
    while True:
        try:
            if updates.numbers(updates.installed()[0]) >= updates.numbers(version):
                break
        except RuntimeError:        # switched off for the moment it is replaced
            pass
        if monitor.waitForAbort(1):
            return
        if time.time() - asked > AGAIN:         # the first answer can be an old copy
            asked = time.time()
            xbmc.executebuiltin('UpdateAddonRepos')
        if time.time() - started > LIMIT:
            updating.hide()
            _allow(False)
            xbmcgui.Dialog().notification('Update', 'It did not come through. Try again later',
                                          xbmcgui.NOTIFICATION_INFO, 5000, False)
            return
    monitor.waitForAbort(1.5)
    if updating.shown():            # hidden with B: it waits until nobody uses Kodi
        updating.show(3, first=False)
        xbmcgui.Window(10000).setProperty('kodipersonal.update_now', '1')


def _allow(on):
    """Kodi's own switch: 0 installs what is new, 2 leaves everything alone (the
    rest is held by resources/lib/freeze.py)."""
    import json
    xbmc.executeJSONRPC(json.dumps({
        'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.SetSettingValue',
        'params': {'setting': 'general.addonupdates', 'value': 0 if on else 2}}))


def main():
    home = xbmcgui.Window(10000)
    if home.getProperty('kodipersonal.update_page') == '1':
        return
    home.setProperty('kodipersonal.update_page', '1')
    try:
        here, news = updates.installed()
        state = home.getProperty('kodipersonal.pass')
        if state == 'waiting':
            if ui.select('Update ' + here, [{'label': 'Finish now', 'detail': 'The screen goes dark for a moment. '
                                             'Otherwise it happens when nobody uses Kodi.'}] + news_rows(news)) == 0:
                home.setProperty('kodipersonal.update_now', '1')
            return
        if home.getProperty('KP.Update') == 'Update ready':
            version, fresh = updates.offered()
            if updates.numbers(version) > updates.numbers(here):
                now = home.getProperty('kodipersonal.update_wait') != '1'
                first = {'label': 'Install now', 'detail': 'Takes about a minute'} if now else {
                    'label': 'Close Kodi', 'detail': 'Open it again after that, then this page installs it. '
                                                     'Something was added since the last start.'}
                if ui.select('Update ' + version, [first] + news_rows(fresh)) == 0:
                    if now:
                        install(version)
                    else:
                        xbmc.executebuiltin('Quit')
                return
        ui.select('What\u2019s new in ' + here, news_rows(news) or [{'label': 'Everything is up to date'}],
                  hints=[('b', 'Back')])
        home.setProperty('kodipersonal.update_seen', here)
    finally:
        home.clearProperty('kodipersonal.update_page')


if __name__ == '__main__':
    main()
