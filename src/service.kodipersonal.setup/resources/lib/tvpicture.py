"""The TV goes to HDR while the start screen is up, not over the film.

Kodi changes the TV when the first picture is ready, so the beginning of every
HDR film went dark. `Action(hdrtoggle)` does the same by hand, but only while
nothing plays, and it only knows "the other way round". Which way it stands is
in Kodi's log, one line for each change, also for the changes Kodi makes itself
(CWIN32Util::ToggleWindowsHDR; Kodi 21). A film that finds the TV as it needs it
changes nothing, and Kodi leaves it as it was: between two episodes the TV stays
in HDR. When nothing plays any more, Lune changes it back.

Off until it is switched on (Options, Picture and sound): tried without an Xbox."""
import os
import re
import time

import xbmc
import xbmcvfs

from resources.lib import kstate

_HDR = re.compile(r'(?<![a-z0-9])(hdr10\+?|hdr10plus|hdr)(?![a-z0-9])', re.I)
ON, OFF = b'Toggle Windows HDR On', b'Toggle Windows HDR Off'


class Picture(object):
    REST = 2.0          # seconds with nothing playing before the TV changes back
    ANSWER = 6.0        # the line in the log comes before this, or never

    def __init__(self, addon, log, jsonrpc, home):
        self.addon, self.log, self.jsonrpc, self.home = addon, log, jsonrpc, home
        self.path = xbmcvfs.translatePath('special://logpath/kodi.log')
        self.at, self.hdr = 0, False        # read up to here; the TV is in HDR
        self.asked = self.changed = 0       # when Lune asked, when it last went to HDR early
        self.want = None
        self.idle = time.time()
        self.blind = False                  # asked, and nothing came of it: never again
        self.hush = 0
        self.able = None

    def _wanted(self):
        try:
            return self.addon.getSetting('hdr_early') == 'true'
        except Exception:
            return False

    def _can(self):
        """Kodi may use HDR on this TV at all (its own setting)."""
        if self.able is None:
            answer = self.jsonrpc('Settings.GetSettingValue', {'setting': 'winsystem.ishdrdisplay'}) or {}
            self.able = bool((answer.get('result') or {}).get('value'))
        return self.able

    def _read(self):
        try:
            size = os.path.getsize(self.path)
            if size < self.at:
                self.at = 0
            if size == self.at:
                return
            with open(self.path, 'rb') as f:
                f.seek(max(0, self.at - 40))        # a line may have been half written
                while True:
                    part = f.read(1 << 20)
                    if not part:
                        break
                    up, down = part.rfind(ON), part.rfind(OFF)
                    if up >= 0 or down >= 0:
                        self.hdr = up > down
            self.at = size
        except (IOError, OSError):
            self.blind = True

    def _ask(self, want, now):
        self.asked, self.want, self.hush = now, want, 4
        self.log('TV picture: to {} while nothing plays.'.format('HDR' if want else 'normal'))
        xbmc.executebuiltin('Action(hdrtoggle)')

    def early(self, now):
        """Seconds since the TV was changed for the film that starts; None: it was not."""
        return now - self.changed if self.changed else None

    def _next_is_hdr(self, since):
        """The source that was picked since the start screen came up."""
        stamp, _, name = self.home.getProperty('kodipersonal.release_next').partition('|')
        try:
            return float(stamp) >= since - 0.5 and bool(_HDR.search(name))
        except ValueError:
            return False

    def step(self, starting):
        """Every tenth of a second, next to the start screen. STARTING: when it
        came up; 0: it is not there."""
        if self.blind or not self._wanted():
            return
        now = time.time()
        if self.hush and now - self.asked > 0.4:    # Kodi's own note about it
            self.hush -= 1
            xbmc.executebuiltin('Dialog.Close(notification,true)')
        if kstate.has_video():
            self.idle = now
            self.asked = 0
            return
        if self.asked:
            self._read()
            if self.hdr == self.want:
                self.asked, self.changed = 0, now if self.want else 0
            elif now - self.asked > self.ANSWER:
                self.blind = True
                self.log('TV picture: this Kodi cannot change it by hand; left to the player.')
            return
        if starting:
            self.idle = now
            if not self._next_is_hdr(starting):
                return
            self._read()
            if not self.hdr and self._can():
                self._ask(True, now)
            elif self.hdr and not self.changed:
                self.changed = now - 60     # it stood in HDR already, from the film before
        elif now - self.idle > self.REST:
            self.changed = 0
            self._read()
            if self.hdr:
                self._ask(False, now)
