# -*- coding: utf-8 -*-
# KODI_PERSONAL build: putting a finished file in place (2026-12-23).
#
# Windows refuses to replace a file while anything is reading it, and here Kodi's
# own windows, the rows on Home and the service all read the same files. Such a
# read takes a moment, so wait for it instead of giving up.
import os
import threading
import time


def swap(tmp, path):
    """os.replace that waits for readers. Raises only after half a second."""
    for left in range(10, -1, -1):
        try:
            os.replace(tmp, path)
            return
        except OSError:
            if not left or not os.path.exists(tmp):
                raise
            time.sleep(0.05)


def write(path, data):
    """Write bytes or text to PATH in one go. Two writers never share a temporary
    file, and a failed write leaves nothing behind."""
    if not isinstance(data, bytes):
        data = data.encode('utf-8')
    tmp = '{}.{}.tmp'.format(path, threading.get_ident())
    try:
        with open(tmp, 'wb') as fh:
            fh.write(data)
        swap(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
