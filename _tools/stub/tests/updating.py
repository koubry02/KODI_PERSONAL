"""An update: only when asked for, under one screen, and never over a film
(resources/lib/updating.py, update_page.py, LaterPass in service.py).
Run: python3 _tools/stub/tests/updating.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup')]
import stubs  # noqa: E402
sys.modules.setdefault('xbmcplugin', type(sys)('xbmcplugin'))
import xbmc  # noqa: E402
import xbmcgui  # noqa: E402
from resources.lib import kstate, updating  # noqa: E402
import service  # noqa: E402
import update_page  # noqa: E402

SKIN, DONE, FILM, OPEN = {'KP.HasUpdating': True}, [], [False], set()


def check(what, got, want=True):
    print('ok' if got == want else 'WRONG', what, '' if got == want else '{} instead of {}'.format(got, want))
    if got != want:
        sys.exit(1)


def builtin(line):
    DONE.append(line)
    name, _, rest = line.partition('(')
    rest = rest[:-1]
    if name == 'Skin.SetBool':
        SKIN[rest] = True
    elif name == 'Skin.Reset':
        SKIN.pop(rest, None)
    elif name == 'ActivateWindow':
        OPEN.add(rest)
    elif name == 'Dialog.Close':
        OPEN.discard(rest.split(',')[0])
    elif name == 'Skin.SetString':
        key, _, value = rest.partition(',')
        SKIN[key] = value


class Now(object):
    """A clock and a monitor in one: waiting is only counting."""
    at, on_wait = 1000.0, None

    def waitForAbort(self, seconds=0):
        Now.at += seconds
        if Now.on_wait:
            Now.on_wait()
        return False


xbmc.executebuiltin = builtin
xbmc.getCondVisibility = lambda c: bool(SKIN.get(c[len('Skin.HasSetting('):-1])) if c.startswith('Skin.HasSetting(') else \
    c[len('Window.IsActive('):-1] in OPEN
xbmc.Monitor = Now
kstate.has_media = lambda: FILM[0]
for module in (updating, update_page, service):
    module.time.time = lambda: Now.at
home = xbmcgui.Window(10000)
allowed = lambda: stubs.SETTINGS.get('general.addonupdates')        # noqa: E731

# Over a film: never.
FILM[0] = True
updating.show()
check('nothing over a film', (updating.shown(), DONE), (False, []))
FILM[0] = False

# Asked for: allowed for that moment, on screen, handed over to the new service.
version = ['1.0.1']
update_page.updates.installed = lambda: (version[0], [])
seen = []


def arrives():
    seen.append((SKIN.get('KP.UpdateText'), allowed()))
    if Now.at > 1012:
        version[0] = '1.0.2'


Now.on_wait = arrives
update_page.install('1.0.2')
check('from looking to downloading, allowed meanwhile', (seen[0], seen[-1]), (('Looking for it', 0), ('Downloading', 0)))
check('then put in place, at once', (SKIN['KP.UpdateText'], home.getProperty('kodipersonal.update_now')), ('Putting it in place', '1'))

# Hidden with B: it goes on, and waits for a quiet moment.
updating.hide()
home.clearProperty('kodipersonal.update_now')
version[0] = '1.0.1'
Now.at, Now.on_wait = 1000.0, lambda: (SKIN.pop('KP.Updating', None), version.__setitem__(0, '1.0.2'))
update_page.install('1.0.2')
check('hidden with B it stays hidden', (updating.shown(), home.getProperty('kodipersonal.update_now')), (False, ''))

# It never comes: the screen goes away and the switch is off again.
version[0], Now.at, Now.on_wait = '1.0.1', 1000.0, None
DONE.clear()
update_page.install('1.0.2')
check('given up: off the screen, nothing allowed', (updating.shown(), allowed()), (False, 2))
check('it asked more than once', DONE.count('UpdateAddonRepos') >= 3)

# The service: allowed by nobody; a film holds the rest back.
stubs.SETTINGS['general.addonupdates'] = 0
service.enforce_addon_update_policy()
check('the service switches it off', allowed(), 2)
home.setProperty('kodipersonal.session', '1')
later = service.LaterPass(True)
home.setProperty('kodipersonal.update_now', '1')
FILM[0] = True
check('not while something plays, even when asked for', later.now(), False)
FILM[0] = False
kstate.dialog_open = lambda: True
check('not over an open window', later.now(), False)
updating.show()
check('our own screen is no such window', later.now())

# The new service starts slower than the page asks: the wish is not lost.
updating.hide()
kstate.dialog_open = lambda: bool(OPEN)
home.setProperty('kodipersonal.update_now', '1')
later = service.LaterPass(True)
check('asked for while the service was starting', later.now())
check('once', home.getProperty('kodipersonal.update_now'), '')
later = service.LaterPass(True)
updating.show()
check('the screen is up and nobody asked: it is what they wait for', (later.now(), OPEN), (True, {'1196'}))

# The skin takes the picture away after four minutes: the buttons come back too.
later = service.LaterPass(True)
SKIN.pop('KP.Updating')
check('the window was left over', OPEN, {'1196'})
later.now()
check('and goes by itself', OPEN, set())
updating.show()
SKIN.pop('KP.Updating')
updating.hide()
check('also at the end', OPEN, set())
updating.show()

# One load of the skin: known by the skin's own window, then the rows.
updating.expect_reload()
window = xbmcgui.Window(updating.SPLASH)
window.setProperty('SplashIsVisible', 'True')
Now.at = 1000.0


def skin():
    if Now.at > 1030:
        window.clearProperty(updating.LOADED)
    if Now.at > 1040:
        window.clearProperty('SplashIsVisible')


Now.on_wait = skin
check('waits for the skin and its rows, no longer', (updating.wait_for_reload(Now()), 1040 < Now.at < 1043), (True, True))
check('and says so', SKIN['KP.UpdateText'], 'Almost there')
