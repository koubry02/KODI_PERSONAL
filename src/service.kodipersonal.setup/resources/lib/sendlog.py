# -*- coding: utf-8 -*-
"""Options > System > Send log: uploads Kodi's log to paste.kodi.tv and shows the short
link. Keys, tokens, logins and private links are taken out first. Needs no other
add-on (a fresh install had none, so the button did nothing; owner, 2026-12-23)."""
import json
import os
import re

import xbmc
import xbmcgui
import xbmcvfs

HOST = 'https://paste.kodi.tv/'
MAX_BYTES = 900 * 1024
START_BYTES = 60 * 1024

_NAME = (r'[\w.\-]*(?:api_?key|token|secret|passw(?:or)?d|client_id|authkey|auth_key|authorization|'
         r'session|username|user_code|device_code|refresh|bearer)[\w\-]*')
_RULES = (
    (re.compile(r'(?i)\bbearer\s+[\w.\-~+/=]+'), 'Bearer ***'),
    # name=value, "name": "value", <setting id="name">value<
    (re.compile(r'(?i)(["\']?\b' + _NAME + r'["\']?\s*[=:]\s*["\']?)(?!["\'\s])[^\s"\'&,;|<>})]+'), r'\1***'),
    (re.compile(r'(?i)(id="' + _NAME + r'"[^>]*>)[^<]+'), r'\1***'),
    (re.compile(r'(://)[^/\s:@]+:[^/\s@]+@'), r'\1***@'),
    # Live TV links carry the login in the path or the query
    (re.compile(r'(?i)(https?://[^/\s"\']+/)(live|movie|series|timeshift)/[^\s"\']+'), r'\1\2/***'),
    # Stremio add-on addresses carry keys in the path: keep the host only
    (re.compile(r'(?i)(https?://[^/\s"\']*(?:strem|torrentio|comet|mediafusion|aiostreams|debrid|torbox|'
                r'premiumize|alldebrid|jackett|duck)[^/\s"\']*/)[^\s"\']+'), r'\1***'),
    (re.compile(r'(?i)(https?://[^/\s"\']+/)[^\s"\']*(?:manifest\.json|\.m3u8?|xmltv|\.xml\.gz)[^\s"\']*'), r'\1***'),
    # any long run of letters and digits left over
    (re.compile(r'\b(?=[\w\-]*\d)(?=[\w\-]*[A-Za-z])[A-Za-z0-9_\-]{28,}\b'), '***'),
)


def clean(text):
    for rule, new in _RULES:
        text = rule.sub(new, text)
    return text


def _read(name):
    path = os.path.join(xbmcvfs.translatePath('special://logpath/'), name)
    try:
        with open(path, 'rb') as fh:
            data = fh.read()
    except OSError:
        return ''
    if len(data) > MAX_BYTES:
        data = data[:START_BYTES] + b'\n[... shortened ...]\n' + data[START_BYTES - MAX_BYTES:]
    # The same fifty lines each time our settings are read: they hid the rest.
    return '\n'.join(line for line in data.decode('utf-8', 'replace').splitlines()
                     if 'error reading the default value of' not in line and 'unable to read setting' not in line
                     and 'CAddonMgr::FindAddons' not in line)


def errors(text):
    """[(add-on file, reason)] for every Python error in the log, last one last."""
    found = []
    for block in re.findall(r'-->Python callback/script returned the following error<--(.*?)-->End of Python',
                            text, re.S):
        reason = re.search(r'Error Contents: (.*)', block)
        files = re.findall(r'File "[^"]*?addons[\\/]([\w.\-]+)[\\/]([^"]+)", line (\d+)', block)
        if reason:
            where = '{} {}:{}'.format(files[-1][0], re.split(r'[\\/]', files[-1][1])[-1], files[-1][2]) if files else ''
            found.append((where, reason.group(1).strip()))
    return found


def build():
    now, old = _read('kodi.log'), _read('kodi.old.log')
    head = ['{} | {}'.format(a, b) for a, b in errors(old) + errors(now)]
    # The error is often from the start before this one.
    lines = [line for line in old.splitlines() if ' error <' in line][-150:]
    # Where it stopped, when it stopped: ours and Kodi's word about scripts, then its last lines.
    steps = [line for line in old.splitlines() if 'KODIPERSONAL' in line or 'CPythonInvoker' in line][-250:]
    text = ('PYTHON ERRORS\n' + '\n'.join(head or ['none']) + '\n\nTHIS START\n' + now +
            '\n\nERRORS OF THE START BEFORE\n' + '\n'.join(lines) +
            '\n\nSTEPS OF THE START BEFORE\n' + '\n'.join(steps) + '\n\nITS LAST LINES\n' + '\n'.join(old.splitlines()[-60:]))
    return clean(text), [(clean(a), clean(b)) for a, b in errors(now) or errors(old)]


def upload(text):
    from urllib.request import Request, urlopen
    request = Request(HOST + 'documents', data=text.encode('utf-8'),
                      headers={'User-Agent': 'Kodi', 'Content-Type': 'text/plain; charset=utf-8'})
    with urlopen(request, timeout=25) as reply:
        return HOST + json.loads(reply.read().decode('utf-8'))['key']


def run(log):
    dialog = xbmcgui.Dialog()
    if not dialog.yesno('Send log', 'Upload the log and get a short link? Keys, logins and private links '
                        'are taken out first. Anyone with the link can read it.',
                        nolabel='Cancel', yeslabel='Upload'):
        return
    xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
    link, problem, found = '', '', []
    try:
        text, found = build()
        link = upload(text)
    except Exception as exc:
        problem = str(exc) or type(exc).__name__
        log('Send log: {}'.format(problem), xbmc.LOGWARNING)
    finally:
        xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
        xbmc.sleep(200)
    last = '\n\nLast error: {}: {}'.format(*found[-1]) if found else ''
    if link:
        log('Send log: uploaded.')
        dialog.ok('Send this link', '[B]{}[/B]{}'.format(link, last))
    else:
        dialog.ok('The log could not be sent', 'Check the internet connection and try again.\n({}){}'.format(
            problem[:120], last))
