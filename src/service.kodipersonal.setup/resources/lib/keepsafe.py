# -*- coding: utf-8 -*-
# KODI_PERSONAL build: a last good copy of the settings that matter (2026-12-23).
#
# Kodi writes an add-on's settings straight over the old file. When the console
# closes the app in that moment the file is cut short, and from then on Kodi can
# neither read nor save it: the sign-ins of that add-on are gone, and every new
# one is gone again at the next start. At each start the service copies every
# good file, and puts the copy back when a file turns out to be cut short.
# The copies hold sign-ins: they stay on this console, next to the originals.
import os
import time
import xml.etree.ElementTree as ET

import xbmcvfs

from resources.lib import files as disk

OWN = 'service.kodipersonal.setup'
ADDONS = (OWN, 'plugin.video.themoviedb.helper', 'script.module.tmdbhelper.sync.trakt',
          'plugin.video.jacktook', 'plugin.video.youtube', 'service.subtitles.a4ksubtitles')


def _read(path):
    try:
        with open(path, 'rb') as fh:
            return fh.read()
    except OSError:
        return None


def good(data):
    try:
        return ET.fromstring(data).tag == 'settings'
    except (ET.ParseError, TypeError, ValueError):
        return False


def check(log, root=None, pause=0.5):
    """Returns the add-ons whose settings had to be put right."""
    root = root or xbmcvfs.translatePath('special://profile/addon_data/')
    kept = os.path.join(root, OWN, 'kept')
    mended = []
    for addon in ADDONS:
        path, copy = os.path.join(root, addon, 'settings.xml'), os.path.join(kept, addon + '.xml')
        try:
            data = _read(path)
            if data is None:
                continue                        # never set up, or removed on purpose
            if not good(data):
                time.sleep(pause)               # perhaps it is being written right now
                data = _read(path)
            if data is not None and good(data):
                if data != _read(copy):
                    os.makedirs(kept, exist_ok=True)
                    disk.write(copy, data)
                continue
            old = _read(copy)
            if old and good(old):
                disk.write(path, old)
                log('Settings: {} was cut short; the last good copy is back.'.format(addon))
            else:
                os.remove(path)
                log('Settings: {} was cut short and there is no copy; it starts anew.'.format(addon))
            mended.append(addon)
        except Exception as exc:
            log('Settings: {} could not be checked: {}'.format(addon, exc))
    return mended
