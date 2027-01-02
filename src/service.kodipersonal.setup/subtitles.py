# -*- coding: utf-8 -*-
# Lune: "Search online" in the subtitles list (Kodi's own window asks here).
# What finds and downloads is resources/lib/subs.py.
import sys
from urllib.parse import parse_qs, urlencode

import xbmc
import xbmcgui
import xbmcplugin

from resources.lib import subs


def main(handle, params):
    if params.get('action') == 'download':
        path = subs.download({'url': params.get('url', ''), 'lang': params.get('lang', '')})
        if path:
            from subtitle_search import cleaned
            path = cleaned(path)
            xbmcplugin.addDirectoryItem(handle, path, xbmcgui.ListItem(label=path), False)
        return
    film = subs.about()
    if params.get('searchstring'):
        film.update(title=params['searchstring'], imdb='')
    languages = [x for x in params.get('languages', '').split(',') if x]
    first = params.get('preferredlanguage')
    if first in languages:
        languages.sort(key=lambda x: x != first)
    for row in subs.search(film, languages):
        li = xbmcgui.ListItem(label=row['lang'], label2=row['name'])
        li.setArt({'icon': str(max(1, min(5, int(row['score'] // 18) + 1))),
                   'thumb': xbmc.convertLanguage(row['lang'], xbmc.ISO_639_1)})
        li.setProperty('sync', 'true' if row['score'] >= 60 else 'false')
        li.setProperty('hearing_imp', 'true' if row['impaired'] else 'false')
        url = 'plugin://service.kodipersonal.setup/?' + urlencode(
            {'action': 'download', 'url': row['url'], 'lang': row['lang']})
        xbmcplugin.addDirectoryItem(handle, url, li, False)


def run(handle, query):
    try:
        main(handle, {k: v[0] for k, v in parse_qs(query.lstrip('?')).items()})
    except Exception as exc:
        subs.log('the window: {!r}'.format(exc), xbmc.LOGERROR)
    xbmcplugin.endOfDirectory(handle)


if __name__ == '__main__':
    run(int(sys.argv[1]), sys.argv[2])
