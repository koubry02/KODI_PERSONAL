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

from resources.lib import kstate

ADDON_PATH = xbmcaddon.Addon('service.kodipersonal.setup').getAddonInfo('path')

COLOURS = {'ready': 'FF66BB6A', 'todo': 'B3FFFFFF', 'attention': 'FFE8AA28', '': 'B3FFFFFF'}
ACTION_BACK = (9, 10, 92)  # parent dir, previous menu, back
ACTION_MOVE = (1, 2, 3, 4, 7)  # left, right, up, down, select
# Which hint glows for an action (every press gets a visible reaction).
ACTION_KEY = {7: 'a', 100: 'a', 9: 'b', 10: 'b', 92: 'b', 117: 'x', 11: 'y'}
PRESS_MS = 70  # how long the glow shows before a press closes the window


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
    xbmc.sleep(PRESS_MS)
    window.close()


def status_icon(state):
    return 'kp/status_{}.png'.format(state) if state else ''


def _hints(window, hints):
    for i, (key, label) in enumerate(hints[:4], 1):
        window.setProperty('hint{}.key'.format(i), key)
        window.setProperty('hint{}.label'.format(i), label)


class _ListWindow(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):
        self.spec = kwargs.pop('spec')
        self.choice, self.presses = -1, 0
        super().__init__(*args)

    def onInit(self):
        spec = self.spec
        # Every call on the window waits for Kodi's next picture (24 of them a
        # second over a film), so only what is there is set, and the rows are
        # built off screen and handed over in one go.
        for key in ('title', 'subtitle', 'glow', 'layout'):
            if spec.get(key):
                self.setProperty(key, spec[key])
        _hints(self, spec.get('hints') or [('a', 'Select'), ('b', 'Back')])
        cid = 200 if spec.get('layout') == 'side' else 100
        self.list = self.getControl(cid)
        items = []
        for row in spec['rows']:
            item = xbmcgui.ListItem(row.get('label', ''), row.get('line', ''), offscreen=True)
            state = row.get('status', '')
            item.setProperties({'icon': row.get('icon') or status_icon(state),
                                'value': row.get('value', ''), 'status': state,
                                'detail': row.get('detail', '')})
            items.append(item)
        self.list.reset()
        self.list.addItems(items)
        if spec.get('preselect'):
            self.list.selectItem(max(0, min(spec.get('preselect', 0), len(spec['rows']) - 1)))
        self.setFocus(self.list)

    def onClick(self, control_id):
        if control_id in (100, 200):
            self.choice = self.list.getSelectedPosition()
            _close_after_glow(self)

    def onAction(self, action):
        self.presses += 1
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


def select(title, rows, subtitle='', preselect=0, layout='page', hints=None, glow='', away=False):
    """rows: [{'label', 'line', 'value', 'status' ('ready'|'todo'|'attention'),
    'detail', 'icon'}]. Returns the index picked, or -1."""
    window = _ListWindow('kp_list.xml', ADDON_PATH, 'Default', '1080i', spec={
        'title': title, 'subtitle': subtitle, 'rows': rows, 'preselect': preselect,
        'layout': layout, 'hints': hints, 'glow': glow})
    run_modal(window, away)
    choice = window.choice
    del window
    return choice


class _CardWindow(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):
        self.spec = kwargs.pop('spec')
        self.choice = -1
        super().__init__(*args)

    def onInit(self):
        spec = self.spec
        for key in ('kicker', 'title', 'meta', 'text', 'poster', 'fanart', 'glow'):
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


def card(title, buttons, kicker='', meta='', text='', poster='', fanart='', glow='', hints=None, until=None):
    window = _CardWindow('kp_card.xml', ADDON_PATH, 'Default', '1080i', spec={
        'title': title, 'buttons': buttons, 'kicker': kicker, 'meta': meta, 'text': text,
        'poster': poster, 'fanart': fanart, 'glow': glow, 'hints': hints})
    run_modal(window, until=until)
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
