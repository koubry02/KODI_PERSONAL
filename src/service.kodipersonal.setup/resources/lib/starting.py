# -*- coding: utf-8 -*-
# Lune: which title is being started (owner, 2027-01-02: "when launching A, while
# B is selected on the Xbox, B's startup screen shows up").
#
# Our edit of TMDb Helper leaves the address it was asked to play in the Home
# property kodipersonal.starting_what, "time|address". When that is not the card
# that is selected on the TV, its picture, logo and name come from the rows on
# disk; what is in none of them is asked, while the start screen is up already.
import re
import threading
import time

FRESH = 120
_NUMBER = re.compile(r'[?&]tmdb_id=(\d+)')
_KIND = re.compile(r'[?&]tmdb_type=(movie|tv)')


def key_of(address, kind='', number=''):
    """'movie:603' or 'show:1399' of an address, or of what a card says itself."""
    got, what = _NUMBER.search(address or ''), _KIND.search(address or '')
    if got and what:
        return ('movie:' if what.group(1) == 'movie' else 'show:') + got.group(1)
    if str(number).isdigit() and kind in ('movie', 'tvshow', 'season', 'episode'):
        return ('movie:' if kind == 'movie' else 'show:') + str(number)
    return ''


def wanted(home):
    """The key of what is being started right now, or ''."""
    stamp, _, address = home.getProperty('kodipersonal.starting_what').partition('|')
    try:
        if not 0 <= time.time() - float(stamp) < FRESH:
            return ''
    except ValueError:
        return ''
    return key_of(address)


def _pictures(f):
    from resources.lib import rows
    art = f.get('art') or {}

    def first(*names):
        return next((rows._plain(art[n]) for n in names if art.get(n)), '')
    return (f.get('showtitle') or f.get('title') or f.get('label') or '',
            first('tvshow.fanart', 'fanart', 'landscape'), first('tvshow.clearlogo', 'clearlogo'))


def look_up(home, key, log):
    """Dress the start screen for KEY, without keeping anybody waiting."""
    def work():
        from resources.lib import rows, watching
        try:
            name, fanart, logo = _pictures(watching._known(key) or {})
            if not fanart:
                kind, _, number = key.partition(':')
                found = rows._directory('{}?info=details&tmdb_type={}&tmdb_id={}&widget=true'.format(
                    watching.TMDBH, 'movie' if kind == 'movie' else 'tv', number)) or [{}]
                name, fanart, logo = _pictures(found[0])
            if wanted(home) != key:
                return                          # something else by now
            home.setProperty('kodipersonal.starting_name', name)
            home.setProperty('kodipersonal.starting_logo', logo)
            home.setProperty('kodipersonal.starting_fanart', fanart)
        except Exception as exc:
            log('Play cover: no picture for {} ({}).'.format(key, exc))
    threading.Thread(target=work, name='kodipersonal-dress', daemon=True).start()


def swap(url, title, log):
    """Something else while a film plays: the start screen first, then the film
    stops behind it. The menus are never seen in between. True when it began."""
    import xbmc
    import xbmcgui
    from resources.lib import kstate
    home = xbmcgui.Window(10000)
    for dialog in ('1140', '1141', 'videobookmarks', 'videoosd'):
        xbmc.executebuiltin('Dialog.Close({},true)'.format(dialog))
    if kstate.dialog_open():
        xbmc.executebuiltin('Dialog.Close(all,true)')
        xbmc.sleep(150)
    if home.getProperty('kodipersonal.cover_ready') == '1' and kstate.fullscreen_video():
        home.setProperty('kodipersonal.starting_what', '{}|{}'.format(time.time(), url))
        home.setProperty('kodipersonal.starting_title', title)
        home.setProperty('kodipersonal.starting_by', 'next')
        home.clearProperty('kodipersonal.switching')
        home.setProperty('kodipersonal.starting_scope', '1')
        home.setProperty('kodipersonal.starting', str(time.time()))
        for _ in range(12):
            if home.getProperty('kodipersonal.cover_up') == '1':
                xbmc.sleep(250)                 # it fades in
                break
            xbmc.sleep(100)
        else:
            home.clearProperty('kodipersonal.starting')
            home.clearProperty('kodipersonal.starting_scope')
    if kstate.has_media():
        xbmc.Player().stop()
    for _ in range(60):
        if not kstate.has_media():
            return True
        xbmc.sleep(100)
    log('Play cover: what played did not stop.')
    return False
