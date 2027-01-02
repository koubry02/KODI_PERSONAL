"""Our own subtitles (resources/lib/subs.py): which fits best, what is refused.
Run: python3 _tools/stub/tests/subs.py"""
import io
import json
import os
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
from resources.lib import subs as s  # noqa: E402

TWO = {'French': ('fre', 'fr'), 'English': ('eng', 'en'), 'Arabic': ('ara', 'ar')}
s.xbmc.ISO_639_1, s.xbmc.ISO_639_2 = 0, 1
s.xbmc.convertLanguage = lambda name, form: TWO.get(name, ('', ''))[0 if form == 1 else 1]
FOLDER = tempfile.mkdtemp()
s.xbmcvfs.translatePath = lambda path: FOLDER
FILM = {'imdb': 'tt1', 'season': 1, 'episode': 1, 'name': 'Bad.Show.S01E01.1080p.BluRay.x265-RARBG.mkv',
        'title': 'Bad Show', 'year': '2008', 'fps': 23.976}


def check(what, got, want):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


def sub(name, lang='fra', fps=23976, url='https://subs5.strem.io/x'):
    return {'lang': lang, 'subtitleFileName': name + '.srt', 'movieReleaseName': name, 'fpsMilli': fps, 'url': url}


asked = []


def site(answers):
    def get(url, accept=''):
        asked.append(url)
        return json.dumps(answers.pop(0)).encode()
    s._get = get


site([{'subtitles': [sub('Bad.Show.S01E01.720p.HDTV.x264-BiA', fps=25000), sub('Bad.Show.S01E01.720p.BluRay.X264-REWARD'),
                     sub('Bad.Show.S01E02.1080p.BluRay.x265-RARBG'), sub('Bad.Show.S01E01.1080p.BluRay.x264-RARBG'),
                     sub('Bad.Show.S01E01.BluRay-RARBG.forced'), sub('Anything', lang='deu')]}])
rows = s.search(FILM, ['French'])
check('best first; another episode and the forced one last', [r['name'][9:36] for r in rows],
      ['S01E01.1080p.BluRay.x264-RA', 'S01E01.720p.BluRay.X264-REW', 'S01E01.720p.HDTV.x264-BiA.s',
       'S01E02.1080p.BluRay.x265-RA', 'S01E01.BluRay-RARBG.forced.'])
check('asked with the number, the episode and the file', asked[0],
      'https://opensubtitles-v3.strem.io/subtitles/series/tt1:1:1/filename=Bad.Show.S01E01.1080p.BluRay.x265-RARBG.mkv.json')
site([{'subtitles': [sub('Bad Show S01E01', 'eng'), sub('Bad Show S01E01', 'fra'), sub('Bad Show S01E01 SDH', 'fra')]}])
check('your language first, without sound descriptions first', [(r['lang'], r['impaired']) for r in s.search(FILM, ['French', 'English'])],
      [('French', False), ('French', True), ('English', False)])
del asked[:]
site([{'subtitles': []}, {'data': [{'publish_id': 'ab1', 'language': 'fr', 'custom_releases': ['x', 'Bad.Show.S01E01.BluRay-RARBG']}]}])
check('nothing there: the second site', [(r['site'], r['url']) for r in s.search(FILM, ['French'])],
      [('Podnapisi', 'https://www.podnapisi.net/subtitles/ab1/download')])
check('asked for the episode', 'seasons=1&episodes=1' in asked[1], True)


def broken(url, accept=''):
    raise OSError('no net')


s._get = broken
check('no network: nothing, no crash', s.search(FILM, ['French']), [])

TEXT = b'1\n00:00:01,000 --> 00:00:02,000\nBonjour, tout le monde, encore une fois.\n'
s._get = lambda url, accept='': TEXT
path = s.download({'url': 'https://subs5.strem.io/x', 'lang': 'French'})
check('downloaded; the name says the language', (open(path, 'rb').read(), path.endswith('.fr.srt')), (TEXT, True))
box = io.BytesIO()
with zipfile.ZipFile(box, 'w') as z:
    z.writestr('../../evil.srt', TEXT)
    z.writestr('read me.txt', 'x' * 5000)
s._get = lambda url, accept='': box.getvalue()
path = s.download({'url': 'https://www.podnapisi.net/x', 'lang': 'French'})
check('out of a zip, into our folder', (open(path, 'rb').read(), os.path.dirname(path)), (TEXT, os.path.join(FOLDER)))
for bad in ('http://subs5.strem.io/x', 'https://evil.com/x', 'https://strem.io.evil.com/x', 'file:///etc/passwd'):
    check('not from ' + bad, s.download({'url': bad, 'lang': 'French'}), '')
s._get = lambda url, accept='': b'<html>' + b'sorry ' * 50
check('a page instead of a file', s.download({'url': 'https://subs5.strem.io/x', 'lang': 'French'}), '')
print('all fine')
