#!/usr/bin/env python3
"""A skin edit that was published must never change: a box that has it skips it
for good (its marker is there), so only new installs would get the change. That
left the tab bar half done on the owner's Xbox (log of 2026-12-23). Put a change
in an edit of its own, on top.

  python3 _tools/check_published_edits.py          against every version in git
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = 'src/service.kodipersonal.setup/resources/skinpatches/'
# Changed after they were published, and healed by an edit on top since.
KNOWN = {'KODIPERSONAL tab steps v3', 'KODIPERSONAL typeface bold v1', 'KODIPERSONAL typeface regular v1',
         'KODIPERSONAL typeface light v1'}
SINCE = 'da0769be'       # 1.0.46, the first one the owner's Xbox had after its reset


def git(*args):
    return subprocess.run(('git', '-C', ROOT) + args, capture_output=True, text=True, check=True).stdout


def main():
    versions = git('log', '--reverse', '--format=%h', SINCE + '^..HEAD', '--', FOLDER).split()
    # Each file as it was in each version; git hands them all over in one go.
    seen, blobs = set(), []
    for version in versions:
        for line in git('ls-tree', version, FOLDER).splitlines():
            blob = line.split()[2]
            if line.endswith('.json') and blob not in seen:
                seen.add(blob)
                blobs.append((version, blob))
    out = subprocess.run(('git', '-C', ROOT, 'cat-file', '--batch'), stdout=subprocess.PIPE, check=True,
                         input='\n'.join(b for _v, b in blobs).encode()).stdout
    published, at = {}, 0
    for version, _blob in blobs:
        end = out.index(b'\n', at)
        size = int(out[at:end].split()[2])
        for edit in json.loads(out[end + 1:end + 1 + size].decode('utf-8')).get('edits', []):
            published.setdefault((edit['file'], edit['marker'], edit['name']), (version, edit['replace']))
        at = end + size + 2
    bad = 0
    for name in sorted(os.listdir(os.path.join(ROOT, FOLDER))):
        with open(os.path.join(ROOT, FOLDER, name), encoding='utf-8') as fh:
            for edit in json.load(fh).get('edits', []):
                old = published.get((edit['file'], edit['marker'], edit['name']))
                if old and old[1] != edit['replace'] and edit['marker'] not in KNOWN:
                    bad += 1
                    print('CHANGED since {}: "{}" in {}'.format(old[0], edit['name'], name))
    print('{} published edits, {} changed'.format(len(published), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
