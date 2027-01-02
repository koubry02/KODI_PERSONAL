#!/usr/bin/env python3
"""Build the add-on's own windows from one set of design tokens, so every
screen of ours looks the same (docs/design). Writes
src/service.kodipersonal.setup/resources/skins/Default/1080i/kp_*.xml.
Edit TOKENS or the templates here, then run this script; never hand-edit the
generated XML."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', 'src', 'service.kodipersonal.setup',
                   'resources', 'skins', 'Default', '1080i')

TOKENS = {
    'bg': 'FF000000',             # page background, black like Home (glow on top)
    'scrim': 'FF141418',          # the floating sheet over a page or a film
    'panel': '14FFFFFF',          # detail panel and unfocused rows
    'focus_fill': '24FFFFFF',     # focused row fill
    'focus_line': 'EBFFFFFF',     # focused row outline
    'text': 'FFFFFFFF',
    'text2': '99FFFFFF',          # secondary text
    'text3': '66FFFFFF',          # hints
    'ready': 'FF66BB6A', 'todo': 'B3FFFFFF', 'attention': 'FFE8AA28',
    'font_title': 'font_title_midi', 'font_row': 'font_main_bold',
    'font_body': 'font_main', 'font_small': 'font_mini',
    'margin': 80,                 # the same as Home and Kodi's own pages
    # Selected = a white line and a soft light, never a white block (2026-12-23).
    'focus': '<texturefocus border="28">kp/soft_focus.png</texturefocus>',
}


def sheet_hints(top, left):
    """The same on the side sheet. What they say comes with the first row (see
    side_window), and they do not glow: the sheet is gone at once."""
    parts = []
    for i in range(1, 5):
        said = 'Container(200).ListItemAbsolute(0).Property(hint{}.{})'
        parts.append('''
        <control type="group">
            <visible>!String.IsEmpty({key})</visible>
            <left>{x}</left><top>{top}</top>
            <control type="image"><left>3</left><top>3</top><width>34</width><height>34</height>
                <texture>kp/glass_$INFO[{key}].png</texture></control>
            <control type="label"><left>50</left><width>200</width><height>40</height>
                <font>{font_small}</font><textcolor>{text2}</textcolor><aligny>center</aligny>
                <label>$INFO[{label}]</label></control>
        </control>'''.format(x=left + 230 * (i - 1), top=top, key=said.format(i, 'key'), label=said.format(i, 'label'), **TOKENS))
    return ''.join(parts)


def hints_group(top=990, left=None):
    # Button hints from window properties hint1..hint4 ("a|Select"): glyph + label.
    parts = []
    x = TOKENS['margin'] if left is None else left
    for i in range(1, 5):
        parts.append('''
        <control type="group">
            <visible>!String.IsEmpty(Window.Property(hint{i}.key))</visible>
            <left>{x}</left><top>{top}</top>
            <control type="image"><left>-40</left><top>-40</top><width>120</width><height>120</height>
                <texture colordiffuse="DDFFFFFF">kp/hint_glow.png</texture>
                <visible>!String.IsEmpty(Window.Property(hint{i}.pressed))</visible>
                <animation effect="fade" start="0" end="100" time="80">Visible</animation>
                <animation effect="fade" start="100" end="0" time="300">Hidden</animation></control>
            <control type="image"><left>3</left><top>3</top><width>34</width><height>34</height>
                <texture>kp/glass_$INFO[Window.Property(hint{i}.key)].png</texture>
                <animation effect="zoom" start="100" end="115" center="20,20" time="80" condition="!String.IsEmpty(Window.Property(hint{i}.pressed))">Conditional</animation></control>
            <control type="label"><left>50</left><width>200</width><height>40</height>
                <font>{font_small}</font><textcolor>{text2}</textcolor><aligny>center</aligny>
                <label>$INFO[Window.Property(hint{i}.label)]</label>
                <visible>String.IsEmpty(Window.Property(hint{i}.pressed))</visible></control>
            <control type="label"><left>50</left><width>200</width><height>40</height>
                <font>{font_small}</font><textcolor>{text}</textcolor><aligny>center</aligny>
                <label>$INFO[Window.Property(hint{i}.label)]</label>
                <visible>!String.IsEmpty(Window.Property(hint{i}.pressed))</visible></control>
        </control>'''.format(i=i, x=x, top=top, **TOKENS))
        x += 230
    return ''.join(parts)


def glide(cid, pitch):
    """The light of the chosen row travels there from the row before it. While a
    list scrolls the two movements cancel out, so the light stands still; for
    that, scrolltime has the same time and curve."""
    move = ('<animation effect="slide" start="0,{}" end="0,0" time="{}" tween="cubic" easing="out" reversible="false" '
            'condition="Container({}).{}">Focus</animation>')
    return move.format(-pitch, GLIDE, cid, 'OnNext') + move.format(pitch, GLIDE, cid, 'OnPrevious')


GLIDE = 150


def rise(delay, far=26, time=240):
    """Things come up into place, one group a beat after the other."""
    return ('<animation type="WindowOpen"><effect type="fade" start="0" end="100" delay="{0}" time="{2}" />'
            '<effect type="slide" start="0,{1}" end="0,0" delay="{0}" time="{3}" tween="cubic" easing="out" /></animation>').format(
                delay, far, time * 2 // 3, time)


def row_ground(width, high):
    """The row itself, which stays where it is while the light arrives."""
    return '''
                <control type="image"><width>{w}</width><height>{high}</height>
                    <texture border="28" colordiffuse="0EFFFFFF">kp/soft.png</texture></control>'''.format(w=width, high=high)


def row_layout(width, focused, high, cid):
    """One line of a menu, a soft container of its own (2026-12-29: the menus of
    Apple TV and Google Maps, still never a white block). The chosen one is
    lighter, with a line around it."""
    t = TOKENS
    box = '''
                <control type="image"><width>{w}</width><height>{high}</height>
                    <texture border="28" colordiffuse="{fill}">kp/soft.png</texture></control>'''.format(
        w=width, high=high, fill='26FFFFFF' if focused else '0EFFFFFF')
    if focused:
        box = row_ground(width, high) + '''
                <control type="group">{glide}{box}
                <control type="image"><width>{w}</width><height>{high}</height>
                    <texture border="28" colordiffuse="{focus_line}">kp/soft_line.png</texture></control></control>'''.format(
            glide=glide(cid, high + 8), box=box, w=width, high=high, **t)
    return '''{box}
                <control type="image"><left>30</left><top>{y}</top><width>42</width><height>42</height>
                    <texture{tone}>$INFO[ListItem.Property(icon)]</texture></control>
                <control type="image"><right>28</right><top>{ys}</top><width>72</width><height>42</height>
                    <texture>$INFO[ListItem.Property(switch),kp/switch_,.png]</texture>
                    <visible>!String.IsEmpty(ListItem.Property(switch))</visible></control>
{texts}{values}'''.format(
        box=box, texts=row_texts(width, focused, high), y=(high - 42) // 2, ys=(high - 42) // 2,
        tone='' if focused else ' colordiffuse="CCFFFFFF"',
        values=value_labels('ListItem', 'right', 30, 0, 360, high))


def row_texts(width, focused, high):
    # Next to the icon, or from the edge of the row when it has none.
    out = []
    for left, cond in ((100, '!String.IsEmpty(ListItem.Property(icon))'), (34, 'String.IsEmpty(ListItem.Property(icon))')):
        lw = width - left - (300 if width > 900 else 40)
        out.append('''
                <control type="group"><visible>{cond}</visible>
                <control type="label"><left>{x}</left><top>{y1}</top><width>{lw}</width><height>40</height>
                    <font>{font_row}</font><textcolor>{text}</textcolor><label>$INFO[ListItem.Label]</label>
                    <visible>!String.IsEmpty(ListItem.Label2)</visible></control>
                <control type="label"><left>{x}</left><top>0</top><width>{lw}</width><height>{high}</height><aligny>center</aligny>
                    <font>{font_row}</font><textcolor>{text}</textcolor><label>$INFO[ListItem.Label]</label>
                    <visible>String.IsEmpty(ListItem.Label2)</visible></control>
                <control type="label"><left>{x}</left><top>{y2}</top><width>{lw}</width><height>34</height>
                    <font>{font_small}</font><textcolor>{text2}</textcolor><scroll>{scroll}</scroll>
                    <label>$INFO[ListItem.Label2]</label></control></control>'''.format(
            cond=cond, x=left, lw=lw, scroll='true' if focused else 'false', high=high,
            y1=high // 2 - 37, y2=high // 2 + 1, **TOKENS))
    return ''.join(out)


def value_labels(src, align, x, y, w, h):
    # One label per status, coloured by token (textcolor cannot take an infolabel).
    out = []
    for state in ('ready', 'todo', 'attention', ''):
        cond = ('String.IsEqual({s}.Property(status),{st})'.format(s=src, st=state) if state
                else 'String.IsEmpty({s}.Property(status))'.format(s=src))
        colour = TOKENS[state] if state else TOKENS['text2']
        out.append('''
                <control type="label"><{a}>{x}</{a}><top>{y}</top><width>{w}</width><height>{h}</height>
                    <align>{align}</align><aligny>center</aligny><font>{font}</font>
                    <textcolor>{c}</textcolor><label>$INFO[{s}.Property(value)]</label>
                    <visible>{cond} + String.IsEmpty({s}.Property(switch))</visible></control>'''.format(
            a='right' if align == 'right' else 'left', x=x, y=y, w=w, h=h, align=align,
            font=TOKENS['font_body'], c=colour, s=src, cond=cond))
    return ''.join(out)


def list_edges(cid, left, top, width, height, ground, texture='kp/edge.png'):
    """What shows that a list goes on: a soft edge in the colour of the GROUND
    ('' on a page with a glow: the arrow alone, under the row that looks out)."""
    def shade(flip):
        return '''            <control type="image"><left>-20</left><width>{}</width><height>90</height>
                <texture colordiffuse="{}"{}>{}</texture></control>'''.format(width + 40, ground, flip, texture) if ground else ''
    edge = '''
        <control type="group"><visible>Container({cid}).Has{way}</visible>
            <left>{left}</left><top>{y}</top><width>{width}</width><height>90</height>
            <animation effect="fade" start="0" end="100" time="120">Visible</animation>
            <animation effect="fade" start="100" end="0" time="120">Hidden</animation>
{shade}
            <control type="image"><left>{mid}</left><top>{ay}</top><width>40</width><height>40</height>
                <texture colordiffuse="FFFFFFFF">special://skin/extras/icons/chevron-{arrow}.png</texture></control>
        </control>'''
    here = dict(cid=cid, left=left, width=width, mid=width // 2 - 20)
    return (edge.format(way='Next', y=top + height - 82, ay=44 if ground else 82, arrow='down', shade=shade(''), **here)
            + edge.format(way='Previous', y=top - 24, ay=0 if ground else -12, arrow='up', shade=shade(' flipy="true"'), **here))


def list_control(cid, left, top, width, height, high, ground):
    """A list that says so when it goes on: the next row looks out from under a
    soft edge, with an arrow (owner, 2026-12-23: "Ah i have to scroll down! I
    didnt know"). HEIGHT is never a whole number of rows for that reason."""
    pitch = high + 8
    assert height % pitch > pitch // 4, 'no row would look out'
    return '''
        <control type="list" id="{cid}">
            <left>{left}</left><top>{top}</top><width>{width}</width><height>{height}</height>
            <onleft>{cid}</onleft><onright>{cid}</onright>
            <scrolltime tween="cubic" easing="out">{glide}</scrolltime>
            <itemlayout height="{pitch}" width="{width}">{off}
            </itemlayout>
            <focusedlayout height="{pitch}" width="{width}">{on}
            </focusedlayout>
        </control>'''.format(cid=cid, left=left, top=top, width=width, height=height, pitch=pitch, glide=GLIDE,
                             off=row_layout(width, False, high, cid), on=row_layout(width, True, high, cid)) + \
        list_edges(cid, left, top, width, height, ground)


def list_window():
    t = TOKENS
    m = t['margin']
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window>
    <defaultcontrol always="true">100</defaultcontrol>
    <animation effect="fade" start="0" end="100" time="120">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="90">WindowClose</animation>
    <controls>
        <!-- full page: Setup, Options -->
        <control type="group">
            <control type="image"><width>1920</width><height>1080</height>
                <texture colordiffuse="{bg}">kp/white.png</texture></control>
            <control type="image"><width>1920</width><height>1080</height>
                <texture colordiffuse="$INFO[Window(Home).Property(kodipersonal.glow)]">kp/glow.png</texture>
                <visible>!String.IsEmpty(Window(Home).Property(kodipersonal.glow))</visible>
                <animation effect="fade" start="60" end="60" time="0" condition="true">Conditional</animation></control>
            <control type="label">{rise0}<left>{m}</left><top>80</top><width>1100</width><height>80</height>
                <font>{font_title}</font><textcolor>{text}</textcolor>
                <label>$INFO[Window.Property(title)]</label></control>
            <control type="label"><left>{m}</left><top>160</top><width>1100</width><height>40</height>
                <font>{font_body}</font><textcolor>{text2}</textcolor>
                <label>$INFO[Window.Property(subtitle)]</label></control>
            <control type="group">{rise1}{full_list}</control>
            <control type="group">{rise2}
                <left>1290</left><top>230</top>
                <visible>!String.IsEmpty(Container(100).ListItem.Property(detail))</visible>
                <control type="image"><width>550</width><height>720</height>
                    <texture border="48" colordiffuse="{panel}">kp/sheet.png</texture></control>
                <control type="image"><width>550</width><height>720</height>
                    <texture border="48" colordiffuse="1FFFFFFF">kp/sheet_line.png</texture></control>
                <control type="image"><left>40</left><top>44</top><width>64</width><height>64</height>
                    <texture>$INFO[Container(100).ListItem.Property(icon)]</texture></control>
                <control type="label"><left>40</left><top>130</top><width>460</width><height>50</height>
                    <font>{font_row}</font><textcolor>{text}</textcolor>
                    <label>$INFO[Container(100).ListItem.Label]</label></control>
{detail_values}
                <control type="textbox"><left>40</left><top>240</top><width>460</width><height>420</height>
                    <font>{font_body}</font><textcolor>{text2}</textcolor>
                    <label>$INFO[Container(100).ListItem.Property(detail)]</label></control>
            </control>
            {hints}
        </control>
    </controls>
</window>
'''.format(full_list=list_control(100, m, 230, 1180, 740, 90, ''),
           hints=hints_group(), m=m, rise0=rise(0, 18), rise1=rise(30), rise2=rise(80, 34, 280),
           detail_values=value_labels('Container(100).ListItem', 'left', 40, 180, 460, 40), **t)


SHEET_TOP, SHEET_ROW, SHEET_MOST = 294, 90, 1016


def side_window():
    """A floating sheet over what is there: Options, More, the menus over a film.

    Every question to an open window waits for Kodi's next free moment, and over
    a film those are rare: the sheet stood there empty for half a second (owner,
    2027-01-02: "player is very slow"). So it gets everything in one go: the
    rows, and with the first of them the title, the line under it and the button
    hints. Until then only the picture gets darker. The sheet is as high as its
    rows need: one background per number of rows."""
    t = TOKENS
    many = 'Container(200).NumItems'
    sheets, moves = [], []
    for n in range(1, 10):
        high = min(SHEET_MOST, SHEET_TOP + SHEET_ROW * n)
        cond = ('Integer.IsEqual({},{})' if n < 9 else 'Integer.IsGreaterOrEqual({},{})').format(many, n)
        sheets.append('''
            <control type="group"><visible>{cond}</visible>
                <control type="image"><left>1184</left><top>32</top><width>704</width><height>{high}</height>
                    <texture border="48" colordiffuse="{scrim}">kp/sheet.png</texture></control>
                <control type="image"><left>1184</left><top>32</top><width>704</width><height>{high}</height>
                    <texture border="48" colordiffuse="24FFFFFF">kp/sheet_line.png</texture></control></control>'''.format(
            cond=cond, high=high, **t))
        if high != SHEET_MOST:
            moves.append('<animation effect="slide" end="0,{}" time="0" condition="{}">Conditional</animation>'.format(
                high - SHEET_MOST, cond))
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window>
    <animation effect="fade" start="0" end="100" time="90">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="80">WindowClose</animation>
    <controls>
        <control type="image"><width>1920</width><height>1080</height>
            <texture colordiffuse="66000000">kp/white.png</texture></control>
        <control type="group">
            <animation effect="slide" end="760,0" time="0" condition="Integer.IsEqual({many},0)">Conditional</animation>
            <animation type="Conditional" condition="Integer.IsGreater({many},0)" reversible="false"><effect type="slide" start="70,0" end="0,0" time="180" tween="cubic" easing="out" /><effect type="fade" start="0" end="100" time="110" /></animation>
            <animation type="WindowClose"><effect type="slide" start="0,0" end="40,0" time="80" tween="cubic" easing="in" /></animation>{sheets}
            <control type="label"><left>1240</left><top>80</top><width>620</width><height>80</height>
                <font>{font_title}</font><textcolor>{text}</textcolor>
                <label>$INFO[Container(200).ListItemAbsolute(0).Property(sheet.title)]</label></control>
            <control type="label"><left>1240</left><top>160</top><width>620</width><height>40</height>
                <font>{font_body}</font><textcolor>{text2}</textcolor>
                <label>$INFO[Container(200).ListItemAbsolute(0).Property(sheet.subtitle)]</label></control>
            {side_list}
            <control type="group">{moves}{side_hints}</control>
        </control>
    </controls>
</window>
'''.format(many=many, sheets=''.join(sheets), moves=''.join(moves),
           side_list=list_control(200, 1220, 222, 632, 748, 82, t['scrim']),
           side_hints=sheet_hints(984, 1244), **t)


def guide_window():
    """One step of the first setup: what it is for, what to do, and a code that
    opens the right page on the phone (setup_wizard.py)."""
    t = TOKENS
    m = t['margin']
    lines = []
    for i in range(1, 6):
        lines.append('''
            <control type="group"><top>{y}</top><visible>!String.IsEmpty(Window.Property(line{i}))</visible>
                <control type="image"><width>52</width><height>52</height><texture colordiffuse="24FFFFFF">kp/circle.png</texture></control>
                <control type="label"><width>52</width><height>52</height><align>center</align><aligny>center</aligny>
                    <font>{font_row}</font><textcolor>{text}</textcolor><label>$NUMBER[{i}]</label>
                    <visible>String.IsEmpty(Window.Property(mark{i}))</visible></control>
                <control type="image"><left>10</left><top>10</top><width>32</width><height>32</height>
                    <texture>$INFO[Window.Property(mark{i})]</texture></control>
                <control type="textbox"><left>82</left><top>6</top><width>950</width><height>84</height>
                    <font>{font_body}</font><textcolor>E6FFFFFF</textcolor><label>$INFO[Window.Property(line{i})]</label></control>
            </control>'''.format(i=i, y=(i - 1) * 98, **t))
    buttons = []
    for i in range(3):
        buttons.append('''
                <control type="button" id="{bid}">
                    <width>380</width><height>78</height>
                    <font>{font_row}</font><textcolor>{text}</textcolor>
                    <align>center</align><aligny>center</aligny>
                    <texturefocus border="28">kp/soft_focus.png</texturefocus><focusedcolor>{text}</focusedcolor>
                    <texturenofocus border="28" colordiffuse="1FFFFFFF">kp/soft.png</texturenofocus>
                    <label>$INFO[Window.Property(button{i})]</label>
                    <visible allowhiddenfocus="true">!String.IsEmpty(Window.Property(button{i}))</visible>
                </control>'''.format(bid=300 + i, i=i, **t))
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window>
    <defaultcontrol always="true">300</defaultcontrol>
    <animation effect="fade" start="0" end="100" time="140">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="90">WindowClose</animation>
    <controls>
        <control type="image"><width>1920</width><height>1080</height>
            <texture colordiffuse="{bg}">kp/white.png</texture></control>
        <control type="image"><width>1920</width><height>1080</height>
            <texture colordiffuse="FF2A3352">kp/glow.png</texture>
            <animation effect="fade" start="70" end="70" time="0" condition="true">Conditional</animation></control>
        <control type="group"><left>{m}</left><top>84</top>
            {rise0}
            <control type="image"><top>4</top><width>56</width><height>56</height>
                <texture>$INFO[Window.Property(icon)]</texture></control>
            <control type="label"><left>80</left><width>950</width><height>64</height><aligny>center</aligny>
                <font>{font_small}</font><textcolor>{text2}</textcolor>
                <label>$INFO[Window.Property(kicker)]</label></control>
            <control type="label"><top>84</top><width>1060</width><height>84</height>
                <font>{font_title}</font><textcolor>{text}</textcolor>
                <label>$INFO[Window.Property(title)]</label></control>
            <control type="textbox"><top>172</top><width>1040</width><height>88</height>
                <font>{font_body}</font><textcolor>{text2}</textcolor>
                <label>$INFO[Window.Property(text)]</label></control>
            <control type="group">{rise1}<top>276</top>{lines}
            </control>
        </control>
        <control type="group"><left>1290</left><top>190</top>
            <visible>!String.IsEmpty(Window.Property(code))</visible>
            <animation type="Visible"><effect type="fade" start="0" end="100" time="200" /><effect type="zoom" start="94" end="100" center="1565,490" time="280" tween="cubic" easing="out" /></animation>
            <control type="image"><width>550</width><height>600</height>
                <texture border="48" colordiffuse="{panel}">kp/sheet.png</texture></control>
            <control type="image"><width>550</width><height>600</height>
                <texture border="48" colordiffuse="1FFFFFFF">kp/sheet_line.png</texture></control>
            <control type="image"><left>75</left><top>56</top><width>400</width><height>400</height>
                <aspectratio>keep</aspectratio><texture>$INFO[Window.Property(code)]</texture></control>
            <control type="label"><left>20</left><top>480</top><width>510</width><height>40</height><align>center</align>
                <font>{font_small}</font><textcolor>{text2}</textcolor>
                <label>$INFO[Window.Property(code_text)]</label></control>
            <control type="label"><left>20</left><top>522</top><width>510</width><height>44</height><align>center</align>
                <font>{font_row}</font><textcolor>{text}</textcolor>
                <label>$INFO[Window.Property(code_place)]</label></control>
        </control>
        <control type="grouplist" id="390"><left>{m}</left><top>876</top><width>1180</width><height>80</height>
            <orientation>horizontal</orientation><itemgap>16</itemgap>{buttons}
        </control>
        {hints}
    </controls>
</window>
'''.format(lines=''.join(lines), buttons=''.join(buttons), hints=hints_group(1000), m=m, rise0=rise(0, 22), rise1=rise(50), **t)


def card_window():
    t = TOKENS
    m = t['margin']
    buttons = []
    for i in range(3):
        buttons.append('''
                <control type="button" id="{bid}">
                    <width>300</width><height>72</height>
                    <font>{font_row}</font><textcolor>{text}</textcolor>
                    <align>center</align><aligny>center</aligny>
                    {focus}<focusedcolor>{text}</focusedcolor>
                    <texturenofocus border="28" colordiffuse="1FFFFFFF">kp/soft.png</texturenofocus>
                    <label>$INFO[Window.Property(button{i})]</label>
                    <visible allowhiddenfocus="true">!String.IsEmpty(Window.Property(button{i}))</visible>
                </control>'''.format(bid=300 + i, i=i, **t))
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window>
    <defaultcontrol always="true">300</defaultcontrol>
    <animation effect="fade" start="0" end="100" time="120">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="90">WindowClose</animation>
    <controls>
        <control type="image"><width>1920</width><height>1080</height>
            <texture colordiffuse="{bg}">kp/white.png</texture></control>
        <control type="image"><width>1920</width><height>1080</height>
            <texture background="true">$INFO[Window.Property(fanart)]</texture>
            <animation effect="fade" start="100" end="25" time="0" condition="true">Conditional</animation></control>
        <control type="image"><width>1920</width><height>1080</height>
            <texture colordiffuse="$INFO[Window.Property(glow)]">kp/glow.png</texture>
            <visible>!String.IsEmpty(Window.Property(glow))</visible></control>
        <control type="image"><left>{m}</left><top>170</top><width>440</width><height>660</height>
            <aspectratio>keep</aspectratio>
            <animation effect="zoom" start="93" end="100" center="auto" time="340" tween="cubic" easing="out">WindowOpen</animation>
            <texture background="true">$INFO[Window.Property(poster)]</texture></control>
        <control type="group"><left>640</left><top>170</top>
            {rise1}
            <animation effect="slide" end="-560,0" time="0" condition="String.IsEmpty(Window.Property(poster))">Conditional</animation>
            <control type="label"><width>1170</width><height>40</height>
                <font>{font_small}</font><textcolor>{text2}</textcolor>
                <label>$INFO[Window.Property(kicker)]</label></control>
            <control type="label"><top>44</top><width>1170</width><height>90</height>
                <font>{font_title}</font><textcolor>{text}</textcolor>
                <label>$INFO[Window.Property(title)]</label></control>
            <control type="label"><top>140</top><width>1170</width><height>44</height>
                <font>{font_body}</font><textcolor>{text}</textcolor>
                <label>$INFO[Window.Property(meta)]</label></control>
            <control type="textbox"><top>210</top><width>1100</width><height>300</height>
                <font>{font_body}</font><textcolor>{text2}</textcolor>
                <label>$INFO[Window.Property(text)]</label></control>
            <control type="grouplist" id="390"><top>560</top><width>1170</width><height>80</height>
                <orientation>horizontal</orientation><itemgap>16</itemgap>{buttons}
            </control>
        </control>
        {hints}
    </controls>
</window>
'''.format(buttons=''.join(buttons), hints=hints_group(), m=m, rise1=rise(40, 30, 280), **t)


def screen_off_window():
    # Black (OLED safe) with a faint clock and title that drift slowly, so
    # nothing stays on one spot. Any button closes it (ui.screen_off).
    t = TOKENS
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window>
    <animation effect="fade" start="0" end="100" time="600">WindowOpen</animation>
    <controls>
        <control type="image"><width>1920</width><height>1080</height>
            <texture colordiffuse="FF000000">kp/white.png</texture></control>
        <control type="group">
            <left>660</left><top>420</top><width>600</width><height>240</height>
            <animation effect="slide" start="-420,-300" end="420,300" time="240000" pulse="true" condition="true">Conditional</animation>
            <control type="label"><width>600</width><height>120</height><align>center</align>
                <font>{font_title}</font><textcolor>33FFFFFF</textcolor>
                <label>$INFO[System.Time]</label></control>
            <control type="label"><top>130</top><width>600</width><height>40</height><align>center</align>
                <font>{font_small}</font><textcolor>26FFFFFF</textcolor>
                <label>$INFO[Window.Property(title)]</label></control>
        </control>
    </controls>
</window>
'''.format(**t)


def screensaver_window():
    """Two pictures that take turns (screensaver.py), a name and a clock that
    change sides, so nothing stays in one place on the TV."""
    def layer(key):
        return """
        <control type="image"><width>1920</width><height>1080</height><aspectratio>scale</aspectratio>
            <texture background="true" colordiffuse="66FFFFFF">$INFO[Window.Property(%s)]</texture>
            <animation effect="zoom" start="100" end="107" center="960,540" time="26000" reversible="false" condition="!String.IsEmpty(Window.Property(%s.move))">Conditional</animation>
            <animation effect="fade" start="100" end="0" time="2400" tween="sine" easing="inout" condition="!String.IsEqual(Window.Property(on),%s)">Conditional</animation></control>""" % (key, key, key)

    def side(number, name_x, name_align, clock_x, clock_align):
        return """
        <control type="group">
            <visible>String.IsEqual(Window.Property(side),%s)</visible>
            <animation effect="fade" time="1600" tween="sine" easing="inout">VisibleChange</animation>
            <control type="image"><left>%d</left><top>850</top><width>520</width><height>130</height>
                <aspectratio align="%s" aligny="bottom">keep</aspectratio><fadetime>600</fadetime>
                <texture background="true" colordiffuse="99FFFFFF">$INFO[Window.Property(logo%s)]</texture></control>
            <control type="label"><left>%d</left><top>900</top><width>1100</width><height>80</height>
                <align>%s</align><aligny>center</aligny><font>font_title_midi</font><textcolor>99FFFFFF</textcolor>
                <label>$INFO[Window.Property(title%s)]</label></control>
            <control type="label"><left>%d</left><top>900</top><width>400</width><height>80</height>
                <align>%s</align><aligny>center</aligny><font>font_title_midi</font><textcolor>59FFFFFF</textcolor>
                <label>$INFO[System.Time]</label></control>
        </control>""" % (number, name_x if name_align == 'left' else 1320, name_align, number,
                         name_x if name_align == 'left' else 740, name_align, number, clock_x, clock_align)
    return HEAD + """
<window>
    <animation effect="fade" start="0" end="100" time="900">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="250">WindowClose</animation>
    <controls>
        <control type="image"><width>1920</width><height>1080</height>
            <texture colordiffuse="FF000000">kp/white.png</texture></control>""" + layer('a') + layer('b') + \
        side('0', 80, 'left', 1440, 'right') + side('1', 0, 'right', 80, 'left') + """
    </controls>
</window>
"""


def aerial_window():
    """A view from the air, where it is and the clock (screensaver.py, aerials.py).
    "veil" is black: it is there while one view goes and the next one comes, and the
    words change sides behind it."""
    def words(number, x, align):
        other, edge = (1040, 'right') if align == 'left' else (80, 'left')
        return """
            <control type="group">
                <visible>String.IsEqual(Window.Property(side),%s)</visible>
                <control type="label"><left>%d</left><top>930</top><width>940</width><height>70</height><align>%s</align><aligny>center</aligny>
                    <font>font_main_bold</font><textcolor>E6FFFFFF</textcolor><shadowcolor>99000000</shadowcolor><label>$INFO[Window.Property(name)]</label></control>
                <control type="grouplist"><left>%d</left><top>930</top><width>800</width><height>70</height><orientation>horizontal</orientation><align>%s</align><itemgap>0</itemgap>
                    <control type="group"><width>58</width><height>70</height><visible>!String.IsEmpty(Window(weather).Property(Current.Temperature)) + !String.IsEmpty(Window(weather).Property(Current.FanartCode))</visible>
                        <control type="image"><left>0</left><top>12</top><width>46</width><height>46</height><aspectratio>keep</aspectratio><texture colordiffuse="E6FFFFFF">$VAR[KP_Weather_Icon]</texture></control></control>
                    <control type="label"><width>auto</width><height>70</height><aligny>center</aligny><visible>!String.IsEmpty(Window(weather).Property(Current.Temperature)) + !String.IsEmpty(Window(weather).Property(Current.FanartCode))</visible>
                        <font>font_main_bold</font><textcolor>E6FFFFFF</textcolor><shadowcolor>99000000</shadowcolor><label>$INFO[Window(weather).Property(Current.Temperature),,°]</label></control>
                    <control type="group"><width>40</width><height>70</height><visible>!String.IsEmpty(Window(weather).Property(Current.Temperature)) + !String.IsEmpty(Window(weather).Property(Current.FanartCode))</visible></control>
                    <control type="label"><width>auto</width><height>70</height><aligny>center</aligny>
                        <font>font_title_midi</font><textcolor>E6FFFFFF</textcolor><shadowcolor>99000000</shadowcolor><label>$INFO[System.Time]</label></control>
                </control>
            </control>""" % (number, x, align, other, edge)
    return HEAD + """
<window>
    <animation effect="fade" start="0" end="100" time="900">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="250">WindowClose</animation>
    <controls>
        <control type="image"><width>1920</width><height>1080</height><texture colordiffuse="FF000000">kp/white.png</texture></control>
        <control type="videowindow"><width>1920</width><height>1080</height></control>
        <control type="image"><top>780</top><width>1920</width><height>300</height><texture colordiffuse="80FFFFFF">kp/shade_bottom.png</texture>
            <visible>String.IsEmpty(Window.Property(veil))</visible><animation effect="fade" time="900">VisibleChange</animation></control>
        <control type="group">
            <visible>String.IsEmpty(Window.Property(veil))</visible><animation effect="fade" time="900">VisibleChange</animation>""" + \
        words('0', 80, 'left') + words('1', 900, 'right') + """
        </control>
        <control type="image"><width>1920</width><height>1080</height><texture colordiffuse="FF000000">kp/white.png</texture>
            <visible>!String.IsEmpty(Window.Property(veil))</visible>
            <animation effect="fade" start="0" end="100" time="900" tween="sine" easing="inout">Visible</animation>
            <animation effect="fade" start="100" end="0" time="1600" tween="sine" easing="inout">Hidden</animation></control>
        <control type="group">
            <visible>!String.IsEmpty(Window.Property(rest))</visible><animation effect="fade" time="1600">VisibleChange</animation>
            <control type="label"><left>80</left><top>930</top><width>1760</width><height>70</height><align>left</align><aligny>center</aligny>
                <font>font_title_midi</font><textcolor>59FFFFFF</textcolor><label>$INFO[System.Time]</label><visible>String.IsEqual(Window.Property(side),1)</visible></control>
            <control type="label"><left>80</left><top>930</top><width>1760</width><height>70</height><align>right</align><aligny>center</aligny>
                <font>font_title_midi</font><textcolor>59FFFFFF</textcolor><label>$INFO[System.Time]</label><visible>String.IsEqual(Window.Property(side),0)</visible></control>
        </control>
    </controls>
</window>
"""


def waiting_body(fanart, logo, title, texture, extra='', name=''):
    """The film's own picture, dimmed for a dark room, and its logo breathing
    in the middle (owner, 2026-12-23: like Stremio, never bright)."""
    return '''<control type="group">@EXTRA@
            <control type="image"><width>1920</width><height>1080</height>
                <texture colordiffuse="FF000000">@MEDIA@</texture></control>
            <control type="image"><width>1920</width><height>1080</height>
                <aspectratio>scale</aspectratio><fadetime>250</fadetime>
                <texture background="true" colordiffuse="4DFFFFFF">@FAN@</texture>
                <animation effect="zoom" start="104" end="100" center="960,540" time="6000" tween="sine" easing="out">WindowOpen</animation></control>
            <control type="group">
                <animation effect="fade" start="100" end="45" time="1100" tween="sine" easing="inout" pulse="true" condition="true">Conditional</animation>
                <control type="image"><left>640</left><top>420</top><width>640</width><height>240</height>
                    <aspectratio align="center" aligny="center">keep</aspectratio>
                    <texture background="true" colordiffuse="D9FFFFFF">$INFO[@LOGO@]</texture></control>
                <control type="label"><left>260</left><top>490</top><width>1400</width><height>100</height><align>center</align><aligny>center</aligny>
                    <font>font_title_midi</font><textcolor>D9FFFFFF</textcolor>
                    <label>@TITLE@</label>
                    <visible>String.IsEmpty(@LOGO@)@NONAME@</visible></control>@NAME@
            </control>
            <control type="image"><left>924</left><top>730</top><width>72</width><height>72</height>
                <texture>special://home/addons/service.kodipersonal.setup/resources/branding/moon.apng</texture></control>
        </control>'''.replace('@FAN@', '$INFO[%s]' % fanart).replace('@LOGO@', logo).replace(
        '@TITLE@', title).replace('@MEDIA@', texture).replace('@EXTRA@', extra).replace(
        '@NONAME@', ' + String.IsEmpty(%s)' % name if name else '').replace('@NAME@', '''
                <control type="label"><left>260</left><top>490</top><width>1400</width><height>100</height><align>center</align><aligny>center</aligny>
                    <font>font_title_midi</font><textcolor>D9FFFFFF</textcolor>
                    <label>$INFO[%s]</label>
                    <visible>String.IsEmpty(%s)</visible></control>''' % (name, logo) if name else '')


def starting_window():
    # Covers the time from Play to the first frame, so Home never flashes in
    # between (owner, 2026-12-01). Opened and closed by tickers.PlayStartCover.
    home = 'Window(Home).Property(kodipersonal.%s)'
    dark = '<visible>String.IsEmpty(' + home % 'cover_clear' + ')</visible>'
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window>
    <animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="300">WindowClose</animation>
    <controls>
        <!-- choosing another source: the film stays in sight -->
        <control type="group"><visible>!String.IsEmpty(''' + home % 'cover_clear' + ''') + !Window.IsVisible(source_select.xml)</visible>
            <centerleft>50%</centerleft><top>900</top><width>520</width><height>88</height>
            <control type="image"><width>520</width><height>88</height><texture border="24" colordiffuse="E617171B">kp/round.png</texture></control>
            <control type="label"><width>520</width><height>88</height><align>center</align><aligny>center</aligny>
                <animation effect="fade" start="100" end="45" time="1100" tween="sine" easing="inout" pulse="true" condition="true">Conditional</animation>
                <font>font_main_bold</font><textcolor>FFFFFFFF</textcolor><label>Looking for sources</label></control>
        </control>
        ''' + waiting_body(home % 'starting_fanart', home % 'starting_logo',
                         '$INFO[' + home % 'starting_title' + ']', 'kp/white.png', dark, home % 'starting_name') + '''
        <control type="label">''' + dark + '''<left>0</left><top>960</top><width>1920</width><height>40</height><align>center</align><aligny>center</aligny>
            <font>font_mini</font><textcolor>80FFFFFF</textcolor>
            <animation effect="fade" start="0" end="100" delay="9000" time="600">WindowOpen</animation>
            <label>Still looking. B to stop</label></control>
        <!-- the TV changes to HDR: plain black until its picture is steady -->
        <control type="image"><visible>!String.IsEmpty(''' + home % 'cover_calm' + ''')</visible>
            <animation effect="fade" start="0" end="100" time="350" tween="sine">Visible</animation>
            <width>1920</width><height>1080</height><texture colordiffuse="FF000000">kp/white.png</texture></control>
    </controls>
</window>
'''


def jacktook_window(status):
    # Jacktook's own waiting screens. While ours is up they are see-through.
    extra = ('\n            <visible>!String.IsEqual(Window(Home).Property(kodipersonal.cover_up),1)</visible>')
    ids = '''
        <control type="label" id="13001"><left>-2000</left><width>10</width><height>10</height><label></label></control>
        <control type="progress" id="13002"><left>-2000</left><width>10</width><height>10</height></control>
        <control type="button" id="13004"><left>-2000</left><width>10</width><height>10</height><label></label></control>
        <control type="button" id="13009"><left>-2000</left><width>10</width><height>10</height><label></label></control>''' if status else ''
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- KODIPERSONAL waiting screen. Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window type="dialog"''' + (' id="13000"' if status else '') + '''>
    <coordinates><left>0</left><top>0</top><width>1920</width><height>1080</height></coordinates>
''' + ('    <defaultcontrol always="true">13009</defaultcontrol>\n' if status else '') + '''    <animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="300">WindowClose</animation>
    <controls>
        ''' + waiting_body('Window.Property(info.fanart)', 'Window.Property(info.clearlogo)', '$INFO[Window(Home).Property(kodipersonal.starting_title)]',
                         'white.png', extra) + ids + '''
    </controls>
</window>
'''


# ---- the source add-on's windows a viewer meets (looks pass, 2026-12-23) -----
# Same control ids and properties as its own files; only the drawing is ours.

KP = 'special://home/addons/service.kodipersonal.setup/resources/skins/Default/media/kp/'
HEAD = """<?xml version="1.0" encoding="UTF-8"?>
<!-- KODIPERSONAL look. Generated by _tools/ui/build_windows.py: do not edit by hand. -->
"""
OPEN_CLOSE = """    <animation effect="fade" start="0" end="100" time="150">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="120">WindowClose</animation>
"""


def box(w, h, fill, line='1FFFFFFF'):
    return ('<control type="image"><width>{w}</width><height>{h}</height><texture border="24" colordiffuse="{f}">{k}round.png</texture></control>'
            '<control type="image"><width>{w}</width><height>{h}</height><texture border="24" colordiffuse="{l}">{k}round_line.png</texture></control>'
            ).format(w=w, h=h, f=fill, l=line, k=KP)


def label(x, y, w, h, text, font='font_main', colour='FFFFFFFF', extra=''):
    return ('<control type="label"><left>{}</left><top>{}</top><width>{}</width><height>{}</height><aligny>center</aligny>'
            '<font>{}</font><textcolor>{}</textcolor><label>{}</label>{}</control>').format(x, y, w, h, font, colour, text, extra)


def pill(cid, w, text='', extra=''):
    return ('<control type="button" id="{c}"><width>{w}</width><height>72</height><align>center</align><aligny>center</aligny>'
            '<font>font_main_bold</font><textcolor>FFFFFFFF</textcolor><focusedcolor>FFFFFFFF</focusedcolor>'
            '<texturefocus border="24">{k}focus.png</texturefocus>'
            '<texturenofocus border="24" colordiffuse="1FFFFFFF">{k}round.png</texturenofocus>'
            '<pulseonselect>no</pulseonselect><label>{t}</label>{e}</control>').format(c=cid, w=w, t=text, e=extra, k=KP)


def resume_window():
    return HEAD + '<window>\n    <defaultcontrol always="true">1002</defaultcontrol>\n' + OPEN_CLOSE + """    <controls>
        <control type="image"><width>1920</width><height>1080</height><texture colordiffuse="B3000000">white.png</texture></control>
        <control type="group"><left>600</left><top>350</top>
            """ + rise(0, 40, 280) + box(720, 360, 'FF17171B') + label(56, 36, 608, 80, 'Keep watching?', 'font_main_bold') + """
            <control type="grouplist"><left>56</left><top>140</top><width>608</width><height>180</height><itemgap>16</itemgap>
                """ + pill(1002, 608) + pill(1003, 608) + """
            </control>
        </control>
    </controls>
</window>
"""


def skip_window():
    # Skip intro: a slim pill that glides in at the bottom right (2026-12-23).
    return HEAD + """<window>
    <onload>Dialog.Close(fullscreeninfo,true)</onload>
    <onload>Dialog.Close(videoosd,true)</onload>
    <defaultcontrol always="true">4001</defaultcontrol>
    <animation type="WindowOpen"><effect type="fade" start="0" end="100" time="260" /><effect type="slide" start="48,0" end="0,0" time="320" tween="cubic" easing="out" /></animation>
    <animation type="WindowClose"><effect type="fade" start="100" end="0" time="160" /><effect type="slide" start="0,0" end="32,0" time="160" /></animation>
    <controls>
        <control type="group"><left>1504</left><top>836</top><width>360</width><height>120</height>
            <control type="button" id="4001"><width>360</width><height>120</height><align>left</align><aligny>center</aligny>
                <textoffsetx>66</textoffsetx>
                <font>font_main_bold</font><textcolor>FFFFFFFF</textcolor><focusedcolor>FFFFFFFF</focusedcolor>
                <texturefocus border="60">""" + KP + """pill_focus.png</texturefocus><texturenofocus border="60">""" + KP + """pill.png</texturenofocus><pulseonselect>no</pulseonselect>
                <label>$INFO[Window.Property(skip_label)]</label></control>
            <control type="image"><right>62</right><top>42</top><width>36</width><height>36</height><aspectratio>keep</aspectratio>
                <texture colordiffuse="FFFFFFFF">special://skin/extras/icons/forward.png</texture></control>
        </control>
    </controls>
</window>
"""


def next_window():
    return HEAD + """<window>
    <onload>Dialog.Close(fullscreeninfo,true)</onload>
    <onload>Dialog.Close(videoosd,true)</onload>
    <defaultcontrol always="true">3001</defaultcontrol>
""" + OPEN_CLOSE + """    <controls>
        <control type="group"><left>1000</left><top>690</top>
            """ + rise(0, 60, 320) + box(840, 320, 'F517171B') + """
            <control type="image"><left>32</left><top>32</top><width>164</width><height>246</height><aspectratio>scale</aspectratio>
                <texture background="true" diffuse="diffuse/poster-w5000.png">$INFO[Window.Property(next.poster)]</texture></control>
            """ + label(228, 28, 580, 36, 'Next episode', 'font_mini', '99FFFFFF') \
        + label(228, 66, 580, 56, '$INFO[Window.Property(next.title)]', 'font_main_bold') \
        + label(228, 118, 580, 44, '$INFO[Window.Property(next.episode_label)]$INFO[Window.Property(next.episode_name),  ,]', 'font_main', 'CCFFFFFF') \
        + label(228, 160, 580, 36, '$INFO[Window.Property(timer_label)]', 'font_mini', '99FFFFFF') + """
            <control type="grouplist"><left>228</left><top>208</top><width>580</width><height>72</height><orientation>horizontal</orientation><itemgap>16</itemgap>
                """ + pill(3001, 250, 'Play now') + pill(3002, 300, 'Keep watching') + """
            </control>
            <control type="progress" id="3014"><left>32</left><top>298</top><width>776</width><height>4</height>
                <texturebg colordiffuse="22FFFFFF">white.png</texturebg><lefttexture></lefttexture>
                <midtexture colordiffuse="EBFFFFFF">white.png</midtexture><righttexture></righttexture><overlaytexture></overlaytexture></control>
        </control>
    </controls>
</window>
"""


def glyphs(x, y, pairs):
    """The coloured buttons with their word, as at the bottom of every page."""
    out = ''
    for key, word in pairs:
        out += ('<control type="image"><left>{}</left><top>{}</top><width>34</width><height>34</height>'
                '<texture>{}glass_{}.png</texture></control>').format(x + 3, y + 3, KP, key)
        out += label(x + 50, y, 130, 40, word, 'font_mini', '99FFFFFF')
        x += 180
    return out


def source_row(title, focused):
    p = '$INFO[ListItem.Property({})]'
    second = ('$INFO[ListItem.Property(hdr_info)]$INFO[ListItem.Property(fullLanguages),     ,]')
    third = ('$INFO[ListItem.Property(size)]$INFO[ListItem.Property(provider),     ,]$INFO[ListItem.Property(indexer),     ,]'
             '$INFO[ListItem.Property(seeders),     , seeds]')
    tone = 'FFFFFFFF' if focused else 'CCFFFFFF'
    return ((box(1180, 148, '24FFFFFF', 'EBFFFFFF') if focused else box(1180, 148, '0FFFFFFF', '00FFFFFF'))
            + '<control type="label"><left>0</left><top>0</top><width>170</width><height>148</height><align>center</align><aligny>center</aligny>'
              '<font>font_main_bold</font><textcolor>FFFFFFFF</textcolor><label>' + p.format('quality') + '</label></control>'
            + label(180, 14, 740, 44, p.format(title), 'font_main_bold', tone, '<scroll>{}</scroll>'.format('true' if focused else 'false'))
            + label(180, 58, 960, 36, second, 'font_mini', 'CCFFFFFF')
            + label(180, 96, 960, 36, third, 'font_mini', '99FFFFFF')
            + '<control type="label"><right>36</right><top>14</top><width>210</width><height>44</height><align>right</align><aligny>center</aligny>'
              '<font>font_mini</font><textcolor>FFFFFFFF</textcolor><label>' + p.format('status') + '</label></control>')


def source_window(kind):
    """kind: 'select' (the source list), 'direct', 'pack' (files in one source)."""
    # One was picked: our own start screen below shows until it plays.
    show = ('<visible>!String.IsEqual(Window().Property(instant_close),true)</visible>'
            '<animation effect="fade" start="100" end="0" time="150" condition="String.IsEqual(Window().Property(resolving),true)'
            ' + String.IsEqual(Window(Home).Property(kodipersonal.cover_up),1)">Conditional</animation>')
    title = 'display_title' if kind == 'select' else 'title'
    chips = ''
    if kind != 'pack':
        def chip(on):
            return ((box(200, 60, '24FFFFFF', 'EBFFFFFF') if on else '')
                    + '<control type="label"><width>200</width><height>60</height><align>center</align><aligny>center</aligny>'
                      '<font>font_mini</font><textcolor>{}</textcolor><label>$INFO[ListItem.Label]</label></control>'.format(
                          'FFFFFFFF' if on else '99FFFFFF'))
        chips = """
        <control type="list" id="1300"><left>420</left><top>76</top><width>840</width><height>60</height><orientation>horizontal</orientation>
            <ondown>1000</ondown>""" + show + """
            <itemlayout width="208" height="60">""" + chip(False) + """</itemlayout>
            <focusedlayout width="208" height="60" condition="Control.HasFocus(1300)">""" + chip(True) + """</focusedlayout>
            <focusedlayout width="208" height="60">""" + chip(False) + """</focusedlayout>
        </control>"""
    # Left opens the filters, X the other things a source can do.
    hint = glyphs(80, 1000, (('a', 'Play'), ('b', 'Back')) + ((('x', 'More'),) if kind == 'select' else ()))
    if kind == 'select':
        hint += label(80 + 3 * 180, 1000, 400, 40, 'Left for filters', 'font_mini', '99FFFFFF')
    return HEAD + """<window type="dialog">
    <coordinates><left>0</left><top>0</top><width>1920</width><height>1080</height></coordinates>
""" + OPEN_CLOSE + """    <controls>
        <control type="group">""" + show + """
            <control type="image"><width>1920</width><height>1080</height><texture colordiffuse="FF000000">white.png</texture></control>
            <control type="image"><width>1920</width><height>1080</height><aspectratio>scale</aspectratio>
                <texture background="true" colordiffuse="26FFFFFF">$INFO[Window().Property(info.fanart)]</texture></control>
            """ + label(80, 66, 340, 80, 'Files' if kind == 'pack' else 'Sources', 'font_title_midi') + """
            <control type="image"><left>1400</left><top>170</top><width>440</width><height>560</height><aspectratio align="center" aligny="top">keep</aspectratio>
                <texture background="true">$INFO[Window().Property(info.poster)]</texture></control>
            <control type="textbox"><left>1400</left><top>760</top><width>440</width><height>200</height>
                <font>font_mini</font><textcolor>99FFFFFF</textcolor><label>$INFO[Window().Property(info.overview)]</label></control>
            """ + hint + """
        </control>""" + chips + """
        <control type="scrollbar" id="1111"><left>1284</left><top>170</top><width>4</width><height>776</height><onleft>1000</onleft><showonepage>false</showonepage>
            <texturesliderbackground colordiffuse="14FFFFFF">white.png</texturesliderbackground>
            <texturesliderbar colordiffuse="99FFFFFF">white.png</texturesliderbar>
            <texturesliderbarfocus colordiffuse="FFFFFFFF">white.png</texturesliderbarfocus>""" + show + """</control>
        <control type="list" id="1000"><left>80</left><top>170</top><width>1180</width><height>780</height>
            <pagecontrol>1111</pagecontrol><onup>""" + ('1000' if kind == 'pack' else '1300') + """</onup><scrolltime tween="quadratic">120</scrolltime>""" + show + """
            <itemlayout width="1180" height="164">""" + source_row(title, False) + """</itemlayout>
            <focusedlayout width="1180" height="164">""" + source_row(title, True) + """</focusedlayout>
        </control>
        <control type="group">""" + show + list_edges(1000, 80, 170, 1180, 780, 'FF000000', KP + 'edge.png') + """</control>
    </controls>
</window>
"""


def filter_window(kind):
    ids = ('1210', 'Filter') if kind == 'type' else ('1200', 'Filter')
    def row(on):
        return ((box(540, 68, '24FFFFFF', 'EBFFFFFF') if on else '')
                + label(28, 0, 484, 68, '$INFO[ListItem.Label]', 'font_main', 'FFFFFFFF' if on else 'B3FFFFFF'))
    return HEAD + '<window id="{}" type="dialog">\n    <defaultcontrol always="true">2000</defaultcontrol>\n'.format(ids[0]) + OPEN_CLOSE + """    <controls>
        <control type="image"><width>1920</width><height>1080</height><texture colordiffuse="B3000000">white.png</texture></control>
        <control type="group"><left>660</left><top>170</top>
            """ + box(600, 740, 'FF17171B') + """
            <control type="label" id="2100"><left>56</left><top>32</top><width>488</width><height>60</height><aligny>center</aligny>
                <font>font_main_bold</font><textcolor>FFFFFFFF</textcolor><label>""" + ids[1] + """</label></control>
            <control type="list" id="2000"><left>30</left><top>112</top><width>540</width><height>592</height>
                <onleft>2000</onleft><onright>2000</onright><onup>2000</onup><ondown>2000</ondown><scrolltime tween="quadratic">120</scrolltime>
                <itemlayout width="540" height="74">""" + row(False) + """</itemlayout>
                <focusedlayout width="540" height="74">""" + row(True) + """</focusedlayout>
            </control>
        </control>
    </controls>
</window>
"""


VIEWER_WINDOWS = {
    'resume_dialog.xml': resume_window, 'skip_intro.xml': skip_window, 'playing_next.xml': next_window,
    'source_select.xml': lambda: source_window('select'), 'source_select_direct.xml': lambda: source_window('direct'),
    'source_pack_select.xml': lambda: source_window('pack'),
    'filter_type.xml': lambda: filter_window('type'), 'filter_items.xml': lambda: filter_window('items'),
}


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for name, build in (('kp_list.xml', list_window), ('kp_side.xml', side_window), ('kp_card.xml', card_window), ('kp_guide.xml', guide_window),
                        ('kp_screenoff.xml', screen_off_window),
                        ('kp_screensaver.xml', screensaver_window),
                        ('kp_aerial.xml', aerial_window),
                        ('kp_starting.xml', starting_window)):
        with open(os.path.join(OUT, name), 'w', encoding='utf-8') as fh:
            fh.write(build())
        print('wrote', name)
    for name, status in (('jacktook_resolver.xml', False), ('jacktook_search_status.xml', True)):
        with open(os.path.join(OUT, '..', '..', '..', 'branding', name), 'w', encoding='utf-8') as fh:
            fh.write(jacktook_window(status))
        print('wrote', name)
    import xml.etree.ElementTree as ET
    for name, build in VIEWER_WINDOWS.items():
        text = build()
        ET.fromstring(text)
        with open(os.path.join(OUT, '..', '..', '..', 'branding', 'jacktook_' + name), 'w', encoding='utf-8') as fh:
            fh.write(text)
        print('wrote', 'jacktook_' + name)
