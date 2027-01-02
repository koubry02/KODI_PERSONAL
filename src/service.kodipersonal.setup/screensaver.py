# -*- coding: utf-8 -*-
# KODI_PERSONAL build: the screensaver. Options > Screen saver says which:
#   aerials  views from the air, from the disk (resources/lib/aerials.py)
#   titles   the big pictures of the titles on the tabs, dark enough for the night;
#            also as long as no view is there, and over a film that is paused
#   clock    only that
# It goes round until somebody wants the TV, or for the hours chosen there; then only
# a faint clock is left.
import json
import os
import random
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ADDON_PATH = xbmcaddon.Addon('service.kodipersonal.setup').getAddonInfo('path')
ROWS = 'special://profile/addon_data/service.kodipersonal.setup/rows/'
EACH = 18               # seconds a picture stays
MOST = 60


def titles():
    """[(name, picture, logo)] of what is in the rows, mixed, each title once."""
    folder, found = xbmcvfs.translatePath(ROWS), {}
    try:
        names = [n for n in os.listdir(folder) if n.endswith('.json')]
    except OSError:
        names = []
    for name in names:
        try:
            with open(os.path.join(folder, name), 'r', encoding='utf-8') as fh:
                files = json.load(fh).get('files') or []
        except Exception:
            continue
        for f in files:
            art = f.get('art') or {}
            picture = art.get('tvshow.fanart') or art.get('fanart')
            title = f.get('showtitle') or f.get('title') or f.get('label')
            if picture and title:
                found.setdefault(title, (title, picture, art.get('tvshow.clearlogo') or art.get('clearlogo') or ''))
    out = list(found.values())
    random.shuffle(out)
    return out[:MOST]


class _Monitor(xbmc.Monitor):
    awake = False

    def onScreensaverDeactivated(self):
        self.awake = True


class _Window(xbmcgui.WindowXMLDialog):
    closed = False

    def onAction(self, action):
        self.closed = True

    def onClick(self, control_id):
        self.closed = True


def main():
    monitor = _Monitor()
    style = xbmcaddon.Addon('service.kodipersonal.setup').getSetting('screen_saver') or 'aerials'
    home = xbmcgui.Window(10000)
    if home.getProperty('kodipersonal.aerial'):
        return                                  # they rest, on black with the clock
    if style == 'aerials' and not xbmc.Player().isPlaying() and home.getProperty('kodipersonal.aerials') == '1':
        # The service flies: Kodi ends a screen saver when a video plays, and stops
        # its script a little later.
        xbmc.executebuiltin('NotifyAll(service.kodipersonal.setup,aerials)')
        return
    window = _Window('kp_screensaver.xml', ADDON_PATH, 'Default', '1080i')
    window.show()

    def wait(seconds):
        """True when it is over."""
        end = time.time() + seconds
        while time.time() < end:
            if window.closed or monitor.awake or monitor.waitForAbort(0.1):
                return True
        return window.closed or monitor.awake

    try:
        show, started, layer, turn = [] if style == 'clock' else titles(), time.time(), 'b', 0
        hours = xbmcaddon.Addon('service.kodipersonal.setup').getSetting('screen_saver_hours') or '0'
        last = int(hours) * 3600 if hours.isdigit() else 0
        while show and (not last or time.time() - started < last):
            title, picture, logo = show[turn % len(show)]
            for url in (picture, logo):
                if url.startswith('image://http'):
                    xbmcvfs.File(url).close()       # into Kodi's cache, so it fades in whole
                if wait(0):
                    return
            layer = 'a' if layer == 'b' else 'b'
            window.setProperty(layer + '.move', '')
            window.setProperty(layer, picture)
            if wait(0.8):
                return
            side = str(turn % 2)
            window.setProperty('title' + side, '' if logo else title)
            window.setProperty('logo' + side, logo)
            window.setProperty('side', side)
            window.setProperty(layer + '.move', '1')
            window.setProperty('on', layer)
            if wait(EACH):
                return
            turn += 1
        while True:
            turn += 1
            side = str(turn % 2)
            for key in ('on', 'title' + side, 'logo' + side):
                window.setProperty(key, '')
            window.setProperty('side', side)
            if wait(60):
                return
    finally:
        window.close()
        del window


if __name__ == '__main__':
    main()
