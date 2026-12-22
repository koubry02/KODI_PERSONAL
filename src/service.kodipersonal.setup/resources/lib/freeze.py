# -*- coding: utf-8 -*-
# KODI_PERSONAL build: keep other add-ons on their installed version
# (owner, 2026-12-22). The build patches files of add-ons it does not own, so a
# silent update of one of them could break it.
#
# Kodi has a switch per add-on ("Auto-update" on its info page), stored as a row
# in Addons*.db, table update_rules, updateRule 1. There is no API for it, so the
# rows are written directly. Kodi reads them only when it starts. The caller
# therefore keeps Kodi's global setting on "notify" in a session that added rows,
# and on "install" once every row was already there at start. The build's own
# add-ons never get a row, so the build itself keeps updating.
import os
import re
import sqlite3
from contextlib import closing

OWN = frozenset(('service.kodipersonal.setup', 'repository.aanotherworld',
                 'resource.font.thoughtstream', 'resource.images.arctic.splash'))
USER_DISABLED_AUTO_UPDATE = 1


def database_path(folder):
    """Newest Addons<N>.db in Kodi's database folder, or ''."""
    found = [(int(m.group(1)), name) for name in os.listdir(folder)
             for m in [re.match(r'^Addons(\d+)\.db$', name, re.I)] if m]
    return os.path.join(folder, max(found)[1]) if found else ''


def apply(folder, enabled=True):
    """Write (or, when not enabled, remove) the rows. Returns how many changed."""
    path = database_path(folder)
    if not path:
        raise IOError('no Addons database in ' + folder)
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        if not enabled:
            return db.execute('DELETE FROM update_rules WHERE updateRule=?',
                              (USER_DISABLED_AUTO_UPDATE,)).rowcount
        installed = {r[0] for r in db.execute('SELECT addonID FROM installed')}
        blocked = {r[0] for r in db.execute('SELECT addonID FROM update_rules')}
        # Any rule, also one Kodi set itself, stops updates: clear our own add-ons.
        freed = 0
        for addon_id in sorted(OWN & blocked):
            freed += db.execute('DELETE FROM update_rules WHERE addonID=?',
                                (addon_id,)).rowcount
        missing = sorted(installed - blocked - OWN)
        db.executemany('INSERT INTO update_rules (addonID, updateRule) VALUES (?, ?)',
                       [(a, USER_DISABLED_AUTO_UPDATE) for a in missing])
        return len(missing) + freed
