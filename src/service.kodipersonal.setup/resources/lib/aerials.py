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
import ssl
import struct
import threading
import time
from collections import namedtuple
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import kstate, sky, viewsources

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FOLDER = 'special://profile/addon_data/service.kodipersonal.setup/aerials/'
MOST = 2500 * 1000 * 1000       # bytes on the disk, until Options says otherwise
SPARE = 6 * 1000 * 1000 * 1000  # and this much stays free
QUIET = 60                      # seconds without a button before one is fetched
PIECE = 256 * 1024
FIRST, THEN = 8, 6 * 3600       # so many soon, then one more every six hours
ENOUGH = 6                      # with so many on the disk nothing is played from the internet
# kind: disk, net (played from the internet), live (a stream without an end), photo
Clip = namedtuple('Clip', 'path name when kind story')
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
    return viewsources.links() + (lune() if every or viewsources.load()['lune'] else []) + viewsources.feeds(every)


def lune():
    try:
        with open(os.path.join(HERE, 'resources', 'config', 'aerials.json'), 'r', encoding='utf-8') as fh:
            found = json.load(fh)['views']
        words = viewsources.words()
        for view in found:
            view['story'] = {'0': words[view['id'] + '_0']} if view['id'] + '_0' in words else {}
        return found
    except (OSError, ValueError, KeyError):
        return []


def _file(view):
    end = os.path.splitext(view['url'].split('?')[0])[1].lower()
    return os.path.join(folder(), view['id'] + (end if end in viewsources.VIDEO else '.mov'))


def ready():
    """[Clip] of what can play now, without the internet."""
    return [Clip(_file(v), v['name'], v.get('time'), 'disk', v.get('story') or {}) for v in views() if os.path.exists(_file(v))] + \
        [Clip(*clip, story={}) for path in viewsources.folders() for clip in viewsources.in_folder(path)]


def online(here):
    """[Clip] to play straight from the internet. 'some': only while there are few on
    the disk; a night of 4K from the internet is hundreds of gigabytes."""
    how = own('sky_online', 'some')
    live = [Clip(path, name, 'day', 'live', {}) for path, name in viewsources.live()]
    if how == 'never' or (how == 'some' and len(here) >= ENOUGH):
        return live
    return live + [Clip(address(v['url']), v['name'], v.get('time'), 'net', v.get('story') or {})
                   for v in views() if not os.path.exists(_file(v))]


def _apples(url):
    return (urlsplit(url).hostname or '').endswith('.apple.com')


def address(url):
    """For Kodi. Apple signs its video server with a certificate of its own, which
    Kodi does not know."""
    return url + '|verifypeer=false' if url.startswith('https') and _apples(url) else url


def trust(url):
    """The same for what is fetched here: Apple's own root, and nothing looser."""
    if not _apples(url):
        return None
    context = ssl.create_default_context()
    context.load_verify_locations(os.path.join(HERE, 'resources', 'config', 'apple_root_ca.txt'))
    return context


def tell():
    home = xbmcgui.Window(10000)
    here = ready()
    if here or online(here):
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
        have = [(_file(v), v['name']) for v in wanted if os.path.exists(_file(v))]
        missing = [v for v in wanted if not os.path.exists(_file(v))]
        # A source somebody added comes first, and its first three soon.
        theirs = [v for v in missing if v.get('own')]
        if theirs:
            missing = theirs
        early = sum(1 for v in wanted if bool(v.get('own')) == bool(theirs) and os.path.exists(_file(v)))
        if early >= FIRST:
            newest = max(os.path.getmtime(path) for path, _n in have)
            if 0 <= time.time() - newest < THEN:
                return None
        begun = [v for v in missing if os.path.exists(_file(v) + '.part')]
        if begun:
            return begun[0]
        seen = {name for _p, name in have}
        missing.sort(key=lambda v: (v['name'] in seen, hash(v['id'] + str(len(have)))))    # another place first
        return missing[0] if missing else None

    def fetch(self, view):
        """True when it is there. What was fetched before a stop is used again."""
        os.makedirs(folder(), exist_ok=True)
        part, began = _file(view) + '.part', time.time()
        at = os.path.getsize(part) if os.path.exists(part) else 0
        ask = Request(view['url'], headers=dict({'User-Agent': 'Lune for Kodi'}, **({'Range': 'bytes={}-'.format(at)} if at else {})))
        with urlopen(ask, timeout=20, context=trust(view['url'])) as answer:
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
        try:
            if chosen():
                viewsources.fetch_words()
        except Exception as exc:
            self.log('Aerial: no words for the views yet ({!r}).'.format(exc))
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


def size_of(path):
    """(width, height) of a photo as it will be seen; None when it does not tell."""
    handle = xbmcvfs.File(path)
    try:
        data = bytes(handle.readBytes(300 * 1024))
    finally:
        handle.close()
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack('>II', data[16:24])
    if data[:2] != b'\xff\xd8':
        return None
    at, turned = 2, False
    while at + 9 < len(data) and data[at] == 0xFF:
        mark, size = data[at + 1], struct.unpack('>H', data[at + 2:at + 4])[0]
        if mark == 0xE1 and data[at + 4:at + 8] == b'Exif':
            part = data[at + 10:at + 2 + size]
            order = '<' if part[:2] == b'II' else '>'
            try:
                start = struct.unpack(order + 'I', part[4:8])[0]
                for n in range(struct.unpack(order + 'H', part[start:start + 2])[0]):
                    tag, _kind, _count, value = struct.unpack(order + 'HHIH', part[start + 2 + n * 12:start + 12 + n * 12])
                    turned = turned or (tag == 0x112 and value >= 5)
            except struct.error:
                pass
        if 0xC0 <= mark <= 0xCF and mark not in (0xC4, 0xC8, 0xCC):
            high, wide = struct.unpack('>HH', data[at + 5:at + 9])
            return (high, wide) if turned else (wide, high)
        at += 2 + size
    return None


def fills(path):
    """A photo about as wide as the TV fills it; an upright one is shown whole."""
    try:
        size = size_of(path)
    except Exception:
        size = None
    return bool(size and size[1] and 1.3 <= size[0] / float(size[1]) <= 2.4)


class _Sky(xbmcgui.WindowXMLDialog):
    closed, step = False, ''

    def onAction(self, action):
        # Left and right go through the views; any other button wants the TV.
        self.step = {1: 'back', 2: 'next', 14: 'next', 15: 'back'}.get(action.getId(), '')
        self.closed = self.closed or not self.step

    def onClick(self, control_id):
        self.closed = True


class Flight(object):
    """One view after the other, black in between, until a button is pressed."""

    def __init__(self, log):
        self.log, self.monitor, self.player = log, xbmc.Monitor(), xbmc.Player()
        self.window, self.thread, self.still = None, None, False
        self.home = xbmcgui.Window(10000)
        self.tell()

    @staticmethod
    def tell():
        tell()

    def start(self):
        if self.thread and self.thread.is_alive() or self.player.isPlaying():
            return
        self.thread = threading.Thread(target=self._fly, name='kodipersonal-flight', daemon=True)
        self.thread.start()

    def woken(self):
        """Nothing played (a photo, the clock), so Kodi's own screen saver came over
        it, and was ended by a button."""
        if self.still and self.window:
            self.window.closed = True

    # ---- time ------------------------------------------------------------

    def _wait(self, seconds, until=lambda: False, each=lambda: None):
        """True when somebody wants the TV or another view."""
        end, tick = time.time() + seconds, 0
        while time.time() < end and not until():
            if self.window.closed or self.window.step or self.monitor.waitForAbort(0.1):
                return True
            tick += 1
            if tick % 10 == 0:
                each()
        return self.window.closed or bool(self.window.step)

    def _over(self):
        last = hours() * 3600
        return bool(last) and time.time() - self.began >= last

    def _night(self):
        """The hours in which it is only a dim clock: '23-7'."""
        try:
            start, end = [int(n) for n in self.look['sky_dark'].split('-')]
        except ValueError:
            return False
        now = time.localtime().tm_hour
        return start <= now or now < end if start > end else start <= now < end

    def _at(self, path):
        """(how far PATH is, how much is left), or (0, 0) while it is not the one that plays."""
        try:
            if self.player.getPlayingFile().split('|')[0] == path.split('|')[0]:
                at, total = self.player.getTime(), self.player.getTotalTime()
                return (at, total - at) if total > 0 else (at, 0)
        except RuntimeError:
            pass
        return 0, 0

    def _began(self, clip):
        at, left = self._at(clip.path)
        return at > .15 if clip.kind == 'live' else .15 < at < 5 and left > 2    # not the end of the same one, a moment ago

    # ---- what stands in the corners --------------------------------------

    def _words(self, clip, at=0, all_of_it=False):
        """Put the words up. New ones about the view fade out and in."""
        know = dict(self.know, story=sky.story_at(clip.story, at), place=clip.name)
        found = sky.properties(self.look, know, self.turned)
        changed = {k: v for k, v in found.items() if self.shown.get(k) != v}
        if changed and not all_of_it and any(k.endswith('text') for k in changed):
            self.window.setProperty('hush', '1')
            if self._wait(.65):
                return
        for key, value in changed.items():
            self.window.setProperty(key, value)
        self.shown.update(changed)
        self.window.setProperty('hush', '')

    # ---- flying ----------------------------------------------------------

    def _fly(self):
        self.began, self.shown, self.turned, self.seen, self.bad = time.time(), {}, False, 0, 0
        self.look = sky.look(own)
        self.home.setProperty(PLAYING, '1')
        self.window = _Sky(sky.NAME, sky.written(self.look), 'Default', '1080i')
        self.window.setProperty('veil', '1')
        self.window.show()
        try:
            self._views()
        except Exception as exc:
            self.log('Aerial: {!r}'.format(exc), xbmc.LOGWARNING)
        finally:
            if self.player.isPlaying():
                self.player.stop()
            self.still = False
            window, self.window = self.window, None
            wanted = window.closed
            window.close()                      # at once: somebody wants the TV
            del window
            for _ in range(40):
                if not self.player.isPlaying() or self.monitor.waitForAbort(0.1):
                    break
            self.home.clearProperty(PLAYING)
            self.log('Aerial: {} views, {:.0f} minutes.'.format(self.seen, (time.time() - self.began) / 60))
            if not self.seen and not wanted:    # no internet, a drive that is gone: your titles
                self.home.clearProperty(READY)
                xbmc.executebuiltin('ActivateScreensaver')

    def _round(self, after):
        """Everything once, mixed; never the one that was just there first."""
        here = ready()
        away = [] if self.bad >= 2 else online(here)
        clips = in_order(here + away, time.localtime().tm_hour)
        if away and here and not self.seen:     # at once, so not one that has to load
            first = next(c for c in clips if c.kind in ('disk', 'photo'))
            clips.remove(first)
            clips.insert(0, first)
        if after and len(clips) > 1 and clips[0].path == after.path:
            clips.append(clips.pop(0))
        return clips

    def _views(self):
        queue, at, step, broken, rounds = [], -1, 1, 0, 0
        while not self.window.closed and broken < 4:
            if self._over() or self._night():
                self._rest()
                continue
            at = max(0, at + step)
            if at >= len(queue):                # after the last one, all of them again
                fresh = self._round(queue[-1] if queue else None)
                rounds += 1
                if not fresh:
                    return
                queue, at = (queue + fresh)[-2000:], min(at, 2000 - len(fresh))
            clip = queue[at]
            if clip.kind == 'net' and self.bad >= 2:
                broken += .01                   # never round and round over what cannot play
                continue
            self.window.step = ''
            done = self._photo(clip) if clip.kind == 'photo' else self._video(clip)
            if done:
                broken = 0
            else:
                broken += 1
                self.bad += clip.kind == 'net'
            if self.window.closed:
                return
            step = -1 if self.window.step == 'back' else 1
            self.window.step = ''
            self.window.setProperty('veil', '1')
            end = time.time() + .85
            while time.time() < end and not self.window.closed:
                if self.monitor.waitForAbort(.05):
                    return

    def _up(self, clip):
        self.seen += 1
        self.turned = self.look['sky_sides'] == 'true' and not self.turned if self.seen > 1 else False
        self.know = sky.knowledge(xbmcgui.Window(12600).getProperty)
        self._words(clip, 0, True)
        self.window.setProperty('veil', '')

    def _video(self, clip):
        window, longest = self.window, int(self.look['sky_longest']) * 60 if self.look['sky_longest'].isdigit() else 0
        if clip.kind == 'live':
            longest = longest or 600
        self.player.play(clip.path, xbmcgui.ListItem(clip.name, path=clip.path, offscreen=True), True)
        if self._wait(8 if clip.kind == 'disk' else 20, lambda: self._began(clip)):
            return True
        if not self._began(clip):
            self.log('Aerial: {} does not play ({}).'.format(clip.name, clip.kind), xbmc.LOGWARNING)
            return False
        self.still = False
        for key in ('photo', 'photo.fill', 'photo.fit'):
            window.setProperty(key, '')
        self._up(clip)

        def end():
            at, left = self._at(clip.path)
            return (left < 1.3 and clip.kind != 'live') or (longest and at > longest)
        self._wait(3600, end, lambda: self._words(clip, self._at(clip.path)[0]))
        return True

    def _photo(self, clip):
        if self.player.isPlaying():
            self.player.stop()
        self.still = True
        fill = fills(clip.path)
        self.window.setProperty('photo', '1')
        self.window.setProperty('photo.fill', clip.path if fill else '')
        self.window.setProperty('photo.fit', '' if fill else clip.path)
        if self._wait(1.2):                     # it loads behind the black
            return True
        self._up(clip)
        seconds = int(self.look['sky_photo']) if self.look['sky_photo'].isdigit() else 30
        self._wait(max(5, seconds), each=lambda: self._words(clip))
        return True

    def _rest(self):
        """Black, with a dim clock that changes sides, so nothing stays in one place."""
        window, turn = self.window, 0
        window.setProperty('veil', '1')
        if self._wait(.85) and window.closed:
            return
        if self.player.isPlaying():
            self.player.stop()
        self.still = True
        while not window.closed and (self._over() or self._night()):
            window.step = ''
            window.setProperty('rest', '1')
            window.setProperty('side', str(turn % 2))
            turn += 1
            self._wait(60)
            if self.monitor.abortRequested():
                window.closed = True
        window.setProperty('rest', '')
