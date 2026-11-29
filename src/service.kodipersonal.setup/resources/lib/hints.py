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

DEFAULT_ITEMS = (
    ('a', 'Select'),
    ('b', 'Back'),
    ('x', 'Options'),
    ('y', 'Search'),
)
BACKGROUND_ITEMS = (
    ('a', 'Select'),
    ('b', 'Back'),
    ('x', 'Options'),
    ('y', 'Now playing'),
    ('view', 'Stop'),
)


# Per-screen button bars (window id -> items), used when nothing plays behind.
SCREEN_ITEMS = {
    11106: (('a', 'Watch'), ('b', 'Back'), ('x', 'Options'), ('y', 'Search')),   # Live TV
    11104: (('a', 'Play'), ('b', 'Back'), ('x', 'Options'), ('y', 'Search')),    # YouTube
}


def _a_label(window_id):
    """What A does on the focused thing, in one word."""
    if window_id == 11106:
        return 'Watch'
    if xbmc.getCondVisibility('Control.HasFocus(300)'):
        return 'Open'                       # the tab bar
    if xbmc.getCondVisibility('ListItem.IsFolder'):
        return 'Open'
    if xbmc.getCondVisibility('ListItem.IsPlayable') or \
            xbmc.getInfoLabel('ListItem.DBType') in ('movie', 'episode', 'video', 'musicvideo'):
        return 'Play'
    return 'Select'


def wanted_items(playing_behind, window_id=None):
    """The bar for what is on screen now: A says what it will do, B only shows
    when it does something (not on the For You tab bar)."""
    base = BACKGROUND_ITEMS if playing_behind else SCREEN_ITEMS.get(window_id, DEFAULT_ITEMS)
    on_home_tabs = window_id == HOME_WINDOW and xbmc.getCondVisibility('Control.HasFocus(300)')
    out = []
    for key, text in base:
        if key == 'a':
            text = _a_label(window_id)
        if key == 'b' and on_home_tabs:
            continue
        out.append((key, text))
    return tuple(out)


ACTIVE = None   # the running bar, for flash() from keys.py
FLASH_SECONDS = 0.3


def flash(key):
    """A button we handle was pressed: its glyph and label glow briefly."""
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
            glow.setVisible(True)
            label.setLabel(text, textColor='FFFFFFFF')
        except Exception:
            return

        def revert():
            try:
                glow.setVisible(False)
                label.setLabel(text, textColor=TEXT_COLOR)
            except Exception:
                pass
        import threading
        threading.Timer(FLASH_SECONDS, revert).start()

    def start(self, monitor, interval=0.25):
        """Run the bar in its own loop, so it follows focus quickly."""
        import threading

        def loop():
            while not monitor.abortRequested():
                self.tick()
                if monitor.waitForAbort(interval):
                    break
            self.stop()
        threading.Thread(target=loop, name='kodipersonal-buttonbar', daemon=True).start()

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
            glow = xbmcgui.ControlImage(gx - 40, ROW_CY - 57, GLYPH + 80, 114,
                                        os.path.join(self.media, 'glow.png'), aspectRatio=0,
                                        colorDiffuse='DDFFFFFF')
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
        for glow in glows:
            glow.setVisible(False)
        self.window = window
        self.window_id = window_id
        self.controls = controls
        self.items = items
        self.visible = True
        self.log('Button bar on window {} ({}).'.format(window_id, ', '.join(i[1] for i in items)))

    def _alive(self):
        # After a skin reload the window is rebuilt and our controls are gone.
        if not self.visible:
            return True
        try:
            return bool(xbmc.getCondVisibility(
                'Control.IsVisible({})'.format(self.controls[0].getId())))
        except Exception:
            return False

    def tick(self):
        try:
            if not self._enabled():
                if self.controls:
                    self._remove()
                    self.log('Button bar switched off in settings.')
                return
            window_id = xbmcgui.getCurrentWindowId()
            if window_id not in HUB_WINDOWS:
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
            idle = xbmc.getGlobalIdleTime() >= IDLE_HIDE_SECONDS or \
                xbmc.getCondVisibility('System.HasActiveModalDialog') or \
                xbmc.getCondVisibility('Window.IsActive(virtualkeyboard)')
            if idle and self.visible:
                for c in self.controls:
                    c.setVisible(False)
                self.visible = False
            elif not idle and not self.visible:
                glows = [parts[0] for parts in self.by_key.values()]
                for c in self.controls:
                    if c not in glows:  # press glows only show on a press
                        c.setVisible(True)
                self.visible = True
        except Exception as exc:
            self.log('Button bar: {}'.format(exc), xbmc.LOGWARNING)
            self.controls = []
            self.items = None
            self.window = None
            self.window_id = None

    def stop(self):
        self._remove()
