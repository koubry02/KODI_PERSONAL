# -*- coding: utf-8 -*-
# Lune: how fast the player is on the real console, in the log (owner,
# 2027-01-02: "player is very slow, veeeery slow"). The test box here cannot
# show it, so the build measures itself: nothing on screen, a line a minute while
# a film plays, one for every menu, and one for every step that took long.
import time

import xbmc

from resources.lib import kstate

EVERY = 60
LONG = 0.3              # seconds a step of the service may take while a film plays
_ASKED = {}             # request -> when its button was pressed


def asked(name):
    _ASKED[name] = time.time()


def taken(name):
    """A request is being dealt with: how long did it wait?"""
    return time.time() - _ASKED.pop(name, time.time())


class Menu(object):
    """One menu over the film, from the button to its rows on screen."""
    now = None

    def __init__(self, name):
        self.name, self.waited, self.began = name, taken(name), time.time()
        Menu.now = self

    @staticmethod
    def shown():
        menu, Menu.now = Menu.now, None
        if menu and kstate.has_video():
            xbmc.log('[KODIPERSONAL] Speed: {} on screen after {:.0f} ms, of which {:.0f} waiting for its turn.'.format(
                menu.name, 1000 * (time.time() - menu.began + menu.waited), 1000 * menu.waited), xbmc.LOGINFO)


class Meter(object):
    def __init__(self, addon, log, jsonrpc):
        self.log, self.jsonrpc, self.last, self.slowest = log, jsonrpc, 0, ('', 0)
        self.started = False

    def step(self, name, seconds):
        if seconds > self.slowest[1]:
            self.slowest = (name, seconds)
        if seconds > LONG and kstate.has_video():
            self.log('Speed: {} took {:.1f} s while a film plays.'.format(name, seconds))

    def _screen(self):
        """Does Kodi change the TV's picture when it starts? One line, once."""
        said = []
        for key in ('videoscreen.screenmode', 'videoplayer.adjustrefreshrate', 'audiooutput.stereoupmix',
                    'audiooutput.streamsilence'):
            answer = (self.jsonrpc('Settings.GetSettingValue', {'setting': key}) or {}).get('result') or {}
            said.append('{} {}'.format(key.partition('.')[2], answer.get('value')))
        self.log('Speed: screen now {}; {}.'.format(xbmc.getInfoLabel('System.ScreenResolution'), ', '.join(said)))

    def tick(self):
        if not self.started:
            self.started = True
            self._screen()
        if not kstate.has_video():
            self.last, self.slowest = 0, ('', 0)
            return
        now = time.time()
        if not self.last:
            self.last = now - EVERY + 15        # the first one soon: most is going on then
        if now - self.last < EVERY:
            return
        self.last = now

        def info(name):
            return xbmc.getInfoLabel(name) or '?'
        self.log('Speed: {} pictures a second, screen {}, processor {}, memory {}; film {} {}x{} at {}, {}; '
                 'slowest step {} {:.0f} ms.'.format(
                     info('System.FPS'), info('System.ScreenResolution'), info('System.CpuUsage').replace('\n', ' '),
                     info('System.Memory(used.percent)'), info('Player.Process(videodecoder)'),
                     info('Player.Process(videowidth)'), info('Player.Process(videoheight)'),
                     info('Player.Process(videofps)'), info('VideoPlayer.HdrType'), self.slowest[0], 1000 * self.slowest[1]))
        self.slowest = ('', 0)
