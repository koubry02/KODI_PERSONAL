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
    'bg': 'FF0B0B0D',             # page background (solid; glow on top)
    'scrim': 'E6000000',          # behind the side panel over video
    'panel': '14FFFFFF',          # detail panel and unfocused rows
    'focus_fill': '24FFFFFF',     # focused row fill
    'focus_line': 'EBFFFFFF',     # focused row outline
    'text': 'FFFFFFFF',
    'text2': '99FFFFFF',          # secondary text
    'text3': '66FFFFFF',          # hints
    'ready': 'FF66BB6A', 'todo': 'B3FFFFFF', 'attention': 'FFE8AA28',
    'font_title': 'font_title_midi', 'font_row': 'font_main_bold',
    'font_body': 'font_main', 'font_small': 'font_mini',
    'margin': 110,
}


def hints_group(top=990):
    # Button hints from window properties hint1..hint4 ("a|Select"): glyph + label.
    parts = []
    x = 110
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


def row_layout(width, focused):
    t = TOKENS
    box = ''
    if focused:
        box = '''
                <control type="image"><width>{w}</width><height>96</height>
                    <texture border="24" colordiffuse="{focus_fill}">kp/round.png</texture></control>
                <control type="image"><width>{w}</width><height>96</height>
                    <texture border="24" colordiffuse="{focus_line}">kp/round_line.png</texture></control>'''.format(w=width, **t)
    return '''{box}
                <control type="image"><left>28</left><top>26</top><width>44</width><height>44</height>
                    <texture>$INFO[ListItem.Property(icon)]</texture>
                    <visible>!String.IsEmpty(ListItem.Property(icon))</visible></control>
                <control type="label"><left>96</left><top>12</top><width>{lw}</width><height>40</height>
                    <font>{font_row}</font><textcolor>{text}</textcolor><label>$INFO[ListItem.Label]</label></control>
                <control type="label"><left>96</left><top>50</top><width>{lw}</width><height>34</height>
                    <font>{font_small}</font><textcolor>{text2}</textcolor><scroll>{scroll}</scroll>
                    <label>$INFO[ListItem.Label2]</label></control>{values}'''.format(
        box=box, lw=width - 96 - (300 if width > 900 else 40), scroll='true' if focused else 'false',
        values=value_labels('ListItem', 'right', 28, 0, 360, 96), **t)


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
                    <visible>{cond}</visible></control>'''.format(
            a='right' if align == 'right' else 'left', x=x, y=y, w=w, h=h, align=align,
            font=TOKENS['font_body'], c=colour, s=src, cond=cond))
    return ''.join(out)


def list_control(cid, left, top, width, height):
    return '''
        <control type="list" id="{cid}">
            <left>{left}</left><top>{top}</top><width>{width}</width><height>{height}</height>
            <onleft>{cid}</onleft><onright>{cid}</onright>
            <scrolltime tween="quadratic">200</scrolltime>
            <itemlayout height="104" width="{width}">{off}
            </itemlayout>
            <focusedlayout height="104" width="{width}">{on}
            </focusedlayout>
        </control>'''.format(cid=cid, left=left, top=top, width=width, height=height,
                             off=row_layout(width, False), on=row_layout(width, True))


def list_window():
    t = TOKENS
    m = t['margin']
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window>
    <defaultcontrol always="true">100</defaultcontrol>
    <animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="150">WindowClose</animation>
    <controls>
        <!-- full page: Setup, Options -->
        <control type="group">
            <visible>!String.IsEqual(Window.Property(layout),side)</visible>
            <control type="image"><width>1920</width><height>1080</height>
                <texture colordiffuse="{bg}">kp/white.png</texture></control>
            <control type="image"><width>1920</width><height>1080</height>
                <texture colordiffuse="$INFO[Window.Property(glow),,]">kp/glow.png</texture>
                <visible>!String.IsEmpty(Window.Property(glow))</visible></control>
            <control type="label"><left>{m}</left><top>80</top><width>1100</width><height>80</height>
                <font>{font_title}</font><textcolor>{text}</textcolor>
                <label>$INFO[Window.Property(title)]</label></control>
            <control type="label"><left>{m}</left><top>160</top><width>1100</width><height>40</height>
                <font>{font_body}</font><textcolor>{text2}</textcolor>
                <label>$INFO[Window.Property(subtitle)]</label></control>
            {full_list}
            <control type="group">
                <left>1270</left><top>230</top>
                <control type="image"><width>540</width><height>700</height>
                    <texture border="24" colordiffuse="{panel}">kp/round.png</texture></control>
                <control type="image"><left>40</left><top>40</top><width>72</width><height>72</height>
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
        <!-- side panel over what is playing: playback menu -->
        <control type="group">
            <visible>String.IsEqual(Window.Property(layout),side)</visible>
            <control type="image"><left>1180</left><width>740</width><height>1080</height>
                <texture colordiffuse="{scrim}">kp/white.png</texture></control>
            <control type="label"><left>1240</left><top>80</top><width>620</width><height>80</height>
                <font>{font_title}</font><textcolor>{text}</textcolor>
                <label>$INFO[Window.Property(title)]</label></control>
            <control type="label"><left>1240</left><top>160</top><width>620</width><height>40</height>
                <font>{font_body}</font><textcolor>{text2}</textcolor>
                <label>$INFO[Window.Property(subtitle)]</label></control>
            {side_list}
        </control>
    </controls>
</window>
'''.format(full_list=list_control(100, m, 230, 1110, 728),
           side_list=list_control(200, 1240, 230, 620, 728),
           hints=hints_group(), m=m,
           detail_values=value_labels('Container(100).ListItem', 'left', 40, 180, 460, 40), **t)


def card_window():
    t = TOKENS
    m = t['margin']
    buttons = []
    for i in range(3):
        buttons.append('''
                <control type="button" id="{bid}">
                    <width>300</width><height>80</height>
                    <font>{font_row}</font><textcolor>{text}</textcolor>
                    <align>center</align><aligny>center</aligny>
                    <texturefocus border="24" colordiffuse="E6FFFFFF">kp/round.png</texturefocus>
                    <focusedcolor>FF0B0B0D</focusedcolor>
                    <animation effect="zoom" start="100" end="105" center="auto" time="120">Focus</animation>
                    <texturenofocus border="24" colordiffuse="{panel}">kp/round.png</texturenofocus>
                    <label>$INFO[Window.Property(button{i})]</label>
                    <visible>!String.IsEmpty(Window.Property(button{i}))</visible>
                </control>'''.format(bid=300 + i, i=i, **t))
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window>
    <defaultcontrol always="true">300</defaultcontrol>
    <animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="150">WindowClose</animation>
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
            <texture background="true">$INFO[Window.Property(poster)]</texture></control>
        <control type="group"><left>640</left><top>170</top>
            <animation effect="slide" end="-530,0" time="0" condition="String.IsEmpty(Window.Property(poster))">Conditional</animation>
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
                <orientation>horizontal</orientation><itemgap>24</itemgap>{buttons}
            </control>
        </control>
        {hints}
    </controls>
</window>
'''.format(buttons=''.join(buttons), hints=hints_group(), m=m, **t)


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


def waiting_body(fanart, logo, title, texture, extra=''):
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
                    <visible>String.IsEmpty(@LOGO@)</visible></control>
            </control>
        </control>'''.replace('@FAN@', '$INFO[%s]' % fanart).replace('@LOGO@', logo).replace(
        '@TITLE@', title).replace('@MEDIA@', texture).replace('@EXTRA@', extra)


def starting_window():
    # Covers the time from Play to the first frame, so Home never flashes in
    # between (owner, 2026-12-01). Opened and closed by tickers.PlayStartCover.
    home = 'Window(Home).Property(kodipersonal.%s)'
    return '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Generated by _tools/ui/build_windows.py: do not edit by hand. -->
<window>
    <animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>
    <animation effect="fade" start="100" end="0" time="300">WindowClose</animation>
    <controls>
        ''' + waiting_body(home % 'starting_fanart', home % 'starting_logo',
                         '$INFO[' + home % 'starting_title' + ']', 'kp/white.png') + '''
        <control type="label"><left>0</left><top>960</top><width>1920</width><height>40</height><align>center</align><aligny>center</aligny>
            <font>font_mini</font><textcolor>80FFFFFF</textcolor>
            <animation effect="fade" start="0" end="100" delay="9000" time="600">WindowOpen</animation>
            <label>Still looking. B to stop</label></control>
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


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for name, build in (('kp_list.xml', list_window), ('kp_card.xml', card_window),
                        ('kp_screenoff.xml', screen_off_window),
                        ('kp_starting.xml', starting_window)):
        with open(os.path.join(OUT, name), 'w', encoding='utf-8') as fh:
            fh.write(build())
        print('wrote', name)
    for name, status in (('jacktook_resolver.xml', False), ('jacktook_search_status.xml', True)):
        with open(os.path.join(OUT, '..', '..', '..', 'branding', name), 'w', encoding='utf-8') as fh:
            fh.write(jacktook_window(status))
        print('wrote', name)
