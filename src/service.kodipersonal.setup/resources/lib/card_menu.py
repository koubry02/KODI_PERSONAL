# -*- coding: utf-8 -*-
# KODI_PERSONAL build: X on a film or an episode (owner, 2026-12-23: "This menu
# has a lot of stuff, keep important, i dont want to scroll down").
#
# Kodi's own menu cannot leave its entries out (Play next, Queue item, Reset
# resume position, Add to favourites...), so films and episodes get this short
# one; everything else keeps Kodi's. On a show X opens its page: there was
# nothing else to choose, unless it is on the Watchlist (taken off here too).
import json
import threading
import time

import xbmc
import xbmcgui

from resources.lib import hints, kstate

_IC = 'special://skin/extras/icons/{}.png'
TMDBH = 'plugin://plugin.video.themoviedb.helper/'


def _number(text):
    return int(text) if text.isdigit() else -1


def look():
    """What is selected, read before our menu opens (then Kodi no longer tells)."""
    where = hints.selected()

    def _info(name):
        return xbmc.getInfoLabel(where + name) or ''
    kind = _info('DBType')
    episode = kind == 'episode'
    path = _info('FileNameAndPath') or _info('FolderPath')
    query = dict(p.partition('=')[::2] for p in path.partition('?')[2].split('&'))
    tmdb = query.get('tmdb_id') or ((_info('UniqueID(tvshow.tmdb)') or _info('Property(tvshow.tmdb_id)'))
                                    if episode else '') or _info('UniqueID(tmdb)') or _info('Property(tmdb_id)')
    return {'where': where, 'kind': kind, 'path': path, 'tmdb': tmdb if tmdb.isdigit() else '',
            'title': _info('Title') or _info('Label'), 'show': _info('TVShowTitle'),
            'season': _number(_info('Season')), 'episode': _number(_info('Episode')),
            'begun': _info('PercentPlayed') not in ('', '0'),
            'watched': _info('PlayCount') not in ('', '0'),
            'watching': _info('Property(kp.watching)') == '1',
            'saved': _info('Property(kp.watchlist)') == '1'}


def own(kind):
    """Does X on this kind of card open something of ours?"""
    return kind in ('movie', 'episode', 'tvshow')


def open(log):
    if kstate.dialog_open() and xbmcgui.getCurrentWindowDialogId() < 11100:
        xbmc.executebuiltin('Action(ContextMenu)')      # a dialog: whatever it does with it
        return
    card = look()
    if not own(card['kind']) or not card['path']:
        xbmc.executebuiltin('Action(ContextMenu)')
        return
    if card['kind'] == 'tvshow' and not (card['watching'] or card['saved']):
        xbmc.executebuiltin('Action(Info)')
        return
    entries = [('details', 'Details', 'info2')]
    if card['kind'] != 'tvshow':
        entries = [('start', 'Play from the beginning' if card['begun'] else 'Play', 'play'),
                   ('source', 'Choose source', 'bars-staggered')]
        if card['kind'] == 'episode' and card['tmdb'] and kstate.window() != hints.VIDEOS:
            entries.append(('episodes', 'All episodes', 'list'))
        entries += [('watched', 'Mark as not watched' if card['watched'] else 'Mark as watched', 'eye'),
                    ('details', 'Details', 'info2')]
    if card['watching']:
        entries.append(('remove', 'Remove from Continue Watching', 'xmark'))
    if card['saved'] and card['tmdb']:
        entries.append(('unsave', 'Remove from Watchlist', 'xmark'))
    from resources.lib import ui
    before = xbmcgui.getCurrentWindowDialogId()
    line = card['show'] and '{}  \u00b7  S{} E{}'.format(card['show'], card['season'], card['episode'])
    pick = ui.select(card['title'], [{'label': label, 'icon': _IC.format(icon)} for _key, label, icon in entries],
                     subtitle=line or '', layout='side')
    if pick < 0:
        return
    what = entries[pick][0]
    for _ in range(20):             # until our menu is gone the card does not hear us
        if xbmcgui.getCurrentWindowDialogId() == before:
            break
        xbmc.sleep(50)
    xbmc.sleep(100)
    log('Card menu: {}.'.format(what))
    if what == 'start':
        xbmc.executebuiltin('PlayMedia({},noresume)'.format(card['path']))
    elif what == 'source':
        xbmc.executebuiltin('RunScript(special://home/addons/service.kodipersonal.setup/context_source.py,{})'.format(
            card['where']))
    elif what == 'episodes':
        xbmc.executebuiltin('ActivateWindow(videos,{}?info=seasons&tmdb_type=tv&tmdb_id={},return)'.format(
            TMDBH, card['tmdb']))
    elif what == 'details':
        xbmc.executebuiltin('Action(Info)')
    elif what == 'remove':
        from resources.lib import watching
        watching.remove(_key(card), log)
    elif what == 'unsave':
        from resources.lib import hearts
        hearts.remove(_key(card), log)
    elif what == 'watched':
        threading.Thread(target=mark, args=(card, not card['watched'], log), name='kodipersonal-mark',
                         daemon=True).start()


def _key(card):
    return card['tmdb'] and '{}:{}'.format('movie' if card['kind'] == 'movie' else 'show', card['tmdb'])


def mark(card, watched, log):
    """Here and on Trakt, then show it."""
    from resources.lib import watching
    details = {'jsonrpc': '2.0', 'id': 1, 'method': 'Files.SetFileDetails',
               'params': {'file': card['path'], 'media': 'video', 'playcount': int(watched),
                          'resume': {'position': 0}}}
    xbmc.executeJSONRPC(json.dumps(details))
    if card['tmdb'] and watching.linked():
        try:
            ids = {'ids': {'tmdb': int(card['tmdb'])}}
            body = {'movies': [ids]} if card['kind'] == 'movie' else {'shows': [dict(ids, seasons=[
                {'number': card['season'], 'episodes': [{'number': card['episode']}]}])]}
            watching.tell('sync/history' if watched else 'sync/history/remove', body)
        except Exception as exc:
            log('Card menu: Trakt did not take it ({}).'.format(type(exc).__name__), xbmc.LOGWARNING)
    if watched and card['watching'] and card['tmdb']:
        watching.finish(_key(card), card['season'], card['episode'], log)
    xbmcgui.Window(10000).setProperty('TMDbHelper.Widgets.Reload', str(int(time.time())))
    if kstate.window() == hints.VIDEOS and not kstate.dialog_open():
        xbmc.executebuiltin('Container.Refresh')
    xbmcgui.Dialog().notification('Marked as watched' if watched else 'Marked as not watched', card['title'],
                                  xbmcgui.NOTIFICATION_INFO, 2500, False)
