# -*- coding: utf-8 -*-
# KODI_PERSONAL build: what the playing file says about itself.
#
# Kodi 21 does not tell three things the build needs (owner, 2026-12-27):
#   - Dolby Atmos: it names only the carrier, Dolby Digital Plus or TrueHD
#   - whether a subtitle track is text, which takes our look, or pictures
#     (Blu-ray, DVD), which nothing can restyle
#   - the names of the chapters, for where the credits start
# All three are at the start of the file, so this reads that part once per film,
# in a thread of its own, through Kodi's own file access.
import threading
import time

import xbmc
import xbmcvfs

HEAD = 400 * 1024               # the list of tracks is in here
SOUND = 3 * 1024 * 1024         # and some of the sound in here
SOUND_AFTER = 12                # seconds; the film fills up first


# ---- Matroska, as much of it as is needed ------------------------------------

def _number(data, at, keep_marker):
    """An EBML number: (value, position after it); value None when unknown."""
    if at >= len(data) or not data[at]:
        return None, len(data)
    size = 8 - data[at].bit_length() + 1
    if at + size > len(data):
        return None, len(data)
    value = int.from_bytes(data[at:at + size], 'big')
    if not keep_marker:
        value &= (1 << (7 * size)) - 1
        if value == (1 << (7 * size)) - 1:
            return -1, at + size        # open end
    return value, at + size


def _children(data, start, end):
    """(id, start, end) of the elements between START and END; the last one may
    be cut off by the end of what was read."""
    at = start
    while at < min(end, len(data)):
        ident, at = _number(data, at, True)
        size, at = _number(data, at, False)
        if ident is None or size is None:
            return
        stop = end if size < 0 else at + size
        yield ident, at, stop
        at = stop


def _uint(data, start, end):
    return int.from_bytes(data[start:end], 'big')


def _text(data, start, end):
    return data[start:end].split(b'\0')[0].decode('utf-8', 'replace')


def _track(data, start, end):
    out = {'type': 0, 'codec': '', 'name': '', 'language': 'eng', 'forced': False}
    for ident, a, b in _children(data, start, end):
        if ident == 0x83:
            out['type'] = _uint(data, a, b)
        elif ident == 0x86:
            out['codec'] = _text(data, a, b)
        elif ident == 0x536E:
            out['name'] = _text(data, a, b)
        elif ident in (0x22B59C, 0x22B59D):
            out['language'] = _text(data, a, b)
        elif ident == 0x55AA:
            out['forced'] = bool(_uint(data, a, b))
    return out


def chapters_in(data, start, end):
    """[(seconds, name)]"""
    out = []

    def walk(a, b):
        for ident, x, y in _children(data, a, b):
            if ident == 0x45B9:                 # an edition
                walk(x, y)
            elif ident == 0xB6:                 # a chapter
                when, name = None, ''
                for i, p, q in _children(data, x, y):
                    if i == 0x91:
                        when = _uint(data, p, q) / 1e9
                    elif i == 0x80:
                        for j, r, s in _children(data, p, q):
                            if j == 0x85 and not name:
                                name = _text(data, r, s)
                if when is not None:
                    out.append((when, name))
    walk(start, end)
    return out


def read_matroska(data):
    """{'tracks': [...], 'chapters': [...] or None, 'chapters_at': offset or None}
    None when it is no Matroska file."""
    if data[:4] != b'\x1a\x45\xdf\xa3':
        return None
    out = {'tracks': [], 'chapters': None, 'chapters_at': None}
    for ident, start, end in _children(data, 0, len(data)):
        if ident != 0x18538067:
            continue
        for i, a, b in _children(data, start, end):
            if i == 0x114D9B74:                 # where the other parts are
                for j, c, d in _children(data, a, b):
                    if j != 0x4DBB:
                        continue
                    seek = dict((k, data[e:f]) for k, e, f in _children(data, c, d))
                    if seek.get(0x53AB) == b'\x10\x43\xa7\x70' and 0x53AC in seek:
                        out['chapters_at'] = start + int.from_bytes(seek[0x53AC], 'big')
            elif i == 0x1654AE6B:
                out['tracks'] = [_track(data, c, d) for j, c, d in _children(data, a, b) if j == 0xAE]
            elif i == 0x1043A770 and b <= len(data):
                out['chapters'] = chapters_in(data, a, b)
            elif i == 0x1F43B675:               # the film itself begins
                break
        break
    return out


# ---- Dolby Atmos in the sound itself -----------------------------------------

class _Bits(object):
    def __init__(self, data):
        self.value, self.left = int.from_bytes(data, 'big'), len(data) * 8

    def get(self, count):
        if count > self.left:
            raise ValueError('short')
        self.left -= count
        return (self.value >> self.left) & ((1 << count) - 1)


def _ddp_frame(data):
    """None: not a Dolby Digital Plus frame. Else True when it carries Atmos
    (ETSI TS 102 366, annex E and H)."""
    b = _Bits(data)
    try:
        if b.get(16) != 0x0B77:
            return None
        kind, _, size, rate = b.get(2), b.get(3), b.get(11), b.get(2)
        if rate == 3:
            b.get(2)
            blocks = 6
        else:
            blocks = (1, 2, 3, 6)[b.get(2)]
        mode, lfe = b.get(3), b.get(1)
        if not 11 <= b.get(5) <= 16 or kind == 3 or size < 63:
            return None
        both = 1 if mode else 2
        for _ in range(both):
            b.get(5)
            if b.get(1):
                b.get(8)
        if kind == 1 and b.get(1):
            b.get(16)
        if b.get(1):                            # mixing
            if mode > 2:
                b.get(2)
                if mode & 1:
                    b.get(6)
            if mode & 4:
                b.get(6)
            if lfe and b.get(1):
                b.get(5)
            if kind == 0:
                for _ in range(both):
                    if b.get(1):
                        b.get(6)
                if b.get(1):
                    b.get(6)
                mix = b.get(2)
                if mix == 1:
                    b.get(5)
                elif mix == 2:
                    b.get(12)
                elif mix == 3:
                    b.get((b.get(5) + 2) * 8)
                if mode < 2:
                    for _ in range(both):
                        if b.get(1):
                            b.get(14)
                if b.get(1):
                    for _ in range(blocks):
                        if blocks == 1 or b.get(1):
                            b.get(5)
        if b.get(1):                            # about the programme
            b.get(5)
            if mode == 2:
                b.get(4)
            if mode >= 6:
                b.get(2)
            for _ in range(both):
                if b.get(1):
                    b.get(8)
            if rate != 3:
                b.get(1)
        if kind == 0 and blocks != 6:
            b.get(1)
        if kind == 2 and (blocks == 6 or b.get(1)):
            b.get(6)
        if not b.get(1):
            return False
        if b.get(6) < 1:
            return False
        b.get(7)
        return bool(b.get(1))
    except ValueError:
        return None


def atmos_in(data):
    """Which of the two carriers has Atmos inside: a set of 'truehd', 'eac3'."""
    out = set()
    at = data.find(b'\xf8\x72\x6f\xba')         # TrueHD: a fourth stream with objects
    while at >= 0:
        if data[at + 8:at + 10] == b'\xb7\x52':
            if at + 17 < len(data) and data[at + 17] & 0x80:
                out.add('truehd')
            break
        at = data.find(b'\xf8\x72\x6f\xba', at + 4)
    # 0B77 turns up by chance too, so several frames have to agree.
    yes = no = 0
    at = data.find(b'\x0b\x77')
    while at >= 0 and yes + no < 40:
        said = _ddp_frame(data[at:at + 96])
        if said is not None:
            yes, no = yes + said, no + (not said)
        at = data.find(b'\x0b\x77', at + 2)
    if yes >= 4 and yes >= no / 3.0:
        out.add('eac3')
    return out


def _read(handle, count):
    """COUNT bytes, or what there is: one read over the network gives less."""
    parts = []
    while count > 0:
        part = bytes(handle.readBytes(min(count, 256 * 1024)))
        if not part:
            break
        parts.append(part)
        count -= len(part)
    return b''.join(parts)


# ---- one reading per film -----------------------------------------------------

class Facts(object):
    """tracks and chapters: None until known, [] when the file does not tell."""

    def __init__(self, path, log):
        self.path, self.log = path, log
        self.tracks = self.chapters = None
        self.atmos = set()
        self.gone = False
        thread = threading.Thread(target=self._work, name='kodipersonal-filefacts')
        thread.daemon = True
        thread.start()

    def _work(self):
        started, handle, monitor = time.time(), None, xbmc.Monitor()
        try:
            handle = xbmcvfs.File(self.path)
            data = _read(handle, HEAD)
            found = read_matroska(data) or {'tracks': [], 'chapters': [], 'chapters_at': None}
            self.tracks = found['tracks']
            self.chapters = found['chapters'] or None
            while time.time() - started < SOUND_AFTER:
                if self.gone or monitor.waitForAbort(0.5):
                    return
            data += _read(handle, SOUND)
            self.atmos = atmos_in(data)
            chapters, at = found['chapters'], found['chapters_at']
            if chapters is None and at and not self.gone:
                handle.seek(at, 0)
                part = _read(handle, 64 * 1024)
                for ident, a, b in _children(part, 0, len(part)):
                    if ident == 0x1043A770:
                        chapters = chapters_in(part, a, b)
                    break
            self.chapters = chapters or []
            self.log('File: {} tracks, {} chapters, Atmos in {}; {:.1f} s.'.format(
                len(self.tracks), len(self.chapters), ', '.join(sorted(self.atmos)) or 'none',
                time.time() - started))
        except Exception as exc:
            self.log('File: could not be read ({!r}).'.format(exc))
        finally:
            self.tracks = self.tracks or []
            self.chapters = self.chapters or []
            if handle is not None:
                try:
                    handle.close()
                except Exception:
                    pass

    def subtitles(self):
        """The subtitle tracks inside the file, in Kodi's order."""
        return [t for t in self.tracks or [] if t['type'] == 17]

    def credits_at(self, length):
        """Where a chapter called credits begins, in seconds; None without one."""
        for when, name in self.chapters or []:
            if length and when > length * 0.6 and any(
                    w in name.lower() for w in ('credit', 'outro', 'ending', 'générique', 'generique')):
                return when
        return None


def is_picture(codec):
    """A subtitle codec that is images: Blu-ray, DVD or broadcast."""
    return any(w in str(codec).upper() for w in ('PGS', 'VOBSUB', 'DVBSUB', 'HDMV'))


def is_atmos(codec, channels, facts, release='', name=''):
    """CODEC and CHANNELS of a track. The sound itself decides; until it was
    read, or when it could not be, the names do."""
    codec, words = str(codec).lower(), '{} {}'.format(name or '', release or '').lower()
    if 'atmos' in codec:
        return True
    carrier = 'truehd' if codec.startswith('truehd') else 'eac3' if codec.startswith('eac3') else ''
    if not carrier or (channels and channels < 6):
        return False
    if any(w in str(name or '').lower() for w in ('comment', 'descri')):
        return False
    return bool(facts and carrier in facts.atmos) or 'atmos' in words


_NOW = []


def start(path, log):
    """Read PATH, the video that plays now; '' for none."""
    for old in _NOW:
        old.gone = True
    _NOW[:] = [Facts(path, log)] if path else []


def of(path):
    """What is known about PATH, or None."""
    return _NOW[0] if _NOW and _NOW[0].path == path else None
