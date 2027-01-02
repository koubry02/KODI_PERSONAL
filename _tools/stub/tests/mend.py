"""TMDb Helper's store: a damaged one starts afresh, a busy or good one stays
(resources/lib/mend.py). Run: python3 _tools/stub/tests/mend.py"""
import os
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402,F401
from resources.lib import kstate, mend as m  # noqa: E402

FOLDER = tempfile.mkdtemp() + os.sep
m.xbmcvfs.translatePath = lambda path: FOLDER
kstate.has_video = lambda: False
kstate.on_home = lambda: True
said, logged = [], []
m.Mender._say = staticmethod(lambda *words: said.append(words[0]))
m.Mender._later = lambda self, work, *args: work(*args)
home = m.xbmcgui.Window(10000)
mender = m.Mender(lambda *a: logged.append(a[0]))


def make(name):
    path = FOLDER + name
    db = sqlite3.connect(path)
    db.execute('CREATE TABLE IF NOT EXISTS t (v TEXT)')
    db.executemany('INSERT INTO t VALUES (?)', [('y' * 3000,)] * 300)
    db.commit()
    db.close()
    return path


def check(what, got, want):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


def error(text):
    home.setProperty('kodipersonal.helper_error', 'TheMovieDb Helper Error|' + text)
    mender.error()


good = make('ItemDetails.db')
check('a good one', m.damaged(good), '')
busy = sqlite3.connect(good)
busy.execute('BEGIN EXCLUSIVE')
check('a busy one is not damaged', m.damaged(good), '')
busy.close()
home.setProperty('kodipersonal.helper_damage', good + '|database disk image is malformed')
mender.damage()
check('said to be broken, reads fine: stays', (os.path.exists(good), said), (True, []))
with open(good, 'r+b') as fh:
    fh.seek(4096 * 3)
    fh.write(b'\x07' * 4096 * 100)
check('a broken one', bool(m.damaged(good)), True)
home.setProperty('kodipersonal.helper_damage', good + '|database disk image is malformed')
mender.damage()
check('starts afresh, and says so', (os.path.exists(good), said), (False, ['Something was put right']))
check('the next one is news', home.getProperty('kodipersonal.helper_damage'), '')
home.setProperty('kodipersonal.helper_damage', os.path.join(tempfile.gettempdir(), 'other.db') + '|malformed')
mender.damage()
check('never a file somewhere else', len(said), 1)

good, other = make('ItemDetails.db'), make('SearchHistory.db')
error("TypeError 'NoneType' object is not iterable in x 1")
check('goes wrong once: try again', (os.path.exists(good), said[1:]), (True, ['That did not load']))
error("TypeError 'NoneType' object is not iterable in x 1")
check('twice: what it looked up goes, what you searched stays',
      (os.path.exists(good), os.path.exists(other), said[2:]), (False, True, ['Something was put right']))
good = make('ItemDetails.db')
for _ in range(4):
    error('ConnectionError: timed out in x 1')
check('no network: nothing is thrown away', (os.path.exists(good), len(said)), (True, 3))
for _ in range(4):
    error('KeyError x in y 2')
check('not again and again', os.path.exists(good), True)
print('all fine')
