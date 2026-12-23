# -*- coding: utf-8 -*-
# KODI_PERSONAL build: look for subtitles online while the film plays (owner,
# 2026-12-23). Kodi's own search opens a big window and pauses the film, and
# stays there when nothing is found.
#
# RunScript(.../subtitle_search.py, <English language name>), started by
# SubtitlesAuto when the video has no subtitles in the chosen language. It runs
# on its own, so a slow site never holds up the rest of the build. It asks
# a4kSubtitles through that add-on's own interface, the way its background
# search does, so no window of theirs opens either.
import sys

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

A4K = 'service.subtitles.a4ksubtitles'
TRIES = 3               # files to try before giving up


def log(text, level=xbmc.LOGINFO):
    xbmc.log('[KODIPERSONAL] Subtitle search: ' + text, level)


def playing():
    try:
        player = xbmc.Player()
        return player.getPlayingFile() if player.isPlayingVideo() else ''
    except Exception:
        return ''


def chosen():
    import json
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue',
            'params': {'setting': 'locale.subtitlelanguage'}})))['result']['value']
    except Exception:
        return ''


def find(language):
    """Paths of downloaded subtitles in LANGUAGE, best first."""
    sys.path.insert(0, xbmcvfs.translatePath(xbmcaddon.Addon(A4K).getAddonInfo('path')))
    from a4kSubtitles.api import A4kSubtitlesApi
    api = A4kSubtitlesApi()
    api.core.kodi.notification = lambda *_args, **_kwargs: None     # we say it ourselves
    params = {'action': 'search', 'languages': language, 'preferredlanguage': language}
    left = TRIES
    for search in (getattr(api, 'quick_search', None), api.search):
        if search is None:
            continue
        try:
            rows = [r for r in search(dict(params)) or [] if r and r.get('lang') == language]
        except Exception as exc:
            log('a search failed: {!r}'.format(exc), xbmc.LOGWARNING)
            continue
        log('{} found.'.format(len(rows)))
        for row in rows:
            if left <= 0:
                return
            left -= 1
            try:
                path = api.download(row)
            except Exception as exc:
                log('a download failed: {!r}'.format(exc), xbmc.LOGWARNING)
                continue
            if path:
                yield path


def main(language):
    home = xbmcgui.Window(10000)
    film = playing()
    if not film or not language:
        return
    if home.getProperty('kodipersonal.subsearch') == film:
        return                              # already looking for this one
    home.setProperty('kodipersonal.subsearch', film)
    try:
        for path in find(language):
            monitor = xbmc.Monitor()
            # Not before the picture moves: while it still loads, a new subtitle
            # can leave the screen black.
            for _ in range(120):
                if playing() != film or xbmc.getInfoLabel('Player.Time') not in ('', '00:00', '00:00:00'):
                    break
                if monitor.waitForAbort(0.5):
                    return
            if playing() != film or chosen() != language:
                log('another video or another choice meanwhile; not used.')
                return
            xbmc.Player().setSubtitles(path)
            log('{} subtitles are on.'.format(language))
            return
        if playing() == film and chosen() == language:
            log('none in {}.'.format(language))
            xbmcgui.Dialog().notification('Subtitles', 'None in {} for this video'.format(language),
                                          xbmcgui.NOTIFICATION_INFO, 4000, False)
    finally:
        if home.getProperty('kodipersonal.subsearch') == film:
            home.clearProperty('kodipersonal.subsearch')


if __name__ == '__main__':
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else '')
    except Exception as exc:
        log('stopped: {!r}'.format(exc), xbmc.LOGERROR)
