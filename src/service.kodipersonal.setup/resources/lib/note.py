# -*- coding: utf-8 -*-
# KODI_PERSONAL build: a short message at the top of the screen.
#
# One way to say something, so all of them look alike: a picture, a few bold
# words, and one softer line under them. The card itself is in the skin
# (resources/skinpatches, "messages v4").
#
#   note('On your Watchlist', 'Dune', 'bookmark')

import xbmcgui

ICONS = 'special://home/addons/service.kodipersonal.setup/resources/skins/Default/media/kp/i/{}.png'


def note(title, text='', icon='info', ms=4000, sound=False):
    """icon: one of kp/i, or a whole picture (a path or an address)."""
    picture = icon if ('/' in icon or '\\' in icon) else ICONS.format(icon)
    xbmcgui.Dialog().notification(title, text or '', picture, ms, sound)
