# -*- coding: utf-8 -*-
"""Button test page: asks for one button at a time and records what arrives.

While the page is open, a temporary keymap
(special://profile/keymaps/kodipersonal_buttontest.xml) makes every button
report its own name to the service with
NotifyAll(service.kodipersonal.setup,btn.<source>.<name>), for both ways Kodi
can read Xbox input:

  joystick  a game controller (Kodi 22 on Xbox reads the Xbox controller this
            way: Kodi's default layout sends Y as FullScreen)
  remote    the media remote and Kodi 21's controller handling
            (xbmc/platform/win10/input/RemoteControlXbox.cpp)

So no button does anything else during the test. The page asks "Press A",
"Press B", ... and records whatever arrives for each prompt, then moves on.
A button that never reaches Kodi gets "no signal" after a few seconds. Three
quick B taps close the page. Anything that still arrives as a plain action is
recorded with its action id and button code. The keymap is removed when the
page closes (and on the next start if Kodi stopped in between).
"""

import os
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

STEP_SECONDS = 7          # wait for a button before "no signal"
TRIPLE_B_SECONDS = 1.6    # three B taps within this time close the page
DEBOUNCE_SECONDS = 0.35   # ignore repeats right after a recorded press
SUMMARY_SECONDS = 120     # the summary closes by itself after this
KEYMAP_FILE = 'kodipersonal_buttontest.xml'
TEST_PROPERTY = 'kodipersonal.buttontest'
NOTIFY = 'NotifyAll(service.kodipersonal.setup,btn.{}.{})'

JOYSTICK_BUTTONS = ('a', 'b', 'x', 'y', 'start', 'back', 'guide', 'up', 'down', 'left', 'right',
                    'leftbumper', 'rightbumper', 'lefttrigger', 'righttrigger',
                    'leftthumb', 'rightthumb')
JOYSTICK_STICKS = ('leftstick', 'rightstick')
REMOTE_BUTTONS = ('select', 'back', 'contentsmenu', 'info', 'display', 'menu', 'title',
                  'play', 'pause', 'stop', 'forward', 'reverse', 'skipplus', 'skipminus',
                  'pageplus', 'pageminus', 'record', 'up', 'down', 'left', 'right')
B_NAMES = {'joystick.b', 'remote.back'}

ACTION_NAMES = {
    1: 'Left', 2: 'Right', 3: 'Up', 4: 'Down', 5: 'PageUp', 6: 'PageDown', 7: 'Select',
    9: 'ParentDir', 10: 'PreviousMenu', 11: 'Info', 12: 'Pause', 13: 'Stop',
    14: 'NextItem', 15: 'PrevItem', 18: 'FullScreen', 24: 'OSD', 77: 'FastForward',
    78: 'Rewind', 79: 'Play', 92: 'Back', 117: 'ContextMenu', 229: 'PlayPause',
}

CONTROLLER = (
    ('A', 'a'), ('B', 'b'), ('X', 'x'), ('Y', 'y'),
    ('View (two squares)', 'view'), ('Menu (three lines)', 'menu'),
    ('Up on the d-pad', None), ('Down on the d-pad', None),
    ('Left on the d-pad', None), ('Right on the d-pad', None),
    ('LB (left bumper)', None), ('RB (right bumper)', None),
    ('LT (left trigger)', None), ('RT (right trigger)', None),
    ('Left stick click', None), ('Right stick click', None),
)
REMOTE = (
    ('OK (centre of the ring)', None), ('Back (arrow)', None),
    ('Up on the ring', None), ('Down on the ring', None),
    ('Left on the ring', None), ('Right on the ring', None),
    ('View (two squares)', 'view'), ('Menu (three lines)', 'menu'),
    ('X', 'x'), ('Y', 'y'), ('A', 'a'), ('B', 'b'),
    ('Play/Pause', None), ('Rewind', None), ('Fast-forward', None),
    ('Channel up', None), ('Channel down', None),
)

_current = None   # the open window, for on_button()


def _keymap_path():
    return os.path.join(xbmcvfs.translatePath('special://profile/keymaps/'), KEYMAP_FILE)


def build_keymap_xml():
    joy = ['      <{0}>{1}</{0}>'.format(b, NOTIFY.format('joystick', b)) for b in JOYSTICK_BUTTONS]
    for stick in JOYSTICK_STICKS:
        for direction in ('up', 'down', 'left', 'right'):
            joy.append('      <{0} direction="{1}">{2}</{0}>'.format(
                stick, direction, NOTIFY.format('joystick', '{}{}'.format(stick, direction))))
    rem = ['      <{0}>{1}</{0}>'.format(b, NOTIFY.format('remote', b)) for b in REMOTE_BUTTONS]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!-- Temporary button test from service.kodipersonal.setup. Removed automatically. -->\n'
            '<keymap>\n  <global>\n'
            '    <joystick profile="game.controller.default">\n' + '\n'.join(joy) + '\n    </joystick>\n'
            '    <remote>\n' + '\n'.join(rem) + '\n    </remote>\n'
            '  </global>\n</keymap>\n')


def install_keymap():
    path = _keymap_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(build_keymap_xml())
    xbmc.executebuiltin('Action(reloadkeymaps)')


def remove_keymap():
    path = _keymap_path()
    if os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            return False
        xbmc.executebuiltin('Action(reloadkeymaps)')
        return True
    return False


def on_button(name):
    """Called by the service monitor for NotifyAll btn.<source>.<name>."""
    window = _current
    if window is not None:
        window.press(name)


class ButtonTestWindow(xbmcgui.WindowDialog):

    def __init__(self, title, steps, media_dir):
        super(ButtonTestWindow, self).__init__()
        self.steps = steps
        self.media = media_dir
        self.index = 0
        self.results = []          # (prompt, status, detail)
        self.b_taps = []
        self.last_record = 0
        self.step_started = time.time()
        self.finished_at = None
        self.closing = False
        self.lock = threading.Lock()
        black = os.path.join(media_dir, 'black.png')
        self.addControl(xbmcgui.ControlImage(0, 0, 1920, 1080, black, aspectRatio=0))
        self.title = xbmcgui.ControlLabel(160, 110, 1600, 50, title, font='font13',
                                          textColor='FFFFFFFF')
        self.counter = xbmcgui.ControlLabel(160, 160, 1600, 40, '', font='font13',
                                            textColor='88FFFFFF')
        self.glyph = xbmcgui.ControlImage(880, 300, 160, 160, black, aspectRatio=2)
        self.prompt = xbmcgui.ControlLabel(160, 500, 1600, 60, '', font='font13',
                                           textColor='FFFFFFFF', alignment=2)
        self.note = xbmcgui.ControlLabel(160, 570, 1600, 50, '', font='font13',
                                         textColor='AAFFFFFF', alignment=2)
        self.listing = xbmcgui.ControlTextBox(160, 220, 1600, 740, font='font13',
                                              textColor='DDFFFFFF')
        self.footer = xbmcgui.ControlLabel(160, 980, 1600, 40,
                                           'Tap B three times to close this test.',
                                           font='font13', textColor='77FFFFFF', alignment=2)
        for c in (self.title, self.counter, self.glyph, self.prompt, self.note,
                  self.listing, self.footer):
            self.addControl(c)
        self.listing.setVisible(False)
        self._show_step()
        self.timer = threading.Thread(target=self._tick)
        self.timer.daemon = True

    # -- drawing --------------------------------------------------------
    def _show_step(self, note=''):
        prompt, glyph = self.steps[self.index]
        self.counter.setLabel('Button {} of {}'.format(self.index + 1, len(self.steps)))
        if glyph:
            self.glyph.setImage(os.path.join(self.media, glyph + '.png'))
        self.glyph.setVisible(bool(glyph))
        self.prompt.setLabel('[B]Press {}[/B]'.format(prompt))
        self.note.setLabel(note)

    def _show_summary(self):
        self.finished_at = time.time()
        for c in (self.glyph, self.prompt, self.note):
            c.setVisible(False)
        self.counter.setLabel('Done. Take a photo of this list.')
        lines = []
        for prompt, status, detail in self.results:
            if status == 'none':
                lines.append('[COLOR FFDE3930]no signal[/COLOR]   {}'.format(prompt))
            else:
                lines.append('{}   [COLOR FF61B442]{}[/COLOR]'.format(prompt, detail))
        self.listing.setText('\n'.join(lines))
        self.listing.setVisible(True)

    # -- flow -----------------------------------------------------------
    def _record(self, status, detail=''):
        prompt = self.steps[self.index][0]
        self.results.append((prompt, status, detail))
        self.index += 1
        self.step_started = time.time()
        self.last_record = time.time()
        if self.index >= len(self.steps):
            self._show_summary()
        else:
            self._show_step('Got: {}'.format(detail) if detail else 'No signal for the last one.')

    def _tick(self):
        while not self.closing:
            xbmc.sleep(250)
            with self.lock:
                if self.closing:
                    return
                if self.finished_at is None:
                    left = STEP_SECONDS - (time.time() - self.step_started)
                    if left <= 0:
                        self._record('none')
                    elif left < STEP_SECONDS - 2:
                        self.note.setLabel('Waiting... {} s'.format(int(left) + 1))
                elif time.time() - self.finished_at > SUMMARY_SECONDS:
                    self._close()

    def _close(self):
        self.closing = True
        self.close()

    def press(self, detail, is_b=None):
        with self.lock:
            if self.closing:
                return
            now = time.time()
            if is_b is None:
                is_b = detail in B_NAMES
            if is_b:
                self.b_taps = [t for t in self.b_taps if now - t < TRIPLE_B_SECONDS] + [now]
                if len(self.b_taps) >= 3:
                    self._close()
                    return
            if self.finished_at is not None or now - self.last_record < DEBOUNCE_SECONDS:
                return
            self._record('ok', detail)

    def onAction(self, action):
        # Buttons from the test keymap arrive as built-in functions (id 122) and
        # are reported through on_button(); record anything else as it is.
        action_id = action.getId()
        if action_id in (0, 122, 107):     # none, built-in, mouse move
            return
        code = action.getButtonCode()
        detail = 'action {} ({}), code {}'.format(
            ACTION_NAMES.get(action_id, action_id), action_id, code)
        self.press(detail, is_b=action_id in (92, 10))


def run_button_test(media_dir, log):
    """Ask which device, run the page, return (device, results) or None."""
    global _current
    pick = xbmcgui.Dialog().select('Button test: which one is in your hand?',
                                   ['Xbox controller', 'Media remote'])
    if pick < 0:
        return None
    device, steps = (('controller', CONTROLLER) if pick == 0 else ('remote', REMOTE))
    home = xbmcgui.Window(10000)
    home.setProperty(TEST_PROPERTY, 'true')   # keys.py ignores buttons meanwhile
    results = []
    try:
        install_keymap()
        window = ButtonTestWindow('Button test: {}'.format(
            'Xbox controller' if pick == 0 else 'media remote'), steps, media_dir)
        _current = window
        window.timer.start()
        from resources.lib import ui
        ui.run_modal(window)
        window.closing = True
        results = list(window.results)
        del window
    finally:
        _current = None
        remove_keymap()
        home.clearProperty(TEST_PROPERTY)
    for prompt, status, detail in results:
        log('Button test ({}): {}: {}'.format(device, prompt, detail if status == 'ok' else 'no signal'))
    return device, results
