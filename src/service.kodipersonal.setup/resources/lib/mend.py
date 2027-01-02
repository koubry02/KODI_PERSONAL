# -*- coding: utf-8 -*-
# Lune: puts TMDb Helper's own store right when it breaks (owner, 2027-01-02:
# "opened a new series, nothing wanted to load, TMDb Helper said there is an
# error. I went and cleared its cache and it worked. Check out why").
#
# Why: it keeps what it knows in small databases. A console ends its apps without
# a goodbye, in the middle of writing too, and one of them can stay damaged
# ("database disk image is malformed"). What is in it still shows, a new title
# does not, and it only says "error". Its author's advice is to delete the file;
# it is made again by itself. So the build does that, at the moment it happens.
#
# Our edits in the add-on (BRANDING_TEXT in service.py) tell two things:
#   helper_damage  a database said it is broken: Home property
#                  kodipersonal.helper_damage, "file|error"
#   helper_error   something went wrong: kodipersonal.helper_error, "who|error"
import os
import sqlite3
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import kstate

FOLDER = 'special://profile/addon_data/plugin.video.themoviedb.helper/database_07/'
WHAT_IT_LOOKED_UP = ('ItemDetails.db', 'ItemContainer.db', 'ItemQueries.db')
NETWORK = ('connection', 'timeout', 'timed out', 'ssl', 'urlopen', 'resolve', 'network', 'http')
AGAIN, AT_MOST = 600, 6 * 3600
LOCK = threading.Lock()


def damaged(path):
    """Why this database cannot be used, or ''. Busy is not damaged."""
    if not os.path.isfile(path) or not os.path.getsize(path):
        return ''
    try:
        db = sqlite3.connect('file:{}?mode=ro'.format(path.replace('\\', '/').replace('?', '%3f').replace('#', '%23')),
                             uri=True, timeout=3)
        try:
            said = db.execute('PRAGMA quick_check(1)').fetchone()
        finally:
            db.close()
        return '' if said and said[0] == 'ok' else str(said and said[0])
    except sqlite3.DatabaseError as exc:
        text = str(exc)
        return '' if 'locked' in text or 'busy' in text or 'unable to open' in text else text


def remove(path):
    """The database and what belongs to it. It may be in use for a moment."""
    for turn in range(20):
        left = [p for p in (path, path + '-wal', path + '-shm') if os.path.exists(p)]
        if not left:
            return True
        for p in left:
            try:
                os.remove(p)
            except OSError:
                pass
        if turn and any(os.path.exists(p) for p in left):
            xbmc.sleep(250)
    return False


class Mender(object):
    def __init__(self, log):
        self.log, self.errors, self.cleared = log, [], 0
        self.home = xbmcgui.Window(10000)

    def _later(self, work, *args):
        def run():
            with LOCK:
                try:
                    work(*args)
                except Exception as exc:
                    self.log('Mend: {}'.format(exc), xbmc.LOGWARNING)
        threading.Thread(target=run, name='kodipersonal-mend', daemon=True).start()

    def damage(self):
        path, _, said = self.home.getProperty('kodipersonal.helper_damage').partition('|')
        self._later(self._damage, path, said)

    def _damage(self, path, said):
        folder = xbmcvfs.translatePath(FOLDER)
        if os.path.normpath(os.path.dirname(path)) != os.path.normpath(folder):
            return
        gone = 'no such' in said                # its tables are missing: made again with the file
        why = said if gone else damaged(path)
        self.log('Mend: {} says "{}"; {}.'.format(os.path.basename(path), said, why or 'it reads fine'))
        if why and os.path.exists(path):
            self._done([path])
        self.home.clearProperty('kodipersonal.helper_damage')       # the next one is news again

    def error(self):
        who, _, said = self.home.getProperty('kodipersonal.helper_error').partition('|')
        self.log('Mend: {} had an error: {}'.format(who.strip() or 'an add-on', said[:600]))
        if 'moviedb' in who.lower():
            self._later(self._error, said)

    def _error(self, said):
        now, folder = time.time(), xbmcvfs.translatePath(FOLDER)
        names = [n for n in os.listdir(folder) if n.endswith('.db')] if os.path.isdir(folder) else []
        bad = [os.path.join(folder, n) for n in names if damaged(os.path.join(folder, n))]
        if bad:
            self._done(bad)
            return
        if any(word in said.lower() for word in NETWORK):
            return
        # Nothing is broken, but it goes wrong again and again: what it looked up
        # may be half there. Clearing that by hand is what helped.
        self.errors = [t for t in self.errors if 0 <= now - t < AGAIN] + [now]
        if len(self.errors) >= 2 and not 0 <= now - self.cleared < AT_MOST:
            self.cleared, self.errors = now, []
            self._done([os.path.join(folder, n) for n in WHAT_IT_LOOKED_UP if n in names])
        elif not kstate.has_video():
            self._say('That did not load', 'Try it again')

    def _done(self, paths):
        for path in paths:
            self.log('Mend: {} {}.'.format(os.path.basename(path),
                                           'starts afresh' if remove(path) else 'is in use and stays'))
        if paths and not kstate.has_video():
            self._say('Something was put right', 'Open it again')
            if not kstate.on_home() and not kstate.dialog_open():
                xbmc.executebuiltin('Container.Refresh')

    @staticmethod
    def _say(title, text):
        from resources.lib.note import note
        note(title, text, 'info', 4000)
