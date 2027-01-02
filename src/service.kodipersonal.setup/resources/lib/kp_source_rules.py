# -*- coding: utf-8 -*-
# KODIPERSONAL build: source rules (docs/design, "Source rules").
#
# Jacktook imports this module through a small patch (service.py,
# patch_jacktook_source_rules). It orders the source list so the first entry is
# the one to auto-play, and the manual list reads best-first:
#
#   1. Usable: no CAM or screener, and not a Dolby Vision-only file (the Xbox
#      shows DV-only files with wrong colours).
#   2. Cached: marked cached by the add-on or Jacktook's debrid check, ahead of
#      unknown, ahead of "download" (not cached). A cached 1080p beats an
#      uncached 4K.
#   3. 4K, then 1080p, then the rest.
#   4. Not too small for its type (the range is under 7).
#   5. HDR10 and Atmos both, then one of them (HDR10 first). This was after the
#      group and the size, and an episode played in plain Dolby Digital while the
#      same one was there in Atmos (owner, 2027-01-02).
#   6. For an episode, the release group of the episode that just played.
#   7. Size inside the range for its type:
#        4K movie 15 to 80 GB, 1080p movie 4 to 20 GB, episode 1 to 15 GB.
#   8. Real-Debrid, then TorBox, then anything else.
#   9. Bigger file, then more seeds.
#
# Nothing is removed: a source that breaks a rule only moves down, so the
# manual list never comes up empty. Auto-play only starts a source that is
# usable and cached (autoplay_ok); otherwise the list opens. Jacktook's own
# filters (CAM off, uncached hidden) still apply before this.
#
# Pure Python apart from one optional Kodi call (reading the release of the
# episode that is playing), so it can be tested off the box.

import re

GB = 1024 ** 3

SIZE_RULES = {
    'movie_4k': (15 * GB, 80 * GB),
    'movie_1080': (4 * GB, 20 * GB),
    'episode': (1 * GB, 15 * GB),
}

# Home window property the service sets to the file name of the episode that is
# playing, so the next episode can keep the same release group.
PLAYING_RELEASE_PROPERTY = 'kodipersonal.playing_release'

_RE_4K = re.compile(r'(?<![a-z0-9])(2160p|4k|uhd)(?![a-z0-9])', re.I)
_RE_1080 = re.compile(r'(?<![a-z0-9])1080[pi](?![a-z0-9])', re.I)
_RE_CAM = re.compile(
    r'(?<![a-z0-9])(cam|camrip|hdcam|hd-?ts|telesync|ts-?rip|tc|telecine|'
    r'scr|screener|dvdscr|bdscr|r5)(?![a-z0-9])', re.I)
_RE_DV = re.compile(r'(?<![a-z0-9])(dv|dovi|dolby[ ._-]?vision)(?![a-z0-9])', re.I)
_RE_HDR = re.compile(r'(?<![a-z0-9])(hdr10\+?|hdr10plus|hdr)(?![a-z0-9])', re.I)
_RE_P5 = re.compile(r'(?<![a-z0-9])(?:dv|dovi|profile)?[ ._-]?p(?:rofile)?[ ._-]?5(?![a-z0-9])', re.I)
_RE_BASE = re.compile(r'(?<![a-z0-9])(?:blu-?ray|bd-?remux|remux|bdrip|(?:dv|dovi|profile)?[ ._-]?p(?:rofile)?[ ._-]?[78](?:[._][0-9])?)(?![a-z0-9])', re.I)
_RE_ATMOS = re.compile(r'(?<![a-z0-9])(atmos|truehd)(?![a-z0-9])', re.I)
_RE_SIZE = re.compile(r'(\d+(?:[.,]\d+)?)\s*(tb|gb|gib|mb|mib)\b', re.I)
_RE_SEEDS = re.compile(r'(?:\U0001F464|seeds?|seeders?|S:)\s*:?\s*(\d+)', re.I)
_RE_EPISODE = re.compile(r'S\d{1,2}[ ._-]?E\d{1,3}|\d{1,2}x\d{2}', re.I)
_RE_GROUP = re.compile(r'-\s?([A-Za-z0-9][A-Za-z0-9_]{1,19})\s*(?:\[[^\]]*\])?$')
_VIDEO_EXT = re.compile(r'\.(mkv|mp4|avi|m4v|ts|webm)$', re.I)
_NOT_GROUPS = {'dl', 'rip', 'web', 'x264', 'x265', 'h264', 'h265', 'hevc', 'aac',
               'dts', 'hd', 'ma', 'sub', 'subs', 'multi', 'vostfr', 'french'}

# Cache markers that Stremio add-ons put in the stream name or description.
_INSTANT_MARKERS = ('+]', '⚡', 'instant', 'cached', '[rd+', '[tb+', 'rd+', 'tb+')
_NOT_INSTANT_MARKERS = ('download', '⏳', '⬇', 'uncached', 'not cached')


def _meta(result):
    meta = getattr(result, 'stremioMetadata', None)
    return meta if isinstance(meta, dict) else {}


def _text(result):
    """Everything known about the source as one string (title, Stremio name and
    description, Jacktook's quality and HDR fields)."""
    meta = _meta(result)
    parts = [getattr(result, 'title', '') or '',
             str(meta.get('name') or ''), str(meta.get('description') or ''),
             str(meta.get('filename') or ''),
             getattr(result, 'quality', '') or '', getattr(result, 'hdr', '') or '']
    return '\n'.join(p for p in parts if p)


def _first_line(result):
    meta = _meta(result)
    for value in (meta.get('filename'), getattr(result, 'title', '')):
        if value:
            return str(value).splitlines()[0].strip()
    return ''


def resolution(text):
    if _RE_4K.search(text):
        return 2
    if _RE_1080.search(text):
        return 1
    return 0


def is_cam(text):
    return bool(_RE_CAM.search(text))


def is_dv_only(text):
    """Dolby Vision without an HDR10 picture under it (profile 5), as far as the
    name tells. Blu-ray (profile 7) and profile 8 always have one."""
    if not _RE_DV.search(text) or _RE_P5.search(text):
        return bool(_RE_P5.search(text))
    return not (_RE_HDR.search(text) or _RE_BASE.search(text))


def has_hdr10(text):
    return bool(_RE_HDR.search(text))


def has_atmos(text):
    return bool(_RE_ATMOS.search(text))


def size_bytes(result, text):
    try:
        size = int(getattr(result, 'size', 0) or 0)
    except (TypeError, ValueError):
        size = 0
    if size > 0:
        return size
    best = 0
    for num, unit in _RE_SIZE.findall(text):
        value = float(num.replace(',', '.'))
        unit = unit.lower()
        mult = {'tb': 1024 ** 4, 'gb': GB, 'gib': GB, 'mb': 1024 ** 2, 'mib': 1024 ** 2}[unit]
        best = max(best, int(value * mult))
    return best


def seeds(result, text):
    try:
        value = int(getattr(result, 'seeders', 0) or 0)
    except (TypeError, ValueError):
        value = 0
    if value > 0:
        return value
    match = _RE_SEEDS.search(text)
    return int(match.group(1)) if match else 0


def cached(result, text):
    """2 = marked cached by the add-on, 1 = Jacktook's check says cached,
    0 = unknown, -1 = marked as a download (not cached)."""
    low = text.lower()
    if any(m in low for m in _NOT_INSTANT_MARKERS):
        return -1
    if any(m in low for m in _INSTANT_MARKERS):
        return 2
    return 1 if getattr(result, 'isCached', False) else 0


def debrid_rank(result, text):
    kind = str(getattr(result, 'debridType', '') or '').lower()
    low = text.lower()
    if 'realdebrid' in kind or '[rd' in low or 'real-debrid' in low or 'realdebrid' in low:
        return 2
    if 'torbox' in kind or '[tb' in low or 'torbox' in low:
        return 1
    return 0


def release_group(name):
    """Release group from a file name: the -GROUP before the extension."""
    if not name:
        return ''
    name = str(name).replace('\\', '/').rsplit('/', 1)[-1]
    name = _VIDEO_EXT.sub('', name.splitlines()[0].strip())
    match = _RE_GROUP.search(name)
    if not match:
        return ''
    group = match.group(1)
    return '' if group.lower() in _NOT_GROUPS else group.lower()


def kind_of(mode, tv_data, text):
    if tv_data or str(mode).lower() in ('tv', 'episode', 'episodes'):
        return 'episode'
    if _RE_EPISODE.search(text) and str(mode).lower() not in ('movies', 'movie'):
        return 'episode'
    return 'movie'


def size_ok(kind, res, size):
    if size <= 0:
        return 1  # unknown: neutral, ahead of a known miss
    if kind == 'episode':
        low, high = SIZE_RULES['episode']
    elif res == 2:
        low, high = SIZE_RULES['movie_4k']
    elif res == 1:
        low, high = SIZE_RULES['movie_1080']
    else:
        return 1
    return 2 if low <= size <= high else 0


def too_small(kind, res, size):
    low = SIZE_RULES['episode' if kind == 'episode' else 'movie_4k' if res == 2 else 'movie_1080'][0]
    return 0 < size < low and res > 0


def score(result, mode='', tv_data=None, group=''):
    text = _text(result)
    res = resolution(text)
    kind = kind_of(mode, tv_data, text)
    size = size_bytes(result, text)
    same_group = int(bool(group) and kind == 'episode'
                     and release_group(_first_line(result)) == group)
    hdr, atmos = int(has_hdr10(text)), int(has_atmos(text))
    return (int(usable(text)), cached(result, text), res, int(not too_small(kind, res, size)),
            hdr + atmos, hdr, same_group, size_ok(kind, res, size),
            debrid_rank(result, text), size, seeds(result, text))


def usable(text):
    return not is_cam(text) and not is_dv_only(text)


def autoplay_ok(result):
    """Auto-play only starts a usable, cached source."""
    text = _text(result)
    return usable(text) and cached(result, text) >= 1


def playing_group():
    """Release group of the episode playing now (set by the service)."""
    try:
        import xbmcgui
        return release_group(xbmcgui.Window(10000).getProperty(PLAYING_RELEASE_PROPERTY))
    except Exception:
        return ''


def rank(results, mode='', tv_data=None, group=None):
    """Return the sources best-first. Stable: equal scores keep their order."""
    if not results:
        return results
    if group is None:
        group = playing_group() if tv_data else ''
    ordered = sorted(results, key=lambda r: score(r, mode, tv_data, group), reverse=True)
    for item in ordered:
        try:
            setattr(item, 'kpRanked', True)
        except Exception:
            pass
    return ordered


def is_ranked(results):
    return bool(results) and all(getattr(r, 'kpRanked', False) for r in results)
