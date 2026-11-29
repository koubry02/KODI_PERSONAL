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
import xml.etree.ElementTree as ET


def load(folder):
    edits = []
    for name in sorted(os.listdir(folder)):
        if name.endswith('.json'):
            with open(os.path.join(folder, name), 'r', encoding='utf-8') as fh:
                edits.extend(json.load(fh).get('edits', []))
    return edits


def plan(skin_path, edits, log):
    """Return {path: new_text} for files that need changes."""
    by_file = {}
    for e in edits:
        by_file.setdefault(e['file'], []).append(e)
    out = {}
    for relpath, file_edits in by_file.items():
        path = os.path.join(skin_path, *relpath.split('/'))
        try:
            with open(path, 'r', encoding='utf-8', newline='') as fh:
                text = fh.read()
        except Exception:
            log('Skin patch: {} not found; skipped.'.format(relpath))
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
                log('Skin patch: "{}" does not match {} (skin changed); skipped.'.format(
                    e['name'], relpath))
                continue
            new = new.replace(e['find'], e['replace'], -1 if e.get('all') else 1)
        if new == text:
            continue
        try:
            ET.fromstring(new.encode('utf-8'))
        except ET.ParseError as exc:
            log('Skin patch: {} would not be valid XML ({}); left untouched.'.format(relpath, exc))
            continue
        out[path] = new
    return out


def apply(skin_path, folder, log):
    changed = []
    for path, text in plan(skin_path, load(folder), log).items():
        tmp = path + '.kodipersonal.tmp'
        try:
            with open(tmp, 'w', encoding='utf-8', newline='') as fh:
                fh.write(text)
            os.replace(tmp, path)
            changed.append(path)
            log('Skin patch: updated {}.'.format(os.path.relpath(path, skin_path)))
        except Exception as exc:
            log('Skin patch: could not write {}: {}'.format(path, exc))
            try:
                os.remove(tmp)
            except Exception:
                pass
    return changed
