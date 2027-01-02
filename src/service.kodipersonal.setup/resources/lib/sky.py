# -*- coding: utf-8 -*-
"""What stands in the corners of the screen saver, and how it looks (owner,
2027-01-02: "i want mine to look like this", about Aerial Views for Android TV).
Our own code: what it shows is the same idea, small calm letters in the corners
that change sides, not its source (GPL).

Options, Screen saver, Look says what goes in each corner:
  none  clock  clock+weather  clock,date  date  weather  forecast
  story   what is seen right now; it changes while the view goes on
  place   only where it is
  words   the owner's own; countdown  days to a date          (<profile>/sky.json)
A corner has two rows, drawn by the window that window_xml() writes for the
chosen size, weight and brightness: Kodi cannot change letters by a property."""
import datetime
import json
import os

CORNERS = ('tl', 'tr', 'bl', 'br')
OTHER = {'tl': 'tr', 'tr': 'tl', 'bl': 'br', 'br': 'bl'}
DEFAULTS = {'sky_tl': 'none', 'sky_tr': 'none', 'sky_bl': 'clock+weather', 'sky_br': 'story', 'sky_size': 'normal',
            'sky_weight': 'light', 'sky_bright': '100', 'sky_sides': 'true', 'sky_line': 'false', 'sky_longest': '0',
            'sky_photo': '30', 'sky_dark': 'never', 'sky_online': 'some'}
SIZES = {'small': 32, 'normal': 40, 'large': 52}
WIDE = 1120                 # the width of a row of words
DAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')
FILE = 'special://profile/addon_data/service.kodipersonal.setup/sky.json'
FOLDER = 'special://profile/addon_data/service.kodipersonal.setup/sky/'
NAME = 'kp_sky.xml'
MEDIA = 'special://home/addons/service.kodipersonal.setup/resources/skins/Default/media/kp/'


def look(get):
    """{setting: value}; GET reads one."""
    out = {}
    for key, usual in DEFAULTS.items():
        out[key] = get(key) or usual
    if out['sky_size'] not in SIZES:
        out['sky_size'] = 'normal'
    if out['sky_weight'] not in ('light', 'regular', 'bold'):
        out['sky_weight'] = 'light'
    return out


# ---- the words -----------------------------------------------------------------

def story_at(story, seconds):
    """STORY is {second: words}: those that hold at SECONDS."""
    best = None
    for start, words in (story or {}).items():
        try:
            start = float(start)
        except (TypeError, ValueError):
            continue
        if start <= max(seconds, 0) and (best is None or start >= best[0]):
            best = (start, words)
    return str(best[1]).replace(u'\xa0', ' ').strip() if best else ''


def day(now):
    return '{} {} {}'.format(DAYS[now.weekday()], now.day, MONTHS[now.month - 1])


def countdown(kept, today):
    """'12 days to Stockholm', 'Stockholm is tomorrow'; '' without one or after it."""
    try:
        then = datetime.date(*[int(n) for n in str(kept.get('date')).split('-')])
    except (TypeError, ValueError):
        return ''
    left, name = (then - today).days, str(kept.get('name') or '').strip()
    if left < 0:
        return ''
    if left == 0:
        return '{} is today'.format(name) if name else 'Today'
    if left == 1:
        return '{} is tomorrow'.format(name) if name else 'Tomorrow'
    return '{} days to {}'.format(left, name) if name else '{} days left'.format(left)


def wrap(text, width):
    """One or two rows of at most WIDTH letters, cut at a word; about even."""
    text = ' '.join(str(text or '').split())
    if len(text) <= width:
        return [text] if text else []
    words, rows = text.split(' '), ['']
    half = max(len(text) // 2 + 4, len(text) - width)
    for word in words:
        longer = (rows[-1] + ' ' + word).strip()
        if len(longer) > (min(width, half) if len(rows) == 1 else width) and rows[-1]:
            if len(rows) == 2:
                rows[-1] = rows[-1][:width - 1].rstrip(' ,.;') + u'\u2026'
                break
            rows.append(word)
        else:
            rows[-1] = longer
    return rows


def corner(value, know, letters, bottom):
    """The two rows of a corner: {'clock', 'weather', 'text', 'soft'}. Words alone may
    take both. SOFT: they change while the view goes on, and fade."""
    rows, parts = [], [p for p in str(value or '').split(',') if p and p != 'none'][:2]
    for part in parts:
        row = {'clock': '', 'weather': '', 'text': '', 'soft': ''}
        if part.startswith('clock'):
            row['clock'] = '1'
            if part == 'clock+weather':
                row['weather'] = know.get('weather') or ''
        elif part == 'weather':
            row['weather'] = know.get('weather') or ''
        else:
            words = know.get('story') or know.get('place') or '' if part == 'story' else know.get(part) or ''
            split = wrap(words, letters)
            if len(split) > 1 and len(parts) > 1:
                split = [split[0].rstrip(' ,.;') + u'\u2026']
            for words in split:
                rows.append({'clock': '', 'weather': '', 'text': words, 'soft': '1' if part == 'story' else ''})
            continue
        if row['clock'] or row['weather']:
            rows.append(row)
    empty = {'clock': '', 'weather': '', 'text': '', 'soft': ''}
    rows = rows[:2]
    return [empty] * (2 - len(rows)) + rows if bottom else rows + [empty] * (2 - len(rows))


def properties(chosen, know, turned):
    """{window property: value} for every corner; TURNED: left and right change places."""
    letters, out = int(WIDE / (SIZES[chosen['sky_size']] * .5)), {}
    for name in CORNERS:
        at = OTHER[name] if turned else name
        for n, row in enumerate(corner(chosen['sky_' + name], know, letters, name[0] == 'b')):
            for key, value in row.items():
                out['{}{}.{}'.format(at, n, key)] = value
    return out


# ---- the owner's own words and date ---------------------------------------------

def load():
    import xbmcvfs
    try:
        with open(xbmcvfs.translatePath(FILE), 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(**more):
    import xbmcvfs
    from resources.lib import files
    path = xbmcvfs.translatePath(FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    files.write(path, json.dumps(dict(load(), **more)))


def ask(value):
    """After a corner was given WORDS or the countdown: what it says."""
    import xbmcgui
    kept = load()
    if value == 'words':
        words = xbmcgui.Dialog().input('Your words', str(kept.get('words') or '')).strip()
        if words:
            save(words=words[:120])
    elif value == 'countdown':
        date = xbmcgui.Dialog().input('The day', type=xbmcgui.INPUT_DATE).replace(' ', '')
        try:
            d, m, y = [int(n) for n in date.split('/')]
            datetime.date(y, m, d)
        except ValueError:
            return
        save(countdown={'date': '{}-{}-{}'.format(y, m, d), 'name': xbmcgui.Dialog().input(
            'What happens then', str((kept.get('countdown') or {}).get('name') or '')).strip()[:60]})


def knowledge(weather):
    """What the corners can say besides the view. WEATHER(name): Kodi's weather page."""
    now, kept = datetime.datetime.now(), load()
    warm = weather('Current.Temperature')
    days = ['{} {}\u00b0 {}\u00b0'.format(weather('Day{}.Title'.format(n))[:3], weather('Day{}.HighTemp'.format(n)), weather('Day{}.LowTemp'.format(n)))
            for n in (1, 2, 3) if weather('Day{}.HighTemp'.format(n))]
    return {'weather': warm + u'\u00b0' if warm else '', 'forecast': '    '.join(days), 'date': day(now),
            'words': str(kept.get('words') or ''), 'countdown': countdown(kept.get('countdown') or {}, now.date())}


# ---- the window -------------------------------------------------------------------

def window_xml(chosen):
    size = SIZES[chosen['sky_size']]
    font, step = 'kp_sky_{}_{}'.format(chosen['sky_size'], chosen['sky_weight']), int(size * 1.3)
    icon = int(size * 1.15)
    used = {name for name in CORNERS if chosen['sky_' + name] != 'none'}
    if chosen['sky_sides'] == 'true':
        used |= {OTHER[name] for name in used}
    words = '<font>{}</font><textcolor>F2FFFFFF</textcolor><shadowcolor>80000000</shadowcolor><aligny>center</aligny>'.format(font)

    def row(name, n):
        top = 52 + n * step if name[0] == 't' else 1080 - 52 - (2 - n) * step
        key = 'Window.Property({}{}.%s)'.format(name, n)
        sky = '!String.IsEmpty({}) + !String.IsEmpty(Window(weather).Property(Current.FanartCode))'.format(key % 'weather')
        return """
            <control type="grouplist"><left>{left}</left><top>{top}</top><width>{width}</width><height>{step}</height>
                <orientation>horizontal</orientation><align>{align}</align><itemgap>0</itemgap>
                <control type="label"><width>auto</width><height>{step}</height>{words}<label>$INFO[System.Time]</label><visible>!String.IsEmpty({clock})</visible></control>
                <control type="group"><width>{gap}</width><height>{step}</height><visible>!String.IsEmpty({clock}) + {sky}</visible></control>
                <control type="group"><width>{wide}</width><height>{step}</height><visible>{sky}</visible>
                    <control type="image"><top>{up}</top><width>{icon}</width><height>{icon}</height><aspectratio>keep</aspectratio><texture colordiffuse="F2FFFFFF">$VAR[KP_Weather_Icon]</texture></control></control>
                <control type="label"><width>auto</width><height>{step}</height>{words}<label>$INFO[{weather}]</label><visible>!String.IsEmpty({weather})</visible></control>
                <control type="label"><width max="{width}">auto</width><height>{step}</height>{words}<label>$INFO[{text}]</label>
                    <visible>!String.IsEmpty({text}) + [String.IsEmpty({soft}) | String.IsEmpty(Window.Property(hush))]</visible>
                    <animation effect="fade" start="0" end="100" time="600">Visible</animation><animation effect="fade" start="100" end="0" time="600">Hidden</animation></control>
            </control>""".format(left=64 if name[1] == 'l' else 1920 - 64 - WIDE, top=top, width=WIDE, step=step, words=words, gap=int(size * .8),
                                 align='left' if name[1] == 'l' else 'right', wide=icon + 12, icon=icon, up=(step - icon) // 2, sky=sky,
                                 clock=key % 'clock', weather=key % 'weather', text=key % 'text', soft=key % 'soft')
    fade = '<visible>String.IsEmpty(Window.Property(veil))</visible><animation effect="fade" time="600">VisibleChange</animation>'
    shade = ''.join("""
        <control type="image"><top>{}</top><width>1920</width><height>340</height><texture{} colordiffuse="99FFFFFF">{}shade_bottom.png</texture>{}</control>""".format(
            740 if side == 'b' else 0, '' if side == 'b' else ' flipy="true"', MEDIA, fade) for side in 'tb' if any(u[0] == side for u in used))
    dim = {'100': '', '80': '33', '60': '66', '40': '99'}.get(chosen['sky_bright'], '')
    return """<?xml version="1.0" encoding="UTF-8"?>
<!-- Written by resources/lib/sky.py for the look that was chosen. -->
<window>
    <animation effect="fade" start="0" end="100" time="900">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="250">WindowClose</animation>
    <controls>
        <control type="image"><width>1920</width><height>1080</height><texture colordiffuse="FF000000">{white}</texture></control>
        <control type="videowindow"><width>1920</width><height>1080</height><visible>String.IsEmpty(Window.Property(photo))</visible></control>
        <control type="image"><width>1920</width><height>1080</height><aspectratio>scale</aspectratio><texture background="true">$INFO[Window.Property(photo.fill)]</texture><visible>!String.IsEmpty(Window.Property(photo.fill))</visible></control>
        <control type="image"><width>1920</width><height>1080</height><aspectratio>keep</aspectratio><texture background="true">$INFO[Window.Property(photo.fit)]</texture><visible>!String.IsEmpty(Window.Property(photo.fit))</visible></control>{dim}{shade}
        <control type="group">{fade}{rows}
        </control>{line}
        <control type="image"><width>1920</width><height>1080</height><texture colordiffuse="FF000000">{white}</texture>
            <visible>!String.IsEmpty(Window.Property(veil))</visible>
            <animation effect="fade" start="0" end="100" time="800" tween="sine" easing="inout">Visible</animation>
            <animation effect="fade" start="100" end="0" time="1200" tween="sine" easing="inout">Hidden</animation></control>
        <control type="group">
            <visible>!String.IsEmpty(Window.Property(rest))</visible><animation effect="fade" time="1600">VisibleChange</animation>{rest}
        </control>
    </controls>
</window>
""".format(white=MEDIA + 'white.png', shade=shade, fade=fade, rows=''.join(row(c, n) for c in CORNERS if c in used for n in (0, 1)),
           dim='' if not dim else '\n        <control type="image"><width>1920</width><height>1080</height><texture colordiffuse="{}000000">{}white.png</texture></control>'.format(dim, MEDIA),
           line='' if chosen['sky_line'] != 'true' else """
        <control type="progress"><top>1076</top><width>1920</width><height>4</height>{}<info>Player.Progress</info>
            <texturebg colordiffuse="26FFFFFF">{}white.png</texturebg><midtexture colordiffuse="B3FFFFFF">{}white.png</midtexture><lefttexture></lefttexture><righttexture></righttexture><overlaytexture></overlaytexture></control>""".format(
               fade.replace('veil))', 'veil)) + String.IsEmpty(Window.Property(photo))'), MEDIA, MEDIA),
           rest=''.join("""
            <control type="label"><left>64</left><top>{}</top><width>1792</width><height>{}</height><align>{}</align><aligny>center</aligny>
                <font>{}</font><textcolor>59FFFFFF</textcolor><label>$INFO[System.Time]</label><visible>String.IsEqual(Window.Property(side),{})</visible></control>""".format(
                    1080 - 52 - step, step, align, font, side) for side, align in ((0, 'right'), (1, 'left'))))


def written(chosen):
    """The folder Kodi is given, with the window for this look in it."""
    import xbmcvfs
    folder = xbmcvfs.translatePath(FOLDER)
    path, text = os.path.join(folder, 'resources', 'skins', 'Default', '1080i', NAME), window_xml(chosen)
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            if fh.read() == text:
                return folder
    except (OSError, ValueError):
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)
    return folder
