# -*- coding: utf-8 -*-
# KODI_PERSONAL build: the page behind the word at the top right of Home
# (resources/lib/updates.py): what an update brings, and what it is doing.
# RunScript, not part of the service: the service is replaced by the update.
import threading
import time

import xbmc
import xbmcgui

from resources.lib import ui, updates

LIMIT = 150             # seconds before it says that it takes longer


def news_rows(news):
    return [{'label': title, 'line': '', 'detail': more} for title, more in news]


class _Steps(ui._ListWindow):
    """The steps, each with its mark; nothing to pick."""
    def mark(self, place, state, value):
        try:
            item = self.list.getListItem(place)
            item.setProperties({'icon': ui.status_icon(state), 'status': state, 'value': value})
        except Exception:
            pass

    def onClick(self, control_id):
        pass


def install(version):
    home = xbmcgui.Window(10000)
    window = _Steps('kp_list.xml', ui.ADDON_PATH, 'Default', '1080i', spec={
        'title': 'Updating to ' + version, 'layout': 'page', 'hints': [('b', 'Hide')], 'rows': [
            {'label': 'Look for it', 'status': 'attention', 'value': 'Now'},
            {'label': 'Download and install', 'status': 'todo'},
            {'label': 'Put it in place', 'status': 'todo', 'detail': 'The screen goes dark for a moment'}]})

    def work():
        monitor, started, told = xbmc.Monitor(), time.time(), False
        xbmc.executebuiltin('UpdateAddonRepos')
        if monitor.waitForAbort(4):
            return
        window.mark(0, 'ready', 'Done')
        window.mark(1, 'attention', 'Now')
        while True:
            try:
                if updates.numbers(updates.installed()[0]) >= updates.numbers(version):
                    break
            except RuntimeError:        # switched off for the moment it is replaced
                pass
            if monitor.waitForAbort(1):
                return
            if time.time() - started > LIMIT and not told:
                told = True
                window.mark(1, 'attention', 'Takes longer, it goes on by itself')
        window.mark(1, 'ready', 'Done')
        window.mark(2, 'attention', 'Now')
        monitor.waitForAbort(1.5)
        window.close()
        home.setProperty('kodipersonal.update_now', '1')        # LaterPass need not wait
    thread = threading.Thread(target=work)
    thread.daemon = True
    thread.start()
    ui.run_modal(window)
    thread.join()


def _installs():
    """Kodi installs updates by itself in this session (resources/lib/freeze.py
    keeps it on telling only while it does not know yet what must stay)."""
    import json
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue',
            'params': {'setting': 'general.addonupdates'}})))['result']['value'] == 0
    except Exception:
        return True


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
                now = _installs()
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
