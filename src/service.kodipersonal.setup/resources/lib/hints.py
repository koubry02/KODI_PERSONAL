# -*- coding: utf-8 -*-
# Button bar: what the controller or remote buttons do right now.
#
# Design: docs/design/kodi_xbox_screens.pdf (no pill, coloured glyphs and
# labels, a soft fade behind them) and docs/ai/CONTROLS.md (what each button does).
# The bar shows on Home and on the Arctic Fuse 3 hub windows (the main tabs),
# hides after a few seconds without input and comes back on the next press.
#
# It changes with context:
#   default             A Select, B Back, X Options, Y Search
#   background playing  A Select, B Back, X Options, Y Now playing, View Stop (on Home)
# (keys.py gives Y and View those meanings; see resources/config/keymap.xml).
#
# The bar is part of the skin (resources/skinpatches/97_button_bar.json, in the
# overlay window 1182). This module only sets Home properties: which buttons,
# their labels, whether to show, which one glows. Until 1.0.38 it added controls
# to the open window from Python; after a skin reload those handles pointed at
# freed controls and Kodi crashed (found 2026-12-22 with the test Kodi).
# Off switch: the add-on's General settings.

import threading
import time

import xbmc
import xbmcgui

HOME_WINDOW = 10000
# Skin custom windows get 10000 added to their id: Custom_1101_*.xml is 11101.
HUB_WINDOWS = frozenset([HOME_WINDOW] + list(range(11101, 11110)))
SEARCH = 11105
VIDEOS = 10025       # seasons, episodes, lists: the bar is in the page itself
BAR_WINDOWS = HUB_WINDOWS | {VIDEOS}

IDLE_HIDE_SECONDS = 8

# Dialogs that do not cover the screen the bar describes: busy spinners (they
# pop up while rows load), volume bar, toasts, and the skin's own overlay
# dialogs (custom ids 1100 to 1199, the top bar lives in one of them).
PASSIVE_DIALOGS = frozenset([0, 9999, 10138, 10160, 10104, 10107, 10120])


def blocking_dialog():
    """Id of a dialog that really covers the screen (keyboard, select, OK,
    context menu, add-on windows), else 0."""
    top = xbmcgui.getCurrentWindowDialogId()
    if top in (10138, 10160) and xbmc.getCondVisibility('Window.IsVisible(virtualkeyboard)'):
        return 10103            # the keyboard behind a spinner
    if top in PASSIVE_DIALOGS or 11100 <= top <= 11199 or 1100 <= top <= 1199:
        return 0
    return top
SLOTS = 5

# Labels say what the button does right there (owner: representative names),
# and a button that does nothing on the focused thing is not shown.
SEARCH_LABEL = {11104: 'Search YouTube', 11106: 'Search channels'}
TAB_BAR = 300        # AF3: focus on the tabs
ROW_NAMES = 601      # AF3 cinema layout: the row names (chips)


def _focus_id():
    try:
        return int(xbmc.getInfoLabel('System.CurrentControlId') or 0)
    except ValueError:
        return 0


def selected():
    """Where the selected title is read. On a series page the episodes are a
    row of their own; plain ListItem is the season there."""
    focus = _focus_id()
    if 530 <= focus <= 539 and xbmcgui.getCurrentWindowId() == VIDEOS:
        return 'Container({}).ListItem.'.format(focus)
    return 'ListItem.'


def _a_label(window_id, focus, item='ListItem.'):
    if focus == TAB_BAR:
        return 'Open'
    if focus == ROW_NAMES:
        return 'See all'
    if window_id == 11106:
        return 'Watch'
    if window_id == 11104:
        return 'Play'
    kind = xbmc.getInfoLabel(item + 'DBType')
    if kind in ('tvshow', 'season', 'set'):
        return 'Open'
    # Same rule as the skin patch "A on a new film opens its page".
    if kind in ('movie', 'episode'):
        if xbmc.getInfoLabel(item + 'PercentPlayed') not in ('', '0'):
            return 'Resume'
        return 'Play' if kind == 'episode' else 'Open'
    if xbmc.getInfoLabel(item + 'Property(IsPlayable)').lower() == 'true':
        return 'Play'
    return 'Select'


def _x_label():
    from resources.lib import card_menu
    return {'on': 'Add to Watchlist', 'off': 'Remove from Watchlist'}.get(card_menu.one_press(), 'More')


def _page_items(playing_behind):
    """Seasons, episodes and lists."""
    item = selected()
    kind = xbmc.getInfoLabel(item + 'DBType')
    items = [('a', 'Episodes' if kind == 'season' else _a_label(VIDEOS, _focus_id(), item)), ('b', 'Back')]
    if kind in ('movie', 'episode', 'tvshow'):
        items.append(('x', _x_label()))
    items.append(('y', 'Now playing' if playing_behind else 'Search'))
    return tuple(items + [('view', 'Home')])


def wanted_items(playing_behind, window_id=None):
    """The bar for what is focused now. Only buttons that do something here,
    each named for what it does."""
    if window_id == VIDEOS:
        return _page_items(playing_behind)
    if window_id == SEARCH:
        kind = xbmc.getInfoLabel('ListItem.DBType')
        items = [('a', _a_label(window_id, _focus_id()) if kind else 'Select'), ('b', 'Back')]
        if kind in ('movie', 'episode', 'tvshow'):
            items.append(('x', _x_label()))
        return tuple(items + [('view', 'Home')])
    focus = _focus_id()
    on_tabs = focus == TAB_BAR
    on_item = not on_tabs and focus != ROW_NAMES and bool(xbmc.getInfoLabel('ListItem.Label'))
    items = [('a', _a_label(window_id, focus))]
    if not on_tabs:
        items.append(('b', 'Top'))                 # B in the rows: up to the tabs
    elif xbmcgui.Window(HOME_WINDOW).getProperty('KP.Top'):
        items.append(('b', 'Tabs'))                # an icon on the right is selected
    elif window_id != HOME_WINDOW:
        items.append(('b', 'For You'))             # B on another tab: For You
    if on_item:
        items.append(('x', _x_label()))
    items.append(('y', 'Now playing' if playing_behind else
                  SEARCH_LABEL.get(window_id, 'Search')))
    if window_id != HOME_WINDOW:
        items.append(('view', 'Home'))
    elif playing_behind:
        items.append(('view', 'Stop'))
    return tuple(items)


def for_phones(skip=''):
    """{button: what it does right now}, for the buttons on a phone (phone.py)."""
    from resources.lib import kstate, ui
    window, dialog = xbmcgui.getCurrentWindowId(), blocking_dialog()
    if dialog == 12901:                     # the player's controls
        return {'a': 'Select', 'b': 'Close', 'x': 'Subtitles', 'y': skip or 'Info', 'view': 'Home', 'menu': 'More'}
    out = {'a': 'Select', 'b': 'Back', 'view': 'Home', 'menu': 'Options'}
    if dialog:
        if dialog >= 13000:
            out.update(ui.HINTS, menu='Close')
        return out
    if window == kstate.FULLSCREEN_VIDEO:
        return {'a': 'Controls', 'b': 'Stop', 'x': 'Subtitles', 'y': skip or 'Info', 'view': 'Home', 'menu': 'More'}
    bar = ACTIVE
    if bar is not None and bar.says and bar.says[0] == window:
        out.update(dict(bar.says[1]))
    else:
        out['y'] = 'Search'
    return out


ACTIVE = None   # the running bar, for flash() from keys.py
FLASH_SECONDS = 0.3


LAST_HANDLED = [0.0]


def flash(key):
    """A button we handle was pressed: its glyph and label glow briefly."""
    LAST_HANDLED[0] = time.time()
    bar = ACTIVE
    if bar is not None:
        bar.flash(key)


class ButtonHints(object):
    def __init__(self, addon, log):
        self.addon = addon
        self.log = log
        self.home = xbmcgui.Window(HOME_WINDOW)
        self.fresh = 0          # when "Play from beginning" was last selected
        self.says = None        # (window, its buttons), for the phones
        global ACTIVE
        ACTIVE = self

    def _set(self, name, value):
        """Write a property only when it differs. Read back from Kodi, not from
        a copy: a skin reload wipes Home properties."""
        name = 'KP.Bar.' + name
        if self.home.getProperty(name) != value:
            self.home.setProperty(name, value)

    def flash(self, key):
        self._set('flash', key)

        def revert():
            if self.home.getProperty('KP.Bar.flash') == key:
                self._set('flash', '')
        threading.Timer(FLASH_SECONDS, revert).start()

    def start(self, monitor, interval=0.25):
        """Run the bar in its own loop, so it follows focus quickly."""
        # Only one bar may draw. After an add-on update the old service can
        # still be running for a moment; two bars drew ghost labels on top of
        # each other (seen on the Xbox). The newest bar owns the screen.
        token = '{:.6f}'.format(time.time())
        home = self.home
        home.setProperty('kodipersonal.buttonbar', token)

        def loop():
            while not monitor.abortRequested():
                owner = home.getProperty('kodipersonal.buttonbar')
                if owner and owner != token:
                    break        # a newer bar took over
                if not owner:
                    # A skin reload (menu rebuild after an update) wipes Home
                    # properties. That used to stop the bar for good.
                    home.setProperty('kodipersonal.buttonbar', token)
                self.tick()
                if monitor.waitForAbort(interval):
                    break
            if home.getProperty('kodipersonal.buttonbar') == token:
                self.stop()
        threading.Thread(target=loop, name='kodipersonal-buttonbar', daemon=True).start()

    def _guess_press(self, window_id):
        """A and B go straight to Kodi, so the bar cannot hear them. It watches
        what they did instead: something opened (A glows), something closed
        or we came back to a tab (B glows), the context menu opened (X)."""
        dialog = xbmcgui.getCurrentWindowDialogId()
        dialog = None if dialog in (9999, 0) else dialog
        state = (window_id, dialog)
        prev, self.prev_state = getattr(self, 'prev_state', None), state
        if prev is None or prev == state or xbmc.getGlobalIdleTime() > 1:
            return
        if time.time() - LAST_HANDLED[0] < 1.0:
            return                       # caused by a button we already lit up
        pwin, pdialog = prev
        key = None
        if pdialog is None and dialog is not None:
            key = 'x' if dialog == 10106 else 'a'
        elif pdialog is not None and dialog is None:
            key = 'b'
        elif window_id != pwin:
            if window_id in HUB_WINDOWS and pwin not in HUB_WINDOWS:
                key = 'b'
            elif window_id not in HUB_WINDOWS:
                key = 'a'
        if key:
            self.flash(key)

    def _from_the_start(self, dialog):
        """Is "Play from beginning" being picked? The source add-on goes on from
        Trakt's place whatever was picked; this tells it (kodipersonal.fresh)."""
        if dialog == 10106:
            picked = xbmc.getInfoLabel('System.CurrentControl') == xbmc.getLocalizedString(12021)
            self.fresh = time.time() if picked else 0
        elif not self.fresh:
            return
        elif time.time() - self.fresh > 3 and not self.home.getProperty('kodipersonal.starting'):
            self.fresh = 0                      # B, not A; or it plays by now
        value = '1' if self.fresh else ''
        if self.home.getProperty('kodipersonal.fresh') != value:
            self.home.setProperty('kodipersonal.fresh', value)

    def _enabled(self):
        try:
            return self.addon.getSettingBool('show_button_hints')
        except Exception:
            return True

    def _search_open(self, window):
        """The search page is a window of another add-on; asked once per window
        (the question makes Kodi's drawing wait)."""
        if getattr(self, 'asked', None) is None or self.asked[0] != window or time.time() - self.asked[1] > 3:
            self.asked = (window, time.time(), xbmc.getCondVisibility(
                'Window.IsActive(script-skinvariables-multisearch-generated.xml)'))
        return self.asked[2]

    def tick(self):
        try:
            window_id = xbmcgui.getCurrentWindowId()
            self._guess_press(window_id)
            self._page_button()
            dialog_up = blocking_dialog()   # the bar describes the screen behind it
            self._from_the_start(dialog_up)
            if window_id >= 13000 and self._search_open(window_id):
                window_id = SEARCH
            if window_id not in BAR_WINDOWS and self.home.getProperty('KP.Bar.title'):
                self._set('title', '')
            on = self._enabled()
            self._set('on', '1' if on else '')
            if not on or window_id not in BAR_WINDOWS:
                self._set('show', '')
                return
            idle = xbmc.getGlobalIdleTime() >= IDLE_HIDE_SECONDS
            self._why('dialog {}'.format(dialog_up) if dialog_up else
                      'idle' if idle else 'shown on {}'.format(window_id))
            if not dialog_up and not idle:
                # The menu on X shows the title; inside a dialog Kodi forgets it.
                show, name = xbmc.getInfoLabel('ListItem.TVShowTitle'), xbmc.getInfoLabel('ListItem.Title')
                self._set('title', '  \u00b7  '.join(t for t in (show, name if name != show else '') if t)
                          or xbmc.getInfoLabel('ListItem.Label'))
                from resources.lib.keys import background_playing
                items = wanted_items(background_playing(), window_id)
                self.says = (xbmcgui.getCurrentWindowId(), items)
                for n in range(SLOTS):
                    key, text = items[n] if n < len(items) else ('', '')
                    self._set('{}.key'.format(n + 1), key)
                    self._set('{}.label'.format(n + 1), text)
            self._set('show', '' if dialog_up or idle else '1')
        except Exception as exc:
            self.log('Button bar: {}'.format(exc), xbmc.LOGWARNING)

    def _page_button(self):
        if getattr(self, 'button', None) is None:
            from resources.lib import card_menu
            self.button = card_menu.PageButton(self.log)
        self.button.tick()

    def _why(self, reason):
        """Log the bar's state once per change, so the Xbox log shows why it
        is hidden (dialog id, idle) or where it is shown."""
        if reason and reason != getattr(self, 'last_why', None):
            self.last_why = reason
            self.log('Button bar: {}.'.format(reason))

    def stop(self):
        self._set('show', '')
