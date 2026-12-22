#!/usr/bin/env python3
"""Install a test Kodi profile (Linux, Kodi 20+): real AF3 skin and its helpers,
module shims backed by system Python packages, stand-ins for add-ons whose
servers are not reachable, and this repo's add-ons. Usage:
  install.py <kodi_home> <repo_src> <af3_dir> <tmdbh_dir> <gh_dir>"""
import os, shutil, sys, site, re

home, src, af3, tmdbh, gh = sys.argv[1:6]
addons = os.path.join(home, 'addons')
os.makedirs(addons, exist_ok=True)
sp = [p for p in site.getsitepackages() if os.path.isdir(p)]


def find_pkg(name):
    for base in ['/usr/lib/python3/dist-packages'] + sp:  # Kodi embeds the system Python
        if os.path.isdir(os.path.join(base, name)):
            return os.path.join(base, name)
    raise SystemExit('missing python package ' + name)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as fh:
        fh.write(text)


def module_shim(addon_id, version, packages):
    d = os.path.join(addons, addon_id)
    shutil.rmtree(d, ignore_errors=True)
    write(os.path.join(d, 'addon.xml'),
          '<addon id="%s" name="%s" version="%s" provider-name="test"><requires>'
          '<import addon="xbmc.python" version="3.0.0"/></requires>'
          '<extension point="xbmc.python.module" library="lib"/></addon>' % (addon_id, addon_id, version))
    os.makedirs(os.path.join(d, 'lib'))
    for p in packages:
        os.symlink(find_pkg(p), os.path.join(d, 'lib', p))


def stub(addon_id, point='xbmc.python.pluginsource', version='99.0.0', extra=''):
    d = os.path.join(addons, addon_id)
    shutil.rmtree(d, ignore_errors=True)
    ext = {'xbmc.python.pluginsource': '<extension point="xbmc.python.pluginsource" library="default.py"><provides>video</provides></extension>',
           'xbmc.service': '<extension point="xbmc.service" library="default.py"/>',
           'xbmc.python.weather': '<extension point="xbmc.python.weather" library="default.py"/>',
           'xbmc.ui.screensaver': '<extension point="xbmc.ui.screensaver" library="default.py"/>',
           'kodi.resource.images': '<extension point="kodi.resource.images" compile="false" type="icons"/>',
           'kodi.resource.font': '<extension point="kodi.resource.font"/>',
           'xbmc.subtitle.module': '<extension point="xbmc.subtitle.module" library="default.py"/>'}[point]
    write(os.path.join(d, 'addon.xml'),
          '<addon id="%s" name="Stand-in %s" version="%s" provider-name="test"><requires>'
          '<import addon="xbmc.python" version="3.0.0"/></requires>%s'
          '<extension point="xbmc.addon.metadata"><summary>test stand-in</summary></extension></addon>'
          % (addon_id, addon_id, version, ext))
    write(os.path.join(d, 'default.py'), 'import xbmc\nxbmc.log("stand-in %s called", xbmc.LOGINFO)\n' % addon_id + extra)
    write(os.path.join(d, 'resources', 'settings.xml'), '<settings version="1"><section id="x"><category id="c"><group id="1"></group></category></section></settings>')


def copy(src_dir, addon_id=None, gui_fix=False):
    addon_id = addon_id or os.path.basename(src_dir.rstrip('/'))
    d = os.path.join(addons, addon_id)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(src_dir, d, ignore=shutil.ignore_patterns('.git', 'tests', '__pycache__'))
    if gui_fix:  # AF3 3.5.x asks for Kodi 22's gui version; this test Kodi is older
        p = os.path.join(d, 'addon.xml')
        s = open(p).read()
        s = re.sub(r'(addon="xbmc.gui" version=")[^"]*', r'\g<1>5.17.0', s)
        open(p, 'w').write(s)


module_shim('script.module.requests', '2.99.0', ['requests', 'urllib3', 'idna', 'certifi', 'chardet'])
module_shim('script.module.qrcode', '9.99.0', ['qrcode'])
for name in ('script.module.jurialmunkey', 'script.module.infotagger', 'script.module.addon.signals',
             'script.skinvariables', 'script.texturemaker', 'script.module.tmdbhelper.sync.trakt'):
    copy(os.path.join(gh, name))
copy(tmdbh, 'plugin.video.themoviedb.helper')
copy(af3, 'skin.arctic.fuse.3', gui_fix=True)
for r in ('resource.images.weathericons.white', 'resource.images.studios.coloured'):
    stub(r, 'kodi.resource.images', '1.0.0')
stub('resource.font.robotocjksc', 'kodi.resource.font', '1.0.0')
stub('resource.font.inter.unicode', 'kodi.resource.font', '1.0.0')
stub('resource.images.arctic.splash', 'kodi.resource.images', '9.0.0')
stub('plugin.video.jacktook')
stub('plugin.video.youtube')
stub('service.subtitles.a4ksubtitles', 'xbmc.subtitle.module')
stub('weather.openmeteo', 'xbmc.python.weather')
stub('screensaver.atv4', 'xbmc.ui.screensaver')
for name in os.listdir(src):
    if os.path.isfile(os.path.join(src, name, 'addon.xml')):
        copy(os.path.join(src, name))
# enable everything that was copied in (run again after Kodi has started)
if len(sys.argv) > 6 and sys.argv[6] == 'enable':
    import json, urllib.request
    def rpc(m, p):
        req = urllib.request.Request('http://127.0.0.1:8080/jsonrpc', json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': m, 'params': p}).encode(), {'Content-Type': 'application/json'})
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    mine = os.listdir(addons)
    for _ in range(4):
        for a in mine:
            rpc('Addons.SetAddonEnabled', {'addonid': a, 'enabled': True})
    off = [x['addonid'] for x in rpc('Addons.GetAddons', {'properties': ['enabled']})['result']['addons'] if x['addonid'] in mine and not x['enabled']]
    print('still disabled:', off)
print('installed', len(os.listdir(addons)), 'add-ons')
