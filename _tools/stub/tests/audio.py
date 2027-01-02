"""The sound track: the best of the right language, also after another source was
picked (tickers.AudioAuto).  Run: python3 _tools/stub/tests/audio.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
sys.modules.setdefault('xbmcplugin', type(sys)('xbmcplugin'))
from resources.lib import tickers as t  # noqa: E402


def check(what, got, want):
    print('ok   ' if got == want else 'WRONG', what, '' if got == want else '{!r} instead of {!r}'.format(got, want))
    if got != want:
        sys.exit(1)


def track(index, language, codec, name='', channels=6):
    return {'index': index, 'language': language, 'codec': codec, 'name': name, 'channels': channels}


clock, idle = [1000.0], [0]
t.time = type('T', (), {'time': staticmethod(lambda: clock[0])})
t.xbmc.getGlobalIdleTime = lambda: idle[0]
t.xbmc.ISO_639_1, t.xbmc.convertLanguage = 0, lambda code, kind: {'eng': 'en', 'rus': 'ru'}.get(code, '')
t.kstate.has_video, t.kstate.live_tv = lambda: True, lambda: False
home = t.xbmcgui.Window(10000)
home.setProperty('kodipersonal.original_language', 'en')
GOOD = [track(0, 'eng', 'ac3'), track(1, 'eng', 'truehd', 'TrueHD 7.1 Atmos', 8), track(2, 'rus', 'eac3')]
kodi = {'path': 'a', 'streams': [], 'now': 0}


class Player(object):
    def getPlayingFile(self):
        return kodi['path']

    def setAudioStream(self, index):
        kodi['now'] = index


t.xbmc.Player = Player
auto = t.AudioAuto(None, lambda *a: None, lambda m, p: {'result': {
    'audiostreams': kodi['streams'], 'currentaudiostream': {'index': kodi['now']}}})


def run(seconds):
    for _ in range(seconds):
        clock[0] += 1
        auto.tick()


run(3)
kodi['streams'] = GOOD
run(2)
check('Atmos, not the first track', kodi['now'], 1)
run(30)
kodi['now'] = 0
run(5)
check('changed by hand later: it stays', kodi['now'], 0)
kodi['now'] = 1

# Another source: the address is new, the tracks are still those of the film before.
kodi['path'] = 'b'
run(1)
home.setProperty('kodipersonal.played', '2')
kodi['now'] = 0
run(1)
check('another source: its Atmos too', kodi['now'], 1)
kodi['path'] = 'c'
run(1)
kodi['now'] = 0             # no new start was told, a button was just pressed: late tracks
idle[0] = 9
run(2)
check('tracks that come late', kodi['now'], 1)
home.setProperty('kodipersonal.played', '3')
kodi['now'] = 0             # the same address again
run(2)
check('the same source again', kodi['now'], 1)
idle[0] = 0
kodi['now'] = 2
run(8)
check('a choice in the first seconds', kodi['now'], 2)
home.setProperty('kodipersonal.played', '4')
run(1)
home.setProperty('kodipersonal.audio_picked', '1')
kodi['now'], idle[0] = 0, 20
run(8)
check('a choice in our menu', kodi['now'], 0)
pick = lambda *s: t.pick_audio(list(s), 'en')       # noqa: E731
check('Atmos in Dolby Digital Plus before DTS-HD', pick(track(0, 'eng', 'dtshd_ma'), track(1, 'eng', 'eac3', 'DDP 5.1 Atmos')), 1)
check('not the commentary', pick(track(0, 'eng', 'ac3'), track(1, 'eng', 'eac3', 'Commentary with Atmos')), 0)
check('never another language', pick(track(0, 'rus', 'truehd', 'Atmos'), track(1, 'eng', 'ac3')), 1)
print('all fine')
