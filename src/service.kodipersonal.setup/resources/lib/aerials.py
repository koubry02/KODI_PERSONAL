# -*- coding: utf-8 -*-
# Lune: views from the air as a screen saver, like Android TV and Apple TV (owner,
# 2027-01-02: "I miss it!!").
#
# The old Aerial add-on streamed a new 4K film every minute. These are fetched
# once, one at a time, when nobody uses the TV, and play from the disk after that:
# they start at once, never stop to load, and cost no internet in the evening.
# Kodi's own screen saver (screensaver.py) asks for them; until the first one is
# there it shows your titles. They fly here, in the service: Kodi calls a screen
# saver off as soon as a video plays.
#
#   resources/config/aerials.json          the views, where they are, their names
#   <profile>/aerials/<id>.mov, .part      on the disk, and on its way
import json
import os
import random
import shutil
import threading
import time
from urllib.request import Request, urlopen

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import kstate, viewsources

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FOLDER = 'special://profile/addon_data/service.kodipersonal.setup/aerials/'
MOST = 2500 * 1000 * 1000       # bytes on the disk, until Options says otherwise
SPARE = 6 * 1000 * 1000 * 1000  # and this much stays free
QUIET = 60                      # seconds without a button before one is fetched
PIECE = 256 * 1024
FIRST, THEN = 3, 6 * 3600       # so many soon, then one more every six hours
PLAYING = 'kodipersonal.aerial'         # Home property while one plays (kstate.has_video)
READY = 'kodipersonal.aerials'          # Home property: '1' when there is something to show


def folder():
    return xbmcvfs.translatePath(FOLDER)


def own(key, default=''):
    import xbmcaddon
    return xbmcaddon.Addon('service.kodipersonal.setup').getSetting(key) or default


def hours():
    """How long it goes on; 0: until somebody wants the TV."""
    return int(own('screen_saver_hours', '0')) if own('screen_saver_hours', '0').isdigit() else 0


def room():
    found = own('screen_saver_space')
    return int(found) * 1000 * 1000 * 1000 if found.isdigit() else MOST


def views(every=False):
    """What can be fetched. EVERY: Lune's own too when they are switched off."""
    return viewsources.links() + (lune() if every or viewsources.load()['lune'] else [])


def lune():
    try:
        with open(os.path.join(HERE, 'resources', 'config', 'aerials.json'), 'r', encoding='utf-8') as fh:
            return json.load(fh)['views']
    except (OSError, ValueError, KeyError):
        return []


def _file(view):
    end = os.path.splitext(view['url'].split('?')[0])[1].lower()
    return os.path.join(folder(), view['id'] + (end if end in viewsources.VIDEO else '.mov'))


def ready():
    """[(path, name, time of day)] of the views that can play now."""
    return [(_file(v), v['name'], v.get('time')) for v in views() if os.path.exists(_file(v))] + \
        [clip for path in viewsources.folders() for clip in viewsources.in_folder(path)]


def tell():
    home = xbmcgui.Window(10000)
    if ready():
        home.setProperty(READY, '1')
    else:
        home.clearProperty(READY)


def chosen():
    return own('screen_saver', 'aerials') == 'aerials'


def tidy():
    """What came from a source that was removed goes."""
    try:
        keep = {v['id'] for v in views(True)}
        for name in os.listdir(folder()):
            if name.split('.')[0] not in keep and name.replace('.part', '').endswith(viewsources.VIDEO):
                os.remove(os.path.join(folder(), name))
    except OSError:
        pass


def _size():
    try:
        return sum(os.path.getsize(os.path.join(folder(), n)) for n in os.listdir(folder()))
    except OSError:
        return 0


def _room():
    try:
        return shutil.disk_usage(folder()).free > SPARE
    except (OSError, AttributeError):       # not every box tells
        return True


class Fetcher(object):
    """Brings them in, one at a time. Stops for a film, and for buttons."""

    def __init__(self, log, tell=lambda: None):
        self.log, self.tell, self.monitor, self.failed = log, tell, xbmc.Monitor(), 0

    def start(self):
        threading.Thread(target=self._loop, name='kodipersonal-aerials', daemon=True).start()

    def _busy(self):
        return kstate.has_video() or xbmc.getGlobalIdleTime() < QUIET

    def _next(self):
        """What to fetch now, or None."""
        tidy()
        if not chosen() or _size() > room() or not _room():
            return None
        wanted = views()
        have = [(_file(v), v['name'], v.get('time')) for v in wanted if os.path.exists(_file(v))]
        missing = [v for v in wanted if not os.path.exists(_file(v))]
        # A source somebody added comes first, and its first three soon.
        theirs = [v for v in missing if v.get('own')]
        if theirs:
            missing = theirs
        early = sum(1 for v in wanted if bool(v.get('own')) == bool(theirs) and os.path.exists(_file(v)))
        if early >= FIRST:
            newest = max(os.path.getmtime(path) for path, _n, _t in have)
            if 0 <= time.time() - newest < THEN:
                return None
        begun = [v for v in missing if os.path.exists(_file(v) + '.part')]
        if begun:
            return begun[0]
        seen = {name for _p, name, _t in have}
        missing.sort(key=lambda v: (v['name'] in seen, hash(v['id'] + str(len(have)))))    # another place first
        return missing[0] if missing else None

    def fetch(self, view):
        """True when it is there. What was fetched before a stop is used again."""
        os.makedirs(folder(), exist_ok=True)
        part, began = _file(view) + '.part', time.time()
        at = os.path.getsize(part) if os.path.exists(part) else 0
        ask = Request(view['url'], headers=dict({'User-Agent': 'Lune for Kodi'}, **({'Range': 'bytes={}-'.format(at)} if at else {})))
        with urlopen(ask, timeout=20) as answer:
            if at and answer.status != 206:         # from the start again
                at = 0
            total = at + int(answer.headers.get('Content-Length') or 0)
            with open(part, 'ab' if at else 'wb') as fh:
                while True:
                    if self.monitor.abortRequested() or self._busy():
                        return False
                    data = answer.read(PIECE)
                    if not data:
                        break
                    fh.write(data)
                    at += len(data)
                    if self.monitor.waitForAbort(0.02):     # others want the line too
                        return False
        if at != total or not total:
            raise OSError('{} of {} bytes'.format(at, total))
        os.replace(part, _file(view))
        self.log('Aerial: {} is here ({:.0f} MB, {:.0f} s).'.format(view['name'], at / 1e6, time.time() - began))
        return True

    def _loop(self):
        if self.monitor.waitForAbort(120):
            return
        while not self.monitor.waitForAbort(20 + min(3600, 60 * self.failed ** 2)):
            view = None
            try:
                if self._busy():
                    continue
                view = self._next()
                if view and self.fetch(view):
                    self.failed = 0
                    self.tell()
            except Exception as exc:
                self.failed += 1
                self.log('Aerial: {} did not come ({!r}).'.format(view and view['name'], exc), xbmc.LOGWARNING)
                if view and self.failed > 2:            # a broken beginning must not be kept for ever
                    try:
                        os.remove(_file(view) + '.part')
                    except OSError:
                        pass


def in_order(clips, hour):
    """Mixed, never the same place twice in a row; in the evening the dark ones first."""
    clips = list(clips)
    random.shuffle(clips)
    if hour >= 19 or hour < 6:
        clips.sort(key=lambda c: c[2] not in ('night', 'sunset'))
    out = []
    while clips:
        pick = next((c for c in clips if not out or c[1] != out[-1][1]), clips[0])
        clips.remove(pick)
        out.append(pick)
    return out


class _Sky(xbmcgui.WindowXMLDialog):
    closed = False

    def onAction(self, action):
        self.closed = True

    def onClick(self, control_id):
        self.closed = True


class Flight(object):
    """One view after the other, black in between, until a button is pressed."""

    def __init__(self, log):
        self.log, self.monitor, self.player = log, xbmc.Monitor(), xbmc.Player()
        self.window, self.thread, self.resting = None, None, False
        self.home = xbmcgui.Window(10000)
        self.tell()

    @staticmethod
    def tell():
        tell()

    def start(self):
        if self.thread and self.thread.is_alive() or self.player.isPlaying():
            return
        clips = ready()
        if clips:
            self.thread = threading.Thread(target=self._fly, args=(clips,), name='kodipersonal-flight', daemon=True)
            self.thread.start()

    def woken(self):
        """Kodi's own screen saver came over the clock and was ended by a button."""
        if self.resting and self.window:
            self.window.closed = True

    def _wait(self, seconds, until=lambda: False):
        """True when it is over."""
        end = time.time() + seconds
        while time.time() < end and not until():
            if self.window.closed or self.monitor.waitForAbort(0.1):
                return True
        return self.window.closed

    def _at(self, path):
        """(how far PATH is, how much is left), or (0, 0) while it is not the one that plays."""
        try:
            if self.player.getPlayingFile() == path:
                at, total = self.player.getTime(), self.player.getTotalTime()
                return (at, total - at) if total > 0 else (0, 0)
        except RuntimeError:
            pass
        return 0, 0

    def _began(self, path):
        at, left = self._at(path)
        return .15 < at < 5 and left > 2        # not the end of the same one, a moment ago

    def _fly(self, clips):
        began, turn = time.time(), 0
        self.home.setProperty(PLAYING, '1')
        self.window = _Sky('kp_aerial.xml', HERE, 'Default', '1080i')
        self.window.setProperty('veil', '1')
        self.window.show()
        try:
            turn = self._views(clips, began)
        except Exception as exc:
            self.log('Aerial: {!r}'.format(exc), xbmc.LOGWARNING)
        finally:
            if self.player.isPlaying():
                self.player.stop()
            self.resting = False
            window, self.window = self.window, None
            window.close()                      # at once: somebody wants the TV
            del window
            for _ in range(40):
                if not self.player.isPlaying() or self.monitor.waitForAbort(0.1):
                    break
            self.home.clearProperty(PLAYING)
            self.log('Aerial: {} views, {:.0f} minutes.'.format(turn, (time.time() - began) / 60))

    def _views(self, clips, began):
        window, turn, broken = self.window, 0, 0
        last = hours() * 3600
        over = lambda: last and time.time() - began >= last       # noqa: E731
        while not over() and broken < 3:            # after the last one, all of them again
            for path, name, _when in in_order(clips, time.localtime().tm_hour):
                if over() or broken >= 3:
                    break
                self.player.play(path, xbmcgui.ListItem(name, path=path, offscreen=True), True)
                if self._wait(8, lambda: self._began(path)):
                    return turn
                if not self._began(path):
                    broken += 1
                    self.log('Aerial: {} does not play.'.format(name), xbmc.LOGWARNING)
                    continue
                broken, turn = 0, turn + 1
                window.setProperty('name', name)
                window.setProperty('side', str(turn % 2))
                window.setProperty('veil', '')
                if self._wait(600, lambda: self._at(path)[1] < 1.3):
                    return turn
                window.setProperty('veil', '1')
                if self._wait(.95):
                    return turn
        if self.player.isPlaying():
            self.player.stop()
        self.resting = True
        while not window.closed:                # the clock changes sides, so nothing stays in one place
            window.setProperty('rest', '1')
            window.setProperty('side', str(turn % 2))
            turn += 1
            if self._wait(60):
                break
        return turn
