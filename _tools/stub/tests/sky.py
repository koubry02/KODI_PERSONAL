"""What stands in the corners of the screen saver (resources/lib/sky.py), and how a
photo is shown (aerials.size_of).  Run: python3 _tools/stub/tests/sky.py"""
import datetime
import io
import os
import sys
import xml.dom.minidom

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
import xbmcgui  # noqa: E402
xbmcgui.WindowXMLDialog = getattr(xbmcgui, 'WindowXMLDialog', object)
from resources.lib import aerials, sky  # noqa: E402


def check(what, got, want):
    print('ok   ' if got == want else 'WRONG', what, '' if got == want else '{!r} instead of {!r}'.format(got, want))
    if got != want:
        sys.exit(1)


STORY = {'0': 'Over the Alps', '90': 'Over the\xa0sea', 'x': 'no'}
check('the words of the moment', [sky.story_at(STORY, s) for s in (0, 89, 90, 999)], ['Over the Alps', 'Over the Alps', 'Over the sea', 'Over the sea'])
check('none', sky.story_at({}, 5), '')
today = datetime.date(2027, 1, 2)
check('days to a date', [sky.countdown({'date': d, 'name': n}, today) for d, n in (
    ('2027-1-14', 'Stockholm'), ('2027-1-3', 'Stockholm'), ('2027-1-2', ''), ('2027-1-1', 'Gone'), ('bad', ''))],
    ['12 days to Stockholm', 'Stockholm is tomorrow', 'Today', '', ''])
check('a date', sky.day(today), 'Saturday 2 January')
check('short words stay in one row', sky.wrap('Flying over Avalon', 40), ['Flying over Avalon'])
long = 'Thousands of sardines swarm into bait balls to protect themselves from predators in the deep blue waters of the cape, again and again'
check('long ones take two, never more', [len(sky.wrap(long, w)) <= 2 and max(map(len, sky.wrap(long, w))) <= w for w in (43, 56, 70)], [True] * 3)
know = {'weather': '18\u00b0', 'story': 'Flying over Avalon', 'place': 'Catalina', 'date': 'Saturday 2 January'}
usual = sky.look({}.get)
now = {k: v for k, v in sky.properties(usual, know, False).items() if v}
check('as it comes', now, {'bl1.clock': '1', 'bl1.weather': '18\u00b0', 'br1.text': 'Flying over Avalon', 'br1.soft': '1'})
check('the other way round', {k: v for k, v in sky.properties(usual, know, True).items() if v},
      {'br1.clock': '1', 'br1.weather': '18\u00b0', 'bl1.text': 'Flying over Avalon', 'bl1.soft': '1'})
check('no story: the place', sky.properties(usual, {'place': 'Dubai'}, False)['br1.text'], 'Dubai')
two = dict(usual, sky_tl='date,clock')
check('two in a corner, from the top', [sky.properties(two, know, False)[k] for k in ('tl0.text', 'tl1.clock')], ['Saturday 2 January', '1'])
for size in sky.SIZES:
    for more in ({}, {'sky_tr': 'forecast', 'sky_line': 'true', 'sky_bright': '40'}, {k: 'none' for k in ('sky_bl', 'sky_br')}):
        xml.dom.minidom.parseString(sky.window_xml(dict(usual, sky_size=size, **more)).encode('utf-8'))
check('nonsense in the settings', sky.look({'sky_size': 'huge', 'sky_weight': '9'}.get)['sky_size'], 'normal')

try:
    from PIL import Image
except ImportError:
    Image = None
if Image:
    def photo(size, kind='JPEG', turn=0):
        out, exif = io.BytesIO(), Image.Exif()
        if turn:
            exif[0x112] = turn
        Image.new('RGB', size).save(out, kind, **({'exif': exif} if turn else {}))
        data = out.getvalue()
        aerials.xbmcvfs.File = lambda p: type('F', (), {'readBytes': lambda s, n: data[:n], 'close': lambda s: None})()
        return aerials.size_of('x'), aerials.fills('x')
    check('a wide photo fills', photo((3000, 2000)), ((3000, 2000), True))
    check('an upright one is whole', photo((2000, 3000)), ((2000, 3000), False))
    check('held upright', photo((3000, 2000), turn=6), ((2000, 3000), False))
    check('a picture', photo((1920, 1080), 'PNG'), ((1920, 1080), True))
    data = b'not a photo'
    aerials.xbmcvfs.File = lambda p: type('F', (), {'readBytes': lambda s, n: data, 'close': lambda s: None})()
    check('no photo at all', aerials.fills('x'), False)
flight = aerials.Flight.__new__(aerials.Flight)
real = aerials.time.localtime
for hours, hour, dark in (('23-7', 23, True), ('23-7', 3, True), ('23-7', 7, False), ('0-8', 12, False), ('0-8', 0, True), ('never', 3, False)):
    flight.look = {'sky_dark': hours}
    aerials.time.localtime = lambda *a: type('T', (), {'tm_hour': hour})()
    check('dim clock {} at {}'.format(hours, hour), flight._night(), dark)
aerials.time.localtime = real
check('only Apple is trusted its own way', (aerials.trust('https://github.com/x'), aerials.address('https://sylvan.apple.com/a.mov'), aerials.address('https://apple.com.evil.test/a')),
      (None, 'https://sylvan.apple.com/a.mov|verifypeer=false', 'https://apple.com.evil.test/a'))
check('and with its root', len(aerials.trust('https://sylvan.apple.com/a.mov').get_ca_certs()) > 0, True)
print('all fine')
