# -*- coding: utf-8 -*-
# KODI_PERSONAL build: the build's own screens, one look (docs/design).
#
#   select(title, rows, ...)  a list page: title, subtitle, rows with a status
#                             icon, a value on the right and a short line under
#                             the name, a detail panel for the focused row, and
#                             the button hints. layout='side' shows it as a
#                             panel on the right over what is playing.
#   card(title, ...)          one item with poster, meta, text and up to three
#                             buttons (Surprise me, confirmations).
# Both windows are generated from shared design tokens by
# _tools/ui/build_windows.py (resources/skins/Default/1080i/kp_*.xml).
# select() returns the chosen row index or -1 (B); card() returns the button
# index or -1 (B).


import xbmcaddon
import xbmcgui

from resources.lib import kstate, speed

ADDON_PATH = xbmcaddon.Addon('service.kodipersonal.setup').getAddonInfo('path')

COLOURS = {'ready': 'FF66BB6A', 'todo': 'B3FFFFFF', 'attention': 'FFE8AA28', '': 'B3FFFFFF'}
ACTION_BACK = (9, 10, 92)  # parent dir, previous menu, back
ACTION_MOVE = (1, 2, 3, 4, 7)  # left, right, up, down, select
# Which hint glows for an action (every press gets a visible reaction).
ACTION_KEY = {7: 'a', 100: 'a', 9: 'b', 10: 'b', 92: 'b', 117: 'x', 11: 'y'}
PRESS_MS = 70  # how long the glow shows before a press closes the window


HINTS = {}                 # what the buttons do in the open window (hints.for_phones)
CLOSED_OUTSIDE = False     # the last window was closed by Kodi (Home button), not by B


AWAY = 25           # seconds without a button, over a film that plays


def run_modal(window, away=False, until=None):
    """doModal() that also ends when Kodi closes the window itself (Home button,
    Dialog.Close). Plain doModal() keeps waiting then, and with it the whole
    service: no menu, no next episode, no start picture until a restart.
    AWAY: over a film it goes away by itself, like the player's controls.
    UNTIL: a function; the window closes when it says True."""
    import threading
    import xbmc
    global CLOSED_OUTSIDE
    CLOSED_OUTSIDE = False
    outside = []
    done = threading.Event()

    def watch():
        monitor, seen, gone, turn = xbmc.Monitor(), False, 0, 0
        quiet = kstate.Quiet(AWAY) if away and kstate.fullscreen_video() else None
        while not done.wait(0.25) and not monitor.abortRequested():
            turn += 1
            if until and seen and until():
                window.close()
                return
            if quiet and seen and turn % 3 == 0 and quiet.due(window.presses):
                window.close()
                return
            if kstate.dialog_open():
                seen, gone = True, 0
            elif seen:
                gone += 1
                if gone >= 2:
                    outside.append(True)
                    window.close()
                    return

    watcher = threading.Thread(target=watch)
    watcher.daemon = True
    watcher.start()
    try:
        window.doModal()
    finally:
        done.set()
        CLOSED_OUTSIDE = bool(outside)


def _flash(window, action_id):
    key = ACTION_KEY.get(action_id)
    if not key:
        return
    slots = [i for i in range(1, 5) if window.getProperty('hint{}.key'.format(i)) == key]
    for i in slots:
        window.setProperty('hint{}.pressed'.format(i), 'true')

    def clear():
        for i in slots:
            try:
                window.clearProperty('hint{}.pressed'.format(i))
            except Exception:
                pass
    import threading
    threading.Timer(0.3, clear).start()


def _close_after_glow(window):
    import xbmc
    if not getattr(window, 'over_film', False):     # over a film the menu is gone at once
        xbmc.sleep(PRESS_MS)
    window.close()


def status_icon(state):
    return {'ready': 'kp/i/check.png', 'attention': 'kp/status_attention.png'}.get(state, '')


def icon(name):
    """One of ours (_tools/draw_icons.py), the same hand as in the phone app."""
    return 'kp/i/{}.png'.format(name)


def _hints(window, hints):
    HINTS.clear()
    HINTS.update(hints[:4])
    for i, (key, label) in enumerate(hints[:4], 1):
        window.setProperty('hint{}.key'.format(i), key)
        window.setProperty('hint{}.label'.format(i), label)


class _ListWindow(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):
        self.spec = kwargs.pop('spec')
        self.choice, self.presses = -1, 0
        self.over_film, self.side, self.filled = bool(self.spec.get('over_film')), False, False
        super().__init__(*args)

    def onInit(self):
        spec = self.spec
        # Every call on an open window waits for Kodi's next free moment, and
        # over a film those are rare. The side sheet gets by with three: its title
        # and its hints travel with the first row (kp_side.xml).
        self.side = spec.get('layout') == 'side'
        if self.side:
            HINTS.clear()
            HINTS.update(self._hints()[:4])
        else:
            for key in ('title', 'subtitle', 'glow'):
                if spec.get(key):
                    self.setProperty(key, spec[key])
            _hints(self, self._hints())
        self.list = self.getControl(200 if self.side else 100)
        self.fill(spec.get('preselect', 0))
        if self.over_film:
            speed.Menu.shown()

    def _hints(self):
        return self.spec.get('hints') or [('a', 'Select'), ('b', 'Back')]

    def _sheet(self):
        """What the first row of the side sheet carries for the sheet itself."""
        out = {'sheet.title': self.spec.get('title') or '', 'sheet.subtitle': self.spec.get('subtitle') or ''}
        for i, (key, label) in enumerate(self._hints()[:4], 1):
            out['hint{}.key'.format(i)], out['hint{}.label'.format(i)] = key, label
        return out

    @staticmethod
    def _show(item, row):
        item.setLabel(row.get('label', ''))
        item.setLabel2(row.get('line', ''))
        state, value = row.get('status', ''), row.get('value', '')
        item.setProperties({'icon': row.get('icon') or status_icon(state), 'value': value, 'status': state,
                            'switch': value.lower() if row.get('toggle') else '', 'detail': row.get('detail', '')})
        return item

    def fill(self, spot):
        rows = self.spec['rows']
        items = [self._show(xbmcgui.ListItem(offscreen=True), row) for row in rows]
        if any(item.getProperty('icon') for item in items):     # the words stay in one line
            for item in items:
                if not item.getProperty('icon'):
                    item.setProperty('icon', icon('blank'))
        if self.side and items:
            items[0].setProperties(self._sheet())
        if self.filled:
            self.list.reset()
        self.list.addItems(items)
        if spot:
            self.list.selectItem(max(0, min(spot, len(rows) - 1)))
        self.setFocus(self.list)            # an empty list cannot have it, so not before
        self.filled = True

    def onClick(self, control_id):
        if control_id not in (100, 200):
            return
        pick, stay = self.list.getSelectedPosition(), self.spec.get('stay')
        rows = stay(pick) if stay else None
        if rows is None:
            self.choice = pick
            _close_after_glow(self)
            return
        # A switch moves where it is; the menu stays open (it used to close and
        # open again for every one).
        same, self.spec['rows'] = len(rows) == len(self.spec['rows']), rows
        if same:
            for n, row in enumerate(rows):
                if self._show(self.list.getListItem(n), row).getProperty('icon') == '':
                    self.list.getListItem(n).setProperty('icon', icon('blank'))
        else:
            self.fill(pick)

    def onAction(self, action):
        self.presses += 1
        if not self.side:
            _flash(self, action.getId())
        if action.getId() in ACTION_BACK:
            self.choice = -1
            _close_after_glow(self)
        elif action.getId() in ACTION_MOVE:
            # Something took the focus away (owner, 2026-12-23: "we cannot control
            # it"): the first press takes it back instead of doing nothing.
            try:
                self.getFocusId()
            except RuntimeError:
                self.setFocus(self.list)


def select(title, rows, subtitle='', preselect=0, layout='page', hints=None, glow='', away=False, stay=None):
    """rows: [{'label', 'line', 'value', 'toggle' (On and Off as a
    switch), 'status' ('ready'|'todo'|'attention'), 'detail', 'icon'}]. Returns the index
    picked, or -1. STAY(index): does it with the menu open and returns the rows as
    they are now, or None to close with this index."""
    window = _ListWindow('kp_side.xml' if layout == 'side' else 'kp_list.xml', ADDON_PATH, 'Default', '1080i', spec={
        'title': title, 'subtitle': subtitle, 'rows': rows, 'preselect': preselect,
        'layout': layout, 'hints': hints, 'glow': glow, 'stay': stay, 'over_film': away})
    run_modal(window, away)
    choice = window.choice
    del window
    return choice


class _CardWindow(xbmcgui.WindowXMLDialog):
    KEYS = ('kicker', 'title', 'meta', 'text', 'poster', 'fanart', 'glow')

    def __init__(self, *args, **kwargs):
        self.spec = kwargs.pop('spec')
        self.choice = -1
        super().__init__(*args)

    def onInit(self):
        spec = self.spec
        for key in self.KEYS:
            self.setProperty(key, spec.get(key) or '')
        buttons = spec.get('buttons') or []
        for i in range(3):
            self.setProperty('button{}'.format(i), buttons[i] if i < len(buttons) else '')
        _hints(self, spec.get('hints') or [('a', 'Select'), ('b', 'Back')])
        self.setFocusId(300)

    def onClick(self, control_id):
        if 300 <= control_id <= 302:
            self.choice = control_id - 300
            _close_after_glow(self)

    def onAction(self, action):
        _flash(self, action.getId())
        if action.getId() in ACTION_BACK:
            self.choice = -1
            _close_after_glow(self)


class _GuideWindow(_CardWindow):
    KEYS = ('kicker', 'title', 'text', 'icon', 'code', 'code_text', 'code_place',
            'line1', 'line2', 'line3', 'line4', 'line5', 'mark1', 'mark2', 'mark3', 'mark4', 'mark5')


def card(title, buttons, kicker='', meta='', text='', poster='', fanart='', glow='', hints=None, until=None):
    window = _CardWindow('kp_card.xml', ADDON_PATH, 'Default', '1080i', spec={
        'title': title, 'buttons': buttons, 'kicker': kicker, 'meta': meta, 'text': text,
        'poster': poster, 'fanart': fanart, 'glow': glow, 'hints': hints})
    run_modal(window, until=until)
    choice = window.choice
    del window
    return choice


def guide(title, lines, buttons, kicker='', text='', icon='', address='', marks=()):
    """A step of the setup: LINES with a number (or the pictures MARKS), BUTTONS, and the web ADDRESS as a code
    for the phone. Returns the button index or -1."""
    import os
    import time
    import xbmcvfs
    from resources.lib import files as disk, qr
    spec = dict({'title': title, 'kicker': kicker, 'text': text, 'icon': icon, 'buttons': buttons},
                **{'line{}'.format(n): x for n, x in enumerate(lines[:5], 1)})
    spec.update({'mark{}'.format(n): x for n, x in enumerate(marks, 1)})
    picture = ''
    if address:
        picture = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(
            'service.kodipersonal.setup').getAddonInfo('profile')), 'page_{}.png'.format(int(time.time())))
        try:
            disk.write(picture, qr.png(address, 440, 440, share=72))
            spec.update(code=picture, code_text='Scan it with your phone', code_place=address.partition('://')[2].rstrip('/'))
        except Exception:           # the address is in the lines too
            picture = ''
    window = _GuideWindow('kp_guide.xml', ADDON_PATH, 'Default', '1080i', spec=spec)
    try:
        run_modal(window)
    finally:
        if picture:
            try:
                os.remove(picture)
            except OSError:
                pass
    choice = window.choice
    del window
    return choice


class _ScreenOff(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):
        self.title = kwargs.pop('title', '')
        super().__init__(*args)

    def onInit(self):
        self.setProperty('title', self.title)

    def onAction(self, action):
        self.close()  # any button wakes the screen

    def onClick(self, control_id):
        self.close()


def screen_off(title=''):
    """Black screen with a faint drifting clock; playback keeps going."""
    window = _ScreenOff('kp_screenoff.xml', ADDON_PATH, 'Default', '1080i', title=title)
    run_modal(window)
    del window
