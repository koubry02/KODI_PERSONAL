# -*- coding: utf-8 -*-
# KODI_PERSONAL build: the screensaver (owner's log, 2026-12-23). Apple closed the
# door its aerial videos came through, so Aerial showed a black screen and tried
# the next of a hundred videos every second. This one shows the big pictures of
# the titles on the tabs instead: dark enough for the night, already on the box,
# and light on the console. After half an hour only a faint clock is left.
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
PICTURES_FOR = 30 * 60  # then only the clock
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
        show, started, layer, turn = titles(), time.time(), 'b', 0
        while show and time.time() - started < PICTURES_FOR:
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
