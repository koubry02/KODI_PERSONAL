# -*- coding: utf-8 -*-
# Button bar: what the controller or remote buttons do right now.
#
# Design: docs/design/kodi_xbox_screens.pdf (no pill, coloured glyphs and
# labels, a soft fade behind them) and docs/CONTROLS.md (what each button does).
# The bar shows on Home and on the Arctic Fuse 3 hub windows (the main tabs),
# hides after a few seconds without input and comes back on the next press.
#
# It changes with context:
#   default             A Select, B Back, X Options, Y Search
#   background playing  A Select, B Back, X Options, Y Now playing, View Stop
# (keys.py gives Y and View those meanings; see resources/config/keymap.xml).
#
# The bar is drawn by adding image and label controls to the current window from
# the setup service, so Arctic Fuse 3 itself is never edited. A skin reload or a
# window change drops added controls, so tick() rebuilds them when needed.
# Off switch: the add-on's General settings.

import os

import xbmc
import xbmcgui

HOME_WINDOW = 10000
# Skin custom windows get 10000 added to their id: Custom_1101_*.xml is 11101.
HUB_WINDOWS = frozenset([HOME_WINDOW] + list(range(11101, 11110)))

IDLE_HIDE_SECONDS = 8

# Dialogs that do not cover the screen the bar describes: busy spinners (they
# pop up while rows load), volume bar, toasts, and the skin's own overlay
# dialogs (custom ids 1100 to 1199, the top bar lives in one of them).
PASSIVE_DIALOGS = frozenset([0, 9999, 10138, 10160, 10104, 10107, 10120])


def blocking_dialog():
    """Id of a dialog that really covers the screen (keyboard, select, OK,
    context menu, add-on windows), else 0."""
    if xbmc.getCondVisibility('Window.IsVisible(virtualkeyboard)'):
        return 10103
    top = xbmcgui.getCurrentWindowDialogId()
    if top in PASSIVE_DIALOGS or 11100 <= top <= 11199 or 1100 <= top <= 1199:
        return 0
    return top
SCREEN_W = 1920       # skin coordinates (Arctic Fuse 3 is 1920x1080)
FADE_H = 150
ROW_CY = 1028         # vertical centre of glyphs and labels
GLYPH = 34
CHAR_W = 14           # rough width of one character of font13 at 1080p
GAP = 10              # glyph to label
ITEM_GAP = 34         # between items
FONT = 'font13'       # every skin must define font13
TEXT_COLOR = 'D9FFFFFF'
XBFONT_CENTER_Y = 0x00000004

# Labels say what the button does right there (owner: representative names),
# and a button that does nothing on the focused thing is not shown.
SEARCH_LABEL = {11102: 'Search movies', 11103: 'Search series', 11104: 'Search YouTube',
                11106: 'Search channels'}
TAB_BAR = 300        # AF3: focus on the tabs
ROW_NAMES = 601      # AF3 cinema layout: the row names (chips)
INFO_TYPES = ('movie', 'tvshow', 'season', 'episode', 'set')


def _focus_id():
    try:
        return int(xbmc.getInfoLabel('System.CurrentControlId') or 0)
    except ValueError:
        return 0


def _a_label(window_id, focus):
    if focus == TAB_BAR:
        return 'Open'
    if focus == ROW_NAMES:
        return 'See all'
    if window_id == 11106:
        return 'Watch'
    if window_id == 11104:
        return 'Play'
    if xbmc.getInfoLabel('ListItem.DBType') in INFO_TYPES:
        return 'Details'           # AF3 opens the details page from a row
    if xbmc.getCondVisibility('ListItem.IsFolder'):
        return 'Open'
    if xbmc.getCondVisibility('ListItem.IsPlayable'):
        return 'Play'
    return 'Select'


def wanted_items(playing_behind, window_id=None):
    """The bar for what is focused now. Only buttons that do something here,
    each named for what it does."""
    focus = _focus_id()
    on_tabs = focus == TAB_BAR
    on_item = not on_tabs and focus != ROW_NAMES and bool(xbmc.getInfoLabel('ListItem.Label'))
    items = [('a', _a_label(window_id, focus))]
    if not on_tabs:
        items.append(('b', 'Top'))                 # B in the rows: up to the tabs
    elif window_id != HOME_WINDOW:
        items.append(('b', 'For You'))             # B on another tab: For You
    if on_item:
        items.append(('x', 'More'))                # context menu of the title
    items.append(('y', 'Now playing' if playing_behind else
                  SEARCH_LABEL.get(window_id, 'Search')))
    if playing_behind:
        items.append(('view', 'Stop'))
    return tuple(items)


ACTIVE = None   # the running bar, for flash() from keys.py
FLASH_SECONDS = 0.3


LAST_HANDLED = [0.0]


def flash(key):
    """A button we handle was pressed: its glyph and label glow briefly."""
    import time
    LAST_HANDLED[0] = time.time()
    bar = ACTIVE
    if bar is not None:
        bar.flash(key)


def layout(items):
    """Return [(key, text, glyph_x, label_x, label_w)] centred on the screen."""
    widths = [len(text) * CHAR_W for _k, text in items]
    total = sum(GLYPH + GAP + w for w in widths) + ITEM_GAP * (len(items) - 1)
    x = (SCREEN_W - total) // 2
    out = []
    for (key, text), w in zip(items, widths):
        out.append((key, text, x, x + GLYPH + GAP, w))
        x += GLYPH + GAP + w + ITEM_GAP
    return out


class ButtonHints(object):
    def __init__(self, addon, log, media_dir):
        self.addon = addon
        self.log = log
        self.media = media_dir
        self.controls = []
        self.items = None
        self.window = None
        self.window_id = None
        self.visible = False
        self.by_key = {}
        global ACTIVE
        ACTIVE = self

    def flash(self, key):
        parts = self.by_key.get(key)
        if not parts or not self.visible:
            return
        glow, label, text = parts
        try:
            glow.setColorDiffuse('DDFFFFFF')
            label.setLabel(text, textColor='FFFFFFFF')
        except Exception:
            return

        def revert():
            try:
                glow.setColorDiffuse('00FFFFFF')
                label.setLabel(text, textColor=TEXT_COLOR)
            except Exception:
                pass
        import threading
        threading.Timer(FLASH_SECONDS, revert).start()

    def start(self, monitor, interval=0.1):
        """Run the bar in its own loop, so it follows focus quickly."""
        import threading

        # Only one bar may draw. After an add-on update the old service can
        # still be running for a moment; two bars drew ghost labels on top of
        # each other (seen on the Xbox). The newest bar owns the screen.
        token = '{:.6f}'.format(time.time())
        home = xbmcgui.Window(HOME_WINDOW)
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
            self.stop()
        threading.Thread(target=loop, name='kodipersonal-buttonbar', daemon=True).start()

    def _guess_press(self, window_id):
        """A and B go straight to Kodi, so the bar cannot hear them. It watches
        what they did instead: something opened (A glows), something closed
        or we came back to a tab (B glows), the context menu opened (X)."""
        import time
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
            self.pending_flash = (key, time.time())

    def _enabled(self):
        try:
            return self.addon.getSettingBool('show_button_hints')
        except Exception:
            return True

    def _remove(self):
        if self.window is not None and self.controls:
            try:
                self.window.removeControls(self.controls)
            except Exception:
                pass
        self.controls = []
        self.items = None
        self.window = None
        self.window_id = None
        self.visible = False

    def _build(self, window_id, items):
        window = xbmcgui.Window(window_id)
        controls = [xbmcgui.ControlImage(0, 1080 - FADE_H, SCREEN_W, FADE_H,
                                         os.path.join(self.media, 'fade.png'), aspectRatio=0)]
        half = GLYPH // 2
        self.by_key = {}
        glows = []
        for key, text, gx, lx, lw in layout(items):
            # Fully transparent until a press: hiding it after adding it let it
            # flash on for a frame every time the bar was rebuilt (tab switch).
            glow = xbmcgui.ControlImage(gx - 40, ROW_CY - 57, GLYPH + 80, 114,
                                        os.path.join(self.media, 'glow.png'), aspectRatio=0,
                                        colorDiffuse='00FFFFFF')
            glows.append(glow)
            controls.append(glow)
            controls.append(xbmcgui.ControlImage(
                gx, ROW_CY - half, GLYPH, GLYPH, os.path.join(self.media, key + '.png'),
                aspectRatio=2))
            label = xbmcgui.ControlLabel(
                lx, ROW_CY - 25, lw + ITEM_GAP, 50, text, font=FONT,
                textColor=TEXT_COLOR, alignment=XBFONT_CENTER_Y)
            controls.append(label)
            self.by_key[key] = (glow, label, text)
        window.addControls(controls)
        xbmcgui.Window(10000).setProperty('kodipersonal.bar_built', '1')
        self.window = window
        self.window_id = window_id
        self.controls = controls
        self.items = items
        self.visible = True
        self.log('Button bar on window {} ({}).'.format(window_id, ', '.join(i[1] for i in items)))

    def _alive(self):
        # After a skin reload the window is rebuilt and our controls are gone;
        # the reload also wipes Home properties, so a flag set at build time
        # tells us. (Control.IsVisible on our ids was wrong: Python control ids
        # start at 3000 and can clash with the skin's own controls, which made
        # the bar rebuild itself every tick and never show.)
        return xbmcgui.Window(10000).getProperty('kodipersonal.bar_built') == '1'

    def tick(self):
        try:
            if not self._enabled():
                if self.controls:
                    self._remove()
                    self.log('Button bar switched off in settings.')
                return
            window_id = xbmcgui.getCurrentWindowId()
            self._guess_press(window_id)
            if window_id not in HUB_WINDOWS:
                return
            # A dialog or the keyboard is on top: hide and touch nothing else.
            # Adding or removing controls under an open keyboard is not safe.
            dialog_up = blocking_dialog()
            self._why('dialog {}'.format(dialog_up) if dialog_up else '')
            if dialog_up:
                if self.visible:
                    for c in self.controls:
                        c.setVisible(False)
                    self.visible = False
                return
            from resources.lib.keys import background_playing
            items = wanted_items(background_playing(), window_id)
            if self.controls and (window_id != self.window_id or self.items != items
                                  or not self._alive()):
                self._remove()
            if not self.controls:
                self._build(window_id, items)
            # Hidden while idle, and while a dialog or the keyboard is on top
            # (the bar describes the screen behind it, not the dialog).
            pending = getattr(self, 'pending_flash', None)
            if pending and time.time() - pending[1] < 1.5 and pending[0] in self.by_key:
                self.pending_flash = None
                self.flash(pending[0])
                self.hold_until = time.time() + FLASH_SECONDS
            held = time.time() < getattr(self, 'hold_until', 0)
            idle = not held and xbmc.getGlobalIdleTime() >= IDLE_HIDE_SECONDS
            self._why('idle' if idle else 'shown on {}'.format(window_id))
            if idle and self.visible:
                for c in self.controls:
                    c.setVisible(False)
                self.visible = False
            elif not idle and not self.visible:
                for c in self.controls:
                    c.setVisible(True)
                self.visible = True
        except Exception as exc:
            self.log('Button bar: {}'.format(exc), xbmc.LOGWARNING)
            self.controls = []
            self.items = None
            self.window = None
            self.window_id = None

    def _why(self, reason):
        """Log the bar's state once per change, so the Xbox log shows why it
        is hidden (dialog id, idle) or where it is shown."""
        if reason and reason != getattr(self, 'last_why', None):
            self.last_why = reason
            self.log('Button bar: {}.'.format(reason))

    def stop(self):
        self._remove()
