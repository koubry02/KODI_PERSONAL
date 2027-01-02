#!/usr/bin/env python3
"""Every quick check, side by side: check.py [part of a name ...]

About half a minute instead of three. Each check gets a folder of its own for what
it writes, so none can spoil another. Prints only what is wrong, and how long it
all took. The pictures and presses on a real Kodi are testkodi/tour.py."""
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = next((p for p in (os.path.expanduser('~/.local/bin/python3.8'), shutil.which('python3.8') or '') if os.path.exists(p)), '')
SRC = 'src/service.kodipersonal.setup'
LIMIT = 150


def checks():
    """(name, command, what its answer must hold)"""
    for path in sorted(glob.glob(os.path.join(ROOT, '_tools/stub/tests/*.py'))):
        name = os.path.basename(path)[:-3]
        yield name, [sys.executable, path], ''
        if OLD and name in ('search_load', 'marks', 'history', 'subs', 'season', 'watching', 'junk'):
            yield name + ' (3.8)', [OLD, path], ''
    yield 'published edits', [sys.executable, '_tools/check_published_edits.py'], ' 0 changed'
    yield 'edits fit the add-ons', [sys.executable, '_tools/check_updates.py'], ''
    yield 'words', ['sh', '-c', "! grep -rnP '\\x{2014}' %s docs/CONTROLS.md --include=*.py --include=*.json --include=*.md "
                                "--include=addon.xml | grep -v 'find\\|LOCALIZE\\|replace'" % SRC], ''
    if OLD:
        yield 'compiles on the Xbox', [OLD, '-c', 'import glob,sys\nfor p in glob.glob(%r, recursive=True):\n  compile(open(p, encoding="utf-8").read(), p, "exec")'
                                       % (SRC + '/**/*.py')], ''
        if os.path.isdir('/tmp/up_plugin.video.jacktook'):
            for mode in ('fresh', 'upgrade'):
                yield 'add-on code, ' + mode, [OLD, '_tools/stub/xbox38.py', mode], ''
    if shutil.which('node'):
        yield 'line to the phone', ['sh', 'phone/test/seal.sh'], ''
        for path in sorted(glob.glob(os.path.join(ROOT, 'phone/app/**/*.js'), recursive=True)):
            if '/lib/' not in path:
                yield 'reads ' + os.path.basename(path), ['node', '--check', path], ''


def run(check):
    name, command, wanted = check
    began, own = time.time(), tempfile.mkdtemp(prefix='check')
    env = dict(os.environ, PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', TMPDIR=own)
    if os.geteuid() == 0 and shutil.which('unshare'):       # its own /tmp/stub/home and /tmp/x38
        for shared in ('/tmp/stub/home', '/tmp/x38'):
            os.makedirs(shared, exist_ok=True)
        os.mkdir(own + '/x38')
        shutil.copytree('/tmp/stub/home', own + '/home')
        command = ['unshare', '-m', 'sh', '-c', 'mount --bind "$1/home" /tmp/stub/home; mount --bind "$1/x38" /tmp/x38; '
                                                'shift; exec "$@"', 'sh', own] + command
    try:
        done = subprocess.run(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=LIMIT, universal_newlines=True, errors='replace')
        said, good = done.stdout, done.returncode == 0 and wanted in done.stdout
    except subprocess.TimeoutExpired:
        said, good = 'still going after {} s'.format(LIMIT), False
    shutil.rmtree(own, ignore_errors=True)
    return name, good, time.time() - began, said


def main():
    began = time.time()
    todo = [c for c in checks() if not sys.argv[1:] or any(a in c[0] for a in sys.argv[1:])]
    todo.sort(key=lambda c: c[0] not in ('match', 'edits fit the add-ons', 'mend'))     # the long ones first
    with ThreadPoolExecutor((os.cpu_count() or 2) * 2) as pool:
        results = list(pool.map(run, todo))
    bad = [r for r in results if not r[1]]
    for name, _good, _took, said in bad:
        print('WRONG  {}\n{}\n'.format(name, '\n'.join('    ' + l for l in said.strip().split('\n')[-14:])))
    print('{} of {} right, {:.0f} s (longest: {}).'.format(
        len(results) - len(bad), len(results), time.time() - began,
        ', '.join('{} {:.0f}'.format(r[0], r[2]) for r in sorted(results, key=lambda r: -r[2])[:3])))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
