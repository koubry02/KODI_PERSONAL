# -*- coding: utf-8 -*-
# KODI_PERSONAL build: skin patches from data (resources/skinpatches/*.json).
#
# One engine for every change to the skin's XML. A patch file lists edits:
#   {"name": "mini player", "file": "1080i/Includes_Background.xml",
#    "marker": "KODIPERSONAL mini player v1",
#    "find": "<exact text>", "replace": "<new text>"}
# Rules, so a patch can never break the skin:
#   - the marker (put it inside "replace" as an XML comment) means "already
#     applied": the edit is skipped;
#   - "find" must occur exactly once (or at least once with "all": true, which
#     replaces every occurrence), or the edit is skipped and logged;
#   - every edit for one file is applied together, the result must parse as
#     XML, and only then the file is replaced (temp file + rename). Otherwise
#     the file is left untouched.
# Edits apply from the next skin load; apply() returns the files changed so the
# caller can reload the skin when idle.

import json
import os
import re
import xml.etree.ElementTree as ET

from resources.lib import files as disk

# Snappy (owner, 2026-12-22): every animation of the skin at 40 percent of its
# time. One factor for all, delays too, so effects that hand over to each other
# still meet. The first value stays in a kp0-time/kp0-delay attribute (Kodi ignores it), so it
# can be undone and patches still find the skin's own text. Spinners and pulses
# (loop, pulse, rotate) and anything over two seconds keep their time.
SPEED = 0.4
_TAG = re.compile(r'<(?:animation|effect)\b[^>]*>')
_TIME = re.compile(r'(?<![\w-])(time|delay)="(\d+)"(?! kp0-)')
_ELEMENT = re.compile(r'<(scrolltime|fadetime)((?:(?! kp0)[^>])*)>(\d+)</')
_UNDO = re.compile(r'(?<![\w-])(time|delay)="(\d+)" kp0-\1="(\d+)"')
_UNDO_ELEMENT = re.compile(r'<(scrolltime|fadetime)([^>]*) kp0="(\d+)">\d+</')


def _faster(value):
    return max(1, int(round(int(value) * SPEED)))


def quick(text):
    def tag(m):
        s = m.group(0)
        if 'loop="true"' in s or 'pulse="true"' in s or '"rotate"' in s:
            return s
        return _TIME.sub(lambda t: t.group(0) if int(t.group(2)) < 2 or int(t.group(2)) > 2000 else
                         '{0}="{1}" kp0-{0}="{2}"'.format(t.group(1), _faster(t.group(2)), t.group(2)), s)

    def element(m):
        if int(m.group(3)) < 2 or int(m.group(3)) > 2000:
            return m.group(0)
        return '<{}{} kp0="{}">{}</'.format(m.group(1), m.group(2), m.group(3), _faster(m.group(3)))
    return _ELEMENT.sub(element, _TAG.sub(tag, text))


def slow(text):
    """The text with the skin's own times back. A first value of 0, or one that
    is the same, says "this time is meant": it stays."""
    def undo(m):
        return m.group(0) if m.group(3) in ('0', m.group(2)) else '{}="{}"'.format(m.group(1), m.group(3))
    return _UNDO_ELEMENT.sub(r'<\1\2>\3</', _UNDO.sub(undo, text))


def quicken(skin_path, log):
    """Speed up every window file that is not yet. Returns how many changed."""
    folder, changed = os.path.join(skin_path, '1080i'), 0
    for base, _dirs, names in os.walk(folder):
        for name in names:
            if not name.endswith('.xml') or name.startswith('script-skinvariables-generator'):
                continue
            path = os.path.join(base, name)
            try:
                with open(path, 'r', encoding='utf-8', newline='') as fh:
                    text = fh.read()
                new = quick(text)
                if new == text:
                    continue
                ET.fromstring(new.encode('utf-8'))
                with open(path + '.kodipersonal.tmp', 'w', encoding='utf-8', newline='') as fh:
                    fh.write(new)
                disk.swap(path + '.kodipersonal.tmp', path)
                changed += 1
            except Exception as exc:
                log('Snappy: {} left as it was ({}).'.format(name, exc))
    if changed:
        log('Snappy: animations shortened in {} skin file(s).'.format(changed))
    return changed


def load(folder):
    edits = []
    for name in sorted(os.listdir(folder)):
        if name.endswith('.json'):
            with open(os.path.join(folder, name), 'r', encoding='utf-8') as fh:
                data = json.load(fh)
            for edit in data.get('edits', []):
                if data.get('group'):
                    edit.setdefault('group', data['group'])
                edits.append(edit)
    return edits


def plan(skin_path, edits, log):
    """Return {path: new_text} for files that need changes.

    Edits with the same "group" belong together (a page with its navigation):
    when one of them no longer fits a newer skin, none of them is applied, so an
    update can take a feature away but never leave it half done."""
    left_out = set()
    while True:
        broken = set()
        out = _plan(skin_path, [e for e in edits if e.get('group') not in left_out], log, broken)
        if not broken:
            return out
        for group in sorted(broken):
            log('Skin patch: "{}" is left out as a whole (skin changed).'.format(group))
        left_out |= broken


def _plan(skin_path, edits, log, broken):
    by_file, missed = {}, []
    for e in edits:
        by_file.setdefault(e['file'], []).append(e)
    out = {}
    for relpath, file_edits in by_file.items():
        path = os.path.join(skin_path, *relpath.split('/'))
        try:
            with open(path, 'r', encoding='utf-8', newline='') as fh:
                text = slow(fh.read())
        except Exception:
            log('Skin patch: {} not found; skipped.'.format(relpath))
            broken.update(e['group'] for e in file_edits if e.get('group'))
            continue
        new = text
        for e in file_edits:
            if e['marker'] in new:
                continue
            if any(not os.path.exists(os.path.join(skin_path, *r.split('/')))
                   for r in e.get('requires', [])):
                log('Skin patch: "{}" waits for its files; skipped.'.format(e['name']))
                continue
            found = new.count(e['find'])
            if found == 0 or (found != 1 and not e.get('all')):
                missed.append((e, relpath))
                continue
            new = new.replace(e['find'], e['replace'], -1 if e.get('all') else 1)
        for e, _rel in [m for m in missed if m[1] == relpath]:
            # Quiet when the edit's partner for another skin version applied.
            if e['marker'] not in new and e.get('partner', e['marker']) not in new:
                log('Skin patch: "{}" does not match {} (skin changed); skipped.'.format(
                    e['name'], relpath))
                if e.get('group'):
                    broken.add(e['group'])
        if new == text:
            continue
        try:
            ET.fromstring(new.encode('utf-8'))
        except ET.ParseError as exc:
            log('Skin patch: {} would not be valid XML ({}); left untouched.'.format(relpath, exc))
            broken.update(e['group'] for e in file_edits if e.get('group'))
            continue
        out[path] = quick(new)
    return out


def apply(skin_path, folder, log):
    changed = []
    for path, text in plan(skin_path, load(folder), log).items():
        tmp = path + '.kodipersonal.tmp'
        try:
            with open(tmp, 'w', encoding='utf-8', newline='') as fh:
                fh.write(text)
            disk.swap(tmp, path)
            changed.append(path)
            log('Skin patch: updated {}.'.format(os.path.relpath(path, skin_path)))
        except Exception as exc:
            log('Skin patch: could not write {}: {}'.format(path, exc))
            try:
                os.remove(tmp)
            except Exception:
                pass
    return changed
