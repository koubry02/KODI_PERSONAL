# -*- coding: utf-8 -*-
"""Button test page: asks for one button at a time and ticks it off.

A full-screen page that catches every button Kodi receives, so nothing behind
it reacts. It asks "Press A", then "Press B", and so on. A button that never
reaches Kodi (LB, RB and the triggers on Xbox) gets "no signal" after a few
seconds and the test moves on. A different button than the one asked for is
named on screen and the test waits. Tapping B three times closes the page at
any time. The result is returned to the caller for the report and the log.

Button codes are Kodi's remote codes on Xbox (xbmc/input/remote/IRRemote.h);
actions are the fallback when a press arrives without a code.
"""

import os
import threading
import time

import xbmc
import xbmcgui

STEP_SECONDS = 7          # wait for a button before "no signal"
TRIPLE_B_SECONDS = 1.6    # three B taps within this time close the page
SUMMARY_SECONDS = 90      # the summary closes by itself after this

# Remote codes (IRRemote.h) and action ids (ActionIDs.h).
CODE_NAMES = {
    11: 'A or OK', 216: 'B or Back', 236: 'X', 195: 'Y', 213: 'View', 247: 'Menu',
    166: 'Up', 167: 'Down', 169: 'Left', 168: 'Right',
    234: 'Play', 230: 'Pause', 224: 'Stop', 226: 'Rewind', 227: 'Fast-forward',
    210: 'Channel up', 211: 'Channel down', 223: 'Next', 221: 'Previous', 229: 'Title',
}
ACTION_NAMES = {
    7: 'A or OK', 92: 'B or Back', 10: 'B or Back', 117: 'X', 11: 'Y', 18: 'View',
    3: 'Up', 4: 'Down', 1: 'Left', 2: 'Right', 68: 'Play', 12: 'Pause', 229: 'Play',
    13: 'Stop', 78: 'Rewind', 77: 'Fast-forward', 5: 'Channel up', 6: 'Channel down',
}
BACK_CODES = {216}
BACK_ACTIONS = {92, 10}

# (prompt, accepted names, glyph or None). Names come from the maps above.
# None as accepted names: the button has no known code on Xbox; any unknown
# press counts and is reported with its code.
CONTROLLER = (
    ('A', {'A or OK'}, 'a'),
    ('B', {'B or Back'}, 'b'),
    ('X', {'X'}, 'x'),
    ('Y', {'Y'}, 'y'),
    ('View (two squares)', {'View'}, 'view'),
    ('Menu (three lines)', {'Menu'}, 'menu'),
    ('Up on the d-pad', {'Up'}, None),
    ('Down on the d-pad', {'Down'}, None),
    ('Left on the d-pad', {'Left'}, None),
    ('Right on the d-pad', {'Right'}, None),
    ('LB (left bumper)', None, None),
    ('RB (right bumper)', None, None),
    ('LT (left trigger)', None, None),
    ('RT (right trigger)', None, None),
)
REMOTE = (
    ('OK (centre of the ring)', {'A or OK'}, None),
    ('Back (arrow)', {'B or Back'}, None),
    ('Up on the ring', {'Up'}, None),
    ('Down on the ring', {'Down'}, None),
    ('Left on the ring', {'Left'}, None),
    ('Right on the ring', {'Right'}, None),
    ('View (two squares)', {'View'}, 'view'),
    ('Menu (three lines)', {'Menu'}, 'menu'),
    ('X', {'X'}, 'x'),
    ('Y', {'Y'}, 'y'),
    ('A', {'A or OK'}, 'a'),
    ('B', {'B or Back'}, 'b'),
    ('Play/Pause', {'Play', 'Pause'}, None),
    ('Rewind', {'Rewind'}, None),
    ('Fast-forward', {'Fast-forward'}, None),
    ('Channel up', {'Channel up'}, None),
    ('Channel down', {'Channel down'}, None),
)

TEST_PROPERTY = 'kodipersonal.buttontest'


def name_of(code, action_id):
    if code in CODE_NAMES:
        return CODE_NAMES[code]
    if code:
        return 'unknown button (code {})'.format(code)
    return ACTION_NAMES.get(action_id, 'unknown (action {})'.format(action_id))


class ButtonTestWindow(xbmcgui.WindowDialog):

    def __init__(self, title, steps, media_dir):
        super(ButtonTestWindow, self).__init__()
        self.steps = steps
        self.media = media_dir
        self.index = 0
        self.results = []          # (prompt, status, detail)
        self.b_taps = []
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
        self.listing = xbmcgui.ControlTextBox(160, 240, 1600, 700, font='font13',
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
        prompt, _names, glyph = self.steps[self.index]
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
            mark = {'ok': '[COLOR FF61B442]OK[/COLOR]',
                    'none': '[COLOR FFDE3930]no signal[/COLOR]'}.get(status, status)
            lines.append('{}   {}{}'.format(mark, prompt, '   ' + detail if detail else ''))
        self.listing.setText('\n'.join(lines))
        self.listing.setVisible(True)

    # -- flow -----------------------------------------------------------
    def _record(self, status, detail=''):
        prompt = self.steps[self.index][0]
        self.results.append((prompt, status, detail))
        self.index += 1
        self.step_started = time.time()
        if self.index >= len(self.steps):
            self._show_summary()
        else:
            self._show_step()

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
                        self.note.setLabel('No signal yet... {} s'.format(int(left) + 1))
                elif time.time() - self.finished_at > SUMMARY_SECONDS:
                    self._close()

    def _close(self):
        self.closing = True
        self.close()

    def onAction(self, action):
        code = action.getButtonCode() & 0xFFF
        action_id = action.getId()
        name = name_of(code, action_id)
        with self.lock:
            if self.closing:
                return
            now = time.time()
            if code in BACK_CODES or (not code and action_id in BACK_ACTIONS):
                self.b_taps = [t for t in self.b_taps if now - t < TRIPLE_B_SECONDS] + [now]
                if len(self.b_taps) >= 3:
                    self._close()
                    return
            if self.finished_at is not None:
                return
            prompt, accepted, _glyph = self.steps[self.index]
            if accepted is None:
                if name.startswith('unknown'):
                    self._record('ok', name)
                else:
                    self.note.setLabel('That was {}. Press {}, or wait.'.format(name, prompt))
                return
            if name in accepted:
                self._record('ok')
            else:
                self.note.setLabel('That was {}. Press {}.'.format(name, prompt))


def run_button_test(media_dir, log):
    """Ask which device, run the page, return (device, results) or None."""
    pick = xbmcgui.Dialog().select('Button test: which one is in your hand?',
                                   ['Xbox controller', 'Media remote'])
    if pick < 0:
        return None
    device, steps = (('controller', CONTROLLER) if pick == 0 else ('remote', REMOTE))
    home = xbmcgui.Window(10000)
    home.setProperty(TEST_PROPERTY, 'true')   # keys.py ignores buttons meanwhile
    try:
        window = ButtonTestWindow('Button test: {}'.format(
            'Xbox controller' if pick == 0 else 'media remote'), steps, media_dir)
        window.timer.start()
        window.doModal()
        window.closing = True
        results = list(window.results)
        del window
    finally:
        home.clearProperty(TEST_PROPERTY)
    for prompt, status, detail in results:
        log('Button test ({}): {}: {}{}'.format(device, prompt, status, ' ' + detail if detail else ''))
    return device, results
