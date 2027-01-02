"""Another add-on off, from Kodi's next start on.

Never while Kodi runs: to switch one off, Kodi holds its list of add-ons and then
waits for that add-on's Python to stop. Any other script that asks for an add-on
in that moment holds Python and waits for the list. Both wait for ever, and the
whole of Kodi with them (owner's Xbox, 2027-01-02: "Almost there" for minutes, no
button did anything; the log ended with YouTube's service that did not stop).
Kodi reads its list of what is on when it starts, so that is where it is written."""
import sqlite3
from contextlib import closing

import xbmc
import xbmcvfs

from resources.lib import freeze

BY_USER = 1         # Kodi's reason: no dependency or update switches it on again


def set_later(addon_id, on, log=None):
    """True when something changed for the next start."""
    try:
        path = freeze.database_path(xbmcvfs.translatePath('special://database/'))
        if not path:
            return False
        with closing(sqlite3.connect(path, timeout=5)) as db, db:
            changed = db.execute('UPDATE installed SET enabled=?, disabledReason=? WHERE addonID=? AND enabled<>?',
                                 (int(on), 0 if on else BY_USER, addon_id, int(on))).rowcount > 0
    except (sqlite3.Error, OSError) as exc:
        if log:
            log('{}: could not be switched {} ({}).'.format(addon_id, 'on' if on else 'off', exc), xbmc.LOGWARNING)
        return False
    if changed and log:
        log('{} is {} from the next start.'.format(addon_id, 'on' if on else 'off'))
    return changed
