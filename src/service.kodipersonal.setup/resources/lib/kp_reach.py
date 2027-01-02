# -*- coding: utf-8 -*-
"""Is the film really there? Asked before Kodi gets the address.

Some sources are only promised: the server answers after half a minute, or not
at all, or sends a short clip that says "not ready". Kodi asks in its drawing
thread, so the whole screen stood still; then the clip played, ended, and the
episode counted as seen (owner, 2027-01-02, Silo). One small question first, and
what played before goes on until the answer is good.

The same question brings the first bit of the file, where it is written which kind
of Dolby Vision it has. Profiles 7 and 8 carry a normal HDR10 picture, which this TV
shows; profile 5 has none and would be green and purple. A name does not always tell.

Jacktook loads this file through its player (service.py, BRANDING_TEXT); no Kodi
in here, so it can be tested anywhere."""
import re
import socket
import struct
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

PATIENCE = 12               # seconds; Kodi would wait thirty
KEEP = 90                   # seconds an answer is good for
CLIP = 20 * 1000 * 1000     # bytes; no film or episode is this small
HEAD, A_MOMENT = 384 * 1024, 4     # how much of the start to read, and for how long
_SIGN = re.compile(r'(?:^|[/_.-])(static|placeholder|downloading|not[_-]?ready|no[_-]?(?:access|matching[_-]?file)|content[_-]?infringing|'
                   r'store[_-]?limit|unauthorized|payment[_-]?required|40[0-9]|45[01]|5\d\d)(?=[/_.-]|$)', re.I)
_HERE = re.compile(r'localhost$|127\.|::1$|10\.|192\.168\.|\d+$')         # this house answers by itself
COLOURS = 'wrong colours'
_known = {}


def _total(answer):
    """The size of the whole file, 0 when it is not told."""
    span = re.search(r'/(\d+)\s*$', answer.headers.get('Content-Range') or '')
    if span:
        return int(span.group(1))
    return int(answer.headers.get('Content-Length') or 0) if answer.status == 200 else 0


def vision(data):
    """(profile, what it falls back to) of the Dolby Vision in DATA, None without."""
    for sign in (b'dvcC', b'dvvC', b'dvwC'):
        at = data.find(sign)
        while at >= 0:
            part = data[at + 4:at + 9]                          # MP4: the box holds it
            if data[:4] == b'\x1a\x45\xdf\xa3':                 # MKV: in the field after it (41ED, a size)
                field = data.find(b'\x41\xed', at, at + 24)
                size = 1 if data[field + 2:field + 3] >= b'\x80' else 2
                part = data[field + 2 + size:field + 7 + size] if field > 0 else b''
            if len(part) == 5 and 1 <= ord(part[:1]) <= 3:
                return ord(part[2:3]) >> 1, ord(part[4:5]) >> 4
            at = data.find(sign, at + 4)
    return None


def _wrong_colours(data):
    found = vision(data)
    return bool(found) and (found[0] == 5 or (found[0] >= 10 and found[1] == 0))


def _read(answer, most):
    """The start of the file; less when it comes slowly."""
    data, end = b'', time.time() + A_MOMENT
    while len(data) < most and time.time() < end:
        part = answer.read(min(32 * 1024, most - len(data)))
        if not part:
            break
        data += part
        if data[:4] != b'\x1a\x45\xdf\xa3' and data[4:8] != b'ftyp':
            break                                               # neither MKV nor MP4
        if b'\x1f\x43\xb6\x75' in data[-len(part) - 4:] and data[:1] == b'\x1a':
            break                                               # MKV: the film itself begins
    return data


def _moov(data):
    """Where an MP4 goes on when its description stands after the film, else 0."""
    at = 0
    while data[4:8] == b'ftyp' and at + 16 <= len(data):
        size, kind = struct.unpack('>I4s', data[at:at + 8])
        if size == 1:
            size = struct.unpack('>Q', data[at + 8:at + 16])[0]
        if kind == b'moov' or size < 8:
            return 0
        at += size
    return at if at > len(data) else 0


def _open(url, start, count):
    span = 'bytes={}-{}'.format(start, start + count - 1)
    return urlopen(Request(url, headers={'User-Agent': 'Kodi/21.2', 'Range': span, 'Accept': '*/*'}), timeout=PATIENCE)


def _ask(url):
    data = b''
    try:
        with _open(url, 0, HEAD) as answer:
            total, kind = _total(answer), (answer.headers.get('Content-Type') or '').lower()
            last = urlsplit(answer.geturl()).path
            if answer.status == 206 and (total >= CLIP or not total) and not kind.startswith(('text/html', 'application/json')):
                try:
                    data = _read(answer, HEAD)
                except Exception:
                    pass                                        # it is there, and that was the question
        if kind.startswith(('text/html', 'application/json')):
            return 'no film'
        if 0 < total < CLIP:
            return 'a clip'
        if last != urlsplit(url).path and last.lower().endswith('.mp4') and total < 5 * CLIP and _SIGN.search(last):
            return 'a clip'
        try:
            later = _moov(data)
            if later and later < total:
                with _open(url, later, HEAD // 4) as answer:
                    if answer.status == 206:
                        data = b''
                        while len(data) < HEAD // 4:
                            part = answer.read(HEAD // 4 - len(data))
                            if not part:
                                break
                            data += part
        except Exception:
            pass
        return COLOURS if _wrong_colours(data) else ''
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
