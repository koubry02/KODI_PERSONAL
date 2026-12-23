# -*- coding: utf-8 -*-
# KODI_PERSONAL build: "Choose source" in the context menu (X / More) of a
# movie or episode card. Opens the source list (same ranking, cached first)
# instead of auto-play (owner, 2026-12-01).
import json
import urllib.parse

import xbmc


def _info(key):
    return xbmc.getInfoLabel('ListItem.{}'.format(key))


def main():
    dbtype = _info('DBType')
    episode = dbtype == 'episode'
    tmdb = ((_info('UniqueID(tvshow.tmdb)') or _info('Property(tvshow.tmdb_id)')) if episode
            else '') or _info('UniqueID(tmdb)') or _info('Property(tmdb_id)')
    imdb = _info('UniqueID(imdb)') or _info('IMDBNumber') or _info('Property(imdb_id)')
    tvdb = _info('UniqueID(tvdb)') or _info('Property(tvdb_id)')
    params = {
        'action': 'search',
        'mode': 'tv' if episode else 'movies',
        'rescrape': 'True',
        'force_select': 'True',
        'query': _info('TVShowTitle') if episode else _info('Title'),
        'ids': json.dumps({'tmdb_id': tmdb, 'tvdb_id': tvdb, 'imdb_id': imdb}),
    }
    if episode:
        params['tv_data'] = json.dumps({'name': _info('Title'), 'episode': _info('Episode'),
                                        'season': _info('Season')})
    url = 'plugin://plugin.video.jacktook/?' + urllib.parse.urlencode(params)
    # From a film's page: the page would stay in front of the video.
    if xbmc.getCondVisibility('Window.IsVisible(movieinformation)'):
        xbmc.executebuiltin('Dialog.Close(all,true)')
        xbmc.sleep(200)
    xbmc.executebuiltin('PlayMedia({})'.format(url))


if __name__ == '__main__':
    main()
