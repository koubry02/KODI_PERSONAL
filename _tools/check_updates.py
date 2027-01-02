#!/usr/bin/env python3
"""Does the build still fit the newest versions of the add-ons it builds on?

Downloads the newest skin, TMDb Helper, Skin Variables and Jacktook from their
own repositories, applies the build's edits to them and lists what no longer
fits. Nothing on the Xbox changes: there the versions are held
(resources/lib/freeze.py) until this passes and a new build is published.

    python3 _tools/check_updates.py            exit code 1 when something broke
"""
import ast
import importlib.util
import io
import os
import re
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETUP = os.path.join(ROOT, 'src', 'service.kodipersonal.setup')
RAW = 'https://raw.githubusercontent.com/'
REPOS = (RAW + 'jurialmunkey/repository.jurialmunkey/master/repo/zips/',
         RAW + 'jurialmunkey/repository.jurialmunkey/master/nexusrepo/zips/',
         RAW + 'jurialmunkey/repository.jurialmunkey/master/omega/zips/',
         RAW + 'jurialmunkey/repository.jurialmunkey/master/piers/zips/',
         RAW + 'Sam-Max/repository.jacktook/master/repo/zips/')
SKIN = 'skin.arctic.fuse.3'
WANTED = (SKIN, 'script.skinvariables', 'plugin.video.themoviedb.helper', 'plugin.video.jacktook')


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'build check'}), timeout=90) as r:
        return r.read()


def number(version):
    return [int(n) for n in re.findall(r'\d+', version)]


def newest():
    def read(repo):
        try:
            return ET.fromstring(fetch(repo + 'addons.xml'))
        except Exception:
            return ET.Element('none')

    found = {}
    with ThreadPoolExecutor(len(REPOS)) as pool:
        trees = list(pool.map(read, REPOS))
    for repo, tree in zip(REPOS, trees):
        for addon in tree.iter('addon'):
            name, version = addon.get('id'), addon.get('version')
            if name in WANTED and (name not in found or number(version) > number(found[name][0])):
                found[name] = (version, '{0}{1}/{1}-{2}.zip'.format(repo, name, version))
    return found


def service():
    """service.py with stand-ins for Kodi's modules."""
    sys.path[:0] = [os.path.join(ROOT, '_tools', 'stub'), SETUP]
    import stubs  # noqa: F401
    spec = importlib.util.spec_from_file_location('setup_service', os.path.join(SETUP, 'service.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_skin(module, path):
    from resources.lib import skinpatch
    lines = []
    # The service makes these two edits itself, before the ones in skinpatches.
    home = os.path.join(path, '1080i', 'Includes_Home.xml')
    with open(home, encoding='utf-8', newline='') as fh:
        text = fh.read()
    if module.AF3_HOME_BACK_OLD not in text:
        lines.append('Skin patch: "home back" does not match 1080i/Includes_Home.xml')
    with open(home, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace(module.AF3_HOME_BACK_OLD, module.AF3_HOME_BACK_NEW))
    folder = os.path.join(SETUP, 'resources', 'skinpatches')
    skinpatch.apply(path, folder, lambda text, *_: lines.append(text))
    lines = [t for t in lines if 'updated' not in t and 'waits for its files' not in t]
    again = skinpatch.apply(path, folder, lambda *_: None)
    if again:
        lines.append('Edits change these files again on every start: {}'.format(
            ', '.join(os.path.basename(p) for p in again)))
    return lines


def check_text(module, addon_id, path):
    lines = []
    for owner, swaps in module.BRANDING_TEXT:
        if owner != addon_id:
            continue
        files = {}
        for rel, old, new in swaps:
            files.setdefault(rel, []).append((old, new))
        for rel, pairs in files.items():
            target = os.path.join(path, rel)
            if not os.path.isfile(target):
                if rel.endswith('.py'):         # texts have had more than one place
                    lines.append('{} is gone'.format(rel))
                continue
            with open(target, encoding='utf-8') as fh:     # any line ending
                text = fh.read()
            for old, new in pairs:
                if old not in text and new not in text:
                    # A later swap may have changed the text, or it is only
                    # there to upgrade what an older build wrote.
                    if '_kp' in old or '_error)' in old or 'KODIPERSONAL' in old:
                        continue
                    lines.append('{}: no longer there: {!r}'.format(rel, old.strip().splitlines()[0][:90]))
                text = text.replace(old, new)
            with open(target, 'w', encoding='utf-8') as fh:     # the next edits build on these
                fh.write(text)
            if rel.endswith('.py') and module._python_problem(text):
                lines.append('{}: {}'.format(rel, module._python_problem(text)))
    return lines


def check_search(path):
    with open(os.path.join(SETUP, 'resources', 'lib', 'quicksearch.py'), encoding='utf-8') as fh:
        tree = ast.parse(fh.read())
    needed = next(ast.literal_eval(n.value) for n in tree.body
                  if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'NEEDED')
    lines, base = [], os.path.join(path, 'resources', 'lib', 'multisearch')
    for place, names in needed.items():
        name, _, owner = place.partition('.')
        try:
            with open(os.path.join(base, name + '.py'), encoding='utf-8') as fh:
                classes = {n.name: n for n in ast.parse(fh.read()).body if isinstance(n, ast.ClassDef)}
        except OSError:
            lines.append('search: {}.py is gone'.format(name))
            continue
        if owner not in classes:
            lines.append('search: {} is gone'.format(place))
            continue
        have = {getattr(n, 'name', None) or getattr(getattr(n, 'targets', [None])[0], 'id', None)
                for n in classes[owner].body}
        lines += ['search: {}.{} is gone'.format(place, n) for n in names if n not in have]
    return lines


def main():
    versions, module, problems = newest(), service(), 0
    with ThreadPoolExecutor(4) as pool:
        zips = {name: pool.submit(fetch, found[1]) for name, found in versions.items()}
    for addon_id in WANTED:
        if addon_id not in versions:
            print('{}: not found in any repository'.format(addon_id))
            problems += 1
            continue
        version = versions[addon_id][0]
        with tempfile.TemporaryDirectory() as folder:
            with zipfile.ZipFile(io.BytesIO(zips[addon_id].result())) as z:
                for name in z.namelist():
                    if name.endswith(('.xml', '.py', '.json', '.po')) and '..' not in name and not name.startswith('/'):
                        z.extract(name, folder)
            path = os.path.join(folder, addon_id)
            lines = check_text(module, addon_id, path)
            if addon_id == SKIN:
                lines += check_skin(module, path)
            if addon_id == 'script.skinvariables':
                lines += check_search(path)
        print('{} {}: {}'.format(addon_id, version, 'fits' if not lines else '{} problem(s)'.format(len(lines))))
        for line in lines:
            print('  - ' + line)
        problems += len(lines)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
