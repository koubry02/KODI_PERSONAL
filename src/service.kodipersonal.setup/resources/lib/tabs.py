# -*- coding: utf-8 -*-
# KODI_PERSONAL build: a tab shows only when its account is set up (owner,
# 2026-12-23). YouTube needs a signed-in account, Live TV a playlist. Both are
# read from the add-ons' own files, not through the add-ons, so a tab does not
# vanish while its add-on updates or restarts.
#
# Until then the add-ons behind the tab are switched off completely, so nothing
# of theirs runs or slows the start. Accounts switches them on for signing in.
# One you switched off by hand stays off: only ours are switched back on.

import json
import xml.etree.ElementTree as ET

import xbmcvfs

from resources.lib import addonswitch

YOUTUBE_SLOT, LIVETV_SLOT, WATCHLIST_SLOT = '1104', '1106', '1107'
YOUTUBE_FILE = 'special://profile/addon_data/plugin.video.youtube/access_manager.json'
# In the order to switch on (SponsorBlock works on top of YouTube).
ADDONS = {YOUTUBE_SLOT: ('plugin.video.youtube', 'script.service.sponsorblock'),
          LIVETV_SLOT: ('pvr.iptvsimple',)}
SETTING = 'parked_addons'
LIVETV_FILE = 'special://profile/addon_data/pvr.iptvsimple/instance-settings-1.xml'


def youtube_ready():
    try:
        with open(xbmcvfs.translatePath(YOUTUBE_FILE), 'r', encoding='utf-8') as fh:
            data = json.load(fh).get('access_manager', {})
        user = data.get('users', {}).get(str(data.get('current_user', 0)), {})
        return bool(user.get('access_token') or user.get('refresh_token'))
    except Exception:
        return False


def livetv_ready():
    try:
        root = ET.parse(xbmcvfs.translatePath(LIVETV_FILE)).getroot()
        values = {s.get('id'): (s.text or '').strip() for s in root.findall('setting')}
        return bool(values.get('m3uUrl') or values.get('m3uPath'))
    except Exception:
        return False


def watchlist_ready():
    """The Watchlist has its own tab once a phone fills it (owner, 2026-12-28)."""
    from resources.lib import phone
    return phone.linked()


def hidden():
    """The slots that stay out of the top bar for now."""
    return {slot for slot, ready in ((YOUTUBE_SLOT, youtube_ready), (LIVETV_SLOT, livetv_ready),
                                (WATCHLIST_SLOT, watchlist_ready))
            if not ready()}


def hubs(data, away):
    """The skin's tab file (bytes) with the slots in AWAY switched off."""
    entries = json.loads(data.decode('utf-8'))
    for entry in entries:
        if entry.get('window') in away:
            entry['disabled'] = 'True'
    return json.dumps(entries, indent=4, ensure_ascii=False).encode('utf-8')


def parked():
    """Add-ons that should be off now, because their tab is not set up."""
    return {addon_id for slot in hidden() for addon_id in ADDONS.get(slot, ())}


def _call(method, **params):
    import xbmc
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(
            {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    except ValueError:
        return {}


def _state(addon_id):
    """True on, False off, None not installed."""
    found = (_call('Addons.GetAddonDetails', addonid=addon_id, properties=['enabled'])
             .get('result') or {}).get('addon')
    return bool(found.get('enabled')) if found else None


def switch_on(slot):
    """For signing in. False when the add-on is not installed."""
    import xbmc
    for addon_id in ADDONS[slot]:
        if _state(addon_id) is False:
            _call('Addons.SetAddonEnabled', addonid=addon_id, enabled=True)
    for _ in range(20):                 # it needs a moment before it answers
        if _state(ADDONS[slot][0]):
            return True
        xbmc.sleep(100)
    return False


def sync_addons(addon, log):
    """Off while the tab is hidden, on again (if we switched it off) when not."""
    ours = {a for a in (addon.getSetting(SETTING) or '').split(',') if a}
    before, off = set(ours), parked()
    for slot in sorted(ADDONS):
        for addon_id in ADDONS[slot]:
            state = _state(addon_id)
            if addon_id in off and state:
                ours.add(addon_id)
                if addon_id.startswith('pvr.'):     # no Python in it: at once
                    _call('Addons.SetAddonEnabled', addonid=addon_id, enabled=False)
                    log('Tabs: {} switched off until it is set up.'.format(addon_id))
                else:
                    addonswitch.set_later(addon_id, False, log)
            elif addon_id not in off and addon_id in ours:
                if state is False:
                    _call('Addons.SetAddonEnabled', addonid=addon_id, enabled=True)
                    log('Tabs: {} switched on.'.format(addon_id))
                elif state:                         # still on, but not at the next start
                    addonswitch.set_later(addon_id, True, log)
                ours.discard(addon_id)
    if ours != before:
        addon.setSetting(SETTING, ','.join(sorted(ours)))
