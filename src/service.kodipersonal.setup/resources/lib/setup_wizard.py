# -*- coding: utf-8 -*-
"""Setup page: link and test everything from one place.

Spec: docs/ai/SETUP_WIZARD.md. Replaces Arctic Fuse 3's own setup wizard.

One list, one row per step, each with its status. Selecting a row runs that
step through the add-on's own flow (Jacktook's debrid and Trakt screens, TMDb
Helper's Trakt screen, the YouTube add-on's sign-in) and comes back with the
new status. Tokens, keys and links stay in the add-ons' own settings; logs only
say "set" or "missing".
"""

import json
import os
import time
import xml.etree.ElementTree as ET

try:
    from urllib.request import Request, urlopen
except ImportError:  # pragma: no cover
    from urllib2 import Request, urlopen

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import kstate

READY, TODO, ATTENTION = 'ready', 'todo', 'attention'
STATE_WORD = {READY: 'Ready', TODO: 'To do', ATTENTION: 'Check'}
STATE_COLOUR = {READY: 'FF66BB6A', TODO: 'B3FFFFFF', ATTENTION: 'FFE8AA28'}

JACKTOOK = 'plugin.video.jacktook'
TMDBH = 'plugin.video.themoviedb.helper'
TMDBH_TRAKT = 'script.module.tmdbhelper.sync.trakt'
YOUTUBE = 'plugin.video.youtube'
IPTV = 'pvr.iptvsimple'
A4K = 'service.subtitles.a4ksubtitles'

# (label, Jacktook enable setting, token setting, auth action)
DEBRID = (
    ('Real-Debrid', 'real_debrid_enabled', 'real_debrid_token', 'rd_auth'),
    ('TorBox', 'torbox_enabled', 'torbox_token', 'tb_auth'),
    ('AllDebrid', 'alldebrid_enabled', 'alldebrid_token', 'ad_auth'),
    ('Premiumize', 'premiumize_enabled', 'premiumize_token', 'pm_auth'),
)
SELF = 'service.kodipersonal.setup'
OMDB_TEST_ID = 'tt0816692'   # Interstellar
HTTP_TIMEOUT = 12
USER_AGENT = 'KODI_PERSONAL setup'


# ---------------------------------------------------------------- helpers

def _addon(addon_id):
    try:
        return xbmcaddon.Addon(addon_id)
    except Exception:
        return None


def _installed(addon_id):
    return bool((_rpc('Addons.GetAddonDetails', addonid=addon_id) or {}).get('addon'))


def _rpc(method, **params):
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(
            {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result')
    except ValueError:
        return None


def _get(addon_id, setting):
    addon = _addon(addon_id)
    if addon is None:
        return ''
    try:
        return addon.getSetting(setting) or ''
    except Exception:
        return ''


def _set(addon_id, setting, value):
    addon = _addon(addon_id)
    if addon is not None:
        addon.setSetting(setting, value)


def _http(url, headers=None, max_bytes=65536):
    """GET url. Returns (status, body bytes) or (None, error text)."""
    hdrs = {'User-Agent': USER_AGENT}
    hdrs.update(headers or {})
    try:
        resp = urlopen(Request(url, headers=hdrs), timeout=HTTP_TIMEOUT)
        return resp.getcode(), resp.read(max_bytes)
    except Exception as exc:
        code = getattr(exc, 'code', None)
        return code, str(getattr(exc, 'reason', exc))


def _json(body):
    try:
        return json.loads(body.decode('utf-8', 'replace'))
    except Exception:
        return None


def _date(text):
    """'2027-03-12T10:00:00.000Z' or a timestamp -> '12 Mar 2027'."""
    try:
        if isinstance(text, (int, float)) or str(text).isdigit():
            return time.strftime('%d %b %Y', time.gmtime(int(text)))
        return time.strftime('%d %b %Y', time.strptime(str(text)[:10], '%Y-%m-%d'))
    except Exception:
        return ''


# Dialogs an add-on flow opens. Window.IsVisible is true for each of them even
# while our spinner is still drawn on top, unlike the topmost-dialog checks.
FLOW_DIALOGS = ('okdialog', 'yesnodialog', 'virtualkeyboard', 'numericinput',
                'selectdialog', 'progressdialog', 'textviewer', 'contextmenu',
                'notification')
BUSY_IDS = (10138, 10160)          # busydialog, busydialognocancel


def _addon_window_open():
    """A window of the add-on is on screen (not just our spinner)."""
    if any(xbmc.getCondVisibility('Window.IsVisible({})'.format(d)) for d in FLOW_DIALOGS):
        return True
    from resources.lib.hints import blocking_dialog
    top = blocking_dialog()
    return bool(top) and top not in BUSY_IDS


def _run(builtin, start_timeout=12.0, finish_timeout=900.0, quiet_needed=3.0):
    """Run an add-on's own flow (sign-in, QR code...) and come back only once
    the user is done with it.

    The old version waited for "a modal dialog that is not the spinner", but
    our spinner stayed open under the add-on's dialogs, so it never saw them:
    after 12 seconds it gave up and the Setup page reopened on top of the
    keyboard, which looked like the keyboard vanishing while typing. Now the
    spinner closes as soon as the add-on shows anything, and we never come back
    while any dialog is still open."""
    monitor = xbmc.Monitor()
    xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
    xbmc.executebuiltin(builtin)
    waited = 0.0
    while waited < start_timeout and not monitor.abortRequested():
        if _addon_window_open():
            break
        monitor.waitForAbort(0.1)
        waited += 0.1
    xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
    # Typing, network sign-in, the next screen of the flow: all of it counts as
    # busy. Only a few seconds with nothing open means the add-on is done.
    quiet, waited = 0.0, 0.0
    while waited < finish_timeout and not monitor.abortRequested():
        from resources.lib.hints import blocking_dialog
        busy = bool(blocking_dialog()) or _addon_window_open()
        quiet = 0.0 if busy else quiet + 0.25
        if quiet >= quiet_needed:
            return
        monitor.waitForAbort(0.25)
        waited += 0.25


# ---------------------------------------------------------------- steps

class Step(object):
    key = ''
    label = ''
    optional = False

    def __init__(self, log):
        self.log = log

    def status(self):
        """Quick check from saved settings: (state, text). No network."""
        raise NotImplementedError

    def test(self):
        """Full test, may use the network: (state, text)."""
        return self.status()

    def run(self):
        raise NotImplementedError


class StremioStep(Step):
    key, label = 'stremio', 'Sources (Stremio)'

    def status(self):
        if _addon(JACKTOOK) is None:
            return ATTENTION, 'Still installing. Restart Kodi once.'
        if _get(JACKTOOK, 'stremio_loggedin') == 'true' and _get(JACKTOOK, 'stremio_auth_key'):
            email = _get(JACKTOOK, 'stremio_email')
            addons = self._known()
            if addons:
                return READY, '{} of {} add-ons on'.format(sum(a['on'] for a in addons), len(addons))
            return READY, 'Your Stremio add-ons' + (' (' + email + ')' if email else '')
        return TODO, 'Log in to Stremio to use your add-ons, such as Torrentio'

    def run(self):
        if _addon(JACKTOOK) is None:
            return
        _set(JACKTOOK, 'stremio_enabled', 'true')
        if _get(JACKTOOK, 'stremio_loggedin') != 'true':
            self.log('Setup: Stremio login in Jacktook.')
            _run('RunPlugin(plugin://{}/?action=stremio_login)'.format(JACKTOOK))
        if _get(JACKTOOK, 'stremio_loggedin') == 'true':
            self.page()

    # Which add-ons are asked for sources (owner, 2026-12-28: "stremio plugins
    # enabling in the setup! An enable all button"). Jacktook keeps the list; it
    # tells and takes it through Home's properties (BRANDING_TEXT in service.py).
    ASKED_AT_ONCE = 8       # Jacktook asks no more than this for one film

    @staticmethod
    def _known():
        try:
            return json.loads(xbmcgui.Window(10000).getProperty('kodipersonal.stremio'))['addons']
        except (ValueError, KeyError, TypeError):
            return []

    def _ask(self, on=None):
        """The list, after setting it to ON (keys; none of them: all)."""
        home = xbmcgui.Window(10000)
        home.clearProperty('kodipersonal.stremio')
        if on is not None:
            home.setProperty('kodipersonal.stremio_set', json.dumps(on))
        xbmc.executebuiltin('RunPlugin(plugin://{}/?action=stremio_toggle_addons&kp={})'.format(
            JACKTOOK, 'list' if on is None else 'set'))
        monitor, until = xbmc.Monitor(), time.time() + 15
        while not home.getProperty('kodipersonal.stremio') and time.time() < until:
            if monitor.waitForAbort(0.1):
                break
        return self._known()

    def _refresh(self):
        _run('RunPlugin(plugin://{}/?action=stremio_update)'.format(JACKTOOK))
        return self._ask()

    def page(self):
        from resources.lib import ui
        addons, focus = self._ask(), 0
        if not addons:
            addons = self._refresh()
        while not xbmc.Monitor().abortRequested():
            on = [a['key'] for a in addons if a['on']]
            rows, acts = [], []
            if len(on) < len(addons):
                rows.append({'label': 'Turn all on', 'value': '{} of {} on'.format(len(on), len(addons))})
                acts.append('all')
            for addon in addons:
                rows.append({'label': addon['name'], 'value': 'On' if addon['on'] else 'Off',
                             'status': READY if addon['on'] else TODO, 'detail': addon['about']})
                acts.append(addon)
            rows.append({'label': 'Get them again from Stremio', 'detail': 'After you added or removed one there'})
            acts.append('again')
            pick = ui.select('Stremio add-ons', rows, preselect=min(focus, len(rows) - 1), subtitle=(
                '' if len(on) <= self.ASKED_AT_ONCE else 'The first {} are asked for each film'.format(self.ASKED_AT_ONCE)))
            if pick < 0:
                return
            act, focus = acts[pick], pick
            if act == 'again':
                addons = self._refresh()
            elif act == 'all':
                addons, focus = self._ask([]), 0
                self.log('Setup: all Stremio add-ons on.')
            else:
                keys = [k for k in on if k != act['key']] if act['on'] else on + [act['key']]
                if not keys:            # none would mean all of them
                    xbmcgui.Dialog().notification('Stremio add-ons', 'At least one stays on',
                                                  xbmcgui.NOTIFICATION_INFO, 3000, False)
                    continue
                every = len(keys) == len(addons)
                had = acts[0] == 'all'
                addons = self._ask([] if every else keys)
                self.log('Setup: a Stremio add-on turned {}.'.format('off' if act['on'] else 'on'))
                # The first row comes and goes; stay on the same add-on.
                focus += (0 if every else 1) - (1 if had else 0)


class DebridStep(Step):
    key, label = 'debrid', 'Debrid'

    def _linked(self):
        return [d for d in DEBRID if _get(JACKTOOK, d[2])]

    def status(self):
        if _addon(JACKTOOK) is None:
            return ATTENTION, 'Still installing. Restart Kodi once.'
        linked = self._linked()
        if not linked:
            return TODO, 'Link Real-Debrid or TorBox for instant sources and account checks'
        return READY, ', '.join(d[0] for d in linked) + ' linked'

    def _test_one(self, name, token):
        if name == 'Real-Debrid':
            code, body = _http('https://api.real-debrid.com/rest/1.0/user',
                               {'Authorization': 'Bearer ' + token})
            data = _json(body) if code == 200 else None
            if not data:
                return ATTENTION, 'Real-Debrid did not accept the login ({})'.format(code)
            if data.get('type') != 'premium':
                return ATTENTION, 'Real-Debrid account is not premium'
            return READY, 'Real-Debrid premium until {}'.format(_date(data.get('expiration')))
        if name == 'TorBox':
            code, body = _http('https://api.torbox.app/v1/api/user/me',
                               {'Authorization': 'Bearer ' + token})
            data = (_json(body) or {}).get('data') if code == 200 else None
            if not data:
                return ATTENTION, 'TorBox did not accept the login ({})'.format(code)
            until = _date(data.get('premium_expires_at'))
            return READY, 'TorBox' + (' until ' + until if until else ' linked')
        return READY, name + ' linked'

    def test(self):
        state, text = self.status()
        if state != READY:
            return state, text
        results = [self._test_one(d[0], _get(JACKTOOK, d[2])) for d in self._linked()]
        worst = ATTENTION if any(r[0] == ATTENTION for r in results) else READY
        return worst, '; '.join(r[1] for r in results)

    def run(self):
        if _addon(JACKTOOK) is None:
            xbmcgui.Dialog().ok('Debrid', 'Still installing. Restart Kodi once and try again.')
            return
        names = ['{}{}'.format(d[0], '  (linked)' if _get(JACKTOOK, d[2]) else '') for d in DEBRID]
        from resources.lib import ui
        pick = ui.select('Which debrid service?', [{'label': n} for n in names], layout='side')
        if pick < 0:
            return
        name, enable, _token, action = DEBRID[pick]
        _set(JACKTOOK, enable, 'true')
        self.log('Setup: linking {} in Jacktook.'.format(name))
        _run('RunPlugin(plugin://{}/?action={})'.format(JACKTOOK, action))


class TraktStep(Step):
    key, label = 'trakt', 'Trakt'

    def _tmdbh_linked(self):
        token = _json(_get(TMDBH_TRAKT, 'token').encode('utf-8')) or {}
        return bool(token.get('access_token'))

    def _jacktook_linked(self):
        return _get(JACKTOOK, 'is_trakt_auth') == 'true'

    def status(self):
        a, b = self._tmdbh_linked(), self._jacktook_linked()
        if a and b:
            user = _get(JACKTOOK, 'trakt_user')
            return READY, 'Linked' + (' as ' + user if user else '') + ' (lists and watch progress)'
        if not a and not b:
            return TODO, 'Two short codes: lists and history, then watch progress'
        return ATTENTION, 'Lists and history linked' if a else 'Watch progress linked'

    def run(self):
        if not self._tmdbh_linked():
            xbmcgui.Dialog().notification('Trakt 1 of 2', 'Lists and history', xbmcgui.NOTIFICATION_INFO, 4000)
            _run('RunScript({},action=authenticate)'.format(TMDBH_TRAKT))
        if not self._jacktook_linked():
            xbmcgui.Dialog().notification('Trakt 2 of 2', 'Watch progress and resume points',
                                          xbmcgui.NOTIFICATION_INFO, 4000)
            _set(JACKTOOK, 'trakt_enabled', 'true')
            _run('RunPlugin(plugin://{}/?action=trakt_auth)'.format(JACKTOOK))


class RatingsStep(Step):
    # MDBList has IMDb plus Rotten Tomatoes critics and audience. An OMDb key
    # from an earlier setup keeps working (no audience score).
    key, label = 'ratings', 'Ratings (IMDb, Rotten Tomatoes)'

    def status(self):
        if _get(SELF, 'mdblist_apikey'):
            return READY, 'MDBList key set'
        if _get(TMDBH, 'omdb_apikey'):
            return READY, 'OMDb key set. A free MDBList key adds audience scores'
        return TODO, 'Free key: mdblist.com, Preferences, API'

    def test(self):
        key = _get(SELF, 'mdblist_apikey')
        if key:
            code, body = _http('https://api.mdblist.com/user?apikey=' + key)
            data = _json(body) if code == 200 else None
            if data and not data.get('error'):
                return READY, 'MDBList key works'
            return ATTENTION, 'MDBList did not accept the key'
        key = _get(TMDBH, 'omdb_apikey')
        if not key:
            return self.status()
        code, body = _http('https://www.omdbapi.com/?apikey={}&i={}'.format(key, OMDB_TEST_ID))
        data = _json(body) if code == 200 else None
        if data and data.get('Response') == 'True':
            return READY, 'OMDb key works (no audience scores)'
        return ATTENTION, 'OMDb did not accept the key'

    def run(self):
        key = xbmcgui.Dialog().input('MDBList key: free at mdblist.com, Preferences, API',
                                     _get(SELF, 'mdblist_apikey')).strip()
        if key:
            _set(SELF, 'mdblist_apikey', key)
            self.log('Setup: MDBList key set.')


class YouTubeStep(Step):
    key, label = 'youtube', 'YouTube'

    def _keys_set(self):
        names = ('youtube.api.key', 'youtube.api.id', 'youtube.api.secret')
        if _addon(YOUTUBE) is not None:
            return all(_get(YOUTUBE, s) for s in names)
        try:      # switched off until it is set up: read its file
            root = ET.parse(xbmcvfs.translatePath(
                'special://profile/addon_data/{}/settings.xml'.format(YOUTUBE))).getroot()
            have = {s.get('id'): s.text for s in root.findall('setting')}
            return all(have.get(s) for s in names)
        except Exception:
            return False

    def _signed_in(self):
        path = xbmcvfs.translatePath('special://profile/addon_data/{}/access_manager.json'.format(YOUTUBE))
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                data = json.load(fh).get('access_manager', {})
            user = str(data.get('current_user', 0))
            details = data.get('users', {}).get(user, {})
            return bool(details.get('access_token'))
        except Exception:
            return False

    def status(self):
        if not _installed(YOUTUBE):
            return ATTENTION, 'Still installing. Restart Kodi once.'
        if not self._signed_in() and not self._keys_set():
            return TODO, 'Sign in to get the YouTube tab (free Google keys first)'
        if not self._signed_in():
            return TODO, 'Keys set. Sign in to get the YouTube tab'
        return READY, 'Signed in'

    def run(self):
        from resources.lib import tabs
        if not tabs.switch_on(tabs.YOUTUBE_SLOT) or _addon(YOUTUBE) is None:
            return
        if not self._keys_set():
            ip = xbmc.getInfoLabel('Network.IPAddress')
            port = _get(YOUTUBE, 'kodion.http.port') or '50152'
            # Let the phone reach the add-on's key page on the home network.
            if _get(YOUTUBE, 'kodion.http.listen') in ('', '127.0.0.1'):
                _set(YOUTUBE, 'kodion.http.listen', '0.0.0.0')
            xbmcgui.Dialog().ok(
                'YouTube keys',
                'Create an API key, client ID and secret in Google Cloud (YouTube Data API v3). '
                'Then on your phone, on the same Wi-Fi, open:[CR][B]http://{}:{}/youtube/api[/B][CR]'
                'and paste them there. Press OK when done.'.format(ip, port))
        if self._keys_set() and not self._signed_in():
            _run('RunPlugin(plugin://{}/sign/in/)'.format(YOUTUBE))


class LiveTVStep(Step):
    key, label = 'livetv', 'Live TV'

    def _path(self):
        return xbmcvfs.translatePath(
            'special://profile/addon_data/{}/instance-settings-1.xml'.format(IPTV))

    def _read(self):
        try:
            root = ET.parse(self._path()).getroot()
            return {s.get('id'): (s.text or '') for s in root.findall('setting')}
        except Exception:
            return {}

    def _write(self, values):
        path = self._path()
        try:
            tree = ET.parse(path)
            root = tree.getroot()
        except Exception:
            root = ET.Element('settings', {'version': '2'})
            tree = ET.ElementTree(root)
            values = dict({'kodi_addon_instance_name': 'KODI_PERSONAL',
                           'kodi_addon_instance_enabled': 'true'}, **values)
        existing = {s.get('id'): s for s in root.findall('setting')}
        for sid, val in values.items():
            node = existing.get(sid)
            if node is None:
                node = ET.SubElement(root, 'setting', {'id': sid})
            node.attrib.pop('default', None)
            node.text = val
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tree.write(path, encoding='utf-8', xml_declaration=False)

    def _restart_addon(self):
        for enabled in ('false', 'true'):
            xbmc.executeJSONRPC(json.dumps({
                'jsonrpc': '2.0', 'id': 1, 'method': 'Addons.SetAddonEnabled',
                'params': {'addonid': IPTV, 'enabled': enabled == 'true'}}))
            xbmc.sleep(1500)

    def status(self):
        if not _installed(IPTV):
            return ATTENTION, 'Still installing. Restart Kodi once.'
        values = self._read()
        if not values.get('m3uUrl') and not values.get('m3uPath'):
            return TODO, 'Add your playlist (M3U) link to get the Live TV tab'
        return READY, 'Playlist set' + (', guide set' if values.get('epgUrl') else ', no guide')

    def test(self):
        state, text = self.status()
        if state != READY:
            return state, text
        values = self._read()
        from resources.lib import livetv
        if values.get('m3uPathType') == '0' and values.get('m3uPath'):
            try:
                with open(values['m3uPath'], 'rb') as fh:
                    channels = fh.read().count(b'#EXTINF')
            except Exception:
                channels = 0
            return (READY, '{} live channels'.format(channels)) if channels else \
                (ATTENTION, 'The playlist has no channels')
        code, body = _http(livetv.source_url() or values['m3uUrl'], max_bytes=4 * 1024 * 1024)
        if code != 200 or not isinstance(body, bytes):
            return ATTENTION, 'The playlist link did not answer ({})'.format(code)
        channels = body.count(b'#EXTINF')
        if not channels:
            return ATTENTION, 'The playlist has no channels'
        guide = ''
        if values.get('epgUrl'):
            gcode, _ = _http(values['epgUrl'], max_bytes=1024)
            guide = ', guide answers' if gcode == 200 else ', guide link did not answer'
        return READY if 'not' not in guide else ATTENTION, '{}{} channels{}'.format(
            channels, '+' if len(body) >= 4 * 1024 * 1024 else '', guide)

    def run(self):
        from resources.lib import tabs
        if not tabs.switch_on(tabs.LIVETV_SLOT):
            return
        values = self._read()
        from resources.lib import livetv as _lt
        m3u = xbmcgui.Dialog().input('Playlist (M3U) link', _lt.source_url() or values.get('m3uUrl', '')).strip()
        if not m3u:
            return
        epg = xbmcgui.Dialog().input('Guide (XMLTV) link, optional', values.get('epgUrl', '')).strip()
        if epg:
            self._write({'epgPathType': '1', 'epgUrl': epg})
        # Keep only the live channels (an Xtream link also carries every film
        # and series, which made Live TV load for minutes). Falls back to the
        # plain remote link if the download fails.
        from resources.lib import livetv
        progress = xbmcgui.DialogProgress()
        progress.create('Live TV', 'Getting your channels...')
        try:
            kept, dropped, _ = livetv.apply(
                m3u, self.log, lambda k, d: progress.update(
                    min(95, (k + d) // 500), 'Getting your channels... {} found'.format(k)))
            progress.close()
            xbmcgui.Dialog().notification('Live TV', '{} channels ready'.format(kept),
                                          xbmcgui.NOTIFICATION_INFO, 4000)
        except Exception as exc:
            progress.close()
            self.log('Setup: live-only playlist failed ({}); using the link as is.'.format(exc))
            self._write({'m3uPathType': '1', 'm3uUrl': m3u,
                         'm3uRefreshMode': '2', 'm3uRefreshHour': '4'})
            self._restart_addon()


class SubtitlesStep(Step):
    key, label, optional = 'subtitles', 'Subtitles', True

    def status(self):
        if _addon(A4K) is None:
            return ATTENTION, 'Still installing. Restart Kodi once.'
        if _get(A4K, 'opensubtitles.username'):
            return READY, 'French, English, Arabic; OpenSubtitles account set'
        return READY, 'French, English, Arabic. Optional: OpenSubtitles account for more results'

    def run(self):
        if _addon(A4K) is None:
            return
        user = xbmcgui.Dialog().input('OpenSubtitles user name (optional)',
                                      _get(A4K, 'opensubtitles.username')).strip()
        if not user:
            return
        password = xbmcgui.Dialog().input('OpenSubtitles password', '',
                                          option=xbmcgui.ALPHANUM_HIDE_INPUT).strip()
        if password:
            _set(A4K, 'opensubtitles.username', user)
            _set(A4K, 'opensubtitles.password', password)
            _set(A4K, 'opensubtitles.enabled', 'true')
            self.log('Setup: OpenSubtitles account set.')


STEPS = (StremioStep, DebridStep, TraktStep, RatingsStep, YouTubeStep, LiveTVStep, SubtitlesStep)


# ---------------------------------------------------------------- page

class SetupPage(object):
    def __init__(self, addon, log, media_dir):
        self.addon = addon
        self.log = log
        self.media = media_dir
        self.steps = [cls(log) for cls in STEPS]
        self.results = {}

    def _icon(self, state):
        return os.path.join(self.media, 'status_{}.png'.format(state))

    def _item(self, label, text, state, word=True):
        if word:
            text = '[COLOR {}]{}[/COLOR]  ·  {}'.format(STATE_COLOUR[state], STATE_WORD[state], text)
        li = xbmcgui.ListItem(label, label2=text)
        li.setArt({'icon': self._icon(state), 'thumb': self._icon(state)})
        return li

    def _status(self, step):
        try:
            return self.results.get(step.key) or step.status()
        except Exception as exc:
            self.log('Setup: status of {} failed: {}'.format(step.key, exc), xbmc.LOGWARNING)
            return ATTENTION, 'Could not check'

    def test_all(self):
        progress = xbmcgui.DialogProgress()
        progress.create('Testing everything', '')
        for i, step in enumerate(self.steps):
            progress.update(int(100 * i / len(self.steps)), 'Testing {}...'.format(step.label))
            try:
                result = step.test()
            except Exception as exc:
                result = (ATTENTION, 'Test failed: {}'.format(exc))
            self.results[step.key] = result
            self.log('Setup test {}: {}'.format(step.key, STATE_WORD[result[0]]))
        progress.close()
        # Results show on the page itself (each line's status); one short summary here.
        counts = [sum(1 for r in self.results.values() if r[0] == st) for st in (READY, TODO, ATTENTION)]
        summary = '{} ready, {} to do, {} to check'.format(*counts)
        xbmcgui.Dialog().notification('Accounts', summary, xbmcgui.NOTIFICATION_INFO, 5000)
        self.log('Setup test summary: ' + summary)

    def show(self):
        """The one setup page. Returns when the user picks Done or goes back."""
        from resources.lib import ui
        focus = 0
        while not xbmc.Monitor().abortRequested():
            rows = []
            for step in self.steps:
                state, text = self._status(step)
                rows.append({'label': step.label, 'line': text, 'value': STATE_WORD[state],
                             'status': state, 'detail': text})
            rows.append({'label': 'Test everything', 'icon': 'kp/status_ready.png'})
            rows.append({'label': 'Done'})
            pick = ui.select('Accounts', rows, preselect=focus)
            focus = max(pick, 0)
            if pick < 0 or pick == len(self.steps) + 1:
                break
            if pick == len(self.steps):
                self.test_all()
                continue
            step = self.steps[pick]
            self.results.pop(step.key, None)
            try:
                step.run()
                self.results[step.key] = step.test()
            except Exception as exc:
                self.log('Setup: {} failed: {}'.format(step.key, exc), xbmc.LOGERROR)
                self.results[step.key] = (ATTENTION, 'Something went wrong; try again')
        self.addon.setSetting('setup_done', 'true')


class SetupWizard(object):
    """Shows the setup page once on first start, and on request."""

    AF3_WIZARD = '1130'

    def __init__(self, addon, log, media_dir):
        self.addon = addon
        self.log = log
        self.media = media_dir
        self.pending = addon.getSetting('setup_done') != 'true'
        self.born = time.time()
        self.requested = False

    def suppress_af3_wizard(self):
        # The skin edits keep it from opening; this is the belt to those braces.
        if time.time() < getattr(self, 'look_again', 0):
            return
        self.look_again = time.time() + (2 if time.time() - self.born < 60 else 60)
        if xbmc.getCondVisibility('Skin.HasSetting(SetupWizard.Pending)'):
            # On the owner's Kodi 21 the reset did not hold, and this wrote the
            # skin's settings every second. Try the other way, then once a minute.
            self.tries = getattr(self, 'tries', 0) + 1
            if self.tries > 3 and time.time() - self.tried_at < 60:
                return
            self.tried_at = time.time()
            xbmc.executebuiltin('Skin.Reset(SetupWizard.Pending)' if self.tries % 2 else
                                'Skin.SetBool(SetupWizard.Pending,false)')
            if self.tries <= 3:
                self.log('Setup: Arctic Fuse 3 setup wizard switched off (the build has its own).')
        if xbmc.getCondVisibility('Window.IsVisible({})'.format(self.AF3_WIZARD)):
            xbmc.executebuiltin('Dialog.Close({},true)'.format(self.AF3_WIZARD))

    def request(self):
        # Asked for (Menu button, settings): open on any window, not only Home.
        self.pending = True
        self.requested = True

    def _ready(self):
        on_home = getattr(self, 'requested', False) or kstate.on_home()
        return (on_home
                and not kstate.dialog_open()
                and not xbmc.getCondVisibility('Window.IsVisible({})'.format(self.AF3_WIZARD)))

    def tick(self):
        self.suppress_af3_wizard()
        if self.pending and self._ready():
            self.pending = False
            self.requested = False
            SetupPage(self.addon, self.log, self.media).show()
            return True   # accounts may have changed: the tabs follow
        return False
