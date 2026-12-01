# -*- coding: utf-8 -*-
# KODI_PERSONAL build: warm the rows once per start (owner, 2026-12-01).
#
# Every tab's rows come from TMDb Helper, which keeps what it fetched on disk.
# Opening each row once, quietly, shortly after Kodi starts means the tabs the
# user has not visited yet fill at once instead of loading on arrival. Runs in
# its own thread, one row at a time, and stops as soon as playback starts.
import glob
import json
import os
import re
import time

import xbmc
import xbmcgui

MENU_GLOB = os.path.join('resources', 'menu', 'skinvariables-shortcut-*widgets.json')
_INFO = re.compile(r'\$INFO\[([^\]]+)\]')


def _paths(addon_path):
    seen, out = set(), []
    for name in sorted(glob.glob(os.path.join(addon_path, MENU_GLOB))):
        try:
            with open(name, 'r', encoding='utf-8') as fh:
                items = json.load(fh)
        except Exception:
            continue
        for item in items if isinstance(items, list) else []:
            path = item.get('path', '') if isinstance(item, dict) else ''
            if not path.startswith('plugin://plugin.video.themoviedb.helper/'):
                continue
            path = _INFO.sub(lambda m: xbmc.getInfoLabel(m.group(1)), path)
            if path not in seen:
                seen.add(path)
                out.append(path)
    return out


def run(addon_path, log, delay=25.0, gap=0.5):
    monitor = xbmc.Monitor()
    if monitor.waitForAbort(delay):
        return
    paths = _paths(addon_path)
    started, done = time.time(), 0
    for path in paths:
        if monitor.abortRequested() or xbmc.getCondVisibility('Player.HasVideo'):
            log('Warm-up: stopped (playback started) after {} rows.'.format(done))
            return
        t0 = time.time()
        xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
            'params': {'directory': path, 'media': 'video', 'properties': ['title'],
                       'limits': {'start': 0, 'end': 20}}}))
        done += 1
        if time.time() - t0 > 8:
            log('Warm-up: slow row ({:.0f} s): {}'.format(time.time() - t0, path[:120]))
        if monitor.waitForAbort(gap):
            return
    log('Warm-up: {} rows ready in {:.0f} s.'.format(done, time.time() - started))


def start(addon_path, log):
    import threading
    threading.Thread(target=run, args=(addon_path, log), name='kodipersonal-warmup',
                     daemon=True).start()
