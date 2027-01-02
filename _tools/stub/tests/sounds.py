# The sounds of the menus: both sets are written whole, one is chosen once, and
# every speaker is only open while nothing plays.
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'src', 'service.kodipersonal.setup'))
import stubs  # noqa: E402,F401
import xbmc
import xbmcvfs

home = tempfile.mkdtemp()
xbmcvfs.translatePath = lambda p: os.path.join(home, 'addons') + os.sep
state = {'lookandfeel.soundskin': 'resource.uisounds.kodi', 'audiooutput.channels': 1,
         'audiooutput.stereoupmix': False, 'audiooutput.truehdpassthrough': True}
wrote, media = [], [False]


def rpc(text):
    q = json.loads(text)
    m, p = q['method'], q['params']
    if m == 'Settings.GetSettingValue':
        if p['setting'] not in state:
            return json.dumps({'error': {}})
        return json.dumps({'result': {'value': state[p['setting']]}})
    if m == 'Settings.SetSettingValue':
        state[p['setting']] = p['value']
        wrote.append((p['setting'].split('.')[1], p['value']))
        return json.dumps({'result': True})
    if m == 'Addons.GetAddonDetails':
        there = os.path.exists(os.path.join(home, 'addons', p['addonid'], 'addon.xml'))
        return json.dumps({'result': {'addon': {'enabled': True}}} if there else {'error': {}})
    return json.dumps({'result': 'OK'})


xbmc.executeJSONRPC = rpc
xbmc.executebuiltin = lambda *a: None
xbmc.getCondVisibility = lambda c: media[0]
from resources.lib import kstate  # noqa: E402
kstate.has_media = lambda: media[0]
from resources.lib import sounds


class Addon(object):
    def __init__(self):
        self.s = {}

    def getSetting(self, k):
        return self.s.get(k, 'false')

    def setSetting(self, k, v):
        self.s[k] = v


addon, log = Addon(), lambda *a: None
sounds.ready(log, addon)
assert state['lookandfeel.soundskin'] == sounds.AROUND and state['audiooutput.channels'] == 10
for one in sounds.SETS:
    folder = os.path.join(home, 'addons', one[0], 'resources')
    names = set(os.listdir(folder))
    assert 'sounds.xml' in names and {f + '.wav' for _a, f in sounds.ACTIONS} | {'message.wav'} <= names, names
del wrote[:]
sounds.ready(log, addon)
assert not wrote, wrote                                 # a second start changes nothing

room = sounds.Room(log, addon)
room.tick()
assert state['audiooutput.stereoupmix'] is True         # the menus: every speaker
room.tick()
media[0] = True
room.tick()
assert state['audiooutput.stereoupmix'] is False        # something plays: as it was
media[0] = False
room.tick()
assert state['audiooutput.stereoupmix'] is True
state['lookandfeel.soundskin'] = ''
room.looked = 0
room.tick()
assert state['audiooutput.stereoupmix'] is False        # switched off in Options
state['audiooutput.stereoupmix'] = True                 # their own wish, not ours
media[0] = True
room.tick()
assert state['audiooutput.stereoupmix'] is True

# No receiver behind the box: two speakers, and Kodi's sound output is not touched.
state.update({'lookandfeel.soundskin': 'resource.uisounds.kodi', 'audiooutput.channels': 1, 'audiooutput.stereoupmix': False})
del state['audiooutput.truehdpassthrough']
sounds.ready(log, Addon())
assert state['lookandfeel.soundskin'] == sounds.STEREO and state['audiooutput.channels'] == 1
# A person who chose other sounds, or none, keeps them.
for theirs in ('', 'resource.uisounds.other'):
    state['lookandfeel.soundskin'] = theirs
    sounds.ready(log, Addon())
    assert state['lookandfeel.soundskin'] == theirs

# The mute in Options: off, and on again as it was.
import xbmcaddon
box = Addon()
xbmcaddon.Addon = lambda *a: box
state['lookandfeel.soundskin'] = sounds.AROUND
sounds.switch(False)
assert state['lookandfeel.soundskin'] == ''
sounds.switch(True)
assert state['lookandfeel.soundskin'] == sounds.AROUND
box.s.clear()
state['lookandfeel.soundskin'] = ''
sounds.switch(True)
assert state['lookandfeel.soundskin'] == sounds.STEREO      # no receiver here, nothing remembered
print('sounds: ok')
