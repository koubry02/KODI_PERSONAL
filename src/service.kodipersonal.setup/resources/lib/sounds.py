# -*- coding: utf-8 -*-
# KODI_PERSONAL build: the sounds of the menus (owner, 2026-12-29).
#
# Made by _tools/draw_sounds.py, kept in resources/sounds, in two sets: one for
# two speakers and one that goes around the room (7.1). Kodi only takes sounds
# from an add-on of its own kind, so this writes them next to ours and chooses
# once. After that the choice is the person's: Playback > Button sounds.
#
# Around the room: Kodi opens a stereo output for its menus, always, so the other
# speakers would stay silent. It opens all of them only with "stereo upmix" on.
# That would also spread stereo videos over every speaker, so it is on in the
# menus and off as soon as something plays (Room.tick). Kodi cannot send its menu
# sounds as Dolby Atmos itself; with the Xbox set to Dolby Atmos for home theatre
# the console packs these eight channels into the Atmos signal it sends out.
# (audiooutput.config "fixed" would do it too, but it switches passthrough off.)

import json
import os
import time
import zlib

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import files as disk, kstate

STEREO = 'resource.uisounds.lune'
AROUND = 'resource.uisounds.lune.around'
SETS = ((STEREO, 'stereo', 'Lune sounds'), (AROUND, 'around', 'Lune sounds, Atmos'))
OWN_ID = 'service.kodipersonal.setup'
KODI_SET = 'resource.uisounds.kodi'
SETTING = 'lookandfeel.soundskin'
UPMIX = 'audiooutput.stereoupmix'
CHANNELS = 'audiooutput.channels'
TWO, ALL = 1, 10                  # 2.0 and 7.1, as Kodi counts them
HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sounds')
ACTIONS = (('left', 'left'), ('right', 'right'), ('up', 'up'), ('down', 'down'),
           ('pageup', 'up'), ('pagedown', 'down'), ('select', 'select'),
           ('parentdir', 'back'), ('previousmenu', 'back'), ('error', 'no'))

ADDON_XML = """<?xml version="1.0" encoding="UTF-8"?>
<addon id="{}" version="{}" name="{}" provider-name="Yassine Koubry">
  <requires>
    <import addon="kodi.resource" version="1.0.0"/>
  </requires>
  <extension point="kodi.resource.uisounds"/>
  <extension point="kodi.addon.metadata">
    <summary lang="en">The sounds of Lune</summary>
    <description lang="en">Small and soft. Made for Lune.</description>
    <platform>all</platform>
  </extension>
</addon>
"""


def _rpc(method, **params):
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(
            {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))) or {}
    except ValueError:
        return {}


def _get(setting):
    """The value, or None when this box does not have the setting."""
    return (_rpc('Settings.GetSettingValue', setting=setting).get('result') or {}).get('value')


def _put(setting, value):
    return _rpc('Settings.SetSettingValue', setting=setting, value=value).get('result') is True


def _known(addon_id):
    return (_rpc('Addons.GetAddonDetails', addonid=addon_id, properties=['enabled', 'version'])
            .get('result') or {}).get('addon') or {}


def chosen():
    return _get(SETTING)


def _sounds_xml():
    rows = ''.join('    <action><name>{}</name><file>{}.wav</file></action>\n'.format(a, f) for a, f in ACTIONS)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<sounds>\n  <actions>\n' + rows + '  </actions>\n  <windows>\n'
            '    <window><name>notification</name><activate>message.wav</activate></window>\n  </windows>\n</sounds>\n')


def _files(kind):
    out, folder = {'sounds.xml': _sounds_xml().encode('utf-8')}, os.path.join(HERE, kind)
    for name in sorted(os.listdir(folder)):
        if name.endswith('.wav'):
            with open(os.path.join(folder, name), 'rb') as fh:
                out[name] = fh.read()
    return out


def _write(addon_id, kind, title):
    """True when the set was new and is written now."""
    want, crc = _files(kind), 0
    for name in sorted(want):
        crc = zlib.crc32(want[name], crc)
    text = ADDON_XML.format(addon_id, '1.0.{}'.format(crc & 0xffffff), title)
    folder = os.path.join(xbmcvfs.translatePath('special://home/addons/'), addon_id)
    xml = os.path.join(folder, 'addon.xml')
    try:
        with open(xml, 'r', encoding='utf-8') as fh:
            if fh.read() == text:
                return False
    except (OSError, ValueError):
        pass
    inside = os.path.join(folder, 'resources')
    if not os.path.isdir(inside):
        os.makedirs(inside)
    for name, data in want.items():
        disk.write(os.path.join(inside, name), data)
    disk.write(xml, text)                   # last: with it the set is whole
    return True


def _surround():
    """Is there a receiver or a soundbar behind this box? Kodi only has the
    TrueHD setting when the output takes it."""
    return _get('audiooutput.truehdpassthrough') is not None


def ready(log, addon):
    """Write our sets when they are new, and choose one the first time."""
    new = [_write(*one) for one in SETS]
    if addon.getSetting('sounds_chosen') == 'true' and not any(new):
        return
    if any(new):
        xbmc.executebuiltin('UpdateLocalAddons')
    monitor, until = xbmc.Monitor(), time.time() + 8
    while not all(_known(one[0]) for one in SETS):
        if time.time() > until:
            log('Sounds: Kodi does not see the new sounds yet, next start again.')
            return
        if monitor.waitForAbort(0.2):
            return
    for one in SETS:
        if not _known(one[0]).get('enabled'):
            _rpc('Addons.SetAddonEnabled', addonid=one[0], enabled=True)
    now = chosen()
    if addon.getSetting('sounds_chosen') != 'true':
        if now == KODI_SET:
            choose(AROUND if _surround() else STEREO)
            log('Sounds: Lune, {}.'.format('around the room' if chosen() == AROUND else 'stereo'))
        addon.setSetting('sounds_chosen', 'true')
    elif now in (STEREO, AROUND):           # new sounds: Kodi reads them again
        _put(SETTING, '')
        _put(SETTING, now)


def choose(which):
    """Take one of the sets ('' is silence)."""
    if which == AROUND and _get(CHANNELS) == TWO:
        _put(CHANNELS, ALL)
    _put(SETTING, which)


def switch(on):
    """On and off, and on is what it was before."""
    addon = xbmcaddon.Addon(OWN_ID)
    now = chosen()
    if not on:
        addon.setSetting('sounds_last', now or '')
        _put(SETTING, '')
    elif not now:
        last = addon.getSetting('sounds_last')
        choose(last if last and (_known(last)) else AROUND if _surround() else STEREO)


def play(name):
    """One of ours by hand, for a button Kodi has no sound for. Silent when the
    person switched them off; Kodi itself keeps quiet during a film."""
    kind = {STEREO: 'stereo', AROUND: 'around'}.get(chosen())
    path = os.path.join(HERE, kind or '', name + '.wav')
    if kind and os.path.exists(path):
        xbmc.playSFX(path)


class Room(object):
    """Opens every speaker for the menus and gives stereo back to what plays."""

    def __init__(self, log, addon):
        self.log, self.addon = log, addon
        self.playing = None             # what the last look saw
        self.looked = 0

    def tick(self):
        # From the moment something is started: a change once it plays would open
        # the sound, and the soundbar, a second time.
        playing = kstate.has_media() or bool(xbmcgui.Window(10000).getProperty('kodipersonal.starting'))
        now = time.time()
        # The choice can change in Kodi's own settings too, so look now and then.
        if playing == self.playing and (playing or now - self.looked < 5):
            return
        self.playing, self.looked = playing, now
        ours = self.addon.getSetting('sounds_upmix') == 'true'      # we switched it on, so we may switch it off
        want = not playing and chosen() == AROUND
        if want and not ours and _get(UPMIX) is False:
            if _put(UPMIX, True):
                self.addon.setSetting('sounds_upmix', 'true')
        elif not want and ours:
            _put(UPMIX, False)
            self.addon.setSetting('sounds_upmix', 'false')
