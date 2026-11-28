# -*- coding: utf-8 -*-
# Xbox controller button hints on the Home screen.
#
# A small bar at the bottom of Home shows what the controller buttons do, using
# Kodi's default gamepad keymap (system/keymaps/joystick.xml):
#   A = Select (hold: context menu), B = Back (hold on Home: power menu),
#   X = context menu (Options), Y = full screen (back to what is playing),
#   Menu = player controls (only shown while something plays).
# The bar is drawn by adding image and label controls to the Home window
# (window id 10000) from the setup service, so Arctic Fuse 3 itself is never
# edited. A skin reload drops added controls, so tick() re-adds them when they
# go missing. The bar hides after a few seconds without input and comes back on
# the next button press. Off switch: the add-on's General settings.

import os

import xbmc
import xbmcgui

HOME_WINDOW = 10000
IDLE_HIDE_SECONDS = 8
BAR_Y = 1000          # skin coordinates (Arctic Fuse 3 is 1920x1080)
BAR_H = 56
GLYPH = 40
CHAR_W = 15           # rough width of one character of font13 at 1080p
ITEM_GAP = 32         # space after each label
GAP = 10
PAD = 24
FONT = 'font13'       # Kodi falls back to font13, which every skin must define
XBFONT_CENTER_Y = 0x00000004

ITEMS = (
    ('a', 'Select', False),
    ('b', 'Back', False),
    ('x', 'Options', False),
    ('y', 'Playing', True),
    ('menu', 'Player', True),
)


class ButtonHints(object):
    def __init__(self, addon, log, media_dir):
        self.addon = addon
        self.log = log
        self.media = media_dir
        self.controls = []
        self.layout = None
        self.visible = False
        self.window = None

    def _enabled(self):
        try:
            return self.addon.getSettingBool('show_button_hints')
        except Exception:
            return True

    def _wanted_items(self, playing):
        return tuple(i for i in ITEMS if playing or not i[2])

    def _remove(self):
        if self.window is not None and self.controls:
            try:
                self.window.removeControls(self.controls)
            except Exception:
                pass
        self.controls = []
        self.layout = None
        self.visible = False

    def _build(self, items):
        self.window = xbmcgui.Window(HOME_WINDOW)
        widths = [len(text) * CHAR_W for _k, text, _p in items]
        width = PAD * 2 + sum(GLYPH + GAP + w + ITEM_GAP for w in widths) - ITEM_GAP
        x0 = (1920 - width) // 2
        cap = BAR_H // 2
        controls = [
            xbmcgui.ControlImage(x0, BAR_Y, cap, BAR_H,
                                 os.path.join(self.media, 'bar_left.png'), aspectRatio=0),
            xbmcgui.ControlImage(x0 + cap, BAR_Y, width - 2 * cap, BAR_H,
                                 os.path.join(self.media, 'bar_mid.png'), aspectRatio=0),
            xbmcgui.ControlImage(x0 + width - cap, BAR_Y, cap, BAR_H,
                                 os.path.join(self.media, 'bar_right.png'), aspectRatio=0),
        ]
        x = x0 + PAD
        gy = BAR_Y + (BAR_H - GLYPH) // 2
        for (key, text, _only_playing), label_w in zip(items, widths):
            controls.append(xbmcgui.ControlImage(
                x, gy, GLYPH, GLYPH, os.path.join(self.media, key + '.png'), aspectRatio=2))
            controls.append(xbmcgui.ControlLabel(
                x + GLYPH + GAP, BAR_Y, label_w + ITEM_GAP, BAR_H, text, font=FONT,
                textColor='FFFFFFFF', alignment=XBFONT_CENTER_Y))
            x += GLYPH + GAP + label_w + ITEM_GAP
        self.window.addControls(controls)
        self.controls = controls
        self.layout = items
        self.visible = True
        self.log('Button hints shown on Home ({}).'.format(', '.join(i[1] for i in items)))

    def _alive(self):
        # After a skin reload the Home window is rebuilt and our controls are gone.
        try:
            return bool(xbmc.getCondVisibility(
                'Control.IsVisible({})'.format(self.controls[0].getId()))) or not self.visible
        except Exception:
            return False

    def tick(self):
        try:
            on_home = xbmcgui.getCurrentWindowId() == HOME_WINDOW
            if not self._enabled():
                if self.controls:
                    self._remove()
                    self.log('Button hints switched off in settings.')
                return
            if not on_home:
                return
            playing = bool(xbmc.getCondVisibility('Player.HasMedia'))
            items = self._wanted_items(playing)
            if self.controls and (self.layout != items or not self._alive()):
                self._remove()
            if not self.controls:
                self._build(items)
            idle = xbmc.getGlobalIdleTime() >= IDLE_HIDE_SECONDS
            if idle and self.visible:
                for c in self.controls:
                    c.setVisible(False)
                self.visible = False
            elif not idle and not self.visible:
                for c in self.controls:
                    c.setVisible(True)
                self.visible = True
        except Exception as exc:
            self.log('Button hints: {}'.format(exc), xbmc.LOGWARNING)
            self.controls = []
            self.layout = None

    def stop(self):
        self._remove()
