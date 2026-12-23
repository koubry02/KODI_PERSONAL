# -*- coding: utf-8 -*-
# KODI_PERSONAL build: the Trailer button (owner, 2026-12-23: "trailer doesn't
# play"). Trailers come from YouTube, and the build keeps that add-on switched
# off until an account is set up (tabs.py), so the skin's button did nothing.
# This switches it on for the length of one trailer, plays it full screen, puts
# everything back and opens the film's page again. No account is needed.
#
# RunScript(.../trailer.py) from the film's page or a card's menu.
import json
import re
import sys
import time

import xbmc
import xbmcaddon
import xbmcgui

YOUTUBE = 'plugin.video.youtube'
OWN = 'service.kodipersonal.setup'
HELPER = 'Window(Home).Property(TMDbHelper.ListItem.{})'
VIDEO_ID = re.compile(r'(?:video_id=|videoid=|[?&]v=|youtu\.be/|/embed/)([\w-]{11})')


def log(text, level=xbmc.LOGINFO):
    xbmc.log('[KODIPERSONAL] Trailer: ' + text, level)


def say(text):
    xbmcgui.Dialog().notification('Trailer', text, xbmcgui.NOTIFICATION_INFO, 4000, False)


def rpc(method, **params):
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(
            {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result') or {}
    except ValueError:
        return {}


def video_id(*texts):
    for text in texts:
        found = VIDEO_ID.search(text or '')
        if found:
            return found.group(1)
    return ''


def ask_list():
    """The film's videos, as the page lists them; a real trailer first."""
    info = xbmc.getInfoLabel
    kind = info(HELPER.format('Monitor.TMDb_Type')) or ('movie' if info('ListItem.DBType') == 'movie' else 'tv')
    tmdb = (info('ListItem.Property(tmdb_id)') if kind == 'movie' else '') or info(HELPER.format('Monitor.TMDb_ID'))
    if not tmdb or kind not in ('movie', 'tv'):
        return ''
    files = rpc('Files.GetDirectory', directory='plugin://plugin.video.themoviedb.helper/?info=videos&nextpage=false'
                '&tmdb_type={}&tmdb_id={}'.format(kind, tmdb), media='video').get('files') or []
    files.sort(key=lambda f: 'trailer' not in str(f.get('label', '')).lower())
    return video_id(*[f.get('file') for f in files])


def ready(tabs):
    """YouTube is there and on. Returns (usable, we switched it on)."""
    state = tabs._state(YOUTUBE)
    if state is None:
        return False, False
    if state:
        return True, False
    rpc('Addons.SetAddonEnabled', addonid=YOUTUBE, enabled=True)
    for _ in range(50):
        if tabs._state(YOUTUBE):
            break
        xbmc.sleep(100)
    try:            # its first-run questions belong to signing in, not to a trailer
        addon = xbmcaddon.Addon(YOUTUBE)
        addon.setSetting('kodion.setup_wizard', 'false')
        addon.setSetting('kodion.setup_wizard.forced_runs', '2000000000')
        # A server that does not answer: on to the next one after 3 seconds, not
        # 9, and 10 for one that falls silent, not 27.
        addon.setSetting('requests.timeout.connect', '3')
        addon.setSetting('requests.timeout.read', '10')
    except Exception as exc:
        log('its first-run questions could not be skipped: {}'.format(exc), xbmc.LOGWARNING)
    xbmc.sleep(1500)        # its own helper service has to be up
    return bool(tabs._state(YOUTUBE)), True


def curtain(up, title=''):
    """The dark start screen (tickers.PlayStartCover) over what happens behind:
    from the page to the trailer and back, never Home in between (owner,
    2026-12-23). Returns whether it is up."""
    home = xbmcgui.Window(10000)
    if not up:
        for key in ('starting', 'starting_scope', 'starting_title'):
            home.clearProperty('kodipersonal.' + key)
        return False
    if home.getProperty('kodipersonal.cover_ready') != '1':
        return False
    home.clearProperty('kodipersonal.switching')
    if title:
        home.setProperty('kodipersonal.starting_title', title)
    home.setProperty('kodipersonal.starting_scope', '1')
    home.setProperty('kodipersonal.starting', str(time.time()))
    for _ in range(20):
        if home.getProperty('kodipersonal.cover_up') == '1':
            xbmc.sleep(220)                 # its fade
            return True
        xbmc.sleep(50)
    return False


def reopen(window, monitor):
    """The film's page again. The start screen is in front, so the window behind
    is told directly; the start screen goes when the page is there."""
    xbmc.executebuiltin('Action(Info,{})'.format(window))
    for _ in range(60):
        if xbmc.getCondVisibility('Window.IsVisible(movieinformation)'):
            monitor.waitForAbort(0.5)
            return
        if monitor.waitForAbort(0.1):
            return


def main():
    home = xbmcgui.Window(10000)
    if home.getProperty('kodipersonal.trailer'):
        return
    info = xbmc.getInfoLabel
    from_page = xbmc.getCondVisibility('Window.IsVisible(movieinformation)')
    window, monitor, player = xbmcgui.getCurrentWindowId(), xbmc.Monitor(), xbmc.Player()
    title = info('ListItem.TVShowTitle') or info('ListItem.Title')
    # 'chosen': one picked from a list of videos; otherwise the film's own trailer.
    chosen = home.getProperty('PlayTrailer') if 'chosen' in sys.argv[1:] else ''
    vid = video_id(chosen) if chosen else video_id(
        info('ListItem.Trailer'), info(HELPER.format('base_trailer')), info(HELPER.format('Trailer'))) or ask_list()
    if not vid:
        say('There is none for this title')
        return
    from resources.lib import tabs
    home.setProperty('kodipersonal.trailer', '1')
    switched, left_page = False, False
    try:
        covered = curtain(True, title)
        if not covered:
            xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
        try:
            usable, switched = ready(tabs)
        finally:
            if not covered:
                xbmc.executebuiltin('Dialog.Close(busydialognocancel,true)')
        if not usable:
            say('YouTube is still installing. Try again in a minute')
            return
        if from_page:
            left_page = True
            xbmc.executebuiltin('Dialog.Close({},true)'.format('movieinformation' if covered else 'all'))
            xbmc.sleep(200)
        if covered and not home.getProperty('kodipersonal.starting'):
            return                                      # B while waiting
        log('playing {}{}.'.format(vid, ' (YouTube on for this one)' if switched else ''))
        xbmc.executebuiltin('PlayMedia(plugin://{}/play/?video_id={},noresume)'.format(YOUTUBE, vid))
        stopped = False
        for _ in range(100):                            # up to 25 s to begin
            if player.isPlayingVideo() or monitor.waitForAbort(0.25):
                break
            if covered and not home.getProperty('kodipersonal.starting'):
                stopped = True
                break
        if not covered and player.isPlayingVideo() and not monitor.waitForAbort(1) and player.isPlayingVideo() \
                and xbmcgui.getCurrentWindowId() != 12005:
            xbmc.executebuiltin('ActivateWindow(fullscreenvideo)')
        if not player.isPlayingVideo():
            if not stopped:
                log('it did not start.', xbmc.LOGWARNING)
                say('It did not start')
            return
        shut = False
        while player.isPlayingVideo():
            if monitor.waitForAbort(0.1):
                return
            asked = home.getProperty('kodipersonal.trailer') == 'stop'      # B (keys.py)
            if shut and not asked:
                continue
            try:
                ending = player.getTotalTime() > 5 and player.getTotalTime() - player.getTime() < 0.9
            except RuntimeError:
                break
            if (asked or ending) and not shut:
                shut = True
                if from_page:
                    curtain(True, title)
            if asked:
                player.stop()
                home.setProperty('kodipersonal.trailer', '1')
    finally:
        try:
            if left_page and not monitor.abortRequested() and not player.isPlayingVideo():
                # Back to the page it was started from.
                for _ in range(20):
                    if xbmcgui.getCurrentWindowId() == window:
                        break
                    monitor.waitForAbort(0.1)
                if xbmcgui.getCurrentWindowId() == window:
                    reopen(window, monitor)
        finally:
            curtain(False)
            home.clearProperty('kodipersonal.trailer')
            if switched:
                tabs.sync_addons(xbmcaddon.Addon(OWN), log)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        log('stopped: {!r}'.format(exc), xbmc.LOGERROR)
