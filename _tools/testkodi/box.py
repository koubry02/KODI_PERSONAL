#!/usr/bin/env python3
"""The test TV: a real Kodi in a folder, with this repo's Lune and made-up films.

  box.py start [--full]     bring it up with the working copy (--full: as after an update)
  box.py stop
  box.py tour [name ...]    open every page, look for faults, measure, one sheet of pictures
  box.py mood slow|fails|empty|odd|fine     how the made-up film service behaves
  box.py press SEED SECS    random buttons
  box.py menus ROUNDS       how fast the player's menus open
  box.py look NAME          one picture

The folder (LUNE_BOX, default /tmp/r2) holds a small Linux with Kodi 21; README.md
says how it is made."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BOX = os.environ.get('LUNE_BOX', '/tmp/r2')
SHOTS = os.environ.get('LUNE_SHOTS', '/tmp/shots')
KODI = BOX + '/root/.kodi'
LOG = KODI + '/temp/kodi.log'
LUNE = 'service.kodipersonal.setup'
FAULTS = re.compile(r'traceback|exception|error type|error contents|unable to (load|find)', re.I)
# The made-up world has no internet and no real add-ons behind it.
EXPECTED = re.compile(r'urlopen|jurialmunkey|getaddrinfo|CCurlFile|Could not resolve|script\.trakt|youtube|sponsorblock|'
                      r'texturemaker|weather|metadata|repository|script\.module|ALSA|Pulse|libva|vdpau|CAddonInstaller', re.I)


def sh(*command, **more):
    return subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True, **more).stdout


def rpc(method, params=None, patience=25):
    body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode()
    request = urllib.request.Request('http://127.0.0.1:8080/jsonrpc', body, {'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=patience) as answer:
        return json.loads(answer.read()).get('result')


def yes(condition):
    return list(rpc('XBMC.GetInfoBooleans', {'booleans': [condition]}).values())[0]


def label(name):
    return list(rpc('XBMC.GetInfoLabels', {'labels': [name]}).values())[0]


def do(builtin):
    rpc('Addons.ExecuteAddon', {'addonid': 'script.test.probe', 'params': ['run:' + builtin]})


def say(message):
    rpc('JSONRPC.NotifyAll', {'sender': LUNE, 'message': message})


def press(*keys):
    for key in keys:
        rpc('Input.' + key.capitalize()) if key != 'contextmenu' else rpc('Input.ContextMenu')
        time.sleep(.12)


def window():
    found = rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id']
    return found - 10000 if found > 11000 else found


def until(condition, limit=10.0):
    """Seconds until CONDITION holds, or None."""
    began = time.time()
    while time.time() - began < limit:
        if window() == condition if isinstance(condition, int) else yes(condition):
            return time.time() - began
        time.sleep(.01)
    return None


def look(name):
    os.makedirs(SHOTS, exist_ok=True)
    sh('chroot', BOX, 'import', '-display', ':99', '-window', 'root', '/t/look.png')
    shutil.copy(BOX + '/t/look.png', '{}/{}.png'.format(SHOTS, name))


def stop():
    sh('pkill', '-9', '-x', 'kodi.bin')
    sh('pkill', '-9', 'Xvfb')
    for lock in ('/tmp/.X99-lock', '/tmp/.X11-unix/X99'):
        if os.path.exists(BOX + lock):
            os.remove(BOX + lock)


def start(full=False):
    stop()
    if not os.path.ismount(BOX + '/proc'):
        sh('mount', '-t', 'proc', 'proc', BOX + '/proc')
        sh('mount', '--rbind', '/dev', BOX + '/dev')
        sh('mount', '-t', 'sysfs', 'sys', BOX + '/sys')
    lune, fake = KODI + '/addons/' + LUNE, HERE + '/fake/'
    shutil.copytree(os.path.join(ROOT, 'src', LUNE), lune, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(fake + 'art', BOX + '/t/art', dirs_exist_ok=True)
    shutil.copytree(HERE + '/script.test.probe', KODI + '/addons/script.test.probe', dirs_exist_ok=True)
    shutil.copy(fake + 'tmdbhelper.py', KODI + '/addons/plugin.video.themoviedb.helper/default.py')
    shutil.copy(fake + 'jacktook.py', KODI + '/addons/plugin.video.jacktook/default.py')
    shutil.copy(fake + 'jacktook_episode.py', KODI + '/addons/plugin.video.jacktook/eptest.py')
    if full:
        path = KODI + '/userdata/addon_data/' + LUNE + '/settings.xml'
        with open(path, encoding='utf-8') as fh:
            lines = [l for l in fh if 'full_pass_stamp' not in l]
        with open(path, 'w', encoding='utf-8') as fh:
            fh.writelines(lines)
    subprocess.Popen(['chroot', BOX, 'sh', '-c', 'Xvfb :99 -screen 0 1920x1080x24 -nolisten tcp >/dev/null 2>&1 & sleep 1; '
                      'HOME=/root DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 exec kodi --standalone >/tmp/kodi_run.log 2>&1'],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    began = time.time()
    while time.time() - began < 150:
        time.sleep(.5)
        try:
            if yes('Window.IsActive(home)') and label('Window(Home).Property(kodipersonal.cover_ready)') == '1':
                break
        except Exception:
            continue
    time.sleep(3)
    print('up after {:.0f} s'.format(time.time() - began))


def home():
    do('Dialog.Close(all,true)')
    if yes('Player.HasVideo'):
        do('PlayerControl(Stop)')
        until('!Player.HasVideo', 8)
    do('ActivateWindow(home)')
    until('Window.IsActive(home) + !System.HasActiveModalDialog', 8)
    time.sleep(.4)


def calm():
    do('Dialog.Close(all,true)')
    until('!System.HasActiveModalDialog', 4)
    time.sleep(.5)


def film(number=9003):
    do('PlayMedia(plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id={})'.format(number))


def episode():
    do('RunPlugin(plugin://plugin.video.jacktook/?action=eptest&ep=1&os=0&oe=0&slow=0)')


TMDBH = 'plugin://plugin.video.themoviedb.helper/?info='
DIALOG = 'System.HasActiveModalDialog'
IDLE = '!Window.IsActive(busydialog) + !Window.IsActive(busydialognocancel) + !Container.IsUpdating'
PLAYS = 'Window.IsActive(fullscreenvideo) + Player.Playing + !Window.IsVisible(kp_starting.xml)'
# name, how to get there, what must then be true, the most it may take (s). None as
# the way: stay where the last stop ended.
STOPS = (
    ('home', home, 'Window.IsActive(home) + ' + IDLE, 2),
    ('home-rows', lambda: press('down', 'down', 'down'), 'Window.IsActive(home)', 1),
    ('home-card-menu', lambda: press('contextmenu'), DIALOG, 2),
    ('home-back-up', lambda: (press('back'), time.sleep(.4), press('back')), 'Window.IsActive(home) + !' + DIALOG, 2),
    ('movies', lambda: (home(), say('key.tabnext')), '!Window.IsActive(home) + !' + DIALOG, 2),
    ('series', lambda: say('key.tabnext'), '!' + DIALOG, 2),
    ('search', lambda: (home(), do('ActivateWindow(1105)')), 3000, 3),    # 3000: our own search window
    ('film-page', lambda: (home(), press('down', 'info')), DIALOG, 4),
    ('film-page-down', lambda: press('down', 'down', 'down'), DIALOG, 1),
    ('seasons', lambda: (home(), do('ActivateWindow(videos,{}seasons&tmdb_type=tv&tmdb_id=9001,return)'.format(TMDBH))),
     'Window.IsActive(videos) + Integer.IsGreater(Container.NumItems,3) + ' + IDLE, 3),
    ('episodes', lambda: do('ActivateWindow(videos,{}episodes&tmdb_type=tv&tmdb_id=9001&season=2,return)'.format(TMDBH)),
     'Window.IsActive(videos) + Integer.IsGreater(Container.NumItems,6) + ' + IDLE, 3),
    ('episode-page', lambda: (time.sleep(.5), press('info')), DIALOG, 4),
    ('library-view', lambda: (home(), do('ActivateWindow(videos,{}popular&tmdb_type=movie,return)'.format(TMDBH))),
     'Window.IsActive(videos) + Integer.IsGreater(Container.NumItems,3) + ' + IDLE, 3),
    ('options', lambda: (home(), say('open_setup')), DIALOG, 3),
    ('options-down', lambda: press('down', 'down', 'down', 'down'), DIALOG, 1),
    ('phones', lambda: (home(), say('phones')), DIALOG, 4),
    ('surprise', lambda: (home(), say('surprise')), 'Window.IsVisible(kp_starting.xml) | ' + DIALOG + ' | Player.HasVideo', 6),
    ('film-starts', lambda: (home(), film()), 'Window.IsVisible(kp_starting.xml)', 2),
    ('film-plays', None, PLAYS, 12),
    ('controls', lambda: rpc('Input.ShowOSD'), 'Window.IsVisible(videoosd)', 1),
    ('episode-plays', lambda: (home(), episode()), PLAYS, 12),
    ('controls-row', lambda: (rpc('Input.ShowOSD'), until('Window.IsVisible(videoosd)', 3), time.sleep(.4), press('down')),
     'Window.IsVisible(1140) | Window.IsVisible(videobookmarks) | Window.IsVisible(1141)', 2),
    ('subtitles', lambda: (calm(), say('player_subtitles')), DIALOG, 1),
    ('audio', lambda: (calm(), say('player_audio')), DIALOG, 1),
    ('playback-menu', lambda: (calm(), say('player_menu')), DIALOG, 1),
    ('paused', lambda: (calm(), rpc('Input.ExecuteAction', {'action': 'pause'})), 'Player.Paused', 1),
    ('back-home', home, 'Window.IsActive(home) + !Player.HasVideo', 4),
)


def faults(since):
    with open(LOG, errors='replace') as fh:
        fh.seek(since)
        text = fh.read()
    found = []
    for line in text.split('\n'):
        if FAULTS.search(line) and not EXPECTED.search(line) and line[60:200] not in [f[60:200] for f in found]:
            found.append(line)
    return found


def tour(only=()):
    wrong, pictures = 0, []
    for name, go, wanted, limit in STOPS:
        if only and not any(name.startswith(o) for o in only):
            continue
        since = os.path.getsize(LOG)
        try:
            if go:
                go()
            took = until(wanted, max(limit * 3, 6))
        except Exception as exc:
            took, wanted = None, repr(exc)
        time.sleep(.9)
        look('tour-' + name)
        pictures.append('{}/tour-{}.png'.format(SHOTS, name))
        bad = faults(since)
        state = 'never: {}'.format(wanted) if took is None else 'slow, {} s allowed'.format(limit) if took > limit else ''
        wrong += bool(state) + bool(bad)
        print('{} {:16} {}{}'.format('ok   ' if not state and not bad else 'WRONG', name,
                                     '' if took is None else '{:5.0f} ms '.format(took * 1000), state))
        with open(LOG, errors='replace') as fh:     # other add-ons' Python, started by this page
            fh.seek(since)
            for line in fh:
                if 'PYSTART' in line:
                    print('        starts ' + line.partition('PYSTART ')[2].strip()[:170])
        for line in bad[:4]:
            print('        ' + line[:260])
    for page in range(0, len(pictures), 9):
        sh('montage', *pictures[page:page + 9], '-tile', '3x', '-geometry', '640x360+4+4', '{}/tour{}.png'.format(SHOTS, page // 9 + 1))
    print('{} wrong; pictures in {}/tour1.png and on'.format(wrong, SHOTS))
    return 1 if wrong else 0


def inside(name, *args):
    shutil.copy('{}/{}.py'.format(HERE, name), BOX + '/t/')
    return subprocess.run(['chroot', BOX, 'python3', '/t/{}.py'.format(name)] + list(args)).returncode


def main(argv):
    what, rest = (argv or ['help'])[0], argv[1:]
    if what == 'start':
        return start('--full' in rest)
    if what == 'stop':
        return stop()
    if what == 'tour':
        return tour(rest)
    if what == 'mood':
        with open(BOX + '/t/mood', 'w') as fh:
            fh.write(' '.join(r for r in rest if r != 'fine'))
        return 0
    if what == 'press':
        return inside('press', *rest)
    if what == 'menus':
        if not yes('Player.HasVideo'):
            episode()
            until(PLAYS, 12)
        return inside('menus', *rest)
    if what == 'look':
        return look(rest[0])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
