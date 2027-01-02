# -*- coding: utf-8 -*-
# KODI_PERSONAL build: draws a saved row as fast as Kodi allows (2026-12-22).
#
# Kodi starts a new Python for every row, so the time goes into imports, not into
# the cards. The service (rows.py) keeps a prepared copy of each row next to it:
# every text and value worked out, in Python's own binary form. This file only
# hands it over. Keep it free of imports: json, urllib and os are too slow here.
# No usable copy (first time, new version): rows.py draws and makes one.
import marshal
import time

import xbmc
import xbmcgui
import xbmcplugin
import xbmcvfs

FORMAT = 3
END = b'#KP'            # a copy cut short by a power cut lacks it; never read such a one
FOLDER = 'special://profile/addon_data/service.kodipersonal.setup/rows/'


def card(record, li=None):
    """(path, list item, is folder) from (path, label, properties, art, calls, is folder)."""
    path, label, props, art, calls, is_folder = record
    if li is None:
        li = xbmcgui.ListItem(label, offscreen=True)
    li.setProperties(props)
    li.setArt(art)
    tag = li.getVideoInfoTag()
    for name, values in calls:
        getattr(tag, name)(*values)
    return path, li, is_folder


def show(handle, row_id, reload_stamp=''):
    """True when the prepared copy was there and is drawn."""
    try:
        with open(xbmcvfs.translatePath(FOLDER) + row_id + '.ready', 'rb') as fh:
            data = fh.read()
        if not data.endswith(END):
            return False
        ready = marshal.loads(data)
        if ready['format'] != FORMAT:
            return False
        items = [card(r) for r in ready['records']]
    except Exception:
        return False
    for key, value in ready.get('params', {}).items():
        xbmcplugin.setProperty(handle, key, value)
    if 'category' in ready:
        xbmcplugin.setPluginCategory(handle, ready['category'])
    xbmcplugin.setContent(handle, ready['content'])
    xbmcplugin.addDirectoryItems(handle, items, len(items))
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)
    if 'params' in ready:
        return True                     # a page: season.Shelf decides
    if (not 0 <= time.time() - ready['time'] < ready['ttl']
            or ready['day'] != time.strftime('%Y%m%d')      # "Tomorrow" is another day now
            or (ready['trakt'] and reload_stamp and ready['reload'] != reload_stamp)):
        xbmc.executebuiltin('NotifyAll(service.kodipersonal.setup,row.{})'.format(row_id))
    return True
