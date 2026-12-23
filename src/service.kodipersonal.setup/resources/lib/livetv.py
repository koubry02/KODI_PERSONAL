# -*- coding: utf-8 -*-
# KODI_PERSONAL build: live-only playlist for Live TV (owner, 2026-12-01).
#
# An Xtream "m3u_plus" link carries every film and series of the provider
# next to the live channels, so the playlist is huge and the Xbox sat on
# "PVR manager is starting up 0%". The build downloads the link itself, keeps
# only live channels, writes a small local playlist and points IPTV Simple at
# it. Runs
# from Setup and once a day in the background.
import os
import re
import time
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit, parse_qs
from urllib.request import Request, urlopen

import xbmc
import xbmcaddon
import xbmcvfs

from resources.lib import files as disk

IPTV = 'pvr.iptvsimple'
SOURCE_SETTING = 'livetv_source'
LAST_SETTING = 'livetv_refreshed'
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) KodiPersonal'
REFRESH_SECONDS = 24 * 3600
_VOD = re.compile(r'/(movie|series)/', re.I)


def local_path():
    return xbmcvfs.translatePath(
        'special://profile/addon_data/service.kodipersonal.setup/live.m3u')


def _instance_path():
    return xbmcvfs.translatePath(
        'special://profile/addon_data/{}/instance-settings-1.xml'.format(IPTV))


def read_instance():
    try:
        root = ET.parse(_instance_path()).getroot()
        return {s.get('id'): (s.text or '') for s in root.findall('setting')}
    except Exception:
        return {}


def write_instance(values):
    path = _instance_path()
    try:
        tree = ET.parse(path)
        root = tree.getroot()
    except Exception:
        root = ET.Element('settings', {'version': '2'})
        tree = ET.ElementTree(root)
        values = dict({'kodi_addon_instance_name': 'KODI_PERSONAL',
                       'kodi_addon_instance_enabled': 'true'}, **values)
    existing = {s.get('id'): s for s in root.findall('setting')}
    changed = False
    for sid, val in values.items():
        node = existing.get(sid)
        if node is None:
            node = ET.SubElement(root, 'setting', {'id': sid})
        if node.text != val or 'default' in node.attrib:
            node.attrib.pop('default', None)
            node.text = val
            changed = True
    if changed:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tree.write(path, encoding='utf-8', xml_declaration=False)
    return changed


def xtream_guide(url):
    """XMLTV link of an Xtream provider from its get.php link, else ''."""
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    if not parts.path.endswith('get.php') or 'username' not in query:
        return ''
    return '{}://{}/xmltv.php?username={}&password={}'.format(
        parts.scheme, parts.netloc, query['username'][0], query.get('password', [''])[0])


def build(url, progress=None, timeout=60):
    """Download the playlist and keep the live channels. Returns (kept, dropped)."""
    resp = urlopen(Request(url, headers={'User-Agent': USER_AGENT}), timeout=timeout)
    out = ['#EXTM3U']
    kept = dropped = 0
    meta = []
    tmp = local_path() + '.tmp'
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    for raw in resp:
        line = raw.decode('utf-8', 'replace').strip()
        if not line:
            continue
        if line.startswith('#EXTM3U'):
            continue
        if line.startswith('#'):
            if line.startswith('#EXTINF'):
                meta = [line]
            elif meta:
                meta.append(line)
            continue
        if _VOD.search(line):
            dropped += 1
        else:
            out.extend(meta + [line])
            kept += 1
        meta = []
        if progress and (kept + dropped) % 2000 == 0:
            progress(kept, dropped)
    with open(tmp, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(out) + '\n')
    disk.swap(tmp, local_path())
    return kept, dropped


def restart_iptv():
    import json
    for enabled in (False, True):
        xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Addons.SetAddonEnabled',
            'params': {'addonid': IPTV, 'enabled': enabled}}))
        xbmc.sleep(1500)


def apply(url, log, progress=None, restart=True):
    """Build the live playlist from url and point IPTV Simple at it."""
    me = xbmcaddon.Addon('service.kodipersonal.setup')
    kept, dropped = build(url, progress)
    if not kept:
        raise ValueError('no live channels in the playlist')
    me.setSetting(SOURCE_SETTING, url)
    me.setSetting(LAST_SETTING, str(int(time.time())))
    values = {'m3uPathType': '0', 'm3uPath': local_path(), 'm3uRefreshMode': '0'}
    # The guide stays whatever the user entered: a provider's full XMLTV can be
    # as heavy as the playlist was (xtream_guide() gives its link if wanted).
    changed = write_instance(values)
    log('Live TV: {} live channels kept, {} films and episodes left out.'.format(kept, dropped))
    if restart:
        restart_iptv()
    return kept, dropped, changed


def source_url():
    """The provider's own link: ours if saved, else IPTV Simple's remote link."""
    me = xbmcaddon.Addon('service.kodipersonal.setup')
    url = me.getSetting(SOURCE_SETTING)
    if url:
        return url
    current = read_instance()
    if current.get('m3uPathType', '1') == '1' and current.get('m3uUrl'):
        return current['m3uUrl']
    return ''


def daily(log):
    """Background refresh once a day (and the first time after this update)."""
    try:
        me = xbmcaddon.Addon('service.kodipersonal.setup')
        last = int(me.getSetting(LAST_SETTING) or 0)
    except Exception:
        last = 0
    if time.time() - last < REFRESH_SECONDS:
        return
    url = source_url()
    if not url:
        return
    try:
        apply(url, log, restart=True)
    except Exception as exc:
        log('Live TV: playlist refresh failed ({}).'.format(exc), xbmc.LOGWARNING)
        try:
            xbmcaddon.Addon('service.kodipersonal.setup').setSetting(
                LAST_SETTING, str(int(time.time()) - REFRESH_SECONDS + 3600))  # retry in 1 h
        except Exception:
            pass
