# -*- coding: utf-8 -*-
"""Xbox check: a one-off report plus a button test page.

Phase 1 of TODO.md. The report answers the questions that decide what the
build can do on this Xbox (is PIL available for poster colours, which add-on
versions are installed). The button test (resources/lib/buttontest.py) is a
full-screen page that asks for one button at a time and ticks it off, so we
learn which controller and media remote buttons reach Kodi. Tap B three times
to close it. The first version of the test used a temporary keymap; a leftover
one is still removed on start.

Nothing here changes any setting of Kodi or of another add-on.
"""

import os
import sys
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

CHECK_REVISION = 'xbox-check-3'
KEYTEST_FILE = 'kodipersonal_keytest.xml'

ADDONS = (
    ('skin.arctic.fuse.3', 'Arctic Fuse 3'),
    ('plugin.video.themoviedb.helper', 'TMDb Helper'),
    ('script.module.tmdbhelper.sync.trakt', 'TMDb Helper Trakt module'),
    ('plugin.video.jacktook', 'Jacktook'),
    ('plugin.video.youtube', 'YouTube'),
    ('pvr.iptvsimple', 'PVR IPTV Simple'),
    ('screensaver.atv4', 'Aerial'),
    ('service.subtitles.a4ksubtitles', 'a4kSubtitles'),
    ('script.module.pil', 'PIL module (script.module.pil)'),
)

def _keymaps_dir():
    return xbmcvfs.translatePath('special://profile/keymaps/')


def _keytest_path():
    return os.path.join(_keymaps_dir(), KEYTEST_FILE)


def _pil_status(log):
    """Can Python in Kodi import PIL? Tries the plain import, then the
    script.module.pil library path if that add-on is installed."""
    try:
        from PIL import Image  # noqa: F401
        return True, 'available'
    except Exception as exc:
        first = str(exc)
    lib = xbmcvfs.translatePath('special://home/addons/script.module.pil/lib')
    if os.path.isdir(lib) and lib not in sys.path:
        sys.path.append(lib)
        try:
            from PIL import Image  # noqa: F401,F811
            return True, 'available through script.module.pil'
        except Exception as exc:
            return False, 'missing ({})'.format(exc)
    return False, 'missing ({})'.format(first)


def _addon_version(addon_id):
    try:
        return xbmcaddon.Addon(addon_id).getAddonInfo('version')
    except Exception:
        return None


def build_report(service_version, log):
    pil_ok, pil_text = _pil_status(log)
    lines = []
    add = lines.append
    add('KODI_PERSONAL Xbox check, service {}'.format(service_version))
    add('')
    add('[B]This Xbox[/B]')
    add('Kodi: {}'.format(xbmc.getInfoLabel('System.BuildVersion') or 'unknown'))
    add('Xbox (UWP): {}'.format('yes' if xbmc.getCondVisibility('System.Platform.UWP') else 'no'))
    add('Python: {}'.format(sys.version.split()[0]))
    add('')
    add('[B]Poster colour background[/B]')
    add('Image library (PIL): {}'.format(pil_text))
    add('Result: {}'.format(
        'the glow can use each poster\'s own colour' if pil_ok else
        'PIL is missing, so the glow will use a colour per genre instead'))
    add('')
    add('[B]Add-ons[/B]')
    for addon_id, name in ADDONS:
        version = _addon_version(addon_id)
        add('{}: {}'.format(name, version or 'not installed'))
    add('')
    add('[B]Button test, next[/B]')
    add('After you close this, a test page asks for one button at a time and ticks')
    add('it off. Buttons that do not reach Kodi show no signal after a few seconds.')
    add('Tap B three times to close it early. Run it again with the media remote when')
    add('it arrives (setup service settings, Run the Xbox check again).')
    add('')
    add('[B]One more, by hand[/B]')
    add('Start Aerial (Settings, Interface, Screensaver, Preview) and leave it for 30')
    add('minutes. Note whether the TV or the Xbox dims or turns off.')
    add('')
    add('Send a photo of this screen and of the test results.')
    text = '\n'.join(lines)
    for line in lines:
        if line:
            log('Xbox check: ' + line.replace('[B]', '').replace('[/B]', ''))
    return text, pil_ok


class XboxCheck(object):
    """Runs the report once per CHECK_REVISION and manages the button test."""

    def __init__(self, addon, log, service_version, auto_run=True):
        self.addon = addon
        self.log = log
        self.service_version = service_version
        # Shows by itself once per CHECK_REVISION, on the Xbox profile only.
        self.pending = auto_run and addon.getSetting('xbox_check_rev') != CHECK_REVISION
        self.remove_leftover_keytest()

    # -- keymap helpers -------------------------------------------------
    def remove_leftover_keytest(self):
        try:
            from resources.lib.buttontest import remove_keymap
            if remove_keymap():
                self.log('Xbox check: removed a leftover button test keymap (v2).')
        except Exception:
            pass
        path = _keytest_path()
        if os.path.exists(path):
            try:
                os.remove(path)
                xbmc.executebuiltin('Action(reloadkeymaps)')
                self.log('Xbox check: removed a leftover button test keymap.')
            except OSError as exc:
                self.log('Xbox check: could not remove the button test keymap: {}'.format(exc),
                         xbmc.LOGERROR)

    def _ready_for_dialog(self):
        return (xbmc.getCondVisibility('Window.IsActive(home)')
                and not xbmc.getCondVisibility('Player.HasMedia')
                and not xbmc.getCondVisibility('System.HasActiveModalDialog'))

    def run(self):
        text, _ = build_report(self.service_version, self.log)
        report_path = os.path.join(xbmcvfs.translatePath(self.addon.getAddonInfo('profile')),
                                   'xbox_check.txt')
        try:
            os.makedirs(os.path.dirname(report_path), exist_ok=True)
            with open(report_path, 'w', encoding='utf-8') as handle:
                handle.write(text.replace('[B]', '').replace('[/B]', ''))
        except OSError:
            pass
        dialog = xbmcgui.Dialog()
        dialog.textviewer('KODI_PERSONAL: Xbox check', text)
        self.addon.setSetting('xbox_check_rev', CHECK_REVISION)
        from resources.lib.buttontest import run_button_test
        media = os.path.join(xbmcvfs.translatePath(self.addon.getAddonInfo('path')),
                             'resources', 'hints')
        outcome = run_button_test(media, self.log)
        if outcome:
            device, results = outcome
            try:
                with open(report_path, 'a', encoding='utf-8') as handle:
                    handle.write('\n\nButton test ({})\n'.format(device))
                    for prompt, status, detail in results:
                        handle.write('{}: {}{}\n'.format(prompt, status, ' ' + detail if detail else ''))
            except OSError:
                pass

    def request(self):
        """Run again on the next tick (from the settings button)."""
        self.pending = True

    def tick(self):
        if self.pending and self._ready_for_dialog():
            self.pending = False
            self.run()

    def stop(self):
        pass
