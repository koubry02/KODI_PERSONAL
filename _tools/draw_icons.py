#!/usr/bin/env python3
"""The icons of our menus on the TV, in the hand of the phone app: thin round
lines on a 24 by 24 grid (phone/app/js/ui.js has the same ones). Writes
resources/skins/Default/media/kp/i/*.png. Needs rsvg-convert."""
import os
import subprocess

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'service.kodipersonal.setup',
                   'resources', 'skins', 'Default', 'media', 'kp', 'i')
S = 'fill="currentColor" stroke="none"'
ICONS = {
    # the same as on the phone
    'search': '<circle cx="10.8" cy="10.8" r="6.3"/><path d="M15.6 15.6 20.5 20.5"/>',
    'heart': '<path d="M12 20S4 15.2 4 9.4A4.4 4.4 0 0 1 12 6.9 4.4 4.4 0 0 1 20 9.4C20 15.2 12 20 12 20z"/>',
    'close': '<path d="M6 6l12 12M18 6 6 18"/>',
    'play': '<path d="M7 4.7v14.6a1 1 0 0 0 1.5.9l12-7.3a1 1 0 0 0 0-1.8l-12-7.3A1 1 0 0 0 7 4.7z" %s/>' % S,
    'pause': '<rect x="5.5" y="4" width="4.6" height="16" rx="1.5" {0}/><rect x="13.9" y="4" width="4.6" height="16" rx="1.5" {0}/>'.format(S),
    'stop': '<circle cx="12" cy="12" r="8.5"/><rect x="9" y="9" width="6" height="6" rx="1.4" %s/>' % S,
    'clock': '<circle cx="12" cy="12" r="8.2"/><path d="M12 7.5V12l3 2"/>',
    'check': '<circle cx="12" cy="12" r="8.5"/><path d="m8.2 12.3 2.6 2.6 5-5.3"/>',
    'gear': '<path d="M4 7.5h9M19 7.5h1M4 16.5h1M11 16.5h9"/><circle cx="16" cy="7.5" r="2.6"/><circle cx="8" cy="16.5" r="2.6"/>',
    'person': '<circle cx="12" cy="8" r="3.8"/><path d="M4.8 20c.6-4 3.4-6 7.2-6s6.6 2 7.2 6"/>',
    'subs': '<rect x="3" y="5" width="18" height="14" rx="3.5"/><path d="M7 14.5h4M14 14.5h3M7 11h2M12 11h5"/>',
    'sound': '<path d="M4 9.7v4.6h3.4L12 18V6L7.4 9.7z"/><path d="M15.4 9a4.2 4.2 0 0 1 0 6M17.9 6.6a7.6 7.6 0 0 1 0 10.8"/>',
    'next': '<path d="M5.5 5.2v13.6a.9.9 0 0 0 1.4.7l9.6-6.8a.9.9 0 0 0 0-1.4L6.9 4.5a.9.9 0 0 0-1.4.7z" %s/><path d="M19 5v14"/>' % S,
    'bell': '<path d="M6.5 10a5.5 5.5 0 0 1 11 0c0 5 2 6.5 2 6.5h-15s2-1.5 2-6.5z"/><path d="M10 19.5a2.2 2.2 0 0 0 4 0"/>',
    'add': '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M12 8.5v7M8.5 12h7"/>',
    'info': '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8v.01"/>',
    'film': '<rect x="4" y="5" width="16" height="14" rx="3"/><path d="m10.5 9.5 4 2.5-4 2.5z"/>',
    'again': '<path d="M5 12a7 7 0 1 0 2.3-5.2L5 9"/><path d="M5 4.5V9h4.5"/>',
    'tv': '<rect x="3" y="5" width="18" height="12" rx="2.5"/><path d="M8.5 20.5h7"/>',
    # only on the TV
    'surprise': '<path d="M5 19 14.500 9.500"/><path d="M17.500 3.500v4M15.500 5.500h4M19.500 12.500v3M18 14h3M9 4v3M7.500 5.500h3"/>',
    'playback': '<circle cx="12" cy="12" r="8.5"/><path d="M10.300 8.900v6.200a.5.5 0 0 0 .75.43l5.100-3.100a.5.5 0 0 0 0-.86l-5.100-3.100a.5.5 0 0 0-.75.43z" %s/>' % S,
    'phone': '<rect x="7" y="3" width="10" height="18" rx="2.6"/><path d="M11 18h2"/>',
    'send': '<path d="M20.500 3.500 10.500 13.500M20.500 3.500l-6.200 17-3.800-7-7-3.800z"/>',
    'power': '<path d="M12 3.500v8M7 6.300a8 8 0 1 0 10 0"/>',
    'letters': '<path d="M4 18.500 8.800 6l4.800 12.500M5.700 14.500h6.200"/><circle cx="17.700" cy="15.500" r="3"/><path d="M20.700 12.500v6"/>',
    'question': '<circle cx="12" cy="12" r="8.5"/><path d="M9.600 9.600a2.450 2.450 0 1 1 3.500 2.200c-.8.4-1.100.8-1.100 1.700M12 16.300v.01"/>',
    'bolt': '<path d="M13 3.500 5.500 13.500h5.700l-.7 7 7.500-10h-5.700z"/>',
    'repeat': '<path d="M5 11V9.500a3 3 0 0 1 3-3h11M16 3.500l3 3-3 3M19 13v1.500a3 3 0 0 1-3 3H5M8 20.500l-3-3 3-3"/>',
    'skip': '<path d="M4 6.300v11.400a.8.8 0 0 0 1.250.66L12 13.600v4.100a.8.8 0 0 0 1.250.66l7.900-5.700a.8.8 0 0 0 0-1.300l-7.900-5.700A.8.8 0 0 0 12 6.300v4.100L5.250 5.650A.8.8 0 0 0 4 6.300z"/>',
    'youtube': '<rect x="3" y="5.500" width="18" height="13" rx="4"/><path d="m10.300 9.300 4.600 2.700-4.600 2.700z" %s/>' % S,
    'sources': '<path d="M12 3.800 3.800 8 12 12.200 20.200 8z"/><path d="m3.800 12 8.200 4.200 8.200-4.200M3.800 16l8.200 4.200 8.200-4.200"/>',
    'moon': '<path d="M19.500 14.200A8 8 0 1 1 9.800 4.500a6.300 6.300 0 0 0 9.700 9.700z"/>',
    'headphones': '<path d="M4.500 15v-3a7.500 7.500 0 0 1 15 0v3"/><rect x="3.500" y="13.500" width="4" height="6.500" rx="1.800"/><rect x="16.500" y="13.500" width="4" height="6.500" rx="1.800"/>',
    'screenoff': '<rect x="3" y="5" width="18" height="12" rx="2.500"/><path d="M8.500 20.500h7M4 3.500l16 15"/>',
    'picture': '<rect x="3" y="5" width="18" height="14" rx="3"/><circle cx="8.500" cy="10" r="1.600"/><path d="m3.500 17 5-4.300 3.500 2.800 3.700-3.700 4.800 4.200"/>',
    'sliders': '<path d="M6 4v7M6 17v3M12 4v2M12 12v8M18 4v8M18 18v2"/><circle cx="6" cy="14" r="2.400"/><circle cx="12" cy="9" r="2.400"/><circle cx="18" cy="15" r="2.400"/>',
    'wifi': '<path d="M3.500 9.500a12.500 12.500 0 0 1 17 0M6.500 13a8 8 0 0 1 11 0M9.500 16.300a3.800 3.800 0 0 1 5 0M12 19.500v.01"/>',
    'list': '<path d="M9 6.500h11M9 12h11M9 17.500h11M4.500 6.500v.01M4.500 12v.01M4.500 17.500v.01"/>',
    'story': '<path d="M5 6.500h14M5 12h14M5 17.500h8"/>',
    'bookmark': '<path d="M7 4h10a1.500 1.500 0 0 1 1.500 1.500V20L12 15.800 5.500 20V5.500A1.500 1.500 0 0 1 7 4z"/>',
    'star': '<path d="m12 3.800 2.500 5.200 5.700.8-4.100 4 1 5.700-5.100-2.700-5.100 2.700 1-5.700-4.100-4 5.700-.8z"/>',
    'cloud': '<path d="M7.500 18.500a4.500 4.500 0 0 1-.6-8.960 5.500 5.500 0 0 1 10.600 1.200 3.900 3.900 0 0 1-.5 7.760z"/>',
    'sync': '<path d="M4.500 12a7.500 7.500 0 0 1 13-5.100L19.500 9M19.500 4.500V9H15M19.500 12a7.500 7.500 0 0 1-13 5.100L4.500 15M4.500 19.500V15H9"/>',
    'antenna': '<rect x="3" y="8" width="18" height="12" rx="3"/><path d="m8 3.500 4 4.500 4-4.500"/>',
    'blank': '',
    'key': '<circle cx="8" cy="15.500" r="4"/><path d="m11 12.700 8-8M16 7.700l2.500 2.500M13.800 9.900l1.800 1.800"/>',
    'download': '<path d="M12 4v10.500M7.700 10.700 12 15l4.300-4.300M5 19.500h14"/>',
    'size': '<path d="M3.500 7.500V6h9v1.500M8 6v12.500M6 18.500h4M14.500 12.500v-1.200h6v1.200M17.500 11.300v7.200M16.200 18.500h2.600"/>',
    'colour': '<path d="M12 3.800c3.300 3.800 5.700 6.600 5.700 9.900a5.700 5.700 0 0 1-11.400 0c0-3.300 2.400-6.100 5.700-9.900z"/>',
    'edge': '<circle cx="12" cy="12" r="8.500"/><path d="M12 3.500a8.500 8.500 0 0 1 0 17z" %s/>' % S,
    'square': '<rect x="4.500" y="4.500" width="15" height="15" rx="3.500"/>',
    'updown': '<path d="M8 19V5M4.500 8.500 8 5l3.500 3.500M16 5v14M12.500 15.500 16 19l3.500-3.500"/>',
    'test': '<path d="M4 12h3.500l2.500-6.500 4 13 2.500-6.500H20"/>',
    'volume': '<path d="M4 9.700v4.600h3.400L12 18V6L7.400 9.700z"/><path d="M16 12h5M18.500 9.500v5"/>',
}


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, body in ICONS.items():
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" color="#fff" stroke="#fff" '
               'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{}</svg>').format(body)
        png = subprocess.run(['rsvg-convert', '-w', '88', '-h', '88'], input=svg.encode(), capture_output=True, check=True).stdout
        with open(os.path.join(OUT, name + '.png'), 'wb') as fh:
            fh.write(png)
    for old in os.listdir(OUT):
        if old[:-4] not in ICONS:
            os.remove(os.path.join(OUT, old))
    print(len(ICONS), 'icons')


if __name__ == '__main__':
    main()
