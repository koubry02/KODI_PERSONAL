import sys; sys.path.insert(0,'/tmp/stub'); import stubs
sys.path.insert(0,'/home/claude/kodi_personal/src/service.kodipersonal.setup')
import service as S
prof=S.detect_device_profile(); print('profile',prof)
S.ADDON.setSetting('device_profile',prof)
S.apply_playback_settings()
print({k:v for k,v in stubs.SETTINGS.items() if 'audio' in k or 'refresh' in k})
S.install_tmdbhelper_players()
S.apply_subtitle_settings(); print(stubs.SETTINGS['subtitles.languages'],stubs.SETTINGS['subtitles.movie'])
S.apply_splash(); S.apply_splash()
import os; print(os.path.getsize('/tmp/stub/home/media/splash.png'))
print('jacktook check',S.check_jacktook_trakt(force_notice=True))
print('jacktook settings',S.apply_jacktook_settings(), stubs.ADDONS['plugin.video.jacktook'])
from resources.lib.hints import ButtonHints
h=ButtonHints(S.ADDON,S.log,'/home/claude/kodi_personal/src/service.kodipersonal.setup/resources/hints')
h.tick(); h.tick(); stubs.COND['Player.HasMedia']=True; h.tick(); h.stop()
