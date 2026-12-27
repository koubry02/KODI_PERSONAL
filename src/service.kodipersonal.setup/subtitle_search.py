# -*- coding: utf-8 -*-
# KODI_PERSONAL build: look for subtitles online while the film plays (owner,
# 2026-12-23). Kodi's own search opens a big window and pauses the film, and
# stays there when nothing is found.
#
# RunScript(.../subtitle_search.py, <English language name>[, better]), started by
# SubtitlesAuto when the video has no subtitles in the chosen language, or, with
# "better", only ones our look cannot be put on (pictures, or a style of their
# own): those stay on until a plain text is found, and nothing is said when none
# is. What is downloaded loses its own colours, sizes and places first. It runs
# on its own, so a slow site never holds up the rest of the build. It asks
# a4kSubtitles through that add-on's own interface, the way its background
# search does, so no window of theirs opens either.
import os
import re
import sys

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

A4K = 'service.subtitles.a4ksubtitles'
TRIES = 3               # files to try before giving up


def log(text, level=xbmc.LOGINFO):
    xbmc.log('[KODIPERSONAL] Subtitle search: ' + text, level)


def playing():
    try:
        player = xbmc.Player()
        return player.getPlayingFile() if player.isPlayingVideo() else ''
    except Exception:
        return ''


def chosen():
    import json
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue',
            'params': {'setting': 'locale.subtitlelanguage'}})))['result']['value']
    except Exception:
        return ''


def _srt_time(text):
    hours, minutes, seconds = text.strip().split(':')
    return '{:02d}:{:02d}:{:06.3f}'.format(int(hours), int(minutes), float(seconds)).replace('.', ',')


def plain(text):
    """A subtitle file as plain SubRip: the words, italics, and lines that stand
    at the top; no colours, sizes, letters or drawings of its own."""
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    if re.search(r'^\[V4\+? Styles\]|^Dialogue:', text, re.M | re.I):
        lines, fields = [], ['layer', 'start', 'end', 'style', 'name', 'l', 'r', 'v', 'effect', 'text']
        events = text[text.lower().find('[events]'):] if '[events]' in text.lower() else text
        for line in events.split('\n'):
            kind, _, rest = line.partition(':')
            if kind.strip().lower() == 'format':
                fields = [f.strip().lower() for f in rest.split(',')]
            elif kind.strip().lower() == 'dialogue':
                row = dict(zip(fields, rest.split(',', len(fields) - 1)))
                words = row.get('text', '')
                if re.search(r'\{[^}]*\\p[1-9]', words):     # a drawing
                    continue
                words = re.sub(r'\{[^}]*\\i1[^}]*\}', '<i>', re.sub(r'\{[^}]*\\i0?\}', '</i>', words))
                words = words.replace('\\N', '\n').replace('\\n', '\n').replace('\\h', ' ')
                words = re.sub(r'\{[^}]*\}', '', words).strip()
                try:
                    if words:
                        lines.append((_srt_time(row['start']), _srt_time(row['end']), words))
                except (KeyError, ValueError):
                    continue
        lines = sorted(set(lines))
        if not lines:
            return ''
        return ''.join('{}\n{} --> {}\n{}\n\n'.format(i + 1, *line) for i, line in enumerate(lines))
    text = re.sub(r'</?font[^>]*>', '', text, flags=re.I)
    return re.sub(r'\{(?!\\an?\d\})[^}\n]*\\[^}\n]*\}', '', text)


def cleaned(path):
    """PATH without a style of its own; PATH itself when that cannot be done."""
    if os.path.splitext(path)[1].lower() not in ('.srt', '.ass', '.ssa'):
        return path
    try:
        with open(path, 'rb') as fh:
            data = fh.read()
        for coding in ('utf-8-sig', 'utf-16', 'cp1252'):
            if coding == 'utf-16' and data[:2] not in (b'\xff\xfe', b'\xfe\xff'):
                continue
            try:
                text = data.decode(coding)
                break
            except UnicodeDecodeError:
                continue
        else:
            return path             # Arabic, Greek...: Kodi knows better than we do
        if coding == 'cp1252' and not re.search(r'</?font|\{\\|Dialogue:', text):
            return path
        words = plain(text)
        if not words or (words == text and path.lower().endswith('.srt')):
            return path
        out = os.path.splitext(path)[0] + '.srt'
        with open(out, 'w', encoding='utf-8-sig' if coding != 'cp1252' else 'cp1252') as fh:
            fh.write(words)
        return out
    except Exception as exc:
        log('could not clean the style ({!r}).'.format(exc), xbmc.LOGWARNING)
        return path


def find(language):
    """Paths of downloaded subtitles in LANGUAGE, best first."""
    sys.path.insert(0, xbmcvfs.translatePath(xbmcaddon.Addon(A4K).getAddonInfo('path')))
    from a4kSubtitles.api import A4kSubtitlesApi
    api = A4kSubtitlesApi()
    api.core.kodi.notification = lambda *_args, **_kwargs: None     # we say it ourselves
    params = {'action': 'search', 'languages': language, 'preferredlanguage': language}
    left = TRIES
    for search in (getattr(api, 'quick_search', None), api.search):
        if search is None:
            continue
        try:
            rows = [r for r in search(dict(params)) or [] if r and r.get('lang') == language]
        except Exception as exc:
            log('a search failed: {!r}'.format(exc), xbmc.LOGWARNING)
            continue
        log('{} found.'.format(len(rows)))
        for row in rows:
            if left <= 0:
                return
            left -= 1
            try:
                path = api.download(row)
            except Exception as exc:
                log('a download failed: {!r}'.format(exc), xbmc.LOGWARNING)
                continue
            if path:
                yield path


def main(language, better=False):
    home = xbmcgui.Window(10000)
    film = playing()
    if not film or not language:
        return
    if home.getProperty('kodipersonal.subsearch') == film:
        return                              # already looking for this one
    home.setProperty('kodipersonal.subsearch', film)
    try:
        for path in find(language):
            monitor = xbmc.Monitor()
            # Not before the picture moves: while it still loads, a new subtitle
            # can leave the screen black.
            for _ in range(120):
                if playing() != film or xbmc.getInfoLabel('Player.Time') not in ('', '00:00', '00:00:00'):
                    break
                if monitor.waitForAbort(0.5):
                    return
            if playing() != film or chosen() != language:
                log('another video or another choice meanwhile; not used.')
                return
            if better and home.getProperty('kodipersonal.subs_mine') == film:
                log('one was picked by hand meanwhile; not used.')
                return
            home.setProperty('kodipersonal.subs_ours', film)    # not a choice: SubtitlesAuto
            xbmc.Player().setSubtitles(cleaned(path))
            log('{} subtitles are on.'.format(language))
            return
        if playing() == film and chosen() == language and not better:
            log('none in {}.'.format(language))
            xbmcgui.Dialog().notification('Subtitles', 'None in {} for this video'.format(language),
                                          xbmcgui.NOTIFICATION_INFO, 4000, False)
    finally:
        if home.getProperty('kodipersonal.subsearch') == film:
            home.clearProperty('kodipersonal.subsearch')


if __name__ == '__main__':
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else '', 'better' in sys.argv[2:])
    except Exception as exc:
        log('stopped: {!r}'.format(exc), xbmc.LOGERROR)
