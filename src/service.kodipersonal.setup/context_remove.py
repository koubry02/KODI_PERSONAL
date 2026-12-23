# -*- coding: utf-8 -*-
# KODI_PERSONAL build: "Remove from Continue Watching" on X (owner, 2026-12-23).
# The service does it (resources/lib/watching.py): it keeps the row.
import xbmc
import xbmcgui


def main():
    path = xbmc.getInfoLabel('ListItem.FileNameAndPath') or xbmc.getInfoLabel('ListItem.FolderPath')
    parts = dict(p.partition('=')[::2] for p in path.partition('?')[2].split('&'))
    tmdb = parts.get('tmdb_id', '')
    if tmdb.isdigit():
        key = '{}:{}'.format('movie' if parts.get('tmdb_type') == 'movie' else 'show', tmdb)
        xbmcgui.Window(10000).setProperty('KP.Remove', key)
        xbmc.executebuiltin('NotifyAll(service.kodipersonal.setup,watching_remove)')


if __name__ == '__main__':
    main()
