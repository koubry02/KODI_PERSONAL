# -*- coding: utf-8 -*-
"""Is the film really there? Asked before Kodi gets the address.

Some sources are only promised: the server answers after half a minute, or not
at all, or sends a short clip that says "not ready". Kodi asks in its drawing
thread, so the whole screen stood still; then the clip played, ended, and the
episode counted as seen (owner, 2027-01-02, Silo). One small question first, and
what played before goes on until the answer is good.

Jacktook loads this file through its player (service.py, BRANDING_TEXT); no Kodi
in here, so it can be tested anywhere."""
import re
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

PATIENCE = 12               # seconds; Kodi would wait thirty
KEEP = 90                   # seconds an answer is good for
CLIP = 20 * 1000 * 1000     # bytes; no film or episode is this small
_SIGN = re.compile(r'(?:^|[/_.-])(static|placeholder|downloading|not[_-]?ready|no[_-]?(?:access|matching[_-]?file)|content[_-]?infringing|'
                   r'store[_-]?limit|unauthorized|payment[_-]?required|40[0-9]|45[01]|5\d\d)(?=[/_.-]|$)', re.I)
_HERE = re.compile(r'localhost$|127\.|::1$|10\.|192\.168\.|\d+$')         # this house answers by itself
_known = {}


def _total(answer):
    """The size of the whole file, 0 when it is not told."""
    span = re.search(r'/(\d+)\s*$', answer.headers.get('Content-Range') or '')
    if span:
        return int(span.group(1))
    return int(answer.headers.get('Content-Length') or 0) if answer.status == 200 else 0


def _ask(url):
    request = Request(url, headers={'User-Agent': 'Kodi/21.2', 'Range': 'bytes=0-1', 'Accept': '*/*'})
    try:
        with urlopen(request, timeout=PATIENCE) as answer:
            total, kind = _total(answer), (answer.headers.get('Content-Type') or '').lower()
            last = urlsplit(answer.geturl()).path
        if kind.startswith(('text/html', 'application/json')):
            return 'no film'
        if 0 < total < CLIP:
            return 'a clip'
        if last != urlsplit(url).path and last.lower().endswith('.mp4') and total < 5 * CLIP and _SIGN.search(last):
            return 'a clip'
        return ''
    except HTTPError as error:
        # These say "ask differently", not "it is not here".
        return '' if error.code in (400, 405, 406, 416, 429) else 'HTTP {}'.format(error.code)
    except (socket.timeout, TimeoutError):
        return 'no answer'
    except URLError as error:
        if isinstance(error.reason, (socket.timeout, TimeoutError)):
            return 'no answer'
        # A name that does not exist, a door that is closed. Anything else may be
        # only us (a certificate): Kodi tries it its own way.
        return 'no server' if isinstance(error.reason, (socket.gaierror, ConnectionError)) else ''
    except Exception:
        return ''


def fault(url, mode):
    """'' when it can play (or nobody can tell), else what is wrong, for the log."""
    url = str(url or '')
    if str(mode) not in ('tv', 'movies') or '|' in url or not url.startswith(('http://', 'https://')):
        return ''
    if _HERE.match(urlsplit(url).hostname or '') or '.m3u' in url.lower():
        return ''
    found = _known.get(url)
    if not found or time.time() - found[0] > KEEP:
        found = _known[url] = (time.time(), _ask(url))
    return found[1]
