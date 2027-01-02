# -*- coding: utf-8 -*-
# KODI_PERSONAL build: Options pages from data (resources/config/options.json).
#
# One engine for every Options page. A page is a title and a list of rows:
#   switch  on/off, bound to one or more settings (all change together)
#   choice  pick one value from a short list, bound to one setting; with a list as
#           value, one for each of several settings
#   info    a line of text; its value can come from a named source (INFO)
#   action  runs a Kodi builtin, or opens a page ("page"), or one of CALLS ("call")
# A binding points at a setting anywhere:
#   {"addon": "<add-on id>", "id": "<setting>", "on": "true", "off": "false"}
#   {"kodi": "<Kodi setting id>", "on": true, "off": false}
#   {"own": "<this add-on's setting>"}            (on/off default true/false)
#   {"sounds": true}                              the button sounds, on and off
# "off" may be left out to leave that setting alone when switching off.
# A row with "requires": "<add-on id>" only shows when that add-on is installed.
# A switch may name "hook": a function in HOOKS run after switching on; for a
# choice it runs after every pick.
# B closes the page; A changes the focused row; the list stays open so several
# things can be changed in one visit.

import json
import os
import random

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import kstate

OWN_ID = 'service.kodipersonal.setup'


class Options(object):
    def __init__(self, log, jsonrpc, config_path):
        self.log = log
        self.jsonrpc = jsonrpc
        self.config_path = config_path

    # ---- settings anywhere --------------------------------------------------

    def _get(self, b):
        if 'sounds' in b:
            from resources.lib import sounds
            return 'true' if sounds.chosen() else 'false'
        if 'kodi' in b:
            resp = self.jsonrpc('Settings.GetSettingValue', {'setting': b['kodi']}) or {}
            return (resp.get('result') or {}).get('value')
        addon_id = b.get('addon') or OWN_ID
        key = b.get('id') or b.get('own')
        try:
            return xbmcaddon.Addon(addon_id).getSetting(key)
        except Exception:
            return None

    def _set(self, b, value):
        if 'sounds' in b:
            from resources.lib import sounds
            sounds.switch(value == 'true')
            kstate.write_settings()
            return
        if 'kodi' in b:
            self.jsonrpc('Settings.SetSettingValue', {'setting': b['kodi'], 'value': value})
            kstate.write_settings()     # now: the Xbox may be switched off on this page
            return
        addon_id = b.get('addon') or OWN_ID
        key = b.get('id') or b.get('own')
        try:
            xbmcaddon.Addon(addon_id).setSetting(key, str(value))
        except Exception as exc:
            self.log('Options: could not set {} {}: {}'.format(addon_id, key, exc), xbmc.LOGWARNING)

    @staticmethod
    def _on_value(b):
        return b['on'] if 'on' in b else ('true' if 'kodi' not in b else True)

    @staticmethod
    def _off_value(b):
        if 'off' in b:
            return b['off']
        if 'kodi' in b:
            return None
        return 'false' if ('own' in b or 'sounds' in b or 'on' not in b) else None

    def _same(self, a, b):
        return str(a).lower() == str(b).lower()

    # ---- rows ---------------------------------------------------------------

    @staticmethod
    def _installed(addon_id):
        try:
            xbmcaddon.Addon(addon_id)
            return True
        except Exception:
            return False

    def _state(self, row):
        kind = row.get('type', 'switch')
        if kind == 'switch':
            b = row['bind'][0]
            on = self._same(self._get(b), self._on_value(b))
            return on, 'On' if on else 'Off'
        if kind == 'choice':
            current = [self._get(b) for b in row['bind']]
            for v in row['values']:
                if isinstance(v['value'], list):
                    if all(self._same(a, b) for a, b in zip(v['value'], current)):
                        return current[0], v['label']
                elif self._same(v['value'], current[0]):
                    return current[0], v['label']
            return current[0], '' if isinstance(row['values'][0]['value'], list) else str(current[0] or '')
        if kind == 'info':
            source = INFO.get(row.get('source', ''))
            return None, source(self) if source else row.get('text', '')
        return None, row.get('text', '')

    def _change(self, row):
        kind = row.get('type', 'switch')
        if kind == 'switch':
            on, _ = self._state(row)
            for b in row['bind']:
                value = self._off_value(b) if on else self._on_value(b)
                if value is not None:
                    self._set(b, value)
            if not on and row.get('hook') in HOOKS:
                HOOKS[row['hook']](self)
            self.log('Options: {} {}'.format(row['label'], 'off' if on else 'on'))
        elif kind == 'choice':
            labels = [v['label'] for v in row['values']]
            from resources.lib import ui
            now = self._state(row)[1]
            pick = ui.select(row['label'], [{'label': x, 'status': 'ready' if x == now else ''} for x in labels],
                             layout='side', preselect=labels.index(now) if now in labels else 0)
            if pick >= 0:
                value = row['values'][pick]['value']
                for n, b in enumerate(row['bind']):
                    self._set(b, value[n] if isinstance(value, list) else value)
                if row.get('hook') in HOOKS:
                    HOOKS[row['hook']](self)
                self.log('Options: {} = {}'.format(row['label'], labels[pick]))
        elif kind == 'action' and row.get('call') in CALLS:
            CALLS[row['call']](self)
        elif kind == 'action' and row.get('builtin'):
            xbmc.executebuiltin(row['builtin'])
            return False
        return True

    # ---- page ---------------------------------------------------------------

    def pages(self):
        try:
            with open(self.config_path, 'r', encoding='utf-8') as fh:
                return json.load(fh).get('pages', {})
        except Exception as exc:
            self.log('Options: could not read {}: {}'.format(self.config_path, exc), xbmc.LOGERROR)
            return {}

    def open(self, page_id):
        page = self.pages().get(page_id)
        if not page:
            self.log('Options: no page {}'.format(page_id), xbmc.LOGWARNING)
            return
        focus = 0
        from resources.lib import ui
        rows = [r for r in page['rows'] if not r.get('requires') or self._installed(r['requires'])]

        def look():
            items = []
            for row in rows:
                _, value = self._state(row)
                if row.get('type') == 'action':
                    items.append({'label': row['label'], 'line': value, 'icon': row.get('icon', '')})
                elif row.get('type') == 'info':
                    items.append({'label': row['label'], 'line': value, 'detail': value, 'icon': row.get('icon', '')})
                else:
                    items.append({'label': row['label'], 'value': value, 'icon': row.get('icon', ''),
                                  'toggle': row.get('type', 'switch') == 'switch', 'detail': row.get('help', '')})
            return items

        def stay(pick):
            if rows[pick].get('type', 'switch') != 'switch' or rows[pick].get('page'):
                return None
            self._change(rows[pick])
            return look()

        while True:
            pick = ui.select(page['title'], look(), subtitle=page.get('subtitle', ''), stay=stay,
                             preselect=focus, layout=page.get('layout', 'page'),
                             hints=[('a', 'Open' if page.get('layout') else 'Change'), ('b', 'Back')])
            if pick < 0:
                return
            focus = pick
            if rows[pick].get('page'):          # B there comes back here
                self.open(rows[pick]['page'])
            elif not self._change(rows[pick]):
                return
            if ui.CLOSED_OUTSIDE:               # Home was pressed: leave every page
                return


# ---- named value sources for info rows -----------------------------------------

def _web_address(opts):
    resp = opts.jsonrpc('Settings.GetSettingValue', {'setting': 'services.webserverport'}) or {}
    port = (resp.get('result') or {}).get('value') or 8080
    ip = xbmc.getIPAddress() or 'not connected'
    on = (opts.jsonrpc('Settings.GetSettingValue', {'setting': 'services.webserver'}) or {}) \
        .get('result', {}).get('value')
    return '{}  port {}'.format(ip, port) if on else 'Turn on the phone remote first'


def _web_login(opts):
    user = (opts.jsonrpc('Settings.GetSettingValue', {'setting': 'services.webserverusername'})
            or {}).get('result', {}).get('value') or 'kodi'
    pwd = (opts.jsonrpc('Settings.GetSettingValue', {'setting': 'services.webserverpassword'})
           or {}).get('result', {}).get('value') or ''
    return 'User {}  password {}'.format(user, pwd) if pwd else 'User {}, no password'.format(user)


INFO = {'web_address': _web_address, 'web_login': _web_login}


# ---- hooks run after a switch turns on ----------------------------------------

def _ensure_web_password(opts):
    """Kodi asks for a password before the web server may run. Make one (shown
    on the page, kept only in Kodi's settings on this Xbox)."""
    resp = opts.jsonrpc('Settings.GetSettingValue', {'setting': 'services.webserverpassword'}) or {}
    if not (resp.get('result') or {}).get('value'):
        pwd = '{:06d}'.format(random.SystemRandom().randint(0, 999999))
        opts.jsonrpc('Settings.SetSettingValue',
                     {'setting': 'services.webserverpassword', 'value': pwd})
        opts.log('Options: phone remote password created (shown on the page, not logged).')


def _sounds(opts):
    from resources.lib import sounds
    sounds.choose(sounds.chosen())          # Atmos also needs all the speakers open


def _views(opts):
    from resources.lib import aerials
    aerials.tell()


def _words_for(key):
    def after(opts):
        """Your words, or days to a date: ask for them."""
        from resources.lib import sky
        sky.ask(xbmcaddon.Addon(OWN_ID).getSetting(key))
    return after


def _view_sources(opts):
    from resources.lib import aerials, viewsources
    viewsources.page(opts.log, aerials.tell)


HOOKS = {'ensure_web_password': _ensure_web_password, 'sounds': _sounds, 'views': _views}
for _corner in ('tl', 'tr', 'bl', 'br'):
    HOOKS['sky_' + _corner] = _words_for('sky_' + _corner)
# "call" of an action row: a page of its own; afterwards this one is there again.
CALLS = {'view_sources': _view_sources}
