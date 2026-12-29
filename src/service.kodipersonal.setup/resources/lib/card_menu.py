# -*- coding: utf-8 -*-
# KODI_PERSONAL build: X on a film or an episode (owner, 2026-12-23: "This menu
# has a lot of stuff, keep important, i dont want to scroll down").
#
# Kodi's own menu cannot leave its entries out (Play next, Queue item, Reset
# resume position, Add to favourites...), so films and episodes get this short
# one; everything else keeps Kodi's.
#
# On a film or series that A opens, X puts it on the Watchlist or takes it off,
# at once and without a menu (owner, 2026-12-28); the rest is under More on its
# page, which is this menu too. Continue Watching and episodes keep the menu on X:
# A plays those, so there is no page on the way.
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
    of = 'tvshow.' if episode else ''
    art = {name: _info('Art({}{})'.format(of, name)) for name in ('poster', 'fanart', 'landscape')}
    return {'where': where, 'kind': kind, 'path': path, 'tmdb': tmdb if tmdb.isdigit() else '',
            'art': {name: url for name, url in art.items() if url}, 'year': '' if episode else _info('Year'),
            'imdb': '' if episode else _info('UniqueID(imdb)') or _info('IMDBNumber'), 'plot': _info('Plot'),
            'title': _info('Title') or _info('Label'), 'show': _info('TVShowTitle'),
            'season': _number(_info('Season')), 'episode': _number(_info('Episode')),
            'begun': _info('PercentPlayed') not in ('', '0'),
            'watched': _info('PlayCount') not in ('', '0'),
            'watching': _info('Property(kp.watching)') == '1'}


def own(kind):
    """Does X on this kind of card open something of ours?"""
    return kind in ('movie', 'episode', 'tvshow')


def one_press():
    """What X does on the selected card: 'on' or 'off' (the Watchlist, at once),
    or '' when it opens the menu. For the button bar too: asked often."""
    where = hints.selected()
    kind = xbmc.getInfoLabel(where + 'DBType')
    if kind not in ('movie', 'tvshow') or xbmc.getInfoLabel(where + 'Property(kp.watching)') or \
            (kind == 'movie' and xbmc.getInfoLabel(where + 'PercentPlayed') not in ('', '0')):
        return ''
    path = xbmc.getInfoLabel(where + 'FileNameAndPath') or xbmc.getInfoLabel(where + 'FolderPath')
    tmdb = dict(p.partition('=')[::2] for p in path.partition('?')[2].split('&')).get('tmdb_id') or \
        xbmc.getInfoLabel(where + 'UniqueID(tmdb)') or xbmc.getInfoLabel(where + 'Property(tmdb_id)')
    if not tmdb.isdigit():
        return ''
    from resources.lib import hearts
    return 'off' if '{}:{}'.format('movie' if kind == 'movie' else 'show', tmdb) in hearts.listed() else 'on'


def open(log):
    if kstate.dialog_open() and xbmcgui.getCurrentWindowDialogId() < 11100:
        xbmc.executebuiltin('Action(ContextMenu)')      # a dialog: whatever it does with it
        return
    card = look()
    if not own(card['kind']) or not card['path']:
        xbmc.executebuiltin('Action(ContextMenu)')
        return
    page = xbmcgui.getCurrentWindowDialogId() == kstate.MOVIE_INFO
    if not page:
        press = one_press()
        if press:
            keep(card, press == 'on', log)
            return
    entries = [('details', 'Details', 'info2')]
    if page:                            # what is not a button there
        entries = [('start', 'Play from the beginning', 'play')] if card['begun'] else []
        if card['kind'] == 'episode' and card['tmdb']:
            entries.append(('episodes', 'All episodes', 'list'))
        if card['kind'] != 'tvshow':
            entries.append(('watched', 'Mark as not watched' if card['watched'] else 'Mark as watched', 'eye'))
        if card['plot']:
            entries.append(('story', 'Description', 'quote'))
        if card['tmdb'] and xbmcgui.Window(10000).getProperty('TMDbHelper.SyncActions.IsAvailable'):
            entries.append(('lists', 'My lists', 'bookmark'))
        if not entries:
            return
    elif card['kind'] != 'tvshow':
        entries = [('start', 'Play from the beginning' if card['begun'] else 'Play', 'play'),
                   ('source', 'Choose source', 'bars-staggered')]
        if card['kind'] == 'episode' and card['tmdb'] and kstate.window() != hints.VIDEOS:
            entries.append(('episodes', 'All episodes', 'list'))
        entries += [('watched', 'Mark as not watched' if card['watched'] else 'Mark as watched', 'eye'),
                    ('details', 'Details', 'info2')]
    if card['watching']:
        entries.append(('remove', 'Remove from Continue Watching', 'xmark'))
    saved = None if page else saves(card)
    if saved is not None:
        entries.append(('unsave', 'Remove from Watchlist', 'xmark') if saved else
                       ('save', 'Add series to Watchlist' if card['kind'] == 'episode' else 'Add to Watchlist', 'bookmark'))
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
    if page and what in ('start', 'episodes'):      # it would stay in front
        xbmc.executebuiltin('Dialog.Close(all,true)')
        xbmc.sleep(200)
    if what == 'start':
        xbmc.executebuiltin('PlayMedia({},noresume)'.format(card['path']))
    elif what == 'source':
        xbmc.executebuiltin('RunScript(special://home/addons/service.kodipersonal.setup/context_source.py,{})'.format(
            card['where']))
    elif what == 'episodes':
        xbmc.executebuiltin('ActivateWindow(videos,{}?info=seasons&tmdb_type=tv&tmdb_id={},return)'.format(
            TMDBH, card['tmdb']))
    elif what == 'story':
        xbmcgui.Dialog().textviewer(card['show'] or card['title'], card['plot'])
    elif what == 'lists':
        number = {'season': card['season'], 'episode': card['episode']} if card['kind'] == 'episode' else {}
        xbmc.executebuiltin('RunScript(plugin.video.themoviedb.helper,sync_options,tmdb_id={},tmdb_type={}{},cache_refresh)'.format(
            card['tmdb'], 'movie' if card['kind'] == 'movie' else 'tv', ''.join(',{}={}'.format(*n) for n in number.items())))
    elif what == 'details':
        xbmc.executebuiltin('Action(Info)')
    elif what == 'remove':
        from resources.lib import watching
        watching.remove(_key(card), log)
    elif what in ('save', 'unsave'):
        keep(card, what == 'save', log)
    elif what == 'watched':
        threading.Thread(target=mark, args=(card, not card['watched'], log), name='kodipersonal-mark',
                         daemon=True).start()


def _key(card):
    return card['tmdb'] and '{}:{}'.format('movie' if card['kind'] == 'movie' else 'show', card['tmdb'])


def saves(card):
    """Is it on the Watchlist? None: we do not know what it is."""
    from resources.lib import hearts
    return _key(card) in hearts.listed() if card['tmdb'] else None


def keep(card, on, log):
    """On or off the Watchlist, said at once."""
    from resources.lib import hearts
    title = card['show'] or card['title']
    if on:
        imdb = card['imdb'] if card['imdb'].startswith('tt') else ''
        hearts.add(_key(card), lambda: hearts.plain(_key(card), title, card['year'] if card['year'].isdigit() else 0,
                                                    card['art'], imdb, '' if card['kind'] == 'episode' else card['plot']), log)
    else:
        hearts.remove(_key(card), log)
    xbmcgui.Dialog().notification('On your Watchlist' if on else 'Off your Watchlist', title,
                                  xbmcgui.NOTIFICATION_INFO, 2500, False)


class PageButton(object):
    """The Watchlist button on a title's page (skinpatches/99zzzzzzzzzzz_watchlist.json):
    what it says (Home property KP.Saved) and its press (KP.SavePress)."""
    LOOK = 1.0          # seconds between two looks at the same page

    def __init__(self, log):
        self.log, self.home, self.title, self.next = log, xbmcgui.Window(10000), None, 0

    def tick(self):
        pressed = self.home.getProperty('KP.SavePress')
        top = xbmcgui.getCurrentWindowDialogId()
        if top != kstate.MOVIE_INFO and not pressed:
            if self.title is not None and top in kstate.NO_DIALOG:
                self.title = None
                self.home.clearProperty('KP.Saved')
            return
        title = xbmc.getInfoLabel('ListItem.Label') + xbmc.getInfoLabel('ListItem.FileNameAndPath')
        if title == self.title and time.time() < self.next and not pressed:
            return
        self.title, self.next = title, time.time() + self.LOOK
        card = look()
        saved = saves(card)
        if pressed:
            self.home.clearProperty('KP.SavePress')
            if saved is None:
                return
            keep(card, not saved, self.log)
            saved = not saved
        self.home.setProperty('KP.Saved', '1' if saved else '')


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
