# -*- coding: utf-8 -*-
"""Xbox check: a one-off report plus a temporary button test.

Phase 1 of TODO.md. The report answers the questions that decide what the
build can do on this Xbox (is PIL available for poster colours, which add-on
versions are installed). The button test writes a temporary keymap that shows a
notification for every remote button Kodi receives, including long presses, so
the owner can tell which buttons of the controller and the media remote reach
Kodi and under which name. The test keymap removes itself after a few minutes,
and a leftover one (for example after a crash) is removed on the next start.

Nothing here changes any setting of Kodi or of another add-on.
"""

import os
import sys
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

CHECK_REVISION = 'xbox-check-1'
KEYTEST_FILE = 'kodipersonal_keytest.xml'
KEYTEST_SECONDS = 180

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

# Remote button names Kodi for Xbox produces (RemoteControlXbox.cpp), with the
# label shown when one arrives. During the test A and B only show their names,
# so the test is short and ends by itself.
TEST_BUTTONS = (
    ('select', 'A or OK'),
    ('back', 'B or Back'),
    ('contentsmenu', 'X'),
    ('info', 'Y'),
    ('display', 'View'),
    ('menu', 'Menu'),
    ('title', 'Title'),
    ('play', 'Play'),
    ('pause', 'Pause'),
    ('stop', 'Stop'),
    ('forward', 'Fast-forward'),
    ('reverse', 'Rewind'),
    ('skipplus', 'Next track'),
    ('skipminus', 'Previous track'),
    ('pageplus', 'Channel up'),
    ('pageminus', 'Channel down'),
    ('record', 'Record'),
)
LONG_PRESS = (
    ('select', 'Hold A or OK'),
    ('back', 'Hold B or Back'),
    ('info', 'Hold Y'),
    ('contentsmenu', 'Hold X'),
)


def _keymaps_dir():
    return xbmcvfs.translatePath('special://profile/keymaps/')


def _keytest_path():
    return os.path.join(_keymaps_dir(), KEYTEST_FILE)


def build_keytest_xml():
    """Keymap for the button test: every button shows its name."""
    lines = []
    for name, label in TEST_BUTTONS:
        lines.append('      <{0}>Notification(Button test,{1},1500)</{0}>'.format(name, label))
    for name, label in LONG_PRESS:
        lines.append('      <{0} mod="longpress">Notification(Button test,{1},2500)</{0}>'.format(name, label))
    body = '\n'.join(lines)
    sections = []
    # Home first (window sections win over global), then global as the fall through.
    for window in ('Home', 'global'):
        sections.append('  <{0}>\n    <remote>\n{1}\n    </remote>\n  </{0}>'.format(window, body))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!-- Temporary button test from service.kodipersonal.setup. Removed automatically. -->\n'
            '<keymap>\n{}\n</keymap>\n').format('\n'.join(sections))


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
    add('After you close this, choose Yes to start a {} minute button test.'.format(KEYTEST_SECONDS // 60))
    add('Go to the For You tab. Press every button on the controller once: A, B, X, Y,')
    add('View, Menu, the d-pad, LB, RB and the triggers. Then hold A, B, X and Y for two')
    add('seconds each. When the media remote arrives, run this check again from the')
    add('setup service settings and do the same with every remote button.')
    add('Each button that reaches Kodi shows its name in a small message.')
    add('Note which ones show nothing. During the test A and B only show their names;')
    add('the test ends by itself and everything goes back to normal.')
    add('')
    add('[B]One more, by hand[/B]')
    add('Start Aerial (Settings, Interface, Screensaver, Preview) and leave it for 30')
    add('minutes. Note whether the TV or the Xbox dims or turns off.')
    add('')
    add('Send a photo of this screen and the list of buttons that worked.')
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
        self.keytest_until = 0
        self.remove_leftover_keytest()

    # -- keymap helpers -------------------------------------------------
    def remove_leftover_keytest(self):
        path = _keytest_path()
        if os.path.exists(path):
            try:
                os.remove(path)
                xbmc.executebuiltin('Action(reloadkeymaps)')
                self.log('Xbox check: removed a leftover button test keymap.')
            except OSError as exc:
                self.log('Xbox check: could not remove the button test keymap: {}'.format(exc),
                         xbmc.LOGERROR)

    def start_keytest(self):
        try:
            os.makedirs(_keymaps_dir(), exist_ok=True)
            with open(_keytest_path(), 'w', encoding='utf-8') as handle:
                handle.write(build_keytest_xml())
        except OSError as exc:
            self.log('Xbox check: could not write the button test keymap: {}'.format(exc),
                     xbmc.LOGERROR)
            return False
        xbmc.executebuiltin('Action(reloadkeymaps)')
        self.keytest_until = time.time() + KEYTEST_SECONDS
        self.log('Xbox check: button test started for {} s.'.format(KEYTEST_SECONDS))
        xbmcgui.Dialog().notification('Button test',
                                      'Press every button now. Ends in {} minutes.'.format(KEYTEST_SECONDS // 60),
                                      xbmcgui.NOTIFICATION_INFO, 6000)
        return True

    def stop_keytest(self):
        self.keytest_until = 0
        self.remove_leftover_keytest()
        xbmcgui.Dialog().notification('Button test', 'Finished. Buttons are back to normal.',
                                      xbmcgui.NOTIFICATION_INFO, 5000)
        self.log('Xbox check: button test finished.')

    # -- report ---------------------------------------------------------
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
        if dialog.yesno('Button test',
                        'Start the {} minute button test now?'.format(KEYTEST_SECONDS // 60)):
            self.start_keytest()

    def request(self):
        """Run again on the next tick (from the settings button)."""
        self.pending = True

    def tick(self):
        if self.keytest_until and time.time() >= self.keytest_until:
            self.stop_keytest()
        if self.pending and not self.keytest_until and self._ready_for_dialog():
            self.pending = False
            self.run()

    def stop(self):
        if self.keytest_until:
            self.keytest_until = 0
            self.remove_leftover_keytest()
