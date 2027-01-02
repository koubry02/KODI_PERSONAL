"""The TV goes to HDR behind the start screen (resources/lib/tvpicture.py), against
a made-up Kodi that changes the TV and writes its log like the real one.
Run: python3 _tools/stub/tests/tvpicture.py"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
from resources.lib import tvpicture as t  # noqa: E402

log_file = os.path.join(tempfile.mkdtemp(), 'kodi.log')
clock = [1000.0]
t.time = type('T', (), {'time': staticmethod(lambda: clock[0])})
home = t.kstate.xbmcgui.Window(10000)


class Kodi(object):
    def __init__(self, works=True):
        self.hdr, self.video, self.works, self.before, self.changes = False, False, works, False, []
        open(log_file, 'w').write('start\n')

    def turn(self):
        if self.works:
            self.hdr = not self.hdr
            self.changes.append((round(clock[0] - 1000, 1), 'on' if self.hdr else 'off', 'film' if self.video else 'menu'))
            open(log_file, 'a').write('x T:1 info <general>: CWIN32Util::ToggleWindowsHDR: Toggle Windows HDR {}.\n'.format(
                'On (OFF => ON)' if self.hdr else 'Off (ON => OFF)'))

    def builtin(self, what, *_):
        if what == 'Action(hdrtoggle)' and not self.video:
            self.turn()

    def play(self, hdr):            # CRendererBase::Configure
        self.video, self.before = True, self.hdr
        if hdr != self.hdr:
            self.turn()

    def stop(self):                 # ~CRendererBase
        if self.hdr != self.before:
            self.turn()
        self.video = False


def check(what, got, want):
    print('ok   ' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


def new(works=True, option='true', able=True):
    clock[0] = 1000.0
    kodi = Kodi(works)
    t.xbmc.executebuiltin = kodi.builtin
    t.kstate.has_video = lambda: kodi.video
    t.xbmcvfs.translatePath = lambda p: log_file
    addon = type('A', (), {'getSetting': lambda self, key: option})()
    home.clearProperty('kodipersonal.release_next')
    return kodi, t.Picture(addon, lambda *a: None, lambda m, p: {'result': {'value': able}}, home)


def run(tv, seconds, since=0):
    for _ in range(int(seconds * 10)):
        clock[0] += 0.1
        tv.step(since)


def film(kodi, tv, name, hdr, seconds=20, load=3):
    since = clock[0]
    run(tv, 1, since)
    home.setProperty('kodipersonal.release_next', '{}|{}'.format(clock[0], name))
    run(tv, load, since)
    kodi.play(hdr)
    early = tv.early(clock[0])
    run(tv, seconds)
    return early


H, S = 'Slow.Thunder.2160p.WEB-DL.DV.HDR10.Atmos', 'Slow.Thunder.1080p.WEB-DL'
kodi, tv = new()
early = film(kodi, tv, H, True)
check('behind the start screen, once', [c[1:] for c in kodi.changes], [('on', 'menu')])
check('the film does not wait', early > 2.5, True)
kodi.stop(); run(tv, 1)
check('not at once back: an episode may follow', kodi.hdr, True)
film(kodi, tv, H, True)
check('the next episode changes nothing', len(kodi.changes), 1)
check('and waits for nothing', tv.early(clock[0]) > 2.5, True)
kodi.stop(); run(tv, 10)
check('back when nothing plays', (kodi.hdr, len(kodi.changes)), (False, 2))
run(tv, 60)
check('and left alone', len(kodi.changes), 2)

kodi, tv = new()
film(kodi, tv, S, False); kodi.stop(); run(tv, 10)
check('a normal film: nothing', kodi.changes, [])
film(kodi, tv, 'No.Mark.2160p', True); kodi.stop(); run(tv, 10)
check('HDR without saying so: Kodi does it, as always', [c[1] for c in kodi.changes], ['on', 'off'])
check('and the film waits, as always', tv.early(clock[0]), None)

kodi, tv = new()
film(kodi, tv, H, False); kodi.stop(); run(tv, 10)
check('said HDR and was not: ends as it began', kodi.hdr, False)
since = clock[0]
home.setProperty('kodipersonal.release_next', '{}|{}'.format(since, H)); run(tv, 5, since); run(tv, 10)
check('nothing came: back', kodi.hdr, False)
film(kodi, tv, H, True, seconds=5); kodi.stop(); film(kodi, tv, S, False, seconds=5); kodi.stop(); run(tv, 10)
check('HDR, then a normal one', kodi.hdr, False)

kodi, tv = new()
home.setProperty('kodipersonal.release_next', '{}|{}'.format(clock[0] - 300, H)); run(tv, 5, clock[0])
check('the one before does not count', kodi.changes, [])
for what, args in (('switched off', {'option': 'false'}), ('a TV without HDR', {'able': False})):
    kodi, tv = new(**args); film(kodi, tv, H, False)
    check(what, kodi.changes, [])
kodi, tv = new(works=False)
film(kodi, tv, H, True, load=8)
check('a Kodi that cannot: once, then never', (tv.blind, tv.early(clock[0])), (True, None))
kodi, tv = new()
kodi.turn(); tv2 = new.__globals__['tv']; run(tv, 5)
check('Lune came back while the TV was still in HDR', kodi.hdr, False)
print('all fine')
