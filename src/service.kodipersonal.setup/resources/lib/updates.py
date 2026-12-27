# -*- coding: utf-8 -*-
# KODI_PERSONAL build: updates, said on Home (owner, 2026-12-27: "when there is
# an update say it upfront on the home page, i click i see whats happening").
#
# Notice puts a word at the top right of Home (property KP.Update, drawn by
# skinpatches/99zzzzzzzz_ui.json): "Update ready", "Updating" or "What's new".
# A on it runs update_page.py. Kodi installs updates by itself once a day; this
# looks every two hours, and the page has it done at once.
import re
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import kstate

OWN_ID = 'service.kodipersonal.setup'
SOURCE = 'https://raw.githubusercontent.com/koubry02/KODI_PERSONAL/main/zips/addons.xml'
FIRST, EVERY = 40, 2 * 3600
SEEN = 'update_seen'            # the version whose news were opened


def numbers(version):
    return tuple(int(n) for n in re.findall(r'\d+', version or '')[:3])


def news_of(text, version):
    """[(title, more)] of VERSION in an add-on's <news>: lines "- Title: more"."""
    found = re.search(r'^\s*v{}\s*\n(.*?)(?=^\s*v\d|\Z)'.format(re.escape(version)), text, re.M | re.S)
    out = []
    for line in (found.group(1) if found else '').split('\n'):
        line = line.strip()
        if line.startswith('- '):
            title, _, more = line[2:].partition(': ')
            out.append((title, more[:1].upper() + more[1:]))
    return out


def offered():
    """(version, news) of the build online; ('', []) when it cannot be asked."""
    import html
    from urllib.request import Request, urlopen
    try:
        with urlopen(Request(SOURCE, headers={'User-Agent': 'KODI_PERSONAL'}), timeout=10) as answer:
            text = answer.read().decode('utf-8')
        own = text[text.index('<addon id="{}"'.format(OWN_ID)):]
        own = own[:own.index('</addon>')]
        version = re.search(r'\sversion="([^"]+)"', own).group(1)
        news = re.search(r'<news>(.*?)</news>', own, re.S)
        return version, news_of(html.unescape(news.group(1)) if news else '', version)
    except Exception:
        return '', []


def installed():
    """(version, news) of the build on this box."""
    addon = xbmcaddon.Addon(OWN_ID)
    version = addon.getAddonInfo('version')
    try:
        import html
        import os
        with open(os.path.join(addon.getAddonInfo('path'), 'addon.xml'), encoding='utf-8') as fh:
            news = re.search(r'<news>(.*?)</news>', fh.read(), re.S)
        return version, news_of(html.unescape(news.group(1)), version)
    except Exception:
        return version, []


class Notice(object):
    def __init__(self, addon, log, jsonrpc):
        self.addon, self.log = addon, log
        self.home = xbmcgui.Window(10000)
        self.version = addon.getAddonInfo('version')
        self.next = time.time() + FIRST
        self.found, self.word = '', None
        if not addon.getSetting(SEEN):
            # A box from before there was a page: this version is news to it.
            addon.setSetting(SEEN, self.version if addon.getSetting('setup_done') != 'true' else '0')

    def tick(self):
        if time.time() >= self.next and not kstate.has_media():
            self.next = time.time() + EVERY
            thread = threading.Thread(target=self._ask, name='kodipersonal-updates')
            thread.daemon = True
            thread.start()
        if self.home.getProperty('kodipersonal.pass'):
            word = 'Updating'
        elif self.found:
            word = 'Update ready'
        elif self.addon.getSetting(SEEN) != self.version and \
                self.home.getProperty('kodipersonal.update_seen') != self.version:
            word = 'What\u2019s new'
        else:
            word = ''
        if word != self.word:
            self.word = word
            self.home.setProperty('KP.Update', word)
            if not word and self.home.getProperty('KP.Top') == 'update':
                self.home.clearProperty('KP.Top')
        if not word and self.addon.getSetting(SEEN) != self.version:
            self.addon.setSetting(SEEN, self.version)       # the page was opened

    def _ask(self):
        version = offered()[0]
        if not version or numbers(version) <= numbers(self.version):
            self.found = ''
            return
        if version != self.found:
            self.found = version
            self.log('Updates: {} is online, {} is here.'.format(version, self.version))
            xbmcgui.Dialog().notification('Update ready', 'Version {}, at the top right of Home'.format(version),
                                          xbmcgui.NOTIFICATION_INFO, 4000, False)
