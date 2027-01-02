# -*- coding: utf-8 -*-
# KODI Personal Setup service
# Applies the personal build defaults (TMDb Helper behavior + source-player slot)
# on first run and after each update, so every home device stays consistent.
# Copies the ThoughtStream colour set and background and deploys the home menu
# files into Arctic Fuse 3 on every start so the theme and menu self-heal after
# an AF3 update overwrites those files. Verifies required add-ons/repos on
# startup and silently heals what it can. Also runs a scheduled texture-cache
# prune (data efficiency) that drops textures unused for a while, on a timer so
# it does not run every start. Keeps the Trakt setup to two connections (TMDb
# Helper reads, Jacktook writes): disables the official script.trakt add-on and
# checks that Jacktook is signed in to Trakt. Xbox build (koubry02): installs the
# Jacktook player for TMDb Helper, applies the Xbox playback profile, subtitle
# defaults, the startup splash, and shows controller button hints on Home. Hotfixes TMDb Helper's Trakt episode play
# params so calendar episodes play, and asserts Kodi's video cache settings.
# Runs the Up Next autoplay fallback (resources/lib/autoplay.py): when a show is
# caught up, the next show in For You's Up Next row plays after a countdown.
# Logging is verbose by design.

import os
import json
import time
import shutil
import re
import zipfile

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import files as disk, kstate
from resources.lib.note import note

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
ADDON_VERSION = ADDON.getAddonInfo('version')
ADDON_PATH = xbmcvfs.translatePath(ADDON.getAddonInfo('path'))
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))

CONFIG_DIR = os.path.join(ADDON_PATH, 'resources', 'config')
COLORS_DIR = os.path.join(ADDON_PATH, 'resources', 'colors')
BACKGROUNDS_DIR = os.path.join(ADDON_PATH, 'resources', 'backgrounds')
MENU_DIR = os.path.join(ADDON_PATH, 'resources', 'menu')
COLOUR_FILE = 'ThoughtStream.xml'
BACKGROUND_FILE = 'thoughtstream_bg.png'
# Xbox profile: a plain dark background (near-black with a faint green glow) and
# AF3's Coal dialogs, so the home screen suits a dark room. The focused item's
# artwork still shows on top the way AF3 draws it.
BACKGROUND_FILE_XBOX = 'xbox_night_bg.jpg'
DIALOG_IMAGE_XBOX = 'Coal'
AF3_ID = 'skin.arctic.fuse.3'
SKINVARS_NODES = 'special://profile/addon_data/script.skinvariables/nodes/skin.arctic.fuse.3/'
SKIN_SETTINGS_FILE = 'skin_settings.json'
VIEWTYPES_FILE = 'viewtypes.json'
VIEWTYPES_DEST = 'special://profile/addon_data/script.skinvariables/skin.arctic.fuse.3-viewtypes.json'
ADVANCEDSETTINGS_FILE = 'advancedsettings.xml'
ADVANCEDSETTINGS_DEST = 'special://profile/advancedsettings.xml'
LOG_TAG = '[KODIPERSONAL]'
LOGFILE = os.path.join(PROFILE, 'kodipersonal.log')

# Service version. addon.xml is authoritative (ADDON_VERSION above); this mirrors
# it for logging and is bumped alongside it.
SERVICE_VERSION = '1.0.80'

# Device-tier profiles. RAM is detected at startup and device profile is chosen
# to balance texture quality against memory pressure. Lite profile is 2-3 GB devices
# (imageres 405, fanartres 720); full profile is 3+ GB devices (imageres 540
# since 0.9.8, was 720; fanartres 1080, audio passthrough). The threshold is 2.8 GB
# (2899 MB to account for OS overhead); >= 2.8 GB chooses full, else lite.
# Each profile has its own advancedsettings.xml (lite vs full) so texture caps
# take effect after the next Kodi restart. When a device switches profiles, the
# texture cache is cleared once per revision so the new caps apply to all art.
PROFILE_THRESHOLD_MB = 2899
PROFILE_LITE = 'lite'
PROFILE_FULL = 'full'
# Kodi for Xbox (UWP). Detected by platform, not RAM: the Xbox app sandbox does
# not expose /proc/meminfo, and the console is the only UWP device this build
# targets. It uses Kodi's default texture sizes and the xbox playback profile
# (Dolby passthrough over eARC, refresh rate switching).
PROFILE_XBOX = 'xbox'
PROFILE_REVISION = 'device-profile-1'

# Scheduled texture-cache prune (data efficiency). A texture unused for longer
# than the stale window is removed, and the prune itself runs at most once per
# interval, gated by the stored timestamp texturecache_pruned (epoch seconds).
# Arithmetic (seconds):
#   interval 7 days  = 7 * 24 * 60 * 60  = 604800
#   stale    30 days = 30 * 24 * 60 * 60 = 2592000
PRUNE_INTERVAL_SECONDS = 604800
PRUNE_STALE_SECONDS = 2592000

# Addon package cache hygiene. Kodi keeps downloaded addon zips here and reuses a
# cached copy without a checksum when the repo gives none, so a corrupt cached zip
# would fail every install attempt. We purge corrupt zips once per version. Note
# this was NOT the cause of the InfoTagger 0.0.9 failure (see
# enforce_addon_update_policy for the real one); it stays as general hygiene.
PACKAGES_DIR = 'special://home/addons/packages/'
INFOTAGGER_ID = 'script.module.infotagger'

# Trakt sync repair. TMDb Helper's next-episodes sync persists an empty or
# truncated result as a successful sync (half day stamp), which is how Up Next
# ends up blank. Its own 'Clear sync data > Progress' action rebuilds watched,
# playback and next-episode data; we fire it once per version, after the
# max_threads cap has been applied so the rebuild itself does not trip the
# rate limit. The script router does not coerce booleans, so the dialog cannot
# be switched off from a builtin; it is a background progress bar, not modal.
TMDBHELPER_ID = 'plugin.video.themoviedb.helper'
# TMDb Helper 6.17 renamed the script argument to invalidate_sync (the legacy
# invalidate_trakt_sync route key still maps to the same method). TMDb Helper
# 6.19 then renamed the datatype: 'watchedprogress' is no longer a route and an
# unknown datatype opens a selection dialog instead of rebuilding, so 0.8.9 uses
# 'watched' (watched, playback progress and next episodes for the selected sync
# provider). TMDb Helper 6.20+ is required by the Trakt provider module anyway.
TRAKTSYNC_REPAIR_BUILTIN = (
    'RunScript(plugin.video.themoviedb.helper,invalidate_sync=watched)')
# TMDb Helper 6.20+ provider add-ons (Trakt and MDbList moved out of core).
TRAKT_MODULE_ID = 'script.module.tmdbhelper.sync.trakt'
MDBLIST_MODULE_ID = 'script.module.tmdbhelper.sync.mdblist'
# Seconds to let TMDb Helper's own service settle after boot before asking it to
# rebuild sync data.
TRAKTSYNC_REPAIR_SETTLE_SECONDS = 15

# TMDb Helper's own window properties, as its get_property writes them (it
# prefixes every name with 'TMDbHelper.').
TRAKT_AUTH_PROPERTY = 'TMDbHelper.TraktIsAuth'
TRAKT_ATTEMPTS_PROPERTY = 'TMDbHelper.TraktRefreshAttempts'

# One-time maintenance revisions. Up to 0.8.5 these jobs were gated on the addon
# version, so EVERY service update re-ran them: a full texture cache wipe (all
# art re-downloaded, slow first browse, extra data), Magneto's defaults action
# (which can overwrite provider choices), and a full Trakt sync rebuild (a burst
# of Trakt calls and a blank Up Next while it rebuilds). Each job now runs once
# per revision. Bump a revision only when that job genuinely needs to run again.
# A device that already ran a job under the old per-version gate (any non-empty
# marker) is treated as done and its marker is rewritten to the revision.
# caps-405-720 -> art-high-540 (0.9.8): full profile imageres 720 -> 540 and TMDb
# Helper artwork from 'original' to High. Art cached under the old sizes would keep
# its larger footprint, so every device clears once and re-caches.
TEXTURE_CLEAR_REVISION = 'art-high-540'
# traktsync-2 (0.8.9): rebuild once after Trakt became TMDb Helper's selected
# sync provider through the new provider module.
# traktsync-3 (0.9.3): rebuild once more after TMDb Helper 6.22 rewrote its
# database layer. On 2026-11-17 Trakt history showed a movie started that day
# while the For You rows (Continue Watching, Continue Movies, Up Next) still
# showed older data, so TMDb Helper's stored sync data was stale, not Trakt.
# The rebuild clears that data and the stored last activities and refetches
# everything from Trakt.
TRAKTSYNC_REPAIR_REVISION = 'traktsync-3'

# Kodi cache (video buffer) settings. Kodi 21 Omega moved these from
# advancedsettings.xml <cache> into the GUI and now ignores the XML tags, so the
# old <cache> block never applied. They are asserted here through JSON-RPC,
# read first and written only when different, like the update policy.
# Values come from Kodi's own option lists (ServicesSettings.cpp):
#   filecache.buffermode 4  = buffer all network filesystems, which includes
#                             internet streams (Kodi default)
#   filecache.memorysize 48 = 48 MB forward buffer (Kodi default 20). A 4K
#                             debrid stream around 60 Mbit/s is about 7.5 MB/s
#                             (60 / 8 = 7.5), so 20 MB holds under 3 seconds and
#                             48 MB about 6.4 seconds (48 / 7.5 = 6.4). Modest on
#                             a 2 GB device; drop to 32 if the GUI gets tight.
#   filecache.readfactor 0  = Adaptive: fills fast, then settles at 1.5x.
KODI_CACHE_SETTINGS = (
    ('filecache.buffermode', 4, 'Cache buffer mode', 'all network filesystems'),
    ('filecache.memorysize', 48, 'Cache memory size', '48 MB'),
    ('filecache.readfactor', 0, 'Cache read factor', 'adaptive'),
)

# Weather. AF3 prints 'time, temperature' in its header whenever Kodi has a weather
# provider. That is Lune itself (weather.py).
WEATHER_ADDON_ID = 'service.kodipersonal.setup'
# Metric units everywhere (koubry02): Kodi's own option values from LangInfo.cpp
# ('c' = Celsius, 'kmh' = kilometres per hour). Asserted on every start.
METRIC_KODI_SETTINGS = (
    ('locale.temperatureunit', 'c', 'Temperature unit', 'Celsius'),
    ('locale.speedunit', 'kmh', 'Speed unit', 'km/h'),
)
# Faster startup (HANDOFF phase 1c): Kodi work at start that this streaming build
# never uses. No local library scans, no UPnP or AirPlay. The web server and
# Zeroconf are left alone (the phone remote needs them).
STARTUP_KODI_SETTINGS = (
    ('videolibrary.updateonstartup', False, 'Video library scan on start', 'off'),
    ('musiclibrary.updateonstartup', False, 'Music library scan on start', 'off'),
    ('services.upnp', False, 'UPnP', 'off'),
    ('services.airplay', False, 'AirPlay', 'off'),
)
WEATHER_KODI_SETTINGS = (
    ('weather.addon', WEATHER_ADDON_ID, 'Weather provider', 'Lune'),
    ('weather.currentlocation', 1, 'Weather location', 'first location'),
)

# TMDb Helper episode play params hotfix. TMDb Helper's newer Trakt item mapper
# (resources/tmdbhelper/lib/items/directories/mapper_standard.py, used by the
# Trakt calendar and other standard Trakt lists) builds episode items whose play
# params carry only info, tmdb_type and tmdb_id. Season and episode live in the
# infolabels but never reach the params. Clicking such an episode therefore calls
# the player with season=None, TMDb Helper falls back to its movie dictionary,
# which has no season/episode keys and returns its '_' placeholder, and Red Light
# crashes on int('_') in sources.py playback_prep. That is the For You My Calendar
# play error. The legacy Trakt path (api/trakt/items.py EPISODE_PARAMS) and the
# stacked calendar path (specified_episodes) both include season and episode,
# which is why Up Next and multi-episode stacks still play.
# The patch adds a get_params override to EpisodeItemMapper that appends season
# and episode. It is applied on every start because a TMDb Helper update replaces
# the file, it is idempotent (marker line), and it stands down by itself if
# upstream adds its own get_params to EpisodeItemMapper or the anchor text changes.
TMDBH_MAPPER_RELPATH = os.path.join(
    'resources', 'tmdbhelper', 'lib', 'items', 'directories', 'mapper_standard.py')
TMDBH_PATCH_MARKER = '# KODIPERSONAL-PATCH episode-params'
TMDBH_PATCH_ANCHOR = (
    "        infolabels['episode'] = self.meta.get('number')\n"
    "        return infolabels\n")
TMDBH_PATCH_BLOCK = (
    "\n"
    "    def get_params(self):  " + TMDBH_PATCH_MARKER + "\n"
    "        params = super().get_params()\n"
    "        params['season'] = self.meta.get('season')\n"
    "        params['episode'] = self.meta.get('number')\n"
    "        return params\n")

# TMDb Helper 6.22.0 (released 2026-11-15) rewrote its database connections and
# removed DatabaseAccess.connection. The Trakt provider add-on it pairs with is
# still 1.2.9 in the jurialmunkey omega repo, and its identifiers/database.py calls
# self.access.connection.open() in is_queried() and get_item(). Every Trakt id
# lookup then raises AttributeError, which empties the Trakt rows (calendar, next
# episodes, watchlists). Upstream fixed it in source (sync.trakt 5ca18de, TMDb
# Helper issue #2002) by using the core session instead, but has not released it.
# This hotfix makes the same one-line change on device. It only acts when the
# installed TMDb Helper has the new session API (files/dbconnection.py present and
# Database.session defined), so an older core that still has .connection is left
# alone. It is idempotent (marker), and it stands down by itself once a fixed
# sync.trakt release replaces the file (the old call is no longer present).
TRAKT_IDS_RELPATH = os.path.join(
    'resources', 'lib', 'tmdbhelper_sync_trakt', 'identifiers', 'database.py')
TRAKT_IDS_PATCH_MARKER = '# KODIPERSONAL-PATCH trakt-ids-session'
TRAKT_IDS_OLD_CALL = 'with self.access.connection.open():'
TRAKT_IDS_NEW_CALL = 'with self.session():  ' + TRAKT_IDS_PATCH_MARKER
TMDBH_DBCONNECTION_RELPATH = os.path.join(
    'resources', 'tmdbhelper', 'lib', 'files', 'dbconnection.py')
TMDBH_DBDATA_RELPATH = os.path.join(
    'resources', 'tmdbhelper', 'lib', 'files', 'dbdata.py')

# New From My Shows (trakt_calendar) only ever showed the oldest day of its week.
# The Trakt provider fetches the whole calendar window in ONE request (startdate-1
# for days+2 days, chronological, oldest first) and then slices it locally with
# limit = pmax * 20 BEFORE filtering to the window and reversing. pmax comes from
# TMDb Helper core: pmax = min(length, 8 if cacheonly else pagemulti_trakt). Widget
# paths are not cacheonly, and pagemulti_trakt is 1 (its maximum is 3), so the
# row's length=8 is ignored and only the first 20 raw items survive: about the
# out-of-window day today-8 plus part of today-7. Everything newer is cut.
# cacheonly=true would lift the cap but also stops online detail lookups, so new
# episodes would show without artwork, and pagemulti_trakt cannot go above 3 or
# be set per list. The cap exists to limit Trakt API paging, which the calendar
# does not use (one request, sliced locally), so this patch gives the calendar
# list the same 8 page ceiling cacheonly lists get: limit = min(length or pmax,
# 8) * 20. A widget without length keeps the old size. Idempotent (marker), and
# it stands down if upstream defines its own limit for calendar lists.
TRAKT_CAL_RELPATH = os.path.join(
    'resources', 'lib', 'tmdbhelper_sync_trakt', 'directories', 'lists_calendar_base.py')
TRAKT_CAL_PATCH_MARKER = '# KODIPERSONAL-PATCH calendar-limit'
TRAKT_CAL_ANCHOR = (
    "    request_url = 'calendars/{trakt_user}/shows/{trakt_path}{start_date}/{total_days}'\n")
TRAKT_CAL_BLOCK = (
    "\n"
    "    @cached_property\n"
    "    def limit(self):  " + TRAKT_CAL_PATCH_MARKER + "\n"
    "        return min(self.length or self.pmax, 8) * 20\n")


def log(msg, level=xbmc.LOGINFO):
    line = '{} {}'.format(LOG_TAG, msg)
    xbmc.log(line, level)
    try:
        if not xbmcvfs.exists(PROFILE):
            xbmcvfs.mkdirs(PROFILE)
        stamp = time.strftime('%Y-%m-%d %H:%M:%S')
        with open(LOGFILE, 'a', encoding='utf-8') as fh:
            fh.write('{} {}\n'.format(stamp, msg))
    except Exception as exc:  # never let logging crash the service
        xbmc.log('{} logfile write failed: {}'.format(LOG_TAG, exc), xbmc.LOGWARNING)


# kodipersonal.log is appended on every boot and had no size cap. Rotate it once
# per start when it passes 512 KB (512 * 1024 = 524288 bytes), keeping one
# previous file, so it cannot grow without bound on a low-storage stick.
LOGFILE_MAX_BYTES = 524288


def rotate_logfile():
    try:
        if os.path.isfile(LOGFILE) and os.path.getsize(LOGFILE) > LOGFILE_MAX_BYTES:
            disk.swap(LOGFILE, LOGFILE + '.old')
            log('Rotated kodipersonal.log (previous run kept as kodipersonal.log.old).')
    except Exception as exc:
        xbmc.log('{} log rotation failed: {}'.format(LOG_TAG, exc), xbmc.LOGWARNING)


def notify(message):
    if ADDON.getSettingBool('show_notifications'):
        note('Setup', message, 'gear', 4000)


def load_config(name):
    path = os.path.join(CONFIG_DIR, name)
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        log('Loaded config {}'.format(name))
        return data
    except Exception as exc:
        log('Failed to load config {}: {}'.format(name, exc), xbmc.LOGERROR)
        return None


def verify_dependencies():
    # Auto-heal missing/disabled required add-ons and repos. Self-contained and
    # guarded so a failure here never crashes the service.
    try:
        from resources.lib.dependencies import verify_dependencies as _verify
        _verify(auto_install=True, notify_on_failure=True)
    except Exception as exc:
        log('Dependency check failed to run: {}'.format(exc), xbmc.LOGWARNING)


def _is_secret_key(key):
    # Setting ids that hold credentials (for example TMDb Helper mdblist_apikey).
    low = key.lower()
    return any(part in low for part in ('apikey', 'api_key', 'token', 'secret', 'password'))


def _apply_addon_settings_file(name, label):
    # Apply a settings map from resources/config/<name> to the addon it names
    # (target_addon). Shared by the TMDb Helper defaults and the scrobbler
    # ownership settings so both log the same way. Returns True only when every
    # key applied, so the version gate retries next start after any failure.
    cfg = load_config(name)
    if not cfg:
        return False
    target = cfg.get('target_addon')
    if not target:
        log('{} has no target_addon; skipping.'.format(name), xbmc.LOGERROR)
        return False
    try:
        addon = xbmcaddon.Addon(target)
    except Exception:
        log('{} is not installed yet; skipping settings apply this pass.'.format(target),
            xbmc.LOGWARNING)
        return False

    applied, failed = 0, 0
    for key, value in cfg.get('settings', {}).items():
        # Never write a credential value into kodi.log or kodipersonal.log.
        shown = '(hidden)' if _is_secret_key(key) else value
        try:
            addon.setSetting(key, str(value))
            applied += 1
            if _is_secret_key(key):
                log('{} {} applied (value hidden).'.format(label, key))
        except Exception as exc:
            failed += 1
            log('Could not set {}={} : {}'.format(key, shown, exc), xbmc.LOGWARNING)
    log('{} settings applied: {} ok, {} failed.'.format(label, applied, failed))
    return failed == 0


def apply_tmdbhelper_settings():
    return _apply_addon_settings_file('tmdbhelper_settings.json', 'TMDb Helper')


def apply_trakt_module_settings():
    # Trakt provider add-on preferences (TMDb Helper 6.20+); see the config comment.
    return _apply_addon_settings_file('trakt_module_settings.json', 'TMDb Helper Trakt module')


def apply_jacktook_settings():
    # Jacktook defaults: Stremio sources on, Trakt scrobbling on, autoplay off.
    return _apply_addon_settings_file('jacktook_settings.json', 'Jacktook')


# Trakt connections. Free Trakt accounts are limited in how many third-party
# apps can be connected at once, so the build uses exactly two:
#   TMDb Helper (Trakt provider module) reads: For You, Up Next, calendar,
#     watchlist, recommendations.
#   Jacktook writes: it plays the stream, so it scrobbles and marks watched.
# The official script.trakt add-on has no job here and is disabled (left
# installed) so a leftover sign-in cannot take one of the two connections.
OFFICIAL_TRAKT_ID = 'script.trakt'
JACKTOOK_ID = 'plugin.video.jacktook'
JACKTOOK_CHECK_INTERVAL = 86400  # seconds; the TV notification repeats at most daily
_last_jacktook_notice = 0.0


def disable_official_trakt():
    details = _jsonrpc('Addons.GetAddonDetails',
                       {'addonid': OFFICIAL_TRAKT_ID, 'properties': ['enabled']})
    addon = (details.get('result') or {}).get('addon')
    if not addon:
        log('script.trakt is not installed; nothing to disable.')
        return True
    if not addon.get('enabled'):
        log('script.trakt already disabled (Jacktook owns Trakt writes).')
        return True
    from resources.lib import addonswitch
    addonswitch.set_later(OFFICIAL_TRAKT_ID, False, log)    # two Trakt connections only: TMDb Helper reads, Jacktook writes
    return True


def check_jacktook_trakt(force_notice=False):
    # Jacktook is the only thing that marks playback watched on Trakt in this
    # build (TMDb Helper scrobbling is 'never'). Logs the state every call and
    # puts a TV notification up, at most once a day, when Jacktook is not signed
    # in to Trakt or has Trakt or scrobbling switched off. Token values are never
    # read or logged; only Jacktook's own is_trakt_auth flag and user name.
    global _last_jacktook_notice
    try:
        jt = xbmcaddon.Addon(JACKTOOK_ID)
    except Exception:
        log('Jacktook is not installed yet; skipping its Trakt check.', xbmc.LOGWARNING)
        return False
    problems = []
    try:
        if jt.getSetting('trakt_enabled') != 'true':
            problems.append('Trakt is switched off in Jacktook')
        if jt.getSetting('is_trakt_auth') != 'true':
            problems.append('not signed in to Trakt')
        if jt.getSetting('trakt_scrobbling_enabled') == 'false':
            problems.append('Trakt scrobbling is off')
        user = jt.getSetting('trakt_user')
    except Exception as exc:
        log('Could not read Jacktook settings: {}'.format(exc), xbmc.LOGWARNING)
        return False
    if not problems:
        log('Jacktook Trakt OK: signed in as {}, scrobbling on.'.format(user or 'unknown'))
        return True
    log('Jacktook Trakt problem: {}. Nothing will be marked watched on Trakt. Fix: '
        'Jacktook settings > Trakt > Authorise.'.format('; '.join(problems)), xbmc.LOGWARNING)
    from resources.lib import updating
    if updating.shown():
        return False            # said later, not over the update
    now = time.time()
    if force_notice or now - _last_jacktook_notice >= JACKTOOK_CHECK_INTERVAL:
        _last_jacktook_notice = now
        note('Trakt', 'Watch progress is not linked. Press Menu, then Trakt', 'sync', 8000, True)
    return False


# Add-ons the Xbox build switches off if present. OpenWizard (a backup tool the
# upstream build shipped) raises "OpenWizard error" on every start on Kodi for
# Xbox. Disabled, not uninstalled, so re-enabling it is one click.
# Kodi's own Version Check stopped being updated after Kodi 21 and shows an
# error on every start of Kodi 22 (owner, 2026-12-23). The Xbox Store updates Kodi.
DISABLE_ADDONS = ('plugin.program.openwizard', 'service.xbmc.versioncheck')


def apply_sounds():
    """Our own sounds for the buttons (resources/lib/sounds.py)."""
    from resources.lib import sounds
    sounds.ready(log, ADDON)


def disable_unwanted_addons():
    for addon_id in DISABLE_ADDONS:
        details = _jsonrpc('Addons.GetAddonDetails',
                           {'addonid': addon_id, 'properties': ['enabled']})
        addon = (details.get('result') or {}).get('addon')
        if not addon or not addon.get('enabled'):
            continue
        from resources.lib import addonswitch
        addonswitch.set_later(addon_id, False, log)


def _read_bytes(path):
    try:
        with open(path, 'rb') as fh:
            return fh.read()
    except Exception:
        return None


def detect_device_profile():
    # Detect total RAM and return 'full' (3+ GB) or 'lite' (< 3 GB).
    # Full profile uses higher texture caps and audio passthrough; lite is conservative.
    # On Android, read /proc/meminfo. On other platforms fall back to Kodi's
    # System.Memory(total) (may be unavailable or inaccurate).
    try:
        if xbmc.getCondVisibility('System.Platform.UWP'):
            log('Kodi for Xbox / UWP detected; chose {} profile.'.format(PROFILE_XBOX))
            return PROFILE_XBOX
    except Exception:
        pass
    try:
        if os.path.exists('/proc/meminfo'):
            with open('/proc/meminfo', 'r') as fh:
                for line in fh:
                    if line.startswith('MemTotal:'):
                        parts = line.split()
                        if len(parts) >= 2:
                            total_kb = int(parts[1])
                            total_mb = total_kb // 1024
                            profile = PROFILE_FULL if total_mb >= PROFILE_THRESHOLD_MB else PROFILE_LITE
                            log('Detected {} MB RAM; chose {} profile.'.format(total_mb, profile))
                            return profile
    except Exception:
        pass
    try:
        info = xbmc.getInfoLabel('System.Memory(total)')
        if info:
            total_mb = int(info.replace('MB', '').strip())
            profile = PROFILE_FULL if total_mb >= PROFILE_THRESHOLD_MB else PROFILE_LITE
            log('Detected {} MB RAM (from Kodi); chose {} profile.'.format(total_mb, profile))
            return profile
    except Exception:
        pass
    log('Could not detect RAM; defaulting to lite profile.', xbmc.LOGWARNING)
    return PROFILE_LITE


def resolve_af3_path():
    # Returns the on-disk path to the installed AF3 skin, or None if not present.
    try:
        af3 = xbmcaddon.Addon(AF3_ID)
    except Exception:
        return None
    return xbmcvfs.translatePath(af3.getAddonInfo('path'))


def apply_skin_patches():
    """Data-driven skin edits (resources/skinpatches/*.json, engine
    resources/lib/skinpatch.py): each file is checked as valid XML before it is
    replaced, and an edit whose text no longer matches is skipped."""
    af3_path = resolve_af3_path()
    if not af3_path:
        return []
    # Files the patches need inside the skin (fonts must sit in its fonts folder).
    assets = os.path.join(ADDON_PATH, 'resources', 'skinassets')
    for root, _dirs, files in os.walk(assets):
        for name in files:
            src = os.path.join(root, name)
            rel = os.path.relpath(src, assets)
            dest = os.path.join(af3_path, rel)
            data = _read_bytes(src)
            if data is not None:
                _copy_if_different(data, os.path.dirname(dest), dest, 'Skin asset ' + rel)
    try:
        from resources.lib import skinpatch
        changed = skinpatch.apply(af3_path, os.path.join(ADDON_PATH, 'resources', 'skinpatches'), log)
        skinpatch.quicken(af3_path, log)
        return changed
    except Exception as exc:
        log('Skin patch: failed: {}'.format(exc), xbmc.LOGERROR)
        return []


def _copy_if_different(src_data, dest_dir, dest, label):
    # Copy bytes to dest only if missing or different. Returns True when the file
    # ends up in place (copied or already current), False when the copy failed.
    if _read_bytes(dest) == src_data:
        log('{} already current at destination; nothing to copy.'.format(label))
        return True
    try:
        if not os.path.isdir(dest_dir):
            os.makedirs(dest_dir, exist_ok=True)
        # A new file, never written into the old one: Kodi may be reading it, and
        # fonts changed under it end in a crash. A new typeface gets new names.
        disk.write(dest, src_data)
        log('{} copied into AF3.'.format(label))
        return True
    except Exception as exc:
        log('Could not copy {} to {}: {}. The skin folder may be read only; '
            'place the file there manually.'.format(label, dest, exc), xbmc.LOGWARNING)
        return False


def _skin_string(sid):
    return xbmc.getInfoLabel('Skin.String({})'.format(sid)) or ''


def _skin_bool(sid):
    return bool(xbmc.getCondVisibility('Skin.HasSetting({})'.format(sid)))


def _set_skin_string(sid, value):
    # Write a skin string only when it differs. Every Skin.SetString is queued on
    # the GUI thread and re-evaluates skin conditions, so blindly re-setting about
    # 40 strings on every boot is avoidable startup work. Returns True if written.
    value = '' if value is None else str(value)
    if _skin_string(sid) == value:
        return False
    # Quote the value so paths with brackets, parentheses or commas pass through
    # the builtin parser intact.
    xbmc.executebuiltin('Skin.SetString({},"{}")'.format(sid, value))
    return True


def _set_skin_bool(sid, enabled):
    # Set or clear a skin bool only when it differs. Returns True if written.
    if _skin_bool(sid) == bool(enabled):
        return False
    if enabled:
        xbmc.executebuiltin('Skin.SetBool({})'.format(sid))
    else:
        xbmc.executebuiltin('Skin.Reset({})'.format(sid))
    return True


def _reset_skin_setting(sid):
    # Skin.Reset only when the setting holds something (string value or bool on).
    # Returns True if written.
    if not _skin_string(sid) and not _skin_bool(sid):
        return False
    xbmc.executebuiltin('Skin.Reset({})'.format(sid))
    return True


def apply_colour_theme():
    # Runs on EVERY start, not gated by the version check. AF3 owns its colors
    # folder, and an AF3 update can wipe our overlay, so we re-copy it whenever
    # it is missing or differs from our bundled copy. This self-heals the theme.
    src = os.path.join(COLORS_DIR, COLOUR_FILE)
    src_data = _read_bytes(src)
    if src_data is None:
        log('Colour set source missing at {}; skipping copy.'.format(src), xbmc.LOGERROR)
        return

    af3_path = resolve_af3_path()
    if not af3_path:
        log('{} is not installed; skipping colour set copy this pass.'.format(AF3_ID))
        return

    dest_dir = os.path.join(af3_path, 'colors')
    dest = os.path.join(dest_dir, COLOUR_FILE)
    log('Colour set source: {}'.format(src))
    log('Colour set destination: {}'.format(dest))
    _copy_if_different(src_data, dest_dir, dest, 'Colour set')


def apply_background():
    # Runs on EVERY start, same self-healing pattern as the colour set. After the
    # file is in place we point AF3 at it with a skin string, but only when AF3
    # is the active skin so we never change another skin's settings.
    profile = ADDON.getSetting('device_profile') or detect_device_profile()
    bg_file = BACKGROUND_FILE_XBOX if profile == PROFILE_XBOX else BACKGROUND_FILE
    dialog_image = DIALOG_IMAGE_XBOX if profile == PROFILE_XBOX else 'Chalk'
    src = os.path.join(BACKGROUNDS_DIR, bg_file)
    src_data = _read_bytes(src)
    if src_data is None:
        log('Background source missing at {}; skipping copy.'.format(src), xbmc.LOGERROR)
        return

    af3_path = resolve_af3_path()
    if not af3_path:
        log('{} is not installed; skipping background copy this pass.'.format(AF3_ID))
        return

    dest_dir = os.path.join(af3_path, 'extras', 'backgrounds')
    dest = os.path.join(dest_dir, bg_file)
    log('Background source: {}'.format(src))
    log('Background destination: {}'.format(dest))
    in_place = _copy_if_different(src_data, dest_dir, dest, 'Background image')
    if not in_place:
        return

    if xbmc.getSkinDir() == AF3_ID:
        image = 'special://skin/extras/backgrounds/{}'.format(bg_file)
        if _set_skin_string('Background.Image', image):
            log('Set Background.Image to {}.'.format(bg_file))
        else:
            log('Background.Image already {}.'.format(bg_file))
        if _set_skin_string('Background.DialogImage', dialog_image):
            log('Set Background.DialogImage to {}.'.format(dialog_image))
    else:
        log('Active skin is {}, not {}; left background skin strings unchanged.'.format(
            xbmc.getSkinDir(), AF3_ID))


def _read_slots_manifest():
    # Supports the new manifest {active_slots:[...], known_slots:[...]} and the
    # legacy flat list [...] for backward compatibility.
    path = os.path.join(MENU_DIR, 'slots.json')
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
    except Exception as exc:
        log('Could not read slots.json: {}'.format(exc), xbmc.LOGWARNING)
        return [], []
    if isinstance(data, dict):
        return data.get('active_slots', []), data.get('known_slots', [])
    return data, []  # legacy flat list


def _is_managed_node(name):
    # Files this build owns and may retire on a device: the numbered home slots
    # (11xx widgets/submenu) and the old More Providers sub-page nodes from an
    # earlier version. Home, power and search nodes are left untouched so we
    # never clobber menus we do not manage.
    if not (name.startswith('skinvariables-shortcut-') and name.endswith('.json')):
        return False
    if 'moreprov-' in name:
        return True
    core = name[len('skinvariables-shortcut-'):-len('.json')]
    return core[:2] == '11' and core[:4].isdigit()


# AF3 3.5 splits the top bar: hubs at menu positions 0-3 are text tabs on the left
# and positions 4-7 become icon-only buttons on the right (next to the power /
# Options tray button). With six provider hubs that turned Disney+ and Prime Video
# into icons. The split lives in AF3's generator data file below; we rewrite its
# left/right position lists so every active hub is a text tab. AF3 updates replace
# the file, so this re-applies on every deploy (startup and the post-update heal).
AF3_HUBS_DATA_RELPATH = os.path.join('shortcuts', 'generator', 'data', 'base', 'home_hubs.xml')
AF3_HUB_POSITIONS = '01234567'
AF3_STOCK_LEFT_TABS = 4
AF3_HUBS_BACKUP = 'home_hubs.af3-original.xml'


def _af3_hub_positions_re(name):
    return re.compile(r'(<list name="{}">\s*<value name="positions">)([0-9]*)(</value>)'.format(name))


def patch_af3_hub_tabs(hub_count):
    # Returns True when the file was changed (caller forces a template rebuild).
    af3_path = resolve_af3_path()
    if not af3_path:
        log('Hub tabs: {} is not installed; skipping.'.format(AF3_ID))
        return False
    path = os.path.join(af3_path, AF3_HUBS_DATA_RELPATH)
    if not os.path.isfile(path):
        log('Hub tabs: {} not found (AF3 before 3.5 has no left/right split); '
            'nothing to patch.'.format(AF3_HUBS_DATA_RELPATH))
        return False
    data = _read_bytes(path)
    if not data:
        log('Hub tabs: could not read {} or it is empty; skipping.'.format(path), xbmc.LOGWARNING)
        return False
    text = data.decode('utf-8')
    left_re, right_re = _af3_hub_positions_re('left'), _af3_hub_positions_re('right')
    left_m, right_m = left_re.search(text), right_re.search(text)
    if not left_m or not right_m:
        log('Hub tabs: left/right position lists not found in {}; AF3 changed the '
            'format, leaving it alone.'.format(AF3_HUBS_DATA_RELPATH), xbmc.LOGWARNING)
        return False
    tabs = max(AF3_STOCK_LEFT_TABS, min(len(AF3_HUB_POSITIONS), int(hub_count)))
    want_left, want_right = AF3_HUB_POSITIONS[:tabs], AF3_HUB_POSITIONS[tabs:]
    have_left, have_right = left_m.group(2), right_m.group(2)
    if (have_left, have_right) == (want_left, want_right):
        log('Hub tabs: AF3 already shows {} hubs as tabs (left {}, right {}); '
            'nothing to change.'.format(tabs, have_left, have_right or 'none'))
        return False
    new_text = left_re.sub(lambda m: m.group(1) + want_left + m.group(3), text, count=1)
    new_text = right_re.sub(lambda m: m.group(1) + want_right + m.group(3), new_text, count=1)
    # Keep AF3's own file once per AF3 version for reference and manual rollback.
    try:
        backup = os.path.join(PROFILE, AF3_HUBS_BACKUP)
        if _read_bytes(backup) != data and have_left == AF3_HUB_POSITIONS[:AF3_STOCK_LEFT_TABS]:
            with open(backup, 'wb') as fh:
                fh.write(data)
            log('Hub tabs: saved AF3 original to {}'.format(backup))
    except Exception as exc:
        log('Hub tabs: could not save backup: {}'.format(exc), xbmc.LOGWARNING)
    # Write through a temp file and swap it in, so an interrupted write can
    # never leave AF3 with an empty data file (that drops the whole hub bar).
    tmp = path + '.kodipersonal.tmp'
    try:
        with open(tmp, 'wb') as fh:
            fh.write(new_text.encode('utf-8'))
        if os.path.getsize(tmp) < len(new_text.encode('utf-8')) or os.path.getsize(tmp) == 0:
            raise IOError('short write to {}'.format(tmp))
        disk.swap(tmp, path)
    except Exception as exc:
        log('Hub tabs: could not write {}: {}'.format(path, exc), xbmc.LOGERROR)
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False
    log('Hub tabs: AF3 left/right split changed from {}/{} to {}/{} so all {} hubs '
        'are text tabs.'.format(have_left, have_right or 'none', want_left,
                                want_right or 'none', hub_count))
    return True


def deploy_menu():
    # Runs on EVERY start, not version-gated. Deploys all skinvariables menu
    # files into the AF3 node folder, sets the HomeSwitcher slot strings, clears
    # stale slots from previous versions, and asks SkinVariables to rebuild so
    # rows render without a cold restart. All ops are guarded.
    if not os.path.isdir(MENU_DIR):
        log('Menu source folder missing at {}; skipping menu deploy.'.format(MENU_DIR),
            xbmc.LOGERROR)
        return

    target_dir = xbmcvfs.translatePath(SKINVARS_NODES)
    try:
        if not os.path.isdir(target_dir):
            os.makedirs(target_dir, exist_ok=True)
            log('Created skinvariables node folder {}'.format(target_dir))
    except Exception as exc:
        log('Could not create menu target dir {}: {}'.format(target_dir, exc), xbmc.LOGWARNING)
        return

    try:
        names = sorted(n for n in os.listdir(MENU_DIR)
                       if n.startswith('skinvariables-shortcut-') and n.endswith('.json'))
    except Exception as exc:
        log('Could not list menu source folder {}: {}'.format(MENU_DIR, exc), xbmc.LOGWARNING)
        return

    from resources.lib import tabs
    away = tabs.hidden()
    deployed_names = set()
    changed = False
    for name in names:
        src = os.path.join(MENU_DIR, name)
        dest = os.path.join(target_dir, name)
        src_data = _read_bytes(src)
        if src_data is None:
            log('Could not read menu file {}; skipping.'.format(src), xbmc.LOGWARNING)
            continue
        if name == 'skinvariables-shortcut-hubs.json' and away:
            src_data = tabs.hubs(src_data, away)
        deployed_names.add(name)
        if _read_bytes(dest) == src_data:
            log('Menu file {} already current.'.format(name))
            continue
        try:
            with open(dest, 'wb') as fh:
                fh.write(src_data)
            changed = True
            log('Menu file {} deployed.'.format(name))
        except Exception as exc:
            log('Could not deploy menu file {} to {}: {}'.format(name, dest, exc),
                xbmc.LOGWARNING)

    # Remove only the node files we manage and no longer ship (old 11xx slots
    # like 1105/1106, and the retired moreprov sub-page nodes). Home, power and
    # search nodes are deliberately left in place.
    try:
        for existing in os.listdir(target_dir):
            if existing not in deployed_names and _is_managed_node(existing):
                os.remove(os.path.join(target_dir, existing))
                changed = True
                log('Removed stale deployed node file {}'.format(existing))
    except Exception as exc:
        log('Could not prune stale node files: {}'.format(exc), xbmc.LOGWARNING)

    active = xbmc.getSkinDir()
    if active != AF3_ID:
        log('Active skin is {}, not {}; left HomeSwitcher slots unchanged and '
            'skipped skin reload.'.format(active, AF3_ID))
        return

    active_slots, known_slots = _read_slots_manifest()
    # Room in the bar for every tab, also one that is hidden for now.
    hub_count = sum(1 for entry in active_slots
                    if entry.get('slot') and entry.get('slot') != 'home')
    active_slots = [entry for entry in active_slots if entry.get('slot') not in away]
    if away:
        log('Tabs: hidden until set up: {}.'.format(', '.join(sorted(away))))
    active_ids = {entry.get('slot') for entry in active_slots if entry.get('slot')}

    # Clear any known slot that is NOT in the active set (migrates away from old
    # layouts, e.g. the previous Disney+/Prime Video on 1105/1106).
    # Switch off inactive slots. Only the Toggle (which decides whether AF3 shows
    # the hub) and the Name are cleared. Mode is left alone on purpose: AF3's
    # startup refills an empty Mode on every load (for example 1107 and 1108 to
    # Wall), so clearing it would look like a change on every boot and force a
    # rebuild and skin reload each time. Up to 0.8.5 every inactive slot counted
    # as a change regardless, which is exactly what forced that per-boot reload.
    for slot in known_slots:
        if slot not in active_ids:
            cleared = False
            for sid in ('HomeSwitcher.{}.Name', 'homeswitcher.{}.toggle'):
                cleared = _reset_skin_setting(sid.format(slot)) or cleared
            if cleared:
                changed = True
                log('Switched off stale HomeSwitcher slot {}.'.format(slot))

    for entry in active_slots:
        slot = entry.get('slot')
        name = entry.get('name')
        toggle = str(entry.get('toggle', 'true')).lower()
        if not slot:
            continue
        written = _set_skin_string('HomeSwitcher.{}.Name'.format(slot), name)
        # The home slot is always present, so it carries no toggle; the custom
        # slots are toggled on.
        if toggle == 'true':
            written = _set_skin_string('homeswitcher.{}.toggle'.format(slot), 'true') or written
        # Layout per tab from lists.json (Simple = the design's cinema layout).
        written = _set_skin_string('homeswitcher.{}.mode'.format(slot), entry.get('mode') or 'Standard') or written
        # Hub type must be Custom (widget rows). Up to 0.9.6 a non-Custom type was
        # reset to empty, but AF3's startup refills an EMPTY type with its stock
        # default for that slot (1106 NextAired, 1107 LiveTV, 1108 Addons), so the
        # Disney+ and Prime Video pages rendered AF3's Next Aired / Live TV hubs
        # instead of our rows (Next Aired with no library also froze the GUI).
        # Write Custom explicitly so the startup default never applies.
        # koubry02 Xbox build: a 'stock' section carries one of AF3's own hub types
        # in hub_type (LiveTV for the Live TV page); every other slot is Custom.
        if slot != 'home':
            hub_type = entry.get('hub_type') or 'Custom'
            type_sid = 'homeswitcher.{}.type'.format(slot)
            previous = _skin_string(type_sid)
            if _set_skin_string(type_sid, hub_type):
                written = True
                log('Set HomeSwitcher slot {} type to {} (was {}).'.format(
                    slot, hub_type, previous or 'empty'))
        if written:
            changed = True
            log('Set HomeSwitcher slot {} ({}): Name{}, mode.'.format(
                slot, name, ', toggle' if toggle == 'true' else ''))
        else:
            log('HomeSwitcher slot {} ({}) already current.'.format(slot, name))

    # AF3 3.5+ shows only 4 hubs as text tabs; widen the tab list to every active
    # hub. The generator hash ignores this data file, so a change here must also
    # force the rebuild below.
    try:
        if patch_af3_hub_tabs(hub_count):
            changed = True
    except Exception as exc:
        log('Hub tabs: patch failed: {}'.format(exc), xbmc.LOGERROR)

    # The home menu is compiled by SkinVariables into a generator includes file
    # (script-skinvariables-generator-includes-.xml); dropping node JSON alone
    # does not update it, and the generator's own hash check ignores node-data
    # changes. So when anything changed we force a rebuild: action=buildtemplate
    # with force bypasses that gate, recompiles the includes from our nodes
    # (including any Custom_Submenu subgroups), and reloads the
    # skin itself, so the new rows actually appear without a cold restart.
    if changed:
        from resources.lib import updating
        updating.reload(updating.build_menu)
        log('Menu changed; SkinVariables template rebuild and skin reload.')
    else:
        log('No menu changes; SkinVariables rebuild not needed.')
    return changed


def tabs_outdated():
    """True when the top bar in the skin does not match what is set up now."""
    from resources.lib import tabs
    name = 'skinvariables-shortcut-hubs.json'
    src = _read_bytes(os.path.join(MENU_DIR, name))
    have = _read_bytes(os.path.join(xbmcvfs.translatePath(SKINVARS_NODES), name))
    if not src or not have:
        return False
    away = tabs.hidden()
    return have != (tabs.hubs(src, away) if away else src)


def refresh_tabs(monitor):
    """After signing in or out: show or hide the YouTube and Live TV tabs."""
    try:
        from resources.lib import tabs
        tabs.sync_addons(ADDON, log)    # before the tab shows, after it is gone
        from resources.lib import updating
        if tabs_outdated() and deploy_menu():
            back = updating.wait_for_reload(monitor)
            updating.hide()
            if back:
                apply_skin_settings()
    except Exception as exc:
        log('Tabs: could not refresh: {}'.format(exc), xbmc.LOGERROR)


def apply_skin_settings():
    # Apply the curated, portable AF3 skin settings that define the ThoughtStream
    # look: bools via Skin.SetBool / Skin.Reset, strings via Skin.SetString. Runs
    # only when AF3 is the active skin, and self-heals the look on every start.
    if xbmc.getSkinDir() != AF3_ID:
        log('Active skin is not {}; skipping skin settings.'.format(AF3_ID))
        return
    cfg = load_config(SKIN_SETTINGS_FILE)
    if not cfg:
        return
    bools = cfg.get('bools', {})
    strings = cfg.get('strings', {})
    # Each setting is read first and written only when it differs, so a steady
    # state boot issues no skin builtins at all. Counts are of writes made.
    nb = 0
    for sid, val in bools.items():
        try:
            if _set_skin_bool(sid, val is True or str(val).lower() == 'true'):
                nb += 1
        except Exception as exc:
            log('Could not set bool {}: {}'.format(sid, exc), xbmc.LOGWARNING)
    ns = 0
    for sid, val in strings.items():
        if val is None or val == '':
            continue
        try:
            if _set_skin_string(sid, val):
                ns += 1
        except Exception as exc:
            log('Could not set string {}: {}'.format(sid, exc), xbmc.LOGWARNING)
    nr = 0
    for sid in cfg.get('reset', []):
        try:
            if _reset_skin_setting(sid):
                nr += 1
        except Exception as exc:
            log('Could not reset {}: {}'.format(sid, exc), xbmc.LOGWARNING)
    log('Skin settings checked ({} bool(s), {} string(s), {} reset(s)); wrote {} bool(s), '
        '{} string(s), {} reset(s).'.format(len(bools), len(strings),
                                            len(cfg.get('reset', [])), nb, ns, nr))


def apply_viewtypes():
    # Deploy the SkinVariables view-type map so list and poster views match the
    # build. Self-healing copy, same pattern as the theme assets.
    src = os.path.join(CONFIG_DIR, VIEWTYPES_FILE)
    src_data = _read_bytes(src)
    if src_data is None:
        log('View types source missing at {}; skipping.'.format(src), xbmc.LOGERROR)
        return
    dest = xbmcvfs.translatePath(VIEWTYPES_DEST)
    dest_dir = os.path.dirname(dest)
    log('View types destination: {}'.format(dest))
    _copy_if_different(src_data, dest_dir, dest, 'View types')


def apply_advancedsettings(profile=None):
    # Deploy advancedsettings.xml into the user profile to cap caches and give a
    # low-RAM device more headroom. Self-healing copy; only takes effect after a
    # Kodi restart, since Kodi reads advancedsettings.xml at startup.
    # If profile is not given, detect RAM and choose 'lite' or 'full'.
    if profile is None:
        profile = detect_device_profile()

    # Check if profile switched (full -> lite or vice versa) and clear texture
    # cache once so the new caps apply to all cached art.
    stored_profile = ADDON.getSetting('device_profile')
    if stored_profile and stored_profile != profile:
        log('Device profile changed from {} to {}; will clear texture cache.'.format(
            stored_profile, profile))
        ADDON.setSetting('texturecache_cleared', '')
    ADDON.setSetting('device_profile', profile)

    src = os.path.join(CONFIG_DIR, 'advancedsettings-{}.xml'.format(profile))
    src_data = _read_bytes(src)
    if src_data is None:
        log('advancedsettings-{}.xml source missing at {}; skipping.'.format(profile, src),
            xbmc.LOGERROR)
        return
    dest = xbmcvfs.translatePath(ADVANCEDSETTINGS_DEST)
    dest_dir = os.path.dirname(dest)
    log('advancedsettings destination: {} (profile: {})'.format(dest, profile))
    if _copy_if_different(src_data, dest_dir, dest, 'advancedsettings.xml'):
        log('advancedsettings.xml in place; takes effect on next Kodi restart.')


def _delete_dir_contents(path):
    # Remove everything inside a directory (files and subfolders), returning the
    # count removed. Guarded per entry so one failure does not stop the rest.
    if not os.path.isdir(path):
        log('Nothing to clear, folder not present: {}'.format(path))
        return 0
    count = 0
    for name in os.listdir(path):
        full = os.path.join(path, name)
        try:
            if os.path.isdir(full):
                shutil.rmtree(full, ignore_errors=True)
            else:
                os.remove(full)
            count += 1
            log('Deleted {}'.format(full))
        except Exception as exc:
            log('Could not delete {}: {}'.format(full, exc), xbmc.LOGWARNING)
    return count


def _revision_done(marker, revision, label):
    # True when a one-time job (see the *_REVISION constants) has already run.
    # A marker holding an old addon version means the job ran under the legacy
    # per-version gate; count that as done and rewrite it to the revision so the
    # next service update does not re-run the job.
    current = ADDON.getSetting(marker)
    if current == revision:
        log('{} already done for revision {}; skipping.'.format(label, revision))
        return True
    # Only an addon version number (for example 0.8.5) is a legacy per-version
    # marker. An older revision name (for example traktsync-1) means the job is
    # due again; up to 0.8.8 any non-empty marker counted as done, so bumping a
    # revision could never re-run its job.
    if current and re.match(r'^\d+(\.\d+)+$', current):
        ADDON.setSetting(marker, revision)
        log('{} already ran under the old per-version gate (marker {}); recorded '
            'revision {} so updates no longer re-run it.'.format(label, current, revision))
        return True
    return False


def apply_playback_settings():
    # Apply playback settings (audio passthrough, refresh rate) for the device
    # profile: playback_settings.json holds one map per profile (full, xbox);
    # lite devices get none. Uses the read first, write only if different pattern.
    profile = ADDON.getSetting('device_profile') or PROFILE_LITE
    cfg = load_config('playback_settings.json')
    if not cfg:
        return
    settings = dict((cfg.get('profiles') or {}).get(profile, {}))
    if 'videoplayer.adjustrefreshrate' in settings and ADDON.getSetting('film_24hz') == 'true':
        settings['videoplayer.adjustrefreshrate'] = 2       # Playback > Film motion at 24 Hz
    if not settings:
        log('No playback settings for the {} profile; leaving audio and video as is.'.format(profile))
        return

    # Kodi hides a passthrough format setting (E-AC3, DTS, TrueHD, DTS-HD) when
    # the audio output does not report that format, and GetSettingValue then
    # returns an error instead of a value. Up to 0.9.6 that missing value counted
    # as "different", so those settings were logged as changed on every start
    # while nothing was written. Unavailable settings are now skipped and logged
    # once per start, and a write only counts when Kodi accepts it.
    applied, skipped, unavailable, failed = 0, 0, [], 0
    for key, desired in settings.items():
        try:
            resp = json.loads(xbmc.executeJSONRPC(json.dumps({
                'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue',
                'params': {'setting': key}})) or '{}')
            if 'error' in resp or 'value' not in resp.get('result', {}):
                unavailable.append(key)
                continue
            actual_value = resp['result']['value']

            if actual_value == desired:
                skipped += 1
                continue
            result = json.loads(xbmc.executeJSONRPC(json.dumps({
                'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.SetSettingValue',
                'params': {'setting': key, 'value': desired}})) or '{}')
            if 'error' in result or result.get('result') is False:
                failed += 1
                log('Playback setting {} could not be set to {} (was {}): {}'.format(
                    key, desired, actual_value, result.get('error', result)), xbmc.LOGWARNING)
                continue
            log('Playback setting {} changed from {} to {}.'.format(key, actual_value, desired))
            _UNSAVED.add(key)
            applied += 1
        except Exception as exc:
            failed += 1
            log('Could not apply playback setting {}: {}'.format(key, exc), xbmc.LOGWARNING)

    if unavailable:
        log('Playback settings not offered by this audio output, left as is: {}.'.format(
            ', '.join(unavailable)))
    if applied or failed:
        log('Playback settings applied: {} changed, {} already correct, {} failed, '
            '{} unavailable.'.format(applied, skipped, failed, len(unavailable)))
    else:
        log('Playback settings already correct ({} checked, {} unavailable).'.format(
            skipped, len(unavailable)))


def clear_texture_cache_once():
    # One-time picture cache clear so the imageres/fanartres caps in
    # advancedsettings.xml take effect for pictures cached before. Once per
    # TEXTURE_CLEAR_REVISION (bump it only when the caps change).
    #
    # Kodi removes them itself, one by one (Textures.RemoveTexture). This used to
    # delete the picture database while Kodi had it open: the next add-on update
    # check, which a first start asks for a moment later, then crashed Kodi
    # (CRepositoryUpdateJob, found 2026-12-23).
    if _revision_done('texturecache_cleared', TEXTURE_CLEAR_REVISION, 'Texture cache clear'):
        return
    resp = _jsonrpc('Textures.GetTextures', {'properties': ['url']})
    if 'result' not in resp:
        log('Texture cache clear: Kodi did not list its pictures; next time.', xbmc.LOGWARNING)
        return
    ids = [t['textureid'] for t in resp['result'].get('textures') or [] if 'textureid' in t]
    ADDON.setSetting('texturecache_cleared', TEXTURE_CLEAR_REVISION)
    log('Texture cache clear for revision {}: {} picture(s).'.format(TEXTURE_CLEAR_REVISION, len(ids)))

    def work():
        monitor, started = xbmc.Monitor(), time.time()
        for count, tid in enumerate(ids):
            _jsonrpc('Textures.RemoveTexture', {'textureid': tid})
            if count % 20 == 19 and monitor.waitForAbort(0.05):
                return
        log('Texture cache clear done in {:.1f} s.'.format(time.time() - started))
    if ids:
        import threading
        threading.Thread(target=work, name='kodipersonal-pictures', daemon=True).start()


def _jsonrpc(method, params):
    # Minimal JSON-RPC helper. Returns the parsed response dict, or {} on error.
    request = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    try:
        answer = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
    except Exception as exc:
        log('JSON-RPC {} failed: {}'.format(method, exc), xbmc.LOGWARNING)
        return {}
    if method == 'Settings.SetSettingValue':
        _UNSAVED.add(params.get('setting'))
    return answer


# Kodi settings changed since they were last written to disk. Kodi itself only
# writes them on a clean exit, and an Xbox closes apps without one: a choice
# made in our pages was then gone at the next start, while our own "done" flag
# was not.
_UNSAVED = set()


def save_kodi_settings():
    if _UNSAVED:
        _UNSAVED.clear()
        # Kodi writes all its settings after any skin setting (SkinBuiltins.cpp).
        xbmc.executebuiltin('Skin.SetBool(KodiPersonal.Saved)')


def _kodi_major():
    # Best-effort Kodi major version from System.BuildVersion, e.g. "21.2 (...)".
    build = xbmc.getInfoLabel('System.BuildVersion') or ''
    try:
        return int(build.split('.', 1)[0].strip())
    except Exception:
        return 0


def _texture_db_names():
    # Textures*.db filenames present, so we can confirm the expected name
    # (Textures13.db on Kodi 19-21) and log anything different on a newer Kodi.
    dbdir = xbmcvfs.translatePath('special://database/')
    names = []
    try:
        for name in os.listdir(dbdir):
            low = name.lower()
            if low.startswith('textures') and low.endswith('.db'):
                names.append(name)
    except Exception as exc:
        log('Could not list database dir {}: {}'.format(dbdir, exc), xbmc.LOGWARNING)
    return names


def _texture_lastused_epoch(value):
    # Parse a Textures.GetTextures lastused value ("YYYY-MM-DD HH:MM:SS", local
    # time) to epoch seconds. Returns None if empty or unparseable.
    if not value:
        return None
    try:
        return time.mktime(time.strptime(value, '%Y-%m-%d %H:%M:%S'))
    except Exception:
        return None


def prune_texture_cache():
    # Scheduled maintenance for data efficiency: remove cached textures not used
    # recently so the texture cache does not grow without bound on a low-storage
    # stick. Runs at most once per PRUNE_INTERVAL_SECONDS, tracked by the stored
    # timestamp texturecache_pruned so it does not run every start. Uses JSON-RPC
    # (Textures.GetTextures / Textures.RemoveTexture) so Kodi manages the locked
    # database and the cached files itself; we never touch the DB file directly
    # here. Fully guarded so nothing can crash the service.
    now = time.time()
    try:
        last = float(ADDON.getSetting('texturecache_pruned') or 0)
    except Exception:
        last = 0

    # Only run if at least the interval has elapsed. now - last must be
    # >= 604800 (7 days). On a fresh device last is 0, so it runs once and stamps.
    if last and (now - last) < PRUNE_INTERVAL_SECONDS:
        hours_left = int((PRUNE_INTERVAL_SECONDS - (now - last)) // 3600)
        log('Texture prune not due yet (about {} h remaining); skipping.'.format(hours_left))
        return

    log('===== Texture cache prune start ({}) ====='.format(
        time.strftime('%Y-%m-%d %H:%M:%S')))
    log('Kodi major version {}; texture DB present: {}'.format(
        _kodi_major(), ', '.join(_texture_db_names()) or 'none'))

    try:
        cutoff = now - PRUNE_STALE_SECONDS  # last used before this = stale
        # lastused is exposed inside each size entry, not at the texture level,
        # so request the sizes property and read lastused from it. sizes is the
        # smallest property set that carries lastused, keeping the response lean
        # on a low-RAM device; the textureid needed for removal is always given.
        resp = _jsonrpc('Textures.GetTextures', {'properties': ['sizes']})
        textures = resp.get('result', {}).get('textures', []) if resp else []
        examined = len(textures)
        removed = 0
        errors = 0
        for tex in textures:
            # Use the most recent lastused across the texture's size entries as
            # its freshness. Skip textures with no usable lastused (for example
            # just-cached art) or that are still within the stale window.
            epochs = [ep for ep in (
                _texture_lastused_epoch(s.get('lastused'))
                for s in (tex.get('sizes') or [])) if ep is not None]
            epoch = max(epochs) if epochs else None
            if epoch is None or epoch >= cutoff:
                continue
            tid = tex.get('textureid')
            if tid is None:
                continue
            result = _jsonrpc('Textures.RemoveTexture', {'textureid': tid})
            if result and 'error' not in result:
                removed += 1
            else:
                errors += 1
        ADDON.setSetting('texturecache_pruned', str(int(now)))
        # PRUNE_STALE_SECONDS // 86400 = 2592000 // 86400 = 30 (days), for the log.
        log('Texture prune done: examined {}, removed {} stale (unused > {} days), '
            '{} error(s).'.format(examined, removed, PRUNE_STALE_SECONDS // 86400, errors))
    except Exception as exc:
        log('Texture cache prune failed: {}'.format(exc), xbmc.LOGERROR)
    log('===== Texture cache prune end =====')


def enforce_addon_update_policy():
    # Two Kodi policies decide whether this build can update itself. They are
    # easy to confuse and 0.7.9 confused them, which caused a regression:
    #   general.addonupdates  Updates: 0 install automatically, 1 notify only,
    #                         2 never check. 2, see the end.
    #   addons.updatemode     Update official add-ons from: 0 official
    #                         repositories only, 1 any repositories. The build
    #                         needs 1.
    # Why 1 matters: script.module.infotagger is installed from Kodi's official
    # repository (origin repository.xbmc.org), and jurialmunkey ships newer
    # InfoTagger builds than the official repo carries. With the policy at 0,
    # Kodi's resolver (CAddonRepos::GetLatestAddonVersionFromAllRepos) only
    # considers the official version for an official-origin addon, so when TMDb
    # Helper requires a newer InfoTagger the update fails with 'The dependency on
    # script.module.infotagger version X could not be satisfied'. 0.7.9 forced
    # addons.updatemode to 0 by mistake; this asserts the correct values, reading
    # first and writing only what differs. Guarded and logged.
    #
    # Since 1.0.39 every add-on that is not ours is held at its version by
    # resources/lib/freeze.py. Kodi loads those rows at start only, so while new
    # rows wait for a restart nothing may install.
    # Since 1.0.60 ours do not update by themselves either (owner, 2026-12-28:
    # "never interupt watching ... I trigger it manually"). Kodi stays on 2, which
    # also keeps its own messages away; updates.py looks and says it on Home, and
    # update_page.py puts it on 0 for the moment he asks for it.
    home = xbmcgui.Window(10000)
    freeze_on = ADDON.getSetting('freeze_addon_updates') != 'false'
    safe = True
    try:
        from resources.lib import freeze
        if freeze_on or ADDON.getSetting('freeze_was_on') == 'true':
            changed = freeze.apply(xbmcvfs.translatePath('special://database/'), freeze_on)
            ADDON.setSetting('freeze_was_on', 'true' if freeze_on else 'false')
            if changed:
                home.setProperty('kodipersonal.freeze_pending', '1')
                log('Update freeze: {} add-on rule(s) changed; active from the next Kodi '
                    'start.'.format(changed))
        safe = not freeze_on or home.getProperty('kodipersonal.freeze_pending') != '1'
    except Exception as exc:
        safe = not freeze_on
        log('Update freeze: could not write the rules ({}); no updates.'.format(exc), xbmc.LOGWARNING)
    home.setProperty('kodipersonal.update_wait', '' if safe else '1')
    _assert_kodi_settings((
        ('general.addonupdates', 2, 'Updates', 'only when asked for'),
        ('addons.updatemode', 1, 'Update official add-ons from', 'any repositories'),
    ), 'Update policy')


def apply_startup_settings():
    _assert_kodi_settings(STARTUP_KODI_SETTINGS, 'Startup setting')


# Startup timing (HANDOFF phase 1c): every step of the service's start is timed and
# logged as "Startup timing: <step> <seconds>", plus the moment Home is first
# idle, so a Kodi log shows where the start time goes.
STARTUP_TIMED_STEPS = (
    'patch_tmdbhelper_episode_params', 'patch_trakt_identifiers_session',
    'patch_trakt_calendar_limit', 'purge_addon_package_cache', 'detect_device_profile',
    'apply_colour_theme', 'apply_background', 'apply_skin_settings', 'apply_viewtypes',
    'apply_advancedsettings', 'clear_texture_cache_once', 'deploy_menu',
    'install_tmdbhelper_players', 'apply_subtitle_settings', 'apply_subtitle_look', 'apply_screensaver',
    'apply_splash', 'patch_af3_loading_screen', 'patch_af3_search_back',
    'patch_af3_home_back', 'apply_keymap', 'enforce_addon_update_policy',
    'apply_cache_settings', 'apply_startup_settings', 'apply_weather', 'retire_addons', 'apply_clock_once',
    'apply_playback_settings', 'check_trakt_auth', 'disable_official_trakt',
    'disable_unwanted_addons', 'check_jacktook_trakt', 'apply_sounds',
)
# One step that fails must not take the others with it: without the service there
# is no Menu button, no next episode and no setup page. Every step here is caught
# on its own and answers this instead (None when not listed).
GUARDED_STEPS = STARTUP_TIMED_STEPS + (
    'mend_settings', 'rotate_logfile', 'full_pass_due', 'record_full_pass', 'record_af3_menu_version',
    'refresh_tmdbhelper_widgets', 'repair_trakt_sync', 'apply_skin_patches',
    'patch_jacktook_source_rules', 'apply_branding', 'log_addon_inventory',
    'needs_apply', 'run_setup', 'home_tab_name', 'prune_texture_cache',
    'verify_dependencies', 'heal_menu_after_skin_update', 'hourly_maintenance',
)
STEP_FALLBACK = {'detect_device_profile': PROFILE_XBOX, 'full_pass_due': True}
FAILED_STEPS = set()
FAILED_PASSES = 'failed_passes'
SERVICE_STARTED_AT = time.time()


def _install_startup_timing():
    import functools
    module = globals()
    for name in GUARDED_STEPS:
        fn = module.get(name)
        if not callable(fn) or getattr(fn, '_timed', False):
            continue

        def make(fn, name):
            @functools.wraps(fn)
            def timed(*args, **kwargs):
                started = time.time()
                try:
                    return fn(*args, **kwargs)
                except Exception:
                    import traceback
                    FAILED_STEPS.add(name)
                    log('Step {} failed, going on without it: {}'.format(
                        name, traceback.format_exc()), xbmc.LOGERROR)
                    return STEP_FALLBACK.get(name)
                finally:
                    if name in STARTUP_TIMED_STEPS:
                        log('Startup timing: {} {:.2f} s'.format(name, time.time() - started))
            timed._timed = True
            return timed
        module[name] = make(fn, name)


def mend_settings():
    from resources.lib import keepsafe
    keepsafe.check(log)


def log_addon_inventory():
    """Once per service version: log every installed add-on (id, version,
    enabled) so the startup clean-up (HANDOFF phase 1c) can pick what to remove
    from real data."""
    if ADDON.getSetting('inventory_logged') == SERVICE_VERSION:
        return
    resp = _jsonrpc('Addons.GetAddons', {'properties': ['version', 'enabled']})
    addons = (resp or {}).get('result', {}).get('addons', [])
    for a in sorted(addons, key=lambda x: x.get('addonid', '')):
        log('Add-on inventory: {} {} {}'.format(
            a.get('addonid'), a.get('version'), 'on' if a.get('enabled') else 'off'))
    log('Add-on inventory: {} add-ons.'.format(len(addons)))
    ADDON.setSetting('inventory_logged', SERVICE_VERSION)


def apply_cache_settings():
    # Video buffer settings (see KODI_CACHE_SETTINGS). Read first, written only
    # when different, so a steady state boot changes nothing.
    _assert_kodi_settings(KODI_CACHE_SETTINGS, 'Cache setting')


def _assert_kodi_settings(wanted, purpose):
    # Shared read-then-write helper for Kodi GUI settings via JSON-RPC.
    for setting, value, label, meaning in wanted:
        try:
            resp = _jsonrpc('Settings.GetSettingValue', {'setting': setting})
            if not resp or 'error' in resp:
                # For example the filecache.* settings do not exist before Kodi 21.
                log('{} {} is not available on this Kodi ({}); skipping.'.format(
                    purpose, setting, resp.get('error') if resp else 'no response'),
                    xbmc.LOGWARNING)
                continue
            current = resp.get('result', {}).get('value')
            if current == value:
                log('{} already {} ({}); nothing to change.'.format(label, value, meaning))
                continue
            log('{} is {}; setting {} to {} ({}).'.format(
                label, current, setting, value, meaning))
            result = _jsonrpc('Settings.SetSettingValue', {'setting': setting, 'value': value})
            if result and 'error' not in result:
                log('{} set to {} ({}).'.format(label, value, meaning))
            else:
                log('Could not set {}: {}'.format(setting, result), xbmc.LOGWARNING)
        except Exception as exc:
            log('{} check for {} failed to run: {}'.format(purpose, setting, exc),
                xbmc.LOGWARNING)


def apply_clock_once():
    # Once; Kodi's own settings can change them back.
    # 14:30 everywhere: the clock in the corner had no AM or PM while "Ends at"
    # did (owner, 2026-12-23).
    # A on something half watched goes on where it was, as the button bar says,
    # without asking first; "Play from beginning" is under X (2026-12-27).
    for mark, setting, value, said in (
            ('clock_24h_v1', 'locale.use24hourclock', '24hours', 'Clock: 24 hours.'),
            ('resume_v1', 'myvideos.playaction', 2, 'Half watched: Play goes on, without a question.'),
            ('resume_a_v1', 'myvideos.selectaction', 2, 'Half watched: A goes on, without a question.')):
        try:
            if ADDON.getSetting(mark) == 'true':
                continue
            result = _jsonrpc('Settings.SetSettingValue', {'setting': setting, 'value': value})
            if result and 'error' not in result:
                ADDON.setSetting(mark, 'true')
                log(said)
            else:
                log('{} could not be set: {}'.format(setting, result), xbmc.LOGWARNING)
        except Exception as exc:
            log('{}: {}'.format(setting, exc), xbmc.LOGWARNING)


def apply_weather():
    _assert_kodi_settings(METRIC_KODI_SETTINGS, 'Unit setting')
    _assert_kodi_settings(WEATHER_KODI_SETTINGS, 'Weather setting')


def check_trakt_auth():
    # Diagnostic only, this changes nothing. TMDb Helper gates scrobbling on a
    # Home window property called TraktIsAuth, which holds the token expiry stamp
    # and is written by TMDb Helper's own service when the Trakt token refreshes
    # successfully (its lib/api/trakt/token.py). If that refresh fails the property
    # stays empty and scrobbling silently stops, while cached widget rows still
    # render, so the build looks fine but nothing gets marked watched. We only read
    # and log it so there is evidence in the log. Fully guarded.
    # The property names carry TMDb Helper's 'TMDbHelper.' prefix: its
    # get_property (script.module.jurialmunkey window.py) prepends it to every
    # name. Up to 0.8.5 this read the bare names, which never exist, so the log
    # always reported EMPTY even on a healthy device.
    try:
        window = xbmcgui.Window(10000)
        value = window.getProperty(TRAKT_AUTH_PROPERTY)
        attempts = window.getProperty(TRAKT_ATTEMPTS_PROPERTY) or '0'
        if not _tmdbhelper_has_trakt_token():
            log('Trakt auth: TMDb Helper has NO stored Trakt token. This is why Up '
                'Next is empty and why a Trakt login dialog appears on every launch '
                '(TMDb Helper drops the token after repeated refresh failures). '
                'Fix: TMDb Helper settings > Accounts > Trakt > authorise, once.', xbmc.LOGWARNING)
            return
        if not value:
            log('Trakt auth: TraktIsAuth is EMPTY, so TMDb Helper will not scrobble '
                'and Trakt rows will go stale. Re-authorise Trakt in TMDb Helper '
                'settings. Failed refresh attempts: {}'.format(attempts), xbmc.LOGWARNING)
            return
        remaining = float(value) - time.time()
        if remaining <= 0:
            log('Trakt auth: token stamp {} has already expired; re-authorise Trakt '
                'in TMDb Helper settings. Failed refresh attempts: {}'.format(
                    value, attempts), xbmc.LOGWARNING)
            return
        # remaining is seconds; 86400 seconds = 1 day.
        log('Trakt auth OK: token valid for about {} day(s), {} failed refresh '
            'attempt(s).'.format(int(remaining // 86400), attempts))
    except Exception as exc:
        log('Trakt auth check failed to run: {}'.format(exc), xbmc.LOGWARNING)


def purge_addon_package_cache():
    # Remove corrupt cached addon zips, and any cached InfoTagger zip, so Kodi's
    # next dependency install downloads a fresh package instead of retrying a
    # broken cached one. Version-gated by packagecache_purged so it runs once per
    # version. Fully guarded so nothing here can crash the service.
    if ADDON.getSetting('packagecache_purged') == ADDON_VERSION:
        log('Package cache already purged for v{}; skipping.'.format(ADDON_VERSION))
        return
    log('===== Package cache purge start (v{}) ====='.format(ADDON_VERSION))
    removed = 0
    try:
        pkgdir = xbmcvfs.translatePath(PACKAGES_DIR)
        if not os.path.isdir(pkgdir):
            log('Package cache folder not present: {}'.format(pkgdir))
        else:
            for name in sorted(os.listdir(pkgdir)):
                if not name.lower().endswith('.zip'):
                    continue
                full = os.path.join(pkgdir, name)
                reason = None
                if name.startswith(INFOTAGGER_ID + '-'):
                    reason = 'cached InfoTagger package, forcing a fresh download'
                elif not zipfile.is_zipfile(full):
                    reason = 'not a valid zip'
                else:
                    try:
                        with zipfile.ZipFile(full) as zf:
                            bad = zf.testzip()
                        if bad:
                            reason = 'corrupt member {}'.format(bad)
                    except Exception as exc:
                        reason = 'unreadable ({})'.format(exc)
                if not reason:
                    continue
                try:
                    os.remove(full)
                    removed += 1
                    log('Removed cached package {}: {}'.format(name, reason))
                except Exception as exc:
                    log('Could not remove {}: {}'.format(full, exc), xbmc.LOGWARNING)
        xbmc.executebuiltin('UpdateAddonRepos')
        ADDON.setSetting('packagecache_purged', ADDON_VERSION)
        log('Package cache purge done for v{}: {} package(s) removed; repo refresh '
            'requested.'.format(ADDON_VERSION, removed))
    except Exception as exc:
        log('Package cache purge failed: {}'.format(exc), xbmc.LOGERROR)
    log('===== Package cache purge end =====')


def _tmdbhelper_has_trakt_token():
    # TMDb Helper's real auth state is its stored user token, not the
    # TraktIsAuth window property. That property is only a cached expiry stamp
    # and can survive while the token itself is gone: TMDb Helper deletes the
    # stored token after more than 3 failed refreshes (its token.py), and from
    # then on any Trakt sync calls is_authorized, which is authorize(forced=True),
    # which opens the device-code login dialog. Its only guard is per process, so
    # it prompts again on every launch. Reading the token here lets us avoid
    # triggering that prompt ourselves. Presence only; the value is never logged.
    # TMDb Helper 6.20+ keeps the token in the Trakt provider module ('token').
    # It copies the old core 'trakt_token' across once but never clears it, so
    # the module is checked first and is authoritative whenever it is installed;
    # the core keys are only a fallback for a device still on an older TMDb Helper.
    try:
        module = xbmcaddon.Addon(TRAKT_MODULE_ID)
    except Exception:
        module = None
    if module is not None:
        try:
            return bool(module.getSetting('token').strip())
        except Exception:
            return False
    try:
        helper = xbmcaddon.Addon(TMDBHELPER_ID)
    except Exception:
        return False
    for key in ('trakt_token', 'user_token'):
        try:
            if helper.getSetting(key).strip():
                return True
        except Exception:
            continue
    return False


def repair_trakt_sync(monitor):
    # One-time rebuild of TMDb Helper's watched, playback and next-episode sync
    # data through its own Clear sync data > Progress action, so a blank Up Next
    # recovers without waiting for the half day stamp. Gated by traktsync_repaired
    # so it runs once per TRAKTSYNC_REPAIR_REVISION, not on every service update
    # (each rebuild clears and refetches all watched data from Trakt). Skipped,
    # with the marker left unset so it retries, when TMDb Helper is missing or has
    # no stored Trakt token, because without a token the rebuild only produces an
    # empty table and forces a login prompt.
    if _revision_done('traktsync_repaired', TRAKTSYNC_REPAIR_REVISION, 'Trakt sync repair'):
        return
    try:
        xbmcaddon.Addon(TMDBHELPER_ID)
    except Exception:
        log('{} is not installed yet; skipping Trakt sync repair this pass.'.format(
            TMDBHELPER_ID), xbmc.LOGWARNING)
        return
    try:
        if not _tmdbhelper_has_trakt_token():
            log('Trakt sync repair deferred: TMDb Helper has NO stored Trakt token, so '
                'Up Next cannot fill and any sync would open the Trakt login dialog. '
                'Authorise Trakt in TMDb Helper settings once; the repair runs on the '
                'next start after that.', xbmc.LOGWARNING)
            return
        log('===== Trakt sync repair start (revision {}) ====='.format(TRAKTSYNC_REPAIR_REVISION))
        if monitor.waitForAbort(TRAKTSYNC_REPAIR_SETTLE_SECONDS):
            log('Abort during Trakt sync repair; leaving marker unset so it retries.',
                xbmc.LOGWARNING)
            return
        xbmc.executebuiltin(TRAKTSYNC_REPAIR_BUILTIN)
        ADDON.setSetting('traktsync_repaired', TRAKTSYNC_REPAIR_REVISION)
        log('Trakt sync repair requested via {}. A background progress bar shows '
            'while TMDb Helper rebuilds; Up Next fills in once it finishes.'.format(
                TRAKTSYNC_REPAIR_BUILTIN))
    except Exception as exc:
        log('Trakt sync repair failed: {}'.format(exc), xbmc.LOGERROR)
    log('===== Trakt sync repair end =====')


def _episode_mapper_block(text):
    # Return (start, end) of the EpisodeItemMapper class body in mapper_standard.py,
    # ending at the next top level class or def, or (-1, -1) if it is not found.
    start = text.find('\nclass EpisodeItemMapper(')
    if start == -1:
        return -1, -1
    ends = [i for i in (text.find('\nclass ', start + 1), text.find('\ndef ', start + 1))
            if i != -1]
    return start, (min(ends) if ends else len(text))


def patch_tmdbhelper_episode_params():
    # Hotfix for the calendar play error (see TMDBH_PATCH_* above). Runs on every
    # start because a TMDb Helper update overwrites the file. Fully guarded and
    # logged; any unexpected shape leaves the file untouched. Returns True only
    # when the file was changed in this pass, so the caller can refresh widgets.
    try:
        helper = xbmcaddon.Addon(TMDBHELPER_ID)
    except Exception:
        log('{} is not installed yet; skipping episode params patch.'.format(
            TMDBHELPER_ID), xbmc.LOGWARNING)
        return False
    try:
        helper_version = helper.getAddonInfo('version')
        helper_path = xbmcvfs.translatePath(helper.getAddonInfo('path'))
        target = os.path.join(helper_path, TMDBH_MAPPER_RELPATH)
        if not os.path.isfile(target):
            log('Episode params patch: {} not found in TMDb Helper v{}; layout changed, '
                'standing down.'.format(TMDBH_MAPPER_RELPATH, helper_version),
                xbmc.LOGWARNING)
            return False
        with open(target, 'r', encoding='utf-8') as fh:
            text = fh.read()

        if TMDBH_PATCH_MARKER in text:
            log('Episode params patch already present in TMDb Helper v{}.'.format(
                helper_version))
            return False

        start, end = _episode_mapper_block(text)
        if start == -1:
            log('Episode params patch: EpisodeItemMapper not found in TMDb Helper v{}; '
                'standing down.'.format(helper_version), xbmc.LOGWARNING)
            return False
        block = text[start:end]
        if 'def get_params' in block:
            log('Episode params patch not needed: TMDb Helper v{} defines its own '
                'EpisodeItemMapper.get_params (likely fixed upstream). Verify calendar '
                'episodes play, then this patch can be retired.'.format(helper_version))
            return False
        if block.count(TMDBH_PATCH_ANCHOR) != 1:
            log('Episode params patch: anchor text not found exactly once in '
                'EpisodeItemMapper (TMDb Helper v{}); standing down so nothing is '
                'corrupted.'.format(helper_version), xbmc.LOGWARNING)
            return False

        anchor_at = start + block.index(TMDBH_PATCH_ANCHOR) + len(TMDBH_PATCH_ANCHOR)
        patched = text[:anchor_at] + TMDBH_PATCH_BLOCK + text[anchor_at:]

        # Sanity check the result compiles before it replaces the original.
        compile(patched, target, 'exec')

        backup = target + '.kodipersonal.bak'
        shutil.copy2(target, backup)
        tmp = target + '.kodipersonal.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            fh.write(patched)
        disk.swap(tmp, target)

        # Drop the stale bytecode so the next plugin call compiles the patched file.
        cache_dir = os.path.join(os.path.dirname(target), '__pycache__')
        if os.path.isdir(cache_dir):
            for name in os.listdir(cache_dir):
                if name.startswith('mapper_standard.'):
                    try:
                        os.remove(os.path.join(cache_dir, name))
                        log('Removed stale bytecode {}'.format(name))
                    except Exception as exc:
                        log('Could not remove bytecode {}: {}'.format(name, exc),
                            xbmc.LOGWARNING)

        log('Episode params patch applied to TMDb Helper v{} ({}); backup at {}. '
            'Calendar episodes now pass season and episode to the player.'.format(
                helper_version, target, backup))
        return True
    except Exception as exc:
        log('Episode params patch failed: {}'.format(exc), xbmc.LOGERROR)
        return False


def _tmdbhelper_has_db_sessions():
    # True when the installed TMDb Helper uses the 6.22.0 session API (and so has no
    # DatabaseAccess.connection). Returns (flag, version) and logs nothing itself.
    try:
        helper = xbmcaddon.Addon(TMDBHELPER_ID)
    except Exception:
        return None, None
    helper_version = helper.getAddonInfo('version')
    helper_path = xbmcvfs.translatePath(helper.getAddonInfo('path'))
    if not os.path.isfile(os.path.join(helper_path, TMDBH_DBCONNECTION_RELPATH)):
        return False, helper_version
    try:
        with open(os.path.join(helper_path, TMDBH_DBDATA_RELPATH), 'r',
                  encoding='utf-8') as fh:
            return 'def session(self' in fh.read(), helper_version
    except Exception:
        return False, helper_version


def patch_trakt_identifiers_session():
    # Hotfix for the Trakt id lookup crash (see TRAKT_IDS_* above). Runs at start
    # and hourly because either add-on can update while the box is on. Fully
    # guarded and logged; any unexpected shape leaves the file untouched. Returns
    # True only when the file was changed in this pass, so the caller can refresh
    # widgets.
    try:
        has_sessions, helper_version = _tmdbhelper_has_db_sessions()
        if has_sessions is None:
            log('{} is not installed yet; skipping Trakt identifiers patch.'.format(
                TMDBHELPER_ID), xbmc.LOGWARNING)
            return False
        if not has_sessions:
            log('Trakt identifiers patch not needed: TMDb Helper v{} still has the '
                'old database connection API.'.format(helper_version))
            return False
        try:
            trakt = xbmcaddon.Addon(TRAKT_MODULE_ID)
        except Exception:
            log('{} is not installed yet; skipping Trakt identifiers patch.'.format(
                TRAKT_MODULE_ID), xbmc.LOGWARNING)
            return False
        trakt_version = trakt.getAddonInfo('version')
        target = os.path.join(xbmcvfs.translatePath(trakt.getAddonInfo('path')),
                              TRAKT_IDS_RELPATH)
        if not os.path.isfile(target):
            log('Trakt identifiers patch: {} not found in {} v{}; layout changed, '
                'standing down.'.format(TRAKT_IDS_RELPATH, TRAKT_MODULE_ID,
                                        trakt_version), xbmc.LOGWARNING)
            return False
        with open(target, 'r', encoding='utf-8') as fh:
            text = fh.read()

        if TRAKT_IDS_PATCH_MARKER in text and TRAKT_IDS_OLD_CALL not in text:
            log('Trakt identifiers patch already present in {} v{}.'.format(
                TRAKT_MODULE_ID, trakt_version))
            return False
        count = text.count(TRAKT_IDS_OLD_CALL)
        if count == 0:
            log('Trakt identifiers patch not needed: {} v{} no longer uses '
                'access.connection (likely fixed upstream). Verify Trakt rows load, '
                'then this patch can be retired.'.format(TRAKT_MODULE_ID, trakt_version))
            return False
        if 'class TraktIdentifiersDatabase(Database)' not in text:
            log('Trakt identifiers patch: TraktIdentifiersDatabase(Database) not found '
                'in {} v{}; standing down so nothing is corrupted.'.format(
                    TRAKT_MODULE_ID, trakt_version), xbmc.LOGWARNING)
            return False

        # Same change as upstream 5ca18de: the core Database session replaces the
        # removed access.connection scope. Database.session() is inherited from
        # TMDb Helper's DatabaseCore, which _tmdbhelper_has_db_sessions confirmed.
        patched = text.replace(TRAKT_IDS_OLD_CALL, TRAKT_IDS_NEW_CALL)

        # Sanity check the result compiles before it replaces the original.
        compile(patched, target, 'exec')

        backup = target + '.kodipersonal.bak'
        shutil.copy2(target, backup)
        tmp = target + '.kodipersonal.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            fh.write(patched)
        disk.swap(tmp, target)

        # Drop the stale bytecode so the next plugin call compiles the patched file.
        cache_dir = os.path.join(os.path.dirname(target), '__pycache__')
        if os.path.isdir(cache_dir):
            for name in os.listdir(cache_dir):
                if name.startswith('database.'):
                    try:
                        os.remove(os.path.join(cache_dir, name))
                        log('Removed stale bytecode {}'.format(name))
                    except Exception as exc:
                        log('Could not remove bytecode {}: {}'.format(name, exc),
                            xbmc.LOGWARNING)

        log('Trakt identifiers patch applied to {} v{} ({} call(s), TMDb Helper v{}); '
            'backup at {}. Trakt id lookups use the core database session.'.format(
                TRAKT_MODULE_ID, trakt_version, count, helper_version, backup))
        return True
    except Exception as exc:
        log('Trakt identifiers patch failed: {}'.format(exc), xbmc.LOGERROR)
        return False


def patch_trakt_calendar_limit():
    # Lets New From My Shows hold its whole week (see TRAKT_CAL_* above). Runs at
    # start and hourly because sync.trakt can update while the box is on, and an
    # update replaces the file. Fully guarded and logged; any unexpected shape
    # leaves the file untouched. Returns True only when the file was changed in
    # this pass, so the caller can refresh widgets.
    try:
        try:
            trakt = xbmcaddon.Addon(TRAKT_MODULE_ID)
        except Exception:
            log('{} is not installed yet; skipping calendar limit patch.'.format(
                TRAKT_MODULE_ID), xbmc.LOGWARNING)
            return False
        trakt_version = trakt.getAddonInfo('version')
        target = os.path.join(xbmcvfs.translatePath(trakt.getAddonInfo('path')),
                              TRAKT_CAL_RELPATH)
        if not os.path.isfile(target):
            log('Calendar limit patch: {} not found in {} v{}; layout changed, '
                'standing down.'.format(TRAKT_CAL_RELPATH, TRAKT_MODULE_ID,
                                        trakt_version), xbmc.LOGWARNING)
            return False
        with open(target, 'r', encoding='utf-8') as fh:
            text = fh.read()

        if TRAKT_CAL_PATCH_MARKER in text:
            log('Calendar limit patch already present in {} v{}.'.format(
                TRAKT_MODULE_ID, trakt_version))
            return False
        if 'def limit(self' in text:
            log('Calendar limit patch not needed: {} v{} defines its own calendar '
                'limit (likely fixed upstream). Check New From My Shows reaches '
                'yesterday, then this patch can be retired.'.format(
                    TRAKT_MODULE_ID, trakt_version))
            return False
        count = text.count(TRAKT_CAL_ANCHOR)
        if count != 1 or 'class ListCalendarProperties(' not in text:
            log('Calendar limit patch: anchor found {} time(s) in {} v{} (expected '
                '1); standing down so nothing is corrupted.'.format(
                    count, TRAKT_MODULE_ID, trakt_version), xbmc.LOGWARNING)
            return False
        if 'from jurialmunkey.ftools import cached_property' not in text:
            log('Calendar limit patch: cached_property import missing in {} v{}; '
                'standing down.'.format(TRAKT_MODULE_ID, trakt_version),
                xbmc.LOGWARNING)
            return False

        # The class level request_url line only exists in ListCalendarProperties,
        # so the property lands in that class, which every episode and movie
        # calendar list inherits.
        patched = text.replace(TRAKT_CAL_ANCHOR, TRAKT_CAL_ANCHOR + TRAKT_CAL_BLOCK)

        # Sanity check the result compiles before it replaces the original.
        compile(patched, target, 'exec')

        backup = target + '.kodipersonal.bak'
        shutil.copy2(target, backup)
        tmp = target + '.kodipersonal.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            fh.write(patched)
        disk.swap(tmp, target)

        # Drop the stale bytecode so the next plugin call compiles the patched file.
        cache_dir = os.path.join(os.path.dirname(target), '__pycache__')
        if os.path.isdir(cache_dir):
            for name in os.listdir(cache_dir):
                if name.startswith('lists_calendar_base.'):
                    try:
                        os.remove(os.path.join(cache_dir, name))
                        log('Removed stale bytecode {}'.format(name))
                    except Exception as exc:
                        log('Could not remove bytecode {}: {}'.format(name, exc),
                            xbmc.LOGWARNING)

        log('Calendar limit patch applied to {} v{}; backup at {}. New From My Shows '
            'keeps up to 160 calendar items, so it reaches yesterday.'.format(
                TRAKT_MODULE_ID, trakt_version, backup))
        return True
    except Exception as exc:
        log('Calendar limit patch failed: {}'.format(exc), xbmc.LOGERROR)
        return False


PLAYERS_DIR = os.path.join(ADDON_PATH, 'resources', 'players')
TMDBH_PLAYERS_DEST = 'special://profile/addon_data/plugin.video.themoviedb.helper/players/'
# Written by versions up to 1.0.38 (a custom splash and its plain logo); apply_splash
# removes them, so Kodi's own startup picture shows.
SPLASH_DEST_PNG = 'special://home/media/splash.png'
LOADING_LOGO_DEST = 'special://home/media/kodipersonal_logo.png'


def install_tmdbhelper_players():
    # TMDb Helper reads user players from its addon_data players folder. The
    # build ships the one it uses (Jacktook's own jacktook.select.json) so the
    # player slot in tmdbhelper_settings.json always resolves, with no
    # third-party players bundle download.
    try:
        names = [n for n in os.listdir(PLAYERS_DIR) if n.endswith('.json')]
    except Exception as exc:
        log('Players folder missing ({}); skipping player install.'.format(exc), xbmc.LOGWARNING)
        return
    dest_dir = xbmcvfs.translatePath(TMDBH_PLAYERS_DEST)
    for name in names:
        data = _read_bytes(os.path.join(PLAYERS_DIR, name))
        if data is None:
            continue
        dest = os.path.join(dest_dir, name)
        if _read_bytes(dest) == data:
            log('TMDb Helper player {} already current.'.format(name))
            continue
        try:
            os.makedirs(dest_dir, exist_ok=True)
            with open(dest, 'wb') as fh:
                fh.write(data)
            log('TMDb Helper player {} installed.'.format(name))
        except Exception as exc:
            log('Could not install player {}: {}'.format(name, exc), xbmc.LOGWARNING)


def apply_subtitle_settings():
    # Kodi subtitle defaults from subtitle_settings.json: our own search
    # (subtitles.py, resources/lib/subs.py), and the languages offered.
    cfg = load_config('subtitle_settings.json')
    if not cfg:
        return
    wanted = [(key, value, 'Subtitle setting ' + key, str(value))
              for key, value in cfg.get('settings', {}).items()]
    _assert_kodi_settings(wanted, 'Subtitle setting')


# Add-ons Lune used to bring and now does the work of itself.
RETIRED = ('service.subtitles.a4ksubtitles', 'weather.openmeteo')


def retire_addons():
    """Off the disk; Kodi forgets an add-on whose folder is gone at its next start.
    Not switched off first (addonswitch.py says why). Their settings stay:
    weather.py reads the place from them."""
    for addon_id in RETIRED:
        path = xbmcvfs.translatePath('special://home/addons/{}'.format(addon_id))
        if not os.path.isdir(path):
            continue
        try:
            os.remove(os.path.join(path, 'addon.xml'))      # without it the rest is only files
        except OSError:
            pass
        shutil.rmtree(path, ignore_errors=True)
        log('{} is no longer needed{}.'.format(addon_id, '' if os.path.isdir(path) else ': removed'))


# One look for every subtitle, also those that bring their own (owner,
# 2026-12-23). Set once; Playback > Subtitle look changes it from there.
SUBTITLE_FONT = ('CinemaWorld-Bold.ttf', 'Cinema Sans Bold')
SUBTITLE_LOOK = (
    ('subtitles.overridefonts', True), ('subtitles.overridestyles', 2),
    ('subtitles.fontname', SUBTITLE_FONT[1]), ('subtitles.fontsize', 42), ('subtitles.style', 0),
    ('subtitles.colorpick', 'FFFFFFFF'), ('subtitles.opacity', 100),
    ('subtitles.bordersize', 12), ('subtitles.bordercolorpick', 'FF000000'), ('subtitles.blur', 0),
    ('subtitles.backgroundtype', 1), ('subtitles.shadowcolor', 'FF000000'),
    ('subtitles.shadowopacity', 70), ('subtitles.shadowsize', 12),
    ('subtitles.bgcolorpick', 'FF000000'), ('subtitles.bgopacity', 60),
    ('subtitles.marginvertical', 4.95), ('subtitles.align', 2),
)


def apply_subtitle_look():
    # Kodi's subtitles only know fonts from its own fonts folder.
    folder = xbmcvfs.translatePath('special://home/media/Fonts')
    target = os.path.join(folder, SUBTITLE_FONT[0])
    source = os.path.join(ADDON_PATH, 'resources', 'skinassets', 'fonts', SUBTITLE_FONT[0])
    if not os.path.exists(target) or os.path.getsize(target) != os.path.getsize(source):
        os.makedirs(folder, exist_ok=True)
        disk.write(target, _read_bytes(source))
        for before in ('CinemaSans-Bold.ttf', 'CinemaSoft-Bold.ttf'):   # the same name inside
            try:
                os.remove(os.path.join(folder, before))
            except OSError:
                pass
        log('Subtitle look: typeface copied.')
    if ADDON.getSetting('subtitle_look_v1') == 'true':
        return
    refused = []
    for key, value in SUBTITLE_LOOK:
        result = _jsonrpc('Settings.SetSettingValue', {'setting': key, 'value': value})
        if not result or 'error' in result:
            refused.append(key)
    ADDON.setSetting('subtitle_look_v1', 'true')
    log('Subtitle look set{}.'.format(', not taken: ' + ', '.join(refused) if refused else ''))


def apply_screensaver():
    # The build's own screensaver (screensaver.py, screensaver_settings.json).
    cfg = load_config('screensaver_settings.json')
    if not cfg:
        return
    wanted = [(key, value, 'Screensaver setting ' + key, str(value))
              for key, value in cfg.get('settings', {}).items()]
    _assert_kodi_settings(wanted, 'Screensaver setting')
    if not _revision_done('screensaver_once', '1', 'Screensaver minutes'):
        _assert_kodi_settings([(key, value, 'Screensaver setting ' + key, str(value))
                               for key, value in cfg.get('once', {}).items()], 'Screensaver setting')
        ADDON.setSetting('screensaver_once', '1')


# Arctic Fuse 3's loading screen ("Arctic Fuse, Loading Widgets...") is the
# dialog Custom_1198_Dialog_Startup.xml. Its <controls> block is replaced with
# our own quiet start screen (owner, 2026-12-23: tasteful, seems quick, not the
# default logo). The <visible> conditions are kept, so it appears and disappears exactly
# when AF3 decides. The patch carries a marker, keeps AF3's original once in the
# service profile, and is re-applied after an AF3 update replaces the file.
# Takes effect from the next Kodi start.
AF3_LOADING_RELPATH = os.path.join('1080i', 'Custom_1198_Dialog_Startup.xml')
AF3_LOADING_BACKUP = 'Custom_1198_Dialog_Startup.af3-original.xml'
AF3_LOADING_ANY = '<!-- KODIPERSONAL loading screen'
AF3_LOADING_MARKER = AF3_LOADING_ANY + ' v5 -->'
AF3_LOADING_TIMER = ('<onload condition="Skin.HasSetting(KP.Updating)">AlarmClock(kpupdating,Skin.Reset(KP.Updating),'
                     '04:00,silent)</onload>\n    <onload>Skin.SetBool(KP.HasUpdating)</onload>')
# Lune's moon comes up from behind a hill, on black, and then glows quietly.
# branding/splash.png, which Kodi shows first, is the same with the moon still
# low, so the two look like one. Drawn by phone/tools/draw.py.
# (kp0-time keeps these times out of the skin-wide speed-up in skinpatch.py.)
_BRANDING = 'special://home/addons/service.kodipersonal.setup/resources/branding/'
AF3_LOADING_CONTROLS = """<controls>
        """ + AF3_LOADING_MARKER + """
        <control type="image">
            <left>0</left>
            <top>0</top>
            <width>100%</width>
            <height>100%</height>
            <texture colordiffuse="ff000000">common/white.png</texture>
        </control>
        <control type="image">
            <left>680</left><top>260</top><width>560</width><height>560</height>
            <texture>""" + _BRANDING + """moon.png</texture>
            <animation type="Conditional" condition="true">
                <effect type="slide" start="0,76" end="0,0" time="1100" kp0-time="1100" tween="cubic" easing="out" />
            </animation>
            <animation type="Conditional" condition="true" pulse="true">
                <effect type="fade" start="100" end="72" delay="1100" kp0-delay="1100" time="1300" kp0-time="1300" tween="sine" easing="inout" />
            </animation>
        </control>
        <control type="image">
            <left>680</left><top>260</top><width>560</width><height>700</height>
            <texture>""" + _BRANDING + """hill.png</texture>
        </control>
        <control type="group"><!-- while the build updates (resources/lib/updating.py) -->
            <visible>Skin.HasSetting(KP.Updating)</visible>
            <animation effect="fade" start="0" end="100" time="400">Visible</animation>
            <control type="label">
                <left>0</left><top>800</top><width>1920</width><height>60</height>
                <align>center</align><aligny>center</aligny><font>font_title_midi</font><textcolor>ffffffff</textcolor>
                <label>Updating Lune</label>
            </control>
            <control type="label">
                <left>0</left><top>862</top><width>1920</width><height>44</height>
                <align>center</align><aligny>center</aligny><font>font_main</font><textcolor>b3ffffff</textcolor>
                <label>$INFO[Skin.String(KP.UpdateText)]</label>
            </control>
            <control type="image">
                <left>780</left><top>932</top><width>360</width><height>4</height>
                <texture colordiffuse="33ffffff">common/white.png</texture>
            </control>
""" + ''.join("""            <control type="image">
                <visible>String.IsEqual(Skin.String(KP.UpdateStep),{})</visible>
                <left>780</left><top>932</top><width>{}</width><height>4</height>
                <texture colordiffuse="ffffffff">common/white.png</texture>
            </control>
""".format(step, 360 * step // 4 - (18 if step == 4 else 0)) for step in (1, 2, 3, 4)) + """        </control>
    </controls>"""


def patch_af3_loading_screen():
    af3_path = resolve_af3_path()
    if not af3_path:
        log('Loading screen: {} is not installed; skipping.'.format(AF3_ID))
        return False
    path = os.path.join(af3_path, AF3_LOADING_RELPATH)
    data = _read_bytes(path)
    if not data:
        log('Loading screen: {} not found; AF3 changed, leaving it alone.'.format(
            AF3_LOADING_RELPATH), xbmc.LOGWARNING)
        return False
    text = data.decode('utf-8')
    if AF3_LOADING_MARKER in text:
        log('Loading screen already in place.')
        return False
    match = re.search(r'<controls>.*</controls>', text, flags=re.S)
    if not match or '<window' not in text:
        log('Loading screen: no <controls> block in {}; leaving it alone.'.format(
            AF3_LOADING_RELPATH), xbmc.LOGWARNING)
        return False
    try:
        if AF3_LOADING_ANY not in text:
            with open(os.path.join(PROFILE, AF3_LOADING_BACKUP), 'wb') as fh:
                fh.write(data)
    except Exception as exc:
        log('Loading screen: could not save AF3 original: {}'.format(exc), xbmc.LOGWARNING)
    head = re.sub(r'<visible>((?:(?!KP\.Updating|</visible>).)+)</visible>',
                  r'<visible>[\1] | [Skin.HasSetting(KP.Updating) + !Player.HasMedia]</visible>', text[:match.start()], flags=re.S)
    if AF3_LOADING_TIMER not in head:           # never for ever, whatever happens to us
        head = re.sub(r'(<window[^>]*>)', lambda m: m.group(1) + '\n    ' + AF3_LOADING_TIMER, head, count=1)
    new_text = head + AF3_LOADING_CONTROLS + text[match.end():]
    tmp = path + '.kodipersonal.tmp'
    try:
        with open(tmp, 'wb') as fh:
            fh.write(new_text.encode('utf-8'))
        disk.swap(tmp, path)
    except Exception as exc:
        log('Loading screen: could not write {}: {}'.format(path, exc), xbmc.LOGERROR)
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False
    log('Loading screen: the moon on black (from the next skin load).')
    return True


AF3_SEARCH_RELPATH = os.path.join('1080i', 'Includes_Search.xml')
AF3_SEARCH_MARKER = '<!-- KODIPERSONAL search back v1 -->'
AF3_SEARCH_EDIT = '<control type="edit" id="100">'


def patch_af3_search_back():
    """B closes Search from the search field (docs/ai/CONTROLS.md).

    AF3's search is SkinVariables' multisearch window, which never closes on
    Back (window.py: the skin closes it by clicking button 109); only Right on
    the field did that. B anywhere else already moves focus to the field, so
    with this patch: results or keyboard, B goes to the field; on the field, B
    closes Search. Applies from the next skin load."""
    af3_path = resolve_af3_path()
    if not af3_path:
        return False
    path = os.path.join(af3_path, AF3_SEARCH_RELPATH)
    data = _read_bytes(path)
    if not data:
        log('Search back: {} not found; AF3 changed, leaving it alone.'.format(
            AF3_SEARCH_RELPATH), xbmc.LOGWARNING)
        return False
    text = data.decode('utf-8')
    if AF3_SEARCH_MARKER in text:
        return False
    if text.count(AF3_SEARCH_EDIT) != 1:
        log('Search back: search field not found as expected in {}; leaving it alone.'.format(
            AF3_SEARCH_RELPATH), xbmc.LOGWARNING)
        return False
    new_text = text.replace(AF3_SEARCH_EDIT, AF3_SEARCH_EDIT + '\n                ' + AF3_SEARCH_MARKER
                            + '\n                <onback>SendClick(109)</onback>', 1)
    tmp = path + '.kodipersonal.tmp'
    try:
        with open(tmp, 'wb') as fh:
            fh.write(new_text.encode('utf-8'))
        disk.swap(tmp, path)
    except Exception as exc:
        log('Search back: could not write {}: {}'.format(path, exc), xbmc.LOGERROR)
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False
    log('Search back: B on the search field now closes Search (from the next skin load).')
    return True


# No add-on names on screen (owner rule, HANDOFF section 3 and phase 1d). Small
# text swaps in the add-ons whose own screens show up during normal use, plus
# neutral images for Jacktook's logo fallbacks. Each swap replaces every
# occurrence, so once applied there is nothing left to match and the pass is a
# no-op; after an add-on update it applies again. A swap whose text is not found
# is skipped (the add-on changed), never forced. Python files are compiled
# before they replace the original, and their bytecode is dropped.
BRANDING_TEXT = (
    # The skin's own Welcome wizard: never asked for, never opened (owner,
    # 2026-12-23; switching it off each time did not hold on Kodi 21).
    (AF3_ID, (
        (os.path.join('shortcuts', 'skinvariables-startup.json'),
         '"Skin.SetBool(SetupWizard.Pending)"', '"Skin.Reset(SetupWizard.Pending)"'),
        (os.path.join('shortcuts', 'skinvariables-build-templates.json'),
         '"Skin.HasSetting(SetupWizard.Pending)"', '"Skin.HasSetting(KP.NoWelcomeWizard)"'),
    )),
    # Fast search with suggestions: everything is in resources/lib/quicksearch.py.
    # One guarded line, so an update of the add-on can at worst bring back the
    # normal search.
    ('script.skinvariables', (
        (os.path.join('resources', 'lib', 'multisearch', 'controller.py'),
         '    **kwargs,\n):\n    MultiSearchController(\n',
         '    **kwargs,\n):\n'
         '    try:  # KODIPERSONAL quick search\n'
         '        import importlib.util\n'
         '        import xbmcvfs\n'
         '        spec = importlib.util.spec_from_file_location("kp_quicksearch", xbmcvfs.translatePath(\n'
         '            "special://home/addons/service.kodipersonal.setup/resources/lib/quicksearch.py"))\n'
         '        quick = importlib.util.module_from_spec(spec)\n'
         '        spec.loader.exec_module(quick)\n'
         '        quick.install()\n'
         '    except Exception as exc:\n'
         '        import xbmc\n'
         '        xbmc.log("[KODI_PERSONAL search] normal search: {!r}".format(exc), xbmc.LOGWARNING)\n'
         '    MultiSearchController(\n'),
    )),
    # "Provider module unavailable" popped up when the Trakt part could not load
    # once, such as while it moves its settings on the first run (owner photo,
    # 2026-12-23). The next row loads it. Tell only when it keeps failing for 3
    # minutes; a load that works clears the mark.
    ('plugin.video.themoviedb.helper', (
        # Windows refuses resolve() to apps on the console: its hourly upkeep died.
        (os.path.join('resources', 'tmdbhelper', 'lib', 'collections', 'database.py'),
         'Path(__file__).resolve()', 'Path(__file__).absolute()'),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'collections', 'runtime_database.py'),
         'Path(filename).resolve()', 'Path(filename).absolute()'),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'collections', 'runtime_database.py'),
         'self.filename.resolve()', 'Path(self.filename).absolute()'),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'script', 'sync', 'provider_errors.py'),
         "        if get_property(self.notification_property):\n"
         "            return False\n"
         "        get_property(self.notification_property, 'True')\n"
         "        return True\n",
         "        import time  # KODIPERSONAL patience\n"
         "        first = get_property(self.notification_property)\n"
         "        if not first:\n"
         "            get_property(self.notification_property, str(int(time.time())))\n"
         "            return False\n"
         "        if not first.isdigit() or time.time() - int(first) < 180:\n"
         "            return False\n"
         "        get_property(self.notification_property, 'True')\n"
         "        return True\n"),
    )),
    ('plugin.video.jacktook', (
        # The list of Stremio add-ons with their switches, for our setup page
        # (resources/lib/setup_wizard.py, StremioStep). An empty choice means all
        # of them, also those added later.
        (os.path.join('lib', 'clients', 'stremio', 'addon_selection.py'),
         'def stremio_toggle_addons(params, check_availability=False):\n'
         '    selected_ids = cache.get(STREMIO_ADDONS_KEY) or ""\n',
         'def _kp_addons(what):  # KODIPERSONAL setup page\n'
         '    from lib.clients.stremio.helpers import get_selected_stream_addons\n'
         '\n'
         '    home = xbmcgui.Window(10000)\n'
         '    every = _deduplicate_addons(get_addons().get_addons_with_resource("stream"))\n'
         '    if what == "set":\n'
         '        known = {addon.key() for addon in every}\n'
         '        wanted = json.loads(home.getProperty("kodipersonal.stremio_set") or "[]")\n'
         '        keys = [key for key in wanted if key in known]\n'
         '        cache.set(STREMIO_ADDONS_KEY, encode_selected_ids(keys), timedelta(days=365 * 20))\n'
         '    on = {addon.key() for addon in get_selected_stream_addons()}\n'
         '    films = _filter_excluded_addons(_filter_stream_addons_by_id_prefix(every, ["tt", "tmdb"]))\n'
         '    skip = ("credit", "trailer", "subtitle")\n'
         '    addons = [a for a in every if a.key() in on or (\n'
         '        a in films and not any(w in str(a.manifest.name).lower() for w in skip))]\n'
         '    rows = []\n'
         '    for addon, option in zip(addons, _build_addon_options(addons)):\n'
         '        rows.append({"key": addon.key(), "name": option.getLabel(), "on": addon.key() in on,\n'
         '                     "about": str(addon.manifest.description or "")[:300]})\n'
         '    home.setProperty("kodipersonal.stremio", json.dumps({"addons": rows}))\n'
         '\n'
         '\n'
         'def stremio_toggle_addons(params, check_availability=False):\n'
         '    if (params or {}).get("kp"):  # KODIPERSONAL setup page\n'
         '        return _kp_addons(params["kp"])\n'
         '    selected_ids = cache.get(STREMIO_ADDONS_KEY) or ""\n'),
        # Its progress box came up over our loading picture, which says the same
        # (owner, 2026-12-28). Without that picture it stays.
        (os.path.join('lib', 'utils', 'general', 'utils.py'),
         'class DialogListener:\n'
         '    def __init__(self):\n'
         '        self._dialog = DialogProgressBG()\n',
         'class _KpNoProgress:  # KODIPERSONAL no progress box\n'
         '    def _nothing(self, *_args, **_kwargs):\n'
         '        pass\n'
         '\n'
         '    create = update = close = _nothing\n'
         '\n'
         '\n'
         'class DialogListener:\n'
         '    def __init__(self):\n'
         '        import xbmcgui  # KODIPERSONAL no progress box\n'
         '\n'
         '        covered = xbmcgui.Window(10000).getProperty("kodipersonal.cover_ready") == "1"\n'
         '        self._dialog = _KpNoProgress() if covered else DialogProgressBG()\n'),
        # Plain words and calm colours in the source list.
        (os.path.join('lib', 'gui', 'source_select.py'), '[COLOR yellow]4k[/COLOR]', '4k'),
        (os.path.join('lib', 'gui', 'source_select.py'), '[COLOR blue]1080p[/COLOR]', '1080p'),
        (os.path.join('lib', 'gui', 'source_select.py'), '[COLOR orange]720p[/COLOR]', '720p'),
        (os.path.join('lib', 'gui', 'source_select.py'), '[COLOR yellow]N/A[/COLOR]', 'N/A'),
        (os.path.join('lib', 'utils', 'general', 'processors.py'), '[COLOR yellow]4k[/COLOR]', '4k'),
        (os.path.join('lib', 'utils', 'general', 'processors.py'), '[COLOR blue]1080p[/COLOR]', '1080p'),
        (os.path.join('lib', 'utils', 'general', 'processors.py'), '[COLOR orange]720p[/COLOR]', '720p'),
        (os.path.join('lib', 'utils', 'general', 'processors.py'), '[COLOR orange]480p[/COLOR]', '480p'),
        (os.path.join('lib', 'utils', 'general', 'processors.py'), '[COLOR yellow]N/A[/COLOR]', 'N/A'),
        (os.path.join('lib', 'utils', 'player', 'utils.py'), '[COLOR yellow]4k[/COLOR]', '4k'),
        (os.path.join('lib', 'utils', 'player', 'utils.py'), '[COLOR blue]1080p[/COLOR]', '1080p'),
        (os.path.join('lib', 'utils', 'player', 'utils.py'), '[COLOR orange]720p[/COLOR]', '720p'),
        (os.path.join('lib', 'utils', 'player', 'utils.py'), '[COLOR orange]480p[/COLOR]', '480p'),
        (os.path.join('lib', 'utils', 'player', 'utils.py'), '[COLOR yellow]N/A[/COLOR]', 'N/A'),
        (os.path.join('lib', 'gui', 'play_next_window.py'), 'f"S{season:02d}E{episode:02d}"', 'f"S{season} E{episode}"'),
        (os.path.join('lib', 'utils', 'debrid', 'debrid_utils.py'), '"[B]Cached[/B]"', '"[B]Ready[/B]"'),
        (os.path.join('lib', 'utils', 'debrid', 'debrid_utils.py'), '"[B]Download[/B]"', '"Not ready yet"'),
        (os.path.join('lib', 'utils', 'general', 'utils.py'),
         'return f"[B][COLOR {color_format}]{provider_name}[/COLOR][/B]"', 'return provider_name'),
        (os.path.join('lib', 'utils', 'general', 'utils.py'),
         'return " ".join(get_random_color(lang) for lang in languages)',
         'return ", ".join(get_random_color(lang) for lang in languages)'),
        (os.path.join('lib', 'gui', 'resume_window.py'),
         'setLabel(translation(90538) % self.resume_percent)',
         'setLabel("Resume at {:.0f}%".format(self.resume_percent))'),
        (os.path.join('lib', 'gui', 'resume_window.py'),
         'setLabel(translation(90539))', 'setLabel("Start again")'),
        (os.path.join('lib', 'gui', 'play_next_window.py'),
         'f"Continuing in {remaining} seconds"', 'f"Starts in {remaining} seconds"'),
        # Kodi 21 on the Xbox (owner's log, 2026-12-23): Python 3.8, and Windows
        # calls that apps on the console do not get.
        # Play stopped with an error: 1.0.42 to 1.0.46 put this line there.
        (os.path.join('lib', 'search.py'),
         '    def __exit__(self, *_error):\n'
         '        self.shutdown(wait=False, cancel_futures=True)\n'
         '        return False\n',
         '    def __exit__(self, *_error):\n'
         '        try:\n'
         '            self.shutdown(wait=False, cancel_futures=True)\n'
         '        except TypeError:             # Kodi 21 has Python 3.8\n'
         '            self.shutdown(wait=False)\n'
         '        return False\n'),
        # The background part (Trakt, updates) did not start.
        (os.path.join('lib', 'torrserver_builtin', '_backends.py'),
         '\nimport ctypes\nimport os\n',
         '\ntry:  # KODIPERSONAL xbox\n    import ctypes\nexcept (ImportError, OSError):\n'
         '    ctypes = None\nimport os\n'),
        (os.path.join('lib', 'torrserver_builtin', '_backends.py'),
         'def platform_key():\n    system = ',
         'def platform_key():\n    if os.name == "nt":  # KODIPERSONAL xbox\n        return None\n    system = '),
        (os.path.join('lib', 'utils', 'general', 'utils.py'),
         '        return True\n    machine = platform.machine().lower()\n    if "ANDROID_STORAGE" in os.environ:\n',
         '        return True\n    if os.name == "nt":  # KODIPERSONAL xbox\n        return False\n'
         '    machine = platform.machine().lower()\n    if "ANDROID_STORAGE" in os.environ:\n'),
        # Nothing it saved (history, chosen sources) reached the disk.
        (os.path.join('lib', 'db', 'pickle_db.py'),
         '                    f.flush()\n                    os.fsync(f.fileno())\n',
         '                    f.flush()\n                    if hasattr(os, "fsync"):  # KODIPERSONAL xbox\n'
         '                        os.fsync(f.fileno())\n'),
        (os.path.join('lib', 'services', 'maintenance.py'),
         'Path(path).resolve().as_uri()', 'Path(path).absolute().as_uri()'),
        (os.path.join('lib', 'api', 'trakt', 'base_cache.py'),
         '            path = path.resolve()\n', '            path = path.absolute()\n'),
        # Mark the moment a source starts resolving: the service covers the
        # screen until the first frame, so Home never flashes in between.
        (os.path.join('lib', 'utils', 'player', 'utils.py'),
         'def resolve_playback_url(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:\n'
         '    indexer_type: str = data.get("type", "")\n',
         'def resolve_playback_url(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:\n'
         '    try:  # KODIPERSONAL play cover\n'
         '        import time as _kp_time\n'
         '        import xbmcgui as _kp_gui\n'
         '        _kp_gui.Window(10000).setProperty("kodipersonal.starting", str(_kp_time.time()))\n'
         '    except Exception:\n'
         '        pass\n'
         '    indexer_type: str = data.get("type", "")\n'),
        # And what it is: the TV can go to HDR meanwhile (resources/lib/tvpicture.py).
        (os.path.join('lib', 'utils', 'player', 'utils.py'),
         '        _kp_gui.Window(10000).setProperty("kodipersonal.starting", str(_kp_time.time()))\n'
         '    except Exception:\n',
         '        _kp_gui.Window(10000).setProperty("kodipersonal.starting", str(_kp_time.time()))\n'
         '        _kp_gui.Window(10000).setProperty("kodipersonal.release_next", "{}|{}".format(  # KODIPERSONAL early picture\n'
         '            _kp_time.time(), data.get("title") or ""))\n'
         '    except Exception:\n'),
        # The cover goes up before the search opens its first progress dialog and
        # comes down when the search gives up (tickers.PlayStartCover).
        (os.path.join('lib', 'search.py'),
         'def run_search_entry(params: dict):\n'
         '    if _handle_super_quick_play(params):\n',
         'def _kp_cover_up(params):  # KODIPERSONAL play cover v2\n'
         '    import time\n'
         '    import xbmcgui\n'
         '    home = xbmcgui.Window(10000)\n'
         '    if home.getProperty("kodipersonal.cover_ready") != "1" or \\\n'
         '            xbmc.getCondVisibility("Player.HasVideo"):\n'
         '        return\n'
         '    home.setProperty("kodipersonal.starting_title", str(params.get("query") or ""))\n'
         '    home.setProperty("kodipersonal.starting_scope", "1")\n'
         '    home.setProperty("kodipersonal.starting", str(time.time()))\n'
         '    for _ in range(20):\n'
         '        if home.getProperty("kodipersonal.cover_up") == "1":\n'
         '            break\n'
         '        xbmc.sleep(50)\n'
         '\n\n'
         'def _kp_home_date(tmdb_id):  # KODIPERSONAL releases\n'
         '    """(premiere, first digital or disc release) of a film, \'\' when unknown."""\n'
         '    from lib.clients.tmdb.utils.utils import get_tmdb_media_details\n'
         '    details = get_tmdb_media_details(tmdb_id, "movies")\n'
         '    dates = []\n'
         '    for country in getattr(getattr(details, "release_dates", None), "results", None) or []:\n'
         '        for release in getattr(country, "release_dates", None) or []:\n'
         '            if getattr(release, "type", 0) in (4, 5):\n'
         '                dates.append(str(getattr(release, "release_date", "") or "")[:10])\n'
         '    dates = sorted(d for d in dates if d)\n'
         '    return str(getattr(details, "release_date", "") or ""), dates[0] if dates else ""\n'
         '\n'
         '\n'
         'def _kp_releases(params):\n'
         '    """A list of "tmdb id|date" for the setup service (rows.py)."""\n'
         '    import sys\n'
         '    from xbmcgui import ListItem\n'
         '    from xbmcplugin import addDirectoryItem, endOfDirectory\n'
         '\n'
         '    def one(tmdb_id):\n'
         '        try:\n'
         '            return tmdb_id, _kp_home_date(tmdb_id)[1]\n'
         '        except Exception:\n'
         '            return tmdb_id, None\n'
         '\n'
         '    ids = [i for i in str(params.get("ids") or "").split(",") if i.isdigit()][:40]\n'
         '    with ThreadPoolExecutor(max_workers=4) as pool:\n'
         '        for tmdb_id, date in pool.map(one, ids):\n'
         '            if date is not None:\n'
         '                item = ListItem("{}|{}".format(tmdb_id, date), offscreen=True)\n'
         '                item.setProperty("isplayable", "true")\n'
         '                addDirectoryItem(int(sys.argv[1]), "plugin://plugin.video.jacktook/?kp=" + tmdb_id, item)\n'
         '    endOfDirectory(int(sys.argv[1]), cacheToDisc=False)\n'
         '\n'
         '\n'
         'def _kp_go(params):\n'
         '    """Not out yet? Say so and ask before looking for links."""\n'
         '    import time\n'
         '    if xbmc.getCondVisibility("Player.HasVideo"):\n'
         '        return True\n'
         '    ids = safe_json_loads(params.get("ids")) or {}\n'
         '    tmdb_id = str(ids.get("tmdb_id") or "")\n'
         '    if not tmdb_id.isdigit():\n'
         '        return True\n'
         '    today = time.strftime("%Y-%m-%d")\n'
         '\n'
         '    def say(date):\n'
         '        day = time.strptime(date, "%Y-%m-%d")\n'
         '        return "{} {} {}".format(day.tm_mday, ("January", "February", "March", "April", "May", "June",\n'
         '                                 "July", "August", "September", "October", "November",\n'
         '                                 "December")[day.tm_mon - 1], day.tm_year)\n'
         '\n'
         '    name = str(params.get("query") or "This title")\n'
         '    if params.get("mode") == "tv":\n'
         '        tv = normalize_tv_data(safe_json_loads(params.get("tv_data")))\n'
         '        date = str(tv.get("air_date") or "")[:10]\n'
         '        if not date and tv.get("season") is not None and tv.get("episode"):\n'
         '            from lib.clients.tmdb.utils.utils import tmdb_get\n'
         '            found = tmdb_get("episode_details", {"id": tmdb_id, "season": tv["season"],\n'
         '                                                 "episode": tv["episode"]})\n'
         '            date = str(getattr(found, "air_date", "") or "")[:10]\n'
         '        if not date or date <= today:\n'
         '            return True\n'
         '        head, text = "Not aired yet", "{} {}x{:02d} airs on {}.".format(\n'
         '            name, tv.get("season"), int(tv.get("episode") or 0), say(date))\n'
         '    else:\n'
         '        premiere, home = _kp_home_date(tmdb_id)\n'
         '        old = time.strftime("%Y-%m-%d", time.localtime(time.time() - 120 * 86400))\n'
         '        if (home and home <= today) or (not home and (not premiere or premiere <= old)):\n'
         '            return True\n'
         '        if premiere > today:\n'
         '            head, text = "Not released yet", "{} comes out on {}.".format(name, say(premiere))\n'
         '        else:\n'
         '            head = "Still in cinemas"\n'
         '            text = "{} has no digital or Blu-ray release yet.".format(name) if not home else \\\n'
         '                "{} comes to digital or Blu-ray on {}.".format(name, say(home))\n'
         '    text += "[CR]Links found now are usually camera recordings or fakes."\n'
         '    return Dialog().yesno(head, text, nolabel="Cancel", yeslabel="Search anyway")\n'
         '\n'
         '\n'
         'def run_search_entry(params: dict):\n'
         '    try:\n'
         '        go = _kp_go(params)\n'
         '    except Exception as e:\n'
         '        kodilog(f"Release check skipped: {e}")\n'
         '        go = True\n'
         '    if not go:\n'
         '        cancel_playback()\n'
         '        return\n'
         '    try:\n'
         '        _kp_cover_up(params)\n'
         '    except Exception as e:\n'
         '        kodilog(f"Play cover skipped: {e}")\n'
         '    try:\n'
         '        return _kp_run_search_entry(params)\n'
         '    finally:\n'
         '        import xbmcgui\n'
         '        for key in ("starting_scope", "starting", "starting_title"):\n'
         '            xbmcgui.Window(10000).clearProperty("kodipersonal." + key)\n'
         '\n\n'
         'def _kp_run_search_entry(params: dict):\n'
         '    if _handle_super_quick_play(params):\n'),
        (os.path.join('lib', 'router.py'),
         '        route_handler = _get_route_handler(action)\n'
         '        route_handler(action, params)\n',
         '        if action == "kp_releases":  # KODIPERSONAL releases\n'
         '            from lib.search import _kp_releases\n'
         '            _kp_releases(params)\n'
         '            return\n'
         '\n'
         '        kp_handler = _get_route_handler(action)\n'
         '        kp_handler(action, params)\n'),
        # S3 E2, as everywhere else (owner, 2026-12-23).
        (os.path.join('lib', 'search.py'),
         '"Not aired yet", "{} {}x{:02d} airs on {}.".format(',
         '"Not aired yet", "{} S{} E{} airs on {}.".format('),
        # Speed (owner, 2026-12-22). Films older than four months and episodes
        # that have aired need no look at the release dates before the search.
        (os.path.join('lib', 'search.py'),
         '    if not tmdb_id.isdigit():\n'
         '        return True\n'
         '    today = time.strftime("%Y-%m-%d")\n',
         '    if not tmdb_id.isdigit():\n'
         '        return True\n'
         '    aired = str(params.get("premiered") or "")[:10]  # KODIPERSONAL known date\n'
         '    if len(aired) == 10 and aired[:4].isdigit() and aired <= time.strftime(\n'
         '            "%Y-%m-%d", time.localtime(time.time() - (0 if params.get("mode") == "tv" else 120 * 86400))):\n'
         '        return True\n'
         '    today = time.strftime("%Y-%m-%d")\n'),
        # Once links are there, a slow add-on gets three more seconds, not its
        # whole timeout.
        (os.path.join('lib', 'search.py'),
         'def _collect_search_results(tasks, listener, show_dialog) -> List[TorrentStream]:\n'
         '    results_by_future = {}\n'
         '    total_tasks = len(tasks)\n'
         '    completed_tasks = 0\n'
         '\n'
         '    for future in as_completed(tasks):\n',
         'class _KpPool(ThreadPoolExecutor):  # KODIPERSONAL stragglers\n'
         '    """Does not wait for lookups that were left behind."""\n'
         '\n'
         '    def __exit__(self, *_error):\n'
         '        try:\n'
         '            self.shutdown(wait=False, cancel_futures=True)\n'
         '        except TypeError:             # Kodi 21 has Python 3.8\n'
         '            self.shutdown(wait=False)\n'
         '        return False\n'
         '\n'
         '\n'
         'def _kp_completed(tasks, found, grace=3.0):\n'
         '    """as_completed, ending a moment after the first links arrived."""\n'
         '    import time\n'
         '    from concurrent.futures import FIRST_COMPLETED, wait\n'
         '    waiting, end = set(tasks), None\n'
         '    while waiting:\n'
         '        done, waiting = wait(waiting, None if end is None else max(0, end - time.time()), FIRST_COMPLETED)\n'
         '        if not done:\n'
         '            kodilog(f"Search: {len(waiting)} slow source(s) left behind")\n'
         '            return\n'
         '        for future in done:\n'
         '            yield future\n'
         '        if end is None and any(found.values()):\n'
         '            end = time.time() + grace\n'
         '\n'
         '\n'
         'def _collect_search_results(tasks, listener, show_dialog) -> List[TorrentStream]:\n'
         '    results_by_future = {}\n'
         '    total_tasks = len(tasks)\n'
         '    completed_tasks = 0\n'
         '\n'
         '    for future in _kp_completed(tasks, results_by_future):\n'),
        (os.path.join('lib', 'search.py'),
         '        with ThreadPoolExecutor(max_workers=_search_worker_count()) as executor:\n'
         '            _submit_search_tasks(\n',
         '        with _KpPool(max_workers=_search_worker_count()) as executor:\n'
         '            _submit_search_tasks(\n'),
        # Playing the same film or episode again within two hours starts from the
        # links found before. Jacktook's own cache is keyed by title only (two
        # films called Dune) and also keeps "nothing found", so it stays unused.
        # "Choose source" always looks again.
        (os.path.join('lib', 'search.py'),
         '    suppress_debrid_dialog = False\n'
         '    try:\n'
         '        results = search_client(\n',
         '    suppress_debrid_dialog = False\n'
         '    kp_key, kp_links = _kp_recent(params, ids, mode, season, episode)  # KODIPERSONAL play again\n'
         '    try:\n'
         '        results = kp_links or search_client(\n'),
        (os.path.join('lib', 'search.py'),
         '    final_results = _prepare_stremio_results(preferred_results) + _process_search_results(\n'
         '        results,\n',
         '    final_results = _prepare_stremio_results(preferred_results) + _kp_process(kp_key, kp_links)(\n'
         '        results,\n'),
        (os.path.join('lib', 'search.py'),
         '    return bypassed_streams + post_results\n'
         '\n'
         '\n'
         'def ',
         '    return bypassed_streams + post_results  # KODIPERSONAL play again\n'
         '\n'
         '\n'
         'def _kp_recent(params, ids, mode, season, episode):\n'
         '    """(key, links found for exactly this title in the last two hours or None)."""\n'
         '    try:\n'
         '        tmdb_id = str((ids or {}).get("tmdb_id") or "")\n'
         '        if not tmdb_id.isdigit() or params.get("force_select") or params.get("scoped_addon_url"):\n'
         '            return "", None\n'
         '        key = "kp_links|{}|{}|{}|{}|{}".format(\n'
         '            mode, tmdb_id, season if mode == "tv" else "", episode if mode == "tv" else "",\n'
         '            _build_search_cache_scope(""))\n'
         '        return key, cache.get(key) or None\n'
         '    except Exception as e:\n'
         '        kodilog(f"Links found before not used: {e}")\n'
         '        return "", None\n'
         '\n'
         '\n'
         'def _kp_process(key, links):\n'
         '    if links:\n'
         '        return lambda *_args, **_kwargs: links\n'
         '\n'
         '    def process(*args, **kwargs):\n'
         '        found = _process_search_results(*args, **kwargs)\n'
         '        if key and found:\n'
         '            try:\n'
         '                from datetime import timedelta\n'
         '                cache.set(key, found, timedelta(hours=2))\n'
         '            except Exception as e:\n'
         '                kodilog(f"Links not kept: {e}")\n'
         '        return found\n'
         '    return process\n'
         '\n'
         '\n'
         'def '),
        # The player shows the real title, never the release file name (owner,
        # 2026-12-22). The search knows it as "query"; auto-play did not pass it.
        (os.path.join('lib', 'search.py'),
         '            autoplay_context=autoplay_context,\n'
         '            playback_context=playback_resume,\n'
         '        ):\n'
         '            return\n',
         '            autoplay_context=autoplay_context,\n'
         '            playback_context=dict(playback_resume, query=query),  # KODIPERSONAL title\n'
         '        ):\n'
         '            return\n'),
        (os.path.join('lib', 'utils', 'general', 'utils.py'),
         'def make_listing(data):\n'
         '    title = data.get("title")\n',
         'def _kp_titles(data):  # KODIPERSONAL title\n'
         '    """(show or movie title, episode title) without release names."""\n'
         '    tv = data.get("tv_data") or {}\n'
         '    episode = str(tv.get("name") or "").strip()\n'
         '    name = str(data.get("query") or "").strip()\n'
         '    if not name:\n'
         '        raw = unquote(str(data.get("title") or "")).split("\\n")[0]\n'
         '        raw = re.sub(r"^(\\s*\\[[^\\]]*\\])+", "", raw)\n'
         '        raw = re.sub(r"[._]+", " ", raw).strip()\n'
         '        cut = re.search(\n'
         '            r"\\W+(?:(?:19|20)\\d\\d(?!\\w)(?!\\W+(?:19|20)\\d\\d(?!\\w))|s\\d{1,2}\\W?e\\d|s\\d{1,2}(?!\\w)|\\d{1,2}x\\d\\d|"\n'
         '            r"(?:2160|1080|720|480)[pi]|4k(?!\\w)|web|bluray)", raw, re.I)\n'
         '        name = raw[:cut.start()].strip(" -([") if cut else raw\n'
         '    return name, episode\n'
         '\n\n'
         'def _kp_details(data):\n'
         '    # Plot, artwork and original language for the player screens.\n'
         '    from lib.clients.tmdb.utils.utils import get_tmdb_media_details\n'
         '    from xbmcgui import Window\n'
         '    home = Window(10000)\n'
         '    home.clearProperty("kodipersonal.original_language")\n'
         '    tmdb_id = (data.get("ids") or {}).get("tmdb_id")\n'
         '    if not tmdb_id:\n'
         '        return\n'
         '    found = get_tmdb_media_details(tmdb_id, "tv" if data.get("mode") == "tv" else "movies")\n'
         '    home.setProperty("kodipersonal.original_language",\n'
         '                     str(getattr(found, "original_language", "") or ""))\n'
         '    for key in ("overview", "poster_path", "backdrop_path", "vote_average", "vote_count",\n'
         '                "release_date", "first_air_date"):\n'
         '        value = getattr(found, key, None)\n'
         '        if value and not data.get(key):\n'
         '            data[key] = value\n'
         '\n\n'
         'def make_listing(data):\n'
         '    original = data\n'
         '    show, episode = _kp_titles(data)\n'
         '    data = dict(data, title=show or data.get("title"))\n'
         '    try:\n'
         '        _kp_details(data)\n'
         '    except Exception as e:\n'
         '        kodilog(f"Player details skipped: {e}")\n'
         '    list_item = _kp_make_listing(data)\n'
         '    for key in ("episode", "season", "name", "id", "imdb_id"):\n'
         '        original[key] = data.get(key)\n'
         '    if data.get("mode") == "tv" and episode:\n'
         '        list_item.setLabel(episode)\n'
         '        list_item.getVideoInfoTag().setTitle(episode)\n'
         '    return list_item\n'
         '\n\n'
         'def _kp_make_listing(data):\n'
         '    title = data.get("title")\n'),
        # Nothing ticked under "Select Stream Addons" means: use every stream
        # add-on from the account (owner, 2026-12-01), minus info-only ones.
        (os.path.join('lib', 'clients', 'stremio', 'helpers.py'),
         '    selected_ids_list = decode_selected_ids(cache.get(STREMIO_ADDONS_KEY))\n'
         '    return _resolve_selected_addons(catalog, selected_ids_list)\n',
         '    selected_ids_list = decode_selected_ids(cache.get(STREMIO_ADDONS_KEY))\n'
         '    picked = _resolve_selected_addons(catalog, selected_ids_list)  # KODIPERSONAL all\n'
         '    if not picked:\n'
         '        skip = ("credit", "trailer", "subtitle")\n'
         '        picked = [a for a in catalog.get_addons_with_resource("stream")\n'
         '                  if not any(w in str(a.manifest.name).lower() for w in skip)]\n'
         '    return picked\n'),
        (os.path.join('lib', 'utils', 'kodi', 'utils.py'),
         'ADDON_NAME = ADDON.getAddonInfo("name")', 'ADDON_NAME = "Playback"'),
        (os.path.join('lib', 'utils', 'kodi', 'utils.py'),
         'def notification(message, heading=ADDON_NAME, icon=ADDON_ICON,',
         'def notification(message, heading=ADDON_NAME, icon="info",'),
        (os.path.join('lib', 'gui', 'external_scraper_dialog.py'),
         'Dialog().ok("Jacktook",', 'Dialog().ok("Sources",'),
        # Source list in the build's look (dark cards, white focus; design tokens
        # in _tools/ui/build_windows.py) instead of the blue default theme.
        (os.path.join('lib', 'gui', 'source_select.py'),
         '"0": {"card_bg": "FF362e33", "card_focus": "992A3E5C", "card_accent": "FF00559D"},',
         '"0": {"card_bg": "FF141416", "card_focus": "38FFFFFF", "card_accent": "EBFFFFFF"},'),
        (os.path.join('resources', 'language', 'English', 'strings.po'),
         'msgid "Jacktook [COLOR FFFF6B00]%s[/COLOR]"', 'msgid "[COLOR FFFF6B00]%s[/COLOR]"'),
        # Stremio answers a wrong email or password with an error message, not
        # a failed request, so Jacktook carried on and showed a misleading
        # "Add-ons Import Failed, check the log". Raise Stremio's own reason
        # instead, so its "Login Failed" box says what is wrong.
        (os.path.join('lib', 'api', 'stremio', 'api_client.py'),
         '        self.authKey = res.get("result", {}).get("authKey", None)\n'
         '        return self.authKey\n',
         '        self.authKey = res.get("result", {}).get("authKey", None)\n'
         '        if not self.authKey:  # KODIPERSONAL stremio login reason\n'
         '            err = res.get("error") or {}\n'
         '            msg = err.get("message") if isinstance(err, dict) else str(err)\n'
         '            raise ValueError(msg or "Stremio did not accept the email or password")\n'
         '        return self.authKey\n'),
        # Another source while something plays (owner, 2026-12-23). The new stream
        # was taken for started because the old one still ran: the old one ending
        # then counted as its end (no Skip intro, no next episode, wrong progress),
        # and B on the source list stopped the film.
        (os.path.join('lib', 'search.py'),
         'def _kp_run_search_entry(params: dict):\n'
         '    if _handle_super_quick_play(params):\n',
         'def _kp_run_search_entry(params: dict):\n'
         '    cancel_playback = _kp_canceller()  # KODIPERSONAL switch\n'
         '    if _handle_super_quick_play(params):\n'),
        (os.path.join('lib', 'search.py'),
         'def _kp_go(params):\n'
         '    """Not out yet? Say so and ask before looking for links."""\n',
         'def _kp_canceller():  # KODIPERSONAL switch\n'
         '    """What plays goes on when the search for another source is given up."""\n'
         '    if not xbmc.getCondVisibility("Player.HasVideo"):\n'
         '        return cancel_playback\n'
         '\n'
         '    def keep():\n'
         '        from lib.utils.kodi.utils import close_busy_dialog, finish_action\n'
         '        close_busy_dialog()\n'
         '        try:\n'
         '            finish_action()\n'
         '        except (RuntimeError, SystemExit):\n'
         '            pass\n'
         '    return keep\n'
         '\n'
         '\n'
         'def _kp_go(params):\n'
         '    """Not out yet? Ask before looking for links."""\n'),
        (os.path.join('lib', 'search.py'),
         '    if home.getProperty("kodipersonal.cover_ready") != "1" or \\\n'
         '            xbmc.getCondVisibility("Player.HasVideo"):\n'
         '        return\n',
         '    if home.getProperty("kodipersonal.cover_ready") != "1":  # KODIPERSONAL switch\n'
         '        return\n'
         '    params["kp_by"] = str(time.time())\n'
         '    home.setProperty("kodipersonal.starting_by", params["kp_by"])\n'
         '    home.setProperty("kodipersonal.switching", "1" if params.get("kp_switch") else "")\n'),
        (os.path.join('lib', 'search.py'),
         '        for key in ("starting_scope", "starting", "starting_title"):\n'
         '            xbmcgui.Window(10000).clearProperty("kodipersonal." + key)\n',
         '        home = xbmcgui.Window(10000)  # KODIPERSONAL switch\n'
         '        # This runs on until its film ends: not over the start of the next one.\n'
         '        if home.getProperty("kodipersonal.starting_by") in ("", str(params.get("kp_by"))):\n'
         '            for key in ("starting_scope", "starting", "starting_title", "switching", "starting_by"):\n'
         '                home.clearProperty("kodipersonal." + key)\n'),
        (os.path.join('lib', 'player.py'),
         '                if self.data.get("direct_playback_handoff"):\n',
         '                self._kp_note_old(list_item)  # KODIPERSONAL switch\n'
         '                if self.data.get("direct_playback_handoff") or get_addon_handle() < 0:\n'),
        (os.path.join('lib', 'player.py'),
         '            while not self.isPlayingVideo():\n'
         '                if not self._owns_playback_session():\n',
         '            while not self._kp_started():  # KODIPERSONAL switch\n'
         '                if not self._owns_playback_session():\n'),
        (os.path.join('lib', 'player.py'),
         'entering main loop")\n'
         '            if timing is not None:\n',
         'entering main loop")\n'
         '            self._kp_wait_shown()  # KODIPERSONAL switch\n'
         '            if timing is not None:\n'),
        (os.path.join('lib', 'player.py'),
         '            self.handle_playback_stop()\n'
         '            kodilog("[PLAYER] monitor: main loop exited',
         '            if not self._owns_playback_session():  # KODIPERSONAL switch\n'
         '                self._was_superseded = True\n'
         '                return\n'
         '            self.handle_playback_stop()  # the end of what this one started\n'
         '            kodilog("[PLAYER] monitor: main loop exited'),
        (os.path.join('lib', 'player.py'),
         '        finally:\n'
         '            self.pause_overlay.hide()\n'
         '            if timing is not None:\n',
         '        finally:\n'
         '            self.pause_overlay.hide()\n'
         '            _kp_home().clearProperty("kodipersonal.skip")  # KODIPERSONAL skip again\n'
         '            if timing is not None:\n'),
        (os.path.join('lib', 'player.py'),
         '    def monitor(self):\n'
         '        timing = getattr(self, "_startup_timing", None)\n',
         '    def _kp_note_old(self, list_item):  # KODIPERSONAL switch\n'
         '        """Remember what plays now; another source of it goes on at the same moment."""\n'
         '        self._kp_old, self._kp_since = "", time.time()\n'
         '        try:\n'
         '            if self.isPlayingVideo():\n'
         '                self._kp_old = self.getPlayingFile()\n'
         '                if _kp_home().getProperty("kodipersonal.switching") == "1":\n'
         '                    spot = self.getTime()\n'
         '                    if spot > 30:\n'
         '                        list_item.setProperty("StartOffset", str(int(spot) - 3))\n'
         '        except RuntimeError:\n'
         '            pass\n'
         '\n'
         '    def _kp_started(self):\n'
         '        """Is it the new stream that plays, not the one before?"""\n'
         '        if not self.isPlayingVideo():\n'
         '            self._kp_old = ""\n'
         '            return False\n'
         '        if getattr(self, "_kp_old", ""):\n'
         '            try:\n'
         '                same = self.getPlayingFile() == self._kp_old\n'
         '            except RuntimeError:\n'
         '                same = False\n'
         '            if same and time.time() - self._kp_since < 30:\n'
         '                return False\n'
         '        return True\n'
         '\n'
         '    def _kp_wait_shown(self):\n'
         '        """Until the picture is there. Before that the loading screen was closed\n'
         '        too early and the place to resume at was missed."""\n'
         '        for _ in range(600):\n'
         '            try:\n'
         '                if get_visibility(video_fullscreen_check) and self.getTime() > 0:\n'
         '                    return\n'
         '            except RuntimeError:\n'
         '                return\n'
         '            if not self.isPlayingVideo() or not self._owns_playback_session() or \\\n'
         '                    self.kodi_monitor.abortRequested():\n'
         '                return\n'
         '            sleep(100)\n'
         '\n'
         '    def _kp_skip_offer(self, kind, inside, end_sec):  # KODIPERSONAL skip again\n'
         '        """Tell the player controls whether there is something to skip now."""\n'
         '        home = _kp_home()\n'
         '        now = home.getProperty("kodipersonal.skip")\n'
         '        if inside and not self.skip_intro_auto:\n'
         '            offer = "{}|{:.1f}".format(kind, end_sec)\n'
         '            if now != offer:\n'
         '                home.setProperty("kodipersonal.skip_label",\n'
         '                                 translation(SKIP_SEGMENT_LABEL_IDS.get(kind, 90160)))\n'
         '                home.setProperty("kodipersonal.skip", offer)\n'
         '        elif now.startswith(kind + "|"):\n'
         '            home.clearProperty("kodipersonal.skip")\n'
         '\n'
         '    def monitor(self):  # KODIPERSONAL switch\n'
         '        timing = getattr(self, "_startup_timing", None)\n'),
        (os.path.join('lib', 'player.py'),
         '\n\nclass JacktookPLayer(xbmc.Player):\n'
         '    _nextep_queue: list = []\n',
         '\n\ndef _kp_home():  # KODIPERSONAL switch\n'
         '    from xbmcgui import Window\n'
         '    return Window(10000)\n'
         '\n\nclass JacktookPLayer(xbmc.Player):  # KODIPERSONAL switch\n'
         '    _nextep_queue: list = []\n'),
        # Skip intro shows every time the intro is entered, not once per film.
        (os.path.join('lib', 'player.py'),
         '                if self.skip_intro_handled.get(segment_type):\n'
         '                    continue\n'
         '\n'
         '                segment = self.skip_intro_segments.get(segment_type)\n',
         '                segment = self.skip_intro_segments.get(segment_type)  # KODIPERSONAL skip again\n'),
        (os.path.join('lib', 'player.py'),
         '                if start_ms <= current_ms <= end_ms:\n'
         '                    self.skip_intro_handled[segment_type] = True\n',
         '                kp_inside = start_ms <= current_ms < end_ms - 2000  # KODIPERSONAL skip again\n'
         '                self._kp_skip_offer(segment_type, kp_inside, end_sec)\n'
         '                if not kp_inside and not self.skip_intro_auto:\n'
         '                    self.skip_intro_handled[segment_type] = False\n'
         '                if (\n'
         '                    kp_inside\n'
         '                    and not self.skip_intro_handled.get(segment_type)\n'
         '                    and (self.skip_intro_auto or not get_visibility("Window.IsVisible(videoosd)"))\n'
         '                ):\n'
         '                    self.skip_intro_handled[segment_type] = True\n'),
        (os.path.join('lib', 'gui', 'skip_intro_window.py'),
         '            end_sec = self.segment_data.get("end_sec", 0)\n'
         '\n'
         '            while not self.closed and self.player.isPlaying():\n',
         '            end_sec = self.segment_data.get("end_sec", 0)\n'
         '            kp_left = 20  # KODIPERSONAL skip again: ten seconds, then it is in the controls\n'
         '\n'
         '            while not self.closed and self.player.isPlaying():\n'
         '                kp_left -= 1\n'
         '                if kp_left < 0:\n'
         '                    break\n'),
        (os.path.join('lib', 'gui', 'skip_intro_window.py'),
         '            self.action = "dismiss"\n'
         '            self.close()\n'
         '\n'
         '    def _do_skip(self):\n',
         '            self.action = "dismiss"\n'
         '            self.close()\n'
         '        elif action_id in KP_KEYS:  # KODIPERSONAL skip again\n'
         '            # The arrows do what they do in the player: the button steps aside.\n'
         '            self.close()\n'
         '            xbmc.executebuiltin(KP_KEYS[action_id])\n'
         '\n'
         '    def _do_skip(self):\n'),
        (os.path.join('lib', 'gui', 'skip_intro_window.py'),
         '\n\nclass SkipIntroWindow(xbmcgui.WindowXMLDialog):\n',
         '\n'
         'KP_KEYS = {1: "Seek(-10)", 2: "Seek(30)", 3: "ActivateWindow(videoosd)", 4: "ActivateWindow(videoosd)"}'
         '  # KODIPERSONAL skip again\n'
         '\n\nclass SkipIntroWindow(xbmcgui.WindowXMLDialog):  # KODIPERSONAL skip again\n'),
        # The same source picked again: same address, still a new start.
        (os.path.join('lib', 'player.py'),
         '        self._kp_old, self._kp_since = "", time.time()\n',
         '        self._kp_old, self._kp_since = "", time.time()  # KODIPERSONAL same source\n'
         '        self._kp_played = _kp_home().getProperty("kodipersonal.played")\n'),
        (os.path.join('lib', 'player.py'),
         '            if same and time.time() - self._kp_since < 30:\n',
         '            if same and time.time() - self._kp_since < 30 and \\\n'
         '                    _kp_home().getProperty("kodipersonal.played") == self._kp_played:\n'),
        # B on the start screen before this had begun: do not begin.
        (os.path.join('lib', 'search.py'),
         'def run_search_entry(params: dict):\n'
         '    try:\n'
         '        go = _kp_go(params)\n',
         'def _kp_gone():  # KODIPERSONAL early cover\n'
         '    import time\n'
         '    import xbmcgui\n'
         '    home = xbmcgui.Window(10000)\n'
         '    try:\n'
         '        gone = 0 <= time.time() - float(home.getProperty("kodipersonal.cancelled")) < 15\n'
         '    except ValueError:\n'
         '        gone = False\n'
         '    home.clearProperty("kodipersonal.cancelled")\n'
         '    return gone\n'
         '\n\n'
         'def run_search_entry(params: dict):\n'
         '    if _kp_gone():\n'
         '        _kp_canceller()()\n'
         '        return\n'
         '    try:\n'
         '        go = _kp_go(params)\n'),
        (os.path.join('lib', 'search.py'),
         '    if not go:\n'
         '        cancel_playback()\n'
         '        return\n',
         '    if not go:\n'
         '        import xbmcgui  # KODIPERSONAL early cover\n'
         '        xbmcgui.Window(10000).clearProperty("kodipersonal.starting")\n'
         '        cancel_playback()\n'
         '        return\n'),
        # Its store of answers read dates with a helper that every add-on in Kodi
        # shares, also after the add-on that brought it had ended: "name 'map' is
        # not defined", and what was stored was asked again (owner's log,
        # 2026-12-23). Read and write them as plain text.
        (os.path.join('lib', 'db', 'cached.py'),
         '                    "SELECT data, expires FROM `cached` WHERE key = ?", (key,)\n',
         '                    "SELECT data, CAST(expires AS TEXT) FROM `cached` WHERE key = ?", (key,)  # KODIPERSONAL dates\n'),
        (os.path.join('lib', 'db', 'cached.py'),
         '                data, expires = result\n',
         '                data, expires = result[0], datetime.fromisoformat(result[1])  # KODIPERSONAL dates\n'),
        (os.path.join('lib', 'db', 'cached.py'),
         '                        utc_now() + expires,\n                    ),\n',
         '                        (utc_now() + expires).isoformat(" "),  # KODIPERSONAL dates\n                    ),\n'),
        # The name of the file that plays: it tells Dolby Atmos (resources/lib/filefacts.py).
        (os.path.join('lib', 'player.py'), '''        self.data = data
        self.url = self.data["url"]''',
         '''        self.data = data
        _kp_home().setProperty("kodipersonal.release", str(data.get("title") or ""))  # KODIPERSONAL release
        self.url = self.data["url"]'''),
        # The next episode without the show's page in between, the card when the credits
        # begin, and a word about a scene after them (owner, 2026-12-27).
        (os.path.join('lib', 'player.py'), '''    def _kp_skip_offer(self, kind, inside, end_sec):  # KODIPERSONAL skip again
''',
         r'''    def _kp_next_cover(self):  # KODIPERSONAL next stays
        """The start screen over the film before it stops, so the show's page is
        never seen between two episodes."""
        home = _kp_home()
        if home.getProperty("kodipersonal.cover_ready") != "1" or getattr(self, "_kp_covered", False):
            return
        self._kp_covered = True
        home.setProperty("kodipersonal.starting_title", xbmc.getInfoLabel("VideoPlayer.TVShowTitle"))
        home.setProperty("kodipersonal.starting_by", "next")
        home.clearProperty("kodipersonal.switching")
        home.setProperty("kodipersonal.starting_scope", "1")
        home.setProperty("kodipersonal.starting", str(time.time()))
        for _ in range(12):
            if home.getProperty("kodipersonal.cover_up") == "1":
                sleep(350)  # it fades in
                break
            sleep(100)

    def _kp_next_dropped(self):
        """B on that start screen: no next episode."""
        return getattr(self, "_kp_covered", False) and not _kp_home().getProperty("kodipersonal.starting")

    def _kp_ending(self):  # KODIPERSONAL credits
        """(second the credits start at or None, a scene comes after them)"""
        total = getattr(self, "total_time", 0) or 0
        if total < 60:
            return None, False
        segments = getattr(self, "skip_intro_segments", None) or {}
        outro = segments.get("outro")
        if outro:
            start = (outro.get("start_ms") or 0) / 1000.0
            end = (outro.get("end_ms") or total * 1000) / 1000.0
            if start > total * 0.5:
                scene = total - end > 20 and not segments.get("preview")
                if not getattr(self, "_kp_told_ending", False):
                    self._kp_told_ending = True
                    _kp_home().setProperty(
                        "kodipersonal.credits_found", "" if scene else "{:.0f}|{:.0f}".format(start, total))
                return start, scene
        try:
            start = float(_kp_home().getProperty("kodipersonal.credits") or 0)
        except ValueError:
            start = 0
        return (start if start > total * 0.5 else None), False

    def _kp_tell_scene(self):
        if self.stinger_notified:
            return
        self.stinger_notified = True
        words = [str(k).lower() for k in self.stinger_keywords or []]
        if "duringcreditsstinger" in words:
            text = "There are scenes during and after the credits" if "aftercreditsstinger" in words \
                else "There is a scene during the credits"
        else:
            text = "There is a scene after the credits"
        notification(text, heading="Not over yet", time=7000, sound=False)

    def _kp_skip_offer(self, kind, inside, end_sec):  # KODIPERSONAL skip again, too
'''),
        (os.path.join('lib', 'player.py'), '''        if not JacktookPLayer._nextep_queue:
            return False

        while JacktookPLayer._nextep_queue:
            entry = JacktookPLayer._nextep_queue.pop(0)
''',
         '''        search = getattr(JacktookPLayer, "_kp_search", None)  # KODIPERSONAL next stays
        if search is not None and search.is_alive():
            search.join(45)
        JacktookPLayer._kp_search = None
        if self._kp_next_dropped():
            del JacktookPLayer._nextep_queue[:]
        if not JacktookPLayer._nextep_queue:
            if getattr(self, "_kp_covered", False):
                _kp_home().clearProperty("kodipersonal.starting")
            return False

        while JacktookPLayer._nextep_queue:
            entry = JacktookPLayer._nextep_queue.pop(0)
'''),
        (os.path.join('lib', 'player.py'), '''        Thread(target=self._background_search_and_queue, args=(item_data, next_tv_data)).start()
''',
         '''        self._kp_next_cover()  # KODIPERSONAL next stays: Play now answers at once
        JacktookPLayer._kp_search = Thread(
            target=self._background_search_and_queue, args=(item_data, next_tv_data))
        JacktookPLayer._kp_search.start()
'''),
        (os.path.join('lib', 'player.py'), '''            f"S{next_tv_data.get('season')}E{next_tv_data.get('episode')}"
        )
        self.stop()
''',
         '''            f"S{next_tv_data.get('season')}E{next_tv_data.get('episode')}"
        )
        self._kp_next_cover()
        self.stop()
'''),
        (os.path.join('lib', 'player.py'), '''                f"({len(cached_results)} sources), stopping player"
            )

        self.stop()
''',
         '''                f"({len(cached_results)} sources), stopping player"
            )

        if self.isPlayingVideo():
            self._kp_next_cover()
        self.stop()
'''),
        (os.path.join('lib', 'player.py'), '''            self.handle_playback_stop()  # the end of what this one started
''',
         '''            search = getattr(JacktookPLayer, "_kp_search", None)  # KODIPERSONAL next stays
            if search is not None and search.is_alive():
                self._kp_next_cover()
            self.handle_playback_stop()  # what this one started has ended
'''),
        (os.path.join('lib', 'player.py'), '''        self.data["next_tv_data"] = next_tv_data
            item_info["next_tv_data"] = next_tv_data
        xbmc.executebuiltin(''',
         '''        self.data["next_tv_data"] = next_tv_data
            item_info["next_tv_data"] = next_tv_data
        else:  # KODIPERSONAL credits: the last one there is, so nothing to offer
            self.next_dialog = False
            return
        xbmc.executebuiltin('''),
        (os.path.join('lib', 'player.py'), '''                if self.current_time < 10:
                    self.playback_started_properly = True
''',
         '''                # KODIPERSONAL credits: also when it went on from the middle
                if self.current_time < max(10, self.total_time - 90):
                    self.playback_started_properly = True
'''),
        (os.path.join('lib', 'player.py'), '''            use_percentage = get_setting("playnext_use_percentage", False)
            if use_percentage:
''',
         '''            kp_start, kp_scene = self._kp_ending()  # KODIPERSONAL credits
            if kp_scene and self.current_time >= kp_start:
                self._kp_tell_scene()
            if kp_scene or (kp_start is not None and self.total_time - kp_start >= 12):
                kp_from = self.total_time - 11 if kp_scene else kp_start
                if self.next_dialog and self.current_time >= kp_from:
                    self._open_next_dialog()
                return

            use_percentage = get_setting("playnext_use_percentage", False)
            if use_percentage:  # KODIPERSONAL credits
'''),
        (os.path.join('lib', 'player.py'), '''        segment_types = ["recap", "intro"]
        if self.skip_credits_enabled:
            segment_types.append("outro")
        return segment_types
''',
         '''        segment_types = ["recap", "intro"]
        # KODIPERSONAL credits: with a scene after them there is something to skip to
        if getattr(self, "skip_credits_enabled", False) or self._kp_ending()[1]:
            segment_types.append("outro")
        return segment_types
'''),
        # The same in the add-on's newer text.
        (os.path.join('lib', 'player.py'), '''        segment_types = ["recap", "intro"]
        if getattr(self, "skip_credits_enabled", False):
            segment_types.append("outro")
        return segment_types
''',
         '''        segment_types = ["recap", "intro"]
        # KODIPERSONAL credits: with a scene after them there is something to skip to
        if getattr(self, "skip_credits_enabled", False) or self._kp_ending()[1]:
            segment_types.append("outro")
        return segment_types
'''),
        (os.path.join('lib', 'player.py'), '''            kodilog(f"Stinger keywords: {self.stinger_keywords}, has_stinger: {self.has_stinger}")
''',
         '''            kodilog(f"Stinger keywords: {self.stinger_keywords}, has_stinger={self.has_stinger}")
            if self.has_stinger:  # KODIPERSONAL credits
                from lib.clients.introdb import kp_film_segments

                self.skip_intro_segments = kp_film_segments(ids)
'''),
        (os.path.join('lib', 'player.py'), '''            if time_left <= stinger_notification_time:
                notification(translation(90183), time=5000)
                self.stinger_notified = True
''',
         '''            kp_start = self._kp_ending()[0]  # KODIPERSONAL credits
            if self.current_time >= kp_start if kp_start else time_left <= stinger_notification_time:
                self._kp_tell_scene()
'''),
        (os.path.join('lib', 'player.py'), '''        kodilog("[PLAYER] handle_playback_stop entered")
''',
         '''        kodilog("[PLAYER] handle_playback_stop: entered")
        if self.has_stinger and 80 <= (self.watched_percentage or 0) < 97:  # KODIPERSONAL credits
            self._kp_tell_scene()  # leaving when the credits roll
'''),
        (os.path.join('lib', 'clients', 'introdb.py'), '''    ("credits", "outro"),
)
''',
         '''    ("credits", "outro"),
    ("preview", "preview"),  # KODIPERSONAL credits: what follows is no scene then
)
'''),
        (os.path.join('lib', 'clients', 'introdb.py'), '''def get_segments(ids, season, episode):
''',
         '''def kp_film_segments(ids):  # KODIPERSONAL credits
    """The credits of a film, or None."""
    selected = _select_id(ids)
    if selected is None:
        return None
    try:
        response = requests.get(
            f"{INTRODB_BASE_URL}{INTRODB_SEGMENTS_PATH}",
            params={selected[0]: selected[1]},
            timeout=INTRODB_TIMEOUT,
        )
        found = _extract_segments(response.json()) if response.status_code == 200 else {}
    except (requests.exceptions.RequestException, ValueError, AttributeError):
        return None
    return {k: v for k, v in found.items() if k in ("outro", "preview")} or None


def get_segments(ids, season, episode):  # KODIPERSONAL credits
'''),
        # It switched subtitles off a few seconds into each film, which then counted
        # as the person's choice for every film after it (owner, 2026-12-25 and 27).
        (os.path.join('lib', 'player.py'), '''            kodilog("Auto subtitle selection disabled")
            self.showSubtitles(False)
''',
         '''            pass  # KODIPERSONAL subtitles: they stay as chosen (tickers.SubtitlesAuto)
'''),
        (os.path.join('lib', 'player.py'), '''            self._queue_from_autoscrape_cache(next_tv_data, ids)
        except Exception as e:
''',
         '''            if self._kp_next_dropped():  # KODIPERSONAL next stays
                self._kp_covered = False
                return
            if not self._queue_from_autoscrape_cache(next_tv_data, ids):
                if getattr(self, "_kp_covered", False):  # the film shows again
                    self._kp_covered = False
                    _kp_home().clearProperty("kodipersonal.starting")
                notification("No source found for it", heading="Next episode", time=5000, sound=False)
        except Exception as e:
'''),
        (os.path.join('resources', 'language', 'resource.language.en_gb', 'strings.po'),
         'msgid "Skip Ending"\nmsgstr "Skip Ending"\n', 'msgid "Skip Ending"\nmsgstr "Skip Credits"\n'),
        # "Play from beginning" went on from Trakt's place all the same (Kodi takes the
        # percentage over the choice); and when Trakt knows no place, ours is used.
        (os.path.join('lib', 'player.py'), '''                self._handle_simkl_scrobble()
            with timing.stage("subtitles"):
''',
         '''                self._handle_simkl_scrobble()
            self._kp_begin_at(list_item)  # KODIPERSONAL begin at
            with timing.stage("subtitles"):
'''),
        (os.path.join('lib', 'player.py'), '''    def _kp_next_dropped(self):
''',
         '''    def _kp_begin_at(self, list_item):  # KODIPERSONAL begin at
        home = _kp_home()
        try:
            if home.getProperty("kodipersonal.fresh") == "1":
                home.clearProperty("kodipersonal.fresh")
                list_item.setProperty("StartPercent", "0")
                return
            if float(list_item.getProperty("StartPercent") or 0) > 0:
                return
            ids, tv = self.data.get("ids") or {}, self.data.get("tv_data") or {}
            film = self.data.get("mode") == "movies"
            place = loads(home.getProperty("kodipersonal.places") or "{}").get(
                "{}:{}".format("movie" if film else "show", ids.get("tmdb_id")))
            if place and 1 < place[2] < 90 and (film or [int(tv.get("season")), int(tv.get("episode"))] == place[:2]):
                list_item.setProperty("StartPercent", str(place[2]))
                self.playback_started_properly = True
        except (TypeError, ValueError, AttributeError, IndexError) as error:
            kodilog(f"Begin at: {error}")

    def _kp_next_dropped(self):  # KODIPERSONAL next stays
'''),
    )),
    # A trailer whose download hangs (owner's log, 2026-12-23: 18 seconds before
    # B did anything). Kodi waits for this helper, the helper for YouTube: let go
    # of Kodi at once, and try the next server when one does not answer.
    ('plugin.video.youtube', (
        (os.path.join('resources', 'lib', 'youtube_plugin', 'kodion', 'network', 'http_server.py'),
         '    def finish_request(self, request, client_address):\n'
         '        handler = self.RequestHandlerClass(request, client_address, self)\n'
         '        HTTPServer._handlers.append(handler)\n'
         '\n'
         '        try:\n'
         '            handler.handle()\n'
         '        finally:\n',
         '    def finish_request(self, request, client_address):\n'
         '        kp_done = _kp_let_go(request)  # KODIPERSONAL let go\n'
         '        handler = self.RequestHandlerClass(request, client_address, self)\n'
         '        HTTPServer._handlers.append(handler)\n'
         '\n'
         '        try:\n'
         '            handler.handle()\n'
         '        finally:\n'
         '            if kp_done:\n'
         '                kp_done.set()\n'),
        (os.path.join('resources', 'lib', 'youtube_plugin', 'kodion', 'network', 'http_server.py'),
         '\n\nclass HTTPServer(ThreadingMixIn, TCPServer):\n',
         '\n\ndef _kp_let_go(request):  # KODIPERSONAL let go\n'
         '    """While a trailer plays: hang up on Kodi the moment it is stopped."""\n'
         '    from threading import Event, Thread\n'
         '    from xbmcgui import Window\n'
         '    home = Window(10000)\n'
         '    if not home.getProperty("kodipersonal.trailer"):\n'
         '        return None\n'
         '    done = Event()\n'
         '\n'
         '    def watch():\n'
         '        while not done.wait(0.1):\n'
         '            if home.getProperty("kodipersonal.trailer") == "stop":\n'
         '                try:\n'
         '                    request.shutdown(socket.SHUT_RDWR)\n'
         '                except (OSError, socket.error):\n'
         '                    pass\n'
         '                return\n'
         '    thread = Thread(target=watch)\n'
         '    thread.daemon = True\n'
         '    thread.start()\n'
         '    return done\n'
         '\n\nclass HTTPServer(ThreadingMixIn, TCPServer):  # KODIPERSONAL let go\n'),
        (os.path.join('resources', 'lib', 'youtube_plugin', 'kodion', 'network', 'http_server.py'),
         '                        byte_range=byte_range,\n'
         '                        timestamp=timestamp,\n'
         '                    )\n'
         '                    break\n'
         '                with response:\n',
         '                        byte_range=byte_range,\n'
         '                        timestamp=timestamp,\n'
         '                    )\n'
         '                    if server in priority_list:  # KODIPERSONAL let go\n'
         '                        priority_list.remove(server)\n'
         '                    continue\n'
         '                with response:\n'),
    )),
    # The start screen from the moment Play is pressed: this add-on and then
    # Jacktook take seconds to begin right after the start of Kodi (owner's log,
    # 2026-12-23: four seconds of nothing).
    ('plugin.video.themoviedb.helper', (
        (os.path.join('resources', 'plugin.py'),
         "    import sys\n"
         "    from tmdbhelper.lib.items.router import Router\n",
         "    import sys\n"
         "    if 'info=play' in sys.argv[2][1:].split('&'):  # KODIPERSONAL early cover\n"
         "        try:\n"
         "            import time\n"
         "            from xbmc import getCondVisibility\n"
         "            from xbmcgui import Window\n"
         "            home = Window(10000)\n"
         "            home.clearProperty('kodipersonal.cancelled')\n"
         "            if home.getProperty('kodipersonal.cover_ready') == '1' and not getCondVisibility('Player.HasVideo'):\n"
         "                for key in ('starting_title', 'starting_scope', 'switching'):\n"
         "                    home.clearProperty('kodipersonal.' + key)\n"
         "                home.setProperty('kodipersonal.starting_by', 'early')\n"
         "                home.setProperty('kodipersonal.starting', str(time.time()))\n"
         "        except Exception:\n"
         "            pass\n"
         "    from tmdbhelper.lib.items.router import Router\n"),
    )),
    # Its store breaks now and then and it only says "error": it tells us, and
    # resources/lib/mend.py puts it right (owner, 2027-01-02).
    ('plugin.video.themoviedb.helper', (
        (os.path.join('resources', 'tmdbhelper', 'lib', 'files', 'dbdata.py'),
         "    def database_initialized(self):\n"
         "        return self.get_window_property(self.database_init_property)\n",
         "    def database_initialized(self):  # KODIPERSONAL mend\n"
         "        return _kp_there(self._db_file) and self.get_window_property(self.database_init_property)\n"),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'files', 'dbdata.py'),
         "DATABASE_NAME = 'database_07'\n"
         "\n"
         "\n"
         "class DatabaseCore:\n",
         "DATABASE_NAME = 'database_07'\n"
         "\n"
         "\n"
         "def _kp_there(path):  # KODIPERSONAL mend: a file that was removed is made again\n"
         "    import os\n"
         "    try:\n"
         "        return os.path.getsize(path) > 0\n"
         "    except OSError:\n"
         "        return False\n"
         "\n"
         "\n"
         "def _kp_tell(path, error):  # KODIPERSONAL mend: a broken one is told, not only logged\n"
         "    text = str(error).lower()\n"
         "    if not any(word in text for word in ('malformed', 'not a database', 'no such table', 'no such column', 'disk i/o')):\n"
         "        return\n"
         "    try:\n"
         "        from xbmc import executebuiltin\n"
         "        from xbmcgui import Window\n"
         "        home, said = Window(10000), '%s|%s' % (path, error)\n"
         "        if home.getProperty('kodipersonal.helper_damage') != said:\n"
         "            home.setProperty('kodipersonal.helper_damage', said)\n"
         "            executebuiltin('NotifyAll(service.kodipersonal.setup,helper_damage)')\n"
         "    except Exception:\n"
         "        pass\n"
         "\n"
         "\n"
         "class DatabaseCore:  # KODIPERSONAL mend\n"),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'files', 'dbdata.py'),
         "        except sqlite3.OperationalError as operational_exception:\n"
         "            self.kodi_log(",
         "        except sqlite3.OperationalError as operational_exception:\n"
         "            _kp_tell(self._db_file, operational_exception)\n"
         "            self.kodi_log("),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'files', 'dbdata.py'),
         "        except Exception as other_exception:\n"
         "            self.kodi_log(",
         "        except Exception as other_exception:\n"
         "            _kp_tell(self._db_file, other_exception)\n"
         "            self.kodi_log("),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'files', 'dbdata.py'),
         "        except Exception as database_exception:\n"
         "            self.kodi_log(",
         "        except Exception as database_exception:\n"
         "            _kp_tell(self._db_file, database_exception)\n"
         "            self.kodi_log("),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'files', 'dbdata.py'),
         "        except Exception as error:\n"
         "            self.kodi_log(f'CACHE: Exception while initializing _database: {error}\\n{self._sc_name}', 1)\n",
         "        except Exception as error:\n"
         "            _kp_tell(self._db_file, error)\n"
         "            self.kodi_log(f'CACHE: Exception while initializing _database: {error}\\n{self._sc_name}', 1)\n"),
    )),
    ('script.module.jurialmunkey', (
        (os.path.join('resources', 'modules', 'jurialmunkey', 'logger.py'),
         "        if notification:\n"
         "            from xbmcgui import Dialog\n"
         "            Dialog().notification(self._notification_head, self._notification_text)\n",
         "        if notification:  # KODIPERSONAL mend\n"
         "            from xbmcgui import Dialog, Window\n"
         "            home = Window(10000)\n"
         "            if home.getProperty('kodipersonal.mending') == '1':\n"
         "                import traceback\n"
         "                home.setProperty('kodipersonal.helper_error', '%s|%s %s in %s' % (\n"
         "                    self._notification_head, type(exception_object).__name__, exception_object,\n"
         "                    ' < '.join('%s %s' % (f.name, f.lineno) for f in reversed(\n"
         "                        traceback.extract_tb(exception_object.__traceback__)[-4:]))))\n"
         "                xbmc.executebuiltin('NotifyAll(service.kodipersonal.setup,helper_error)')\n"
         "            else:\n"
         "                Dialog().notification(self._notification_head, self._notification_text)\n"),
    )),
    # Play goes straight to Jacktook (resources/lib/kp_direct.py); the old way is
    # still there behind it.
    ('plugin.video.themoviedb.helper', (
        (os.path.join('resources', 'plugin.py'),
         "    from tmdbhelper.lib.items.router import Router\n"
         "    Router(int(sys.argv[1]), sys.argv[2][1:]).run()",
         "    straight = False  # KODIPERSONAL straight\n"
         "    if 'info=play' in sys.argv[2][1:].split('&'):\n"
         "        try:\n"
         "            from xbmcvfs import translatePath\n"
         "            sys.path.append(translatePath('special://home/addons/service.kodipersonal.setup/resources/lib'))\n"
         "            import kp_direct\n"
         "            straight = kp_direct.go(sys.argv)\n"
         "        except Exception:\n"
         "            pass\n"
         "    if not straight:\n"
         "        from tmdbhelper.lib.items.router import Router\n"
         "        Router(int(sys.argv[1]), sys.argv[2][1:]).run()"),
    )),
    ('plugin.video.jacktook', (
        (os.path.join('lib', 'search.py'),
         'def run_search_entry(params: dict):\n'
         '    if _kp_gone():\n'
         '        _kp_canceller()()\n'
         '        return\n',
         'def _kp_ask(params):  # KODIPERSONAL straight\n'
         '    """Started with a number only: the names, and the other numbers. The same\n'
         '    look-up is needed for the player later, and is kept."""\n'
         '    from json import dumps\n'
         '    from lib.clients.tmdb.utils.utils import get_tmdb_media_details, tmdb_get\n'
         '    film = params.get("mode") == "movies"\n'
         '    ids, tv = safe_json_loads(params.get("ids")) or {}, safe_json_loads(params.get("tv_data")) or {}\n'
         '    number = str(ids.get("tmdb_id") or "")\n'
         '    with ThreadPoolExecutor(max_workers=2) as pool:\n'
         '        about = pool.submit(get_tmdb_media_details, number, "movies" if film else "tv")\n'
         '        part = None if film else pool.submit(tmdb_get, "episode_details", {\n'
         '            "id": number, "season": int(tv["season"]), "episode": int(tv["episode"])})\n'
         '        found = about.result()\n'
         '        try:\n'
         '            episode = part.result() if part else None\n'
         '        except Exception as e:\n'
         '            kodilog(f"Straight: no name for the episode: {e}")\n'
         '            episode = None\n'
         '    name = str(getattr(found, "title" if film else "name", "") or "")\n'
         '    if not name:\n'
         '        return False\n'
         '    other = getattr(found, "external_ids", None)\n'
         '    for key in ("imdb_id", "tvdb_id"):\n'
         '        ids[key] = str(getattr(other, key, None) or getattr(found, key, None) or "")\n'
         '    date = getattr(found, "release_date", "") if film else getattr(episode, "air_date", "")\n'
         '    params.update(query=name, ids=dumps(ids), premiered=str(date or "")[:10])\n'
         '    if not film:\n'
         '        params["tv_data"] = dumps(dict(tv, name=str(getattr(episode, "name", "") or "")))\n'
         '    return True\n'
         '\n'
         '\n'
         'def _kp_old_way(params):\n'
         '    """Not found here: TMDb Helper tries, as it always did."""\n'
         '    ids, tv = safe_json_loads(params.get("ids")) or {}, safe_json_loads(params.get("tv_data")) or {}\n'
         '    film = params.get("mode") == "movies"\n'
         '    where = "" if film else "&season={}&episode={}".format(tv.get("season"), tv.get("episode"))\n'
         '    cancel_playback()\n'
         '    xbmc.executebuiltin("PlayMedia(plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type={}&tmdb_id={}{}"\n'
         '                        "&kp_way=old)".format("movie" if film else "tv", ids.get("tmdb_id"), where))\n'
         '\n'
         '\n'
         'def run_search_entry(params: dict):  # KODIPERSONAL straight\n'
         '    if _kp_gone():\n'
         '        _kp_canceller()()\n'
         '        return\n'
         '    if params.get("kp_ask"):\n'
         '        try:\n'
         '            known = _kp_ask(params)\n'
         '        except Exception as e:\n'
         '            kodilog(f"Straight: {e}")\n'
         '            known = False\n'
         '        if not known:\n'
         '            _kp_old_way(params)\n'
         '            return\n'),
    )),
    # A show's seasons and episodes open from Lune's own copy (kp_direct.page).
    ('plugin.video.themoviedb.helper', (
        (os.path.join('resources', 'plugin.py'),
         "    if not straight:\n"
         "        from tmdbhelper.lib.items.router import Router\n",
         "    if 'info=seasons' in sys.argv[2] or 'info=episodes' in sys.argv[2]:  # KODIPERSONAL kept pages\n"
         "        try:\n"
         "            from xbmcvfs import translatePath\n"
         "            sys.path.append(translatePath('special://home/addons/service.kodipersonal.setup/resources/lib'))\n"
         "            import kp_direct\n"
         "            straight = kp_direct.page(sys.argv)\n"
         "        except Exception:\n"
         "            pass\n"
         "    if straight is False:\n"
         "        from tmdbhelper.lib.items.router import Router\n"),
    )),
    # What is being started, for the start screen's picture: what was pressed on
    # a phone is not what is selected on the TV (owner, 2027-01-02).
    ('plugin.video.themoviedb.helper', (
        (os.path.join('resources', 'plugin.py'),
         "            home.clearProperty('kodipersonal.cancelled')\n"
         "            if home.getProperty('kodipersonal.cover_ready')",
         "            home.clearProperty('kodipersonal.cancelled')\n"
         "            home.setProperty('kodipersonal.starting_what', '%s|%s' % (time.time(), sys.argv[2]))\n"
         "            if home.getProperty('kodipersonal.cover_ready')"),
    )),
    ('plugin.video.jacktook', (
        # The number it gives for an episode is the show's; TMDb Helper takes it
        # for the episode's own and looked up another title.
        (os.path.join('lib', 'utils', 'general', 'utils.py'),
         '    set_media_infoTag(list_item, data=data, mode=mode, detailed=True)\n'
         '\n'
         '    return list_item\n',
         '    set_media_infoTag(list_item, data=data, mode=mode, detailed=True)\n'
         '    if mode == "episode" and ids.get("tmdb_id"):  # KODIPERSONAL show number\n'
         '        list_item.getVideoInfoTag().setUniqueID(str(ids.get("tmdb_id")), "tvshow.tmdb")\n'
         '\n'
         '    return list_item\n'),
        # Trakt calls everything past 80 percent watched. Ten minutes before the
        # end it is not, and the episode stood in Continue Watching with a tick;
        # once the credits roll it is, also in a file with long ones.
        (os.path.join('lib', 'player.py'),
         '            try:\n'
         '                TraktAPI().scrobble.trakt_stop_scrobble(self.data)\n',
         '            try:\n'
         '                if self._kp_halfway():\n'
         '                    TraktAPI().scrobble.trakt_pause_scrobble(self.data)\n'
         '                else:\n'
         '                    TraktAPI().scrobble.trakt_stop_scrobble(self.data)\n'),
        (os.path.join('lib', 'player.py'),
         '    def handle_playback_stop(self):\n'
         '        kodilog("[PLAYER] handle_playback_stop: entered")\n',
         '    def _kp_halfway(self):  # KODIPERSONAL watched or not\n'
         '        try:\n'
         '            percent, start = float(self.data.get("progress") or 0), self._kp_ending()[0]\n'
         '            if start and float(self.current_time or 0) >= start - 5:\n'
         '                self.data["progress"] = max(percent, 95.0)\n'
         '                return False\n'
         '            return 80 <= percent < 90\n'
         '        except Exception:\n'
         '            return False\n'
         '\n'
         '    def handle_playback_stop(self):  # KODIPERSONAL watched or not\n'
         '        kodilog("[PLAYER] handle_playback_stop: entered")\n'),
        (os.path.join('lib', 'player.py'),
         '        if not playback_id or not completed:\n'
         '            return\n'
         '        self._trakt_playback_delete_attempted = True\n',
         '        if not playback_id or not completed or self._kp_halfway():\n'
         '            return\n'
         '        self._trakt_playback_delete_attempted = True\n'),
        # Ask the server first (resources/lib/kp_reach.py). Not there: what plays goes
        # on, the list stays open, and on its own Lune takes the next source.
        # An edit never holds the text it looks for: 1.0.78 did, and put itself in
        # again at every start. The first two take all of those out.
        (os.path.join('lib', 'player.py'),
         '    def _kp_reach(self, data):  # KODIPERSONAL is it there\n'
         '        """False when this source cannot play; nothing was touched yet."""\n'
         '        self._kp_unready = False\n'
         '        try:\n'
         '            import importlib.util\n'
         '            import sys\n'
         '            from xbmcvfs import translatePath\n'
         '            mod = sys.modules.get("kp_reach")\n'
         '            if mod is None:\n'
         '                spec = importlib.util.spec_from_file_location("kp_reach", translatePath(\n'
         '                    "special://home/addons/service.kodipersonal.setup/resources/lib/kp_reach.py"))\n'
         '                mod = importlib.util.module_from_spec(spec)\n'
         '                spec.loader.exec_module(mod)\n'
         '                sys.modules["kp_reach"] = mod\n'
         '            began = time.time()\n'
         '            fault = mod.fault(data.get("url"), data.get("mode"))\n'
         '            took = time.time() - began\n'
         '            name = str(data.get("title") or "").split("\\n")[0][:110]\n'
         '            xbmc.log("[KODIPERSONAL] Source: {} ({}, {:.1f} s).".format(name, fault or "ready", took), xbmc.LOGINFO)\n'
         '        except Exception as error:\n'
         '            kodilog(f"Source: not asked: {error}")\n'
         '            return True\n'
         '        if not fault:\n'
         '            return True\n'
         '        self._kp_unready = True\n'
         '        if getattr(self, "_kp_more", False):\n'
         '            return False  # auto_play takes the next one\n'
         '        close_busy_dialog()\n'
         '        notification("This source is not ready. Pick another one")\n'
         '        if self.on_error:\n'
         '            self.on_error()  # back to the list\n'
         '            return False\n'
         '        home = _kp_home()\n'
         '        for key in ("starting", "starting_scope", "switching"):\n'
         '            home.clearProperty("kodipersonal." + key)\n'
         '        if not self.isPlayingVideo():\n'
         '            try:\n'
         '                setResolvedUrl(get_addon_handle(), False, ListItem(offscreen=True))\n'
         '            except Exception:\n'
         '                pass\n'
         '        return False\n'
         '\n',
         ''),
        (os.path.join('lib', 'player.py'),
         '        if not self._kp_reach(data):  # KODIPERSONAL is it there\n'
         '            return\n',
         ''),
        (os.path.join('lib', 'player.py'),
         '    def run(self, data=None):\n'
         '        if data is None:\n'
         '            data = {}\n',
         '    def _kp_reach(self, data):  # KODIPERSONAL there first\n'
         '        """False when this source cannot play; nothing was touched yet."""\n'
         '        self._kp_unready = False\n'
         '        try:\n'
         '            import importlib.util\n'
         '            import sys\n'
         '            from xbmcvfs import translatePath\n'
         '            mod = sys.modules.get("kp_reach")\n'
         '            if mod is None:\n'
         '                spec = importlib.util.spec_from_file_location("kp_reach", translatePath(\n'
         '                    "special://home/addons/service.kodipersonal.setup/resources/lib/kp_reach.py"))\n'
         '                mod = importlib.util.module_from_spec(spec)\n'
         '                spec.loader.exec_module(mod)\n'
         '                sys.modules["kp_reach"] = mod\n'
         '            began = time.time()\n'
         '            fault = mod.fault(data.get("url"), data.get("mode"))\n'
         '            took = time.time() - began\n'
         '            name = str(data.get("title") or "").split("\\n")[0][:110]\n'
         '            xbmc.log("[KODIPERSONAL] Source: {} ({}, {:.1f} s).".format(name, fault or "ready", took), xbmc.LOGINFO)\n'
         '        except Exception as error:\n'
         '            kodilog(f"Source: not asked: {error}")\n'
         '            return True\n'
         '        if not fault:\n'
         '            return True\n'
         '        self._kp_unready = True\n'
         '        if getattr(self, "_kp_more", False):\n'
         '            return False  # auto_play takes the next one\n'
         '        close_busy_dialog()\n'
         '        notification("The colours of this one would be wrong on your TV. Pick another one"\n'
         '                     if fault == "wrong colours" else "This source is not ready. Pick another one")\n'
         '        if self.on_error:\n'
         '            self.on_error()  # back to the list\n'
         '            return False\n'
         '        home = _kp_home()\n'
         '        for key in ("starting", "starting_scope", "switching"):\n'
         '            home.clearProperty("kodipersonal." + key)\n'
         '        if not self.isPlayingVideo():\n'
         '            try:\n'
         '                setResolvedUrl(get_addon_handle(), False, ListItem(offscreen=True))\n'
         '            except Exception:\n'
         '                pass\n'
         '        return False\n'
         '\n'
         '    def run(self, data=None):\n'
         '        data = {} if data is None else data\n'
         '        if not self._kp_reach(data):  # KODIPERSONAL there first\n'
         '            return\n'),
        (os.path.join('lib', 'search.py'),
         'def auto_play(\n'
         '    results: List[TorrentStream],\n',
         'def auto_play(results, *args, **kwargs):  # KODIPERSONAL is it there\n'
         '    """The best source that is really there; after four that are not, the list."""\n'
         '    del _KP_UNREADY[:]\n'
         '    for _ in range(4):\n'
         '        before = len(_KP_UNREADY)\n'
         '        played = _kp_auto_play(results, *args, **kwargs)\n'
         '        if len(_KP_UNREADY) == before:\n'
         '            return played\n'
         '    notification("The best sources are not ready. Pick one")\n'
         '    return False\n'
         '\n'
         '\n'
         '_KP_UNREADY: list = []\n'
         '\n'
         '\n'
         'def _kp_same(result):\n'
         '    return (str(result.title), str(result.url), str(result.infoHash))\n'
         '\n'
         '\n'
         'def _kp_auto_play(\n'
         '    results: List[TorrentStream],\n'),
        (os.path.join('lib', 'search.py'),
         '    quality_matches = [r for r in quality_matches if _kp_same(r) not in _KP_UNREADY]  # KODIPERSONAL is it there\n'
         '    if not quality_matches and _KP_UNREADY:\n'
         '        notification("The best sources are not ready. Pick one")\n'
         '        return False\n',
         ''),
        (os.path.join('lib', 'search.py'),
         '    if not quality_matches:\n'
         '        notification("No sources found with the preferred quality.")\n',
         '    quality_matches = [r for r in quality_matches if _kp_same(r) not in _KP_UNREADY]  # KODIPERSONAL there first\n'
         '    if not quality_matches and _KP_UNREADY:\n'
         '        notification("The best sources are not ready. Pick one")\n'
         '        return False\n'
         '    if not quality_matches:  # KODIPERSONAL there first\n'
         '        notification("No sources found with the preferred quality.")\n'),
        (os.path.join('lib', 'search.py'),
         '    player = JacktookPLayer()\n'
         '    player.run(data=playback_info)\n'
         '    del player\n'
         '    return True\n',
         '    player = JacktookPLayer()\n'
         '    player._kp_more = True  # KODIPERSONAL is it there\n'
         '    player.run(data=playback_info)\n'
         '    if player._kp_unready:\n'
         '        _KP_UNREADY.append(_kp_same(selected_result))\n'
         '    del player\n'
         '    return True\n'),
        # Another source goes on where the film is now. The place kept from before
        # won over it, and the film jumped back (owner, 2027-01-02).
        (os.path.join('lib', 'player.py'),
         '        home = _kp_home()\n'
         '        try:\n'
         '            if home.getProperty("kodipersonal.fresh") == "1":\n',
         '        home = _kp_home()\n'
         '        try:\n'
         '            if home.getProperty("kodipersonal.switching") == "1" and self.isPlayingVideo():  # KODIPERSONAL here and now\n'
         '                self.playback_started_properly = True  # _kp_note_old says where\n'
         '                return\n'
         '            if home.getProperty("kodipersonal.fresh") == "1":\n'),
        (os.path.join('lib', 'player.py'),
         '                    if spot > 30:\n'
         '                        list_item.setProperty("StartOffset", str(int(spot) - 3))\n',
         '                    if spot > 8:  # KODIPERSONAL here and now\n'
         '                        # Kodi forgets the seconds as soon as there is a percentage.\n'
         '                        if list_item.getProperty("StartPercent"):\n'
         '                            list_item.setProperty("StartPercent", str(100.0 * (spot - 3) / max(self.getTotalTime(), spot)))\n'
         '                        else:\n'
         '                            list_item.setProperty("StartOffset", str(int(spot) - 3))\n'),
        # A clip of a minute is no episode: nothing was watched.
        (os.path.join('lib', 'player.py'),
         '    def handle_playback_stop(self):  # KODIPERSONAL watched or not\n'
         '        kodilog("[PLAYER] handle_playback_stop: entered")\n',
         '    def handle_playback_stop(self):  # KODIPERSONAL watched or not, no clip\n'
         '        kodilog("[PLAYER] handle_playback_stop: entered")\n'
         '        try:\n'
         '            if 0 < float(self.total_time or 0) < 90 and self.data.get("mode") in ("tv", "movies"):\n'
         '                xbmc.log("[KODIPERSONAL] Source: only a clip of {:.0f} s; not counted.".format(float(self.total_time)), xbmc.LOGINFO)\n'
         '                self.data["progress"] = 0.0\n'
         '                close_busy_dialog()\n'
         '                clear_property("jacktook_next_dialog_action")\n'
         '                return\n'
         '        except (TypeError, ValueError):\n'
         '            pass\n'),
    )),
    ('plugin.video.themoviedb.helper', (
        # Episodes not aired yet: dimmed white, not red italic (owner, 2026-12-01).
        (os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'listitem.py'),
         "label_format_unaired = '[COLOR=ffcc0000][I]{}[/I][/COLOR]'",
         "label_format_unaired = '[COLOR=99FFFFFF]{}[/COLOR]'"),
        # Season lists, search results: the date and "not out yet" tag that the
        # build's own rows get from ratings.py.
        (os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'finaliser.py'),
         '        return self.list_item.finalise()\n\n\nclass ItemFinaliserPages(',
         '        try:\n'
         '            _kp_dates(self.list_item)\n'
         '        except Exception:\n'
         '            pass\n'
         '        return self.list_item.finalise()\n'
         '\n'
         '\n'
         'def _kp_dates(item):  # KODIPERSONAL release tag\n'
         '    import datetime\n'
         '    info = item.infolabels\n'
         "    kind = info.get('mediatype')\n"
         "    if kind not in ('movie', 'tvshow', 'season', 'episode'):\n"
         '        return\n'
         "    date = datetime.date(*[int(i) for i in str(info.get('premiered') or '')[:10].split('-')])\n"
         '    days = (date - datetime.date.today()).days\n'
         "    months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()\n"
         "    short = '{} {}'.format(date.day, months[date.month - 1])\n"
         "    ahead, past = ('Airs', 'Aired') if kind == 'episode' else ('Out', 'Released')\n"
         "    near = {-1: 'yesterday', 0: 'today', 1: 'tomorrow'}\n"
         "    item.infoproperties['kp.date'] = '{} {}'.format(\n"
         "        ahead if days >= 0 else past, near.get(days) or '{} {}'.format(short, date.year))\n"
         '    if days > 0:\n'
         "        text = short if days <= 180 else str(date.year)\n"
         "        item.infoproperties['kp.tag'] = ('Tomorrow' if days == 1 else text) if kind == 'episode' else 'Out ' + text\n"
         '\n'
         '\n'
         'class ItemFinaliserPages('),
        # The same plot ending as in the build's rows (resources/lib/plottext.py).
        (os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'finaliser.py'),
         '    info = item.infolabels\n'
         "    kind = info.get('mediatype')\n",
         '    info = item.infolabels\n'
         '    try:  # KODIPERSONAL plot\n'
         "        text = _kp_plottext()\n"
         "        item.infoproperties['kp.plot'] = text.shorten(\n"
         "            info.get('plot'), text.plot_lines(info.get('mediatype'), info.get('tagline')))\n"
         '    except Exception:\n'
         '        pass\n'
         "    kind = info.get('mediatype')\n"),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'items', 'finaliser.py'),
         '\n\ndef _kp_dates(item):  # KODIPERSONAL release tag\n',
         '\n\ndef _kp_plottext(loaded=[]):\n'
         '    if not loaded:\n'
         '        import importlib.util\n'
         '        import xbmcvfs\n'
         '        spec = importlib.util.spec_from_file_location("kp_plottext", xbmcvfs.translatePath(\n'
         '            "special://home/addons/service.kodipersonal.setup/resources/lib/plottext.py"))\n'
         '        loaded.append(importlib.util.module_from_spec(spec))\n'
         '        spec.loader.exec_module(loaded[0])\n'
         '    return loaded[0]\n'
         '\n\ndef _kp_dates(item):  # KODIPERSONAL release tag v2\n'),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'player', 'dialog', 'player.py'),
         "ProgressDialogPersistant('TMDbHelper',", "ProgressDialogPersistant('Playback',"),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'update', 'monitor.py'),
         "notification('TMDbHelper',", "notification('Library',"),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'window', 'manager.py'),
         "notification('TMDbHelper',", "notification('Playback',"),
        (os.path.join('resources', 'tmdbhelper', 'lib', 'script', 'method', 'maintenance.py'),
         "head = 'TMDbHelper'", "head = 'Maintenance'"),
    )),
    ('skin.arctic.fuse.3', (
        (os.path.join('1080i', 'Includes_Furniture.xml'),
         '$INFO[System.AddonVersion(skin.arctic.fuse.3),arctic.fuse v,]', ''),
        (os.path.join('1080i', 'Includes_Search.xml'),
         '$INFO[System.AddonVersion(skin.arctic.fuse.3),arctic.fuse v,]', ''),
        (os.path.join('1080i', 'Includes_Labels.xml'),
         '$INFO[System.BuildVersion,Kodi ,]$INFO[System.AddonVersion(skin.arctic.fuse.3), • AF3 v,]', ''),
        (os.path.join('1080i', 'Includes_Settings.xml'),
         '$INFO[System.BuildVersion,Kodi ,]$INFO[System.AddonVersion(skin.arctic.fuse.3), • AF3 v,]', ''),
    )),
)
BRANDING_IMAGES = (
    ('plugin.video.jacktook', os.path.join('resources', 'skins', 'Default', 'media', 'jtk_clearlogo.png'),
     'blank.png'),
    ('plugin.video.jacktook', os.path.join('resources', 'skins', 'Default', 'media', 'jtk_fanart.png'),
     'dark.png'),
    # Its waiting screens: see through to our own while that is up, else the same look.
    ('plugin.video.jacktook', os.path.join('resources', 'skins', 'Default', '1080i', 'resolver.xml'),
     'jacktook_resolver.xml'),
    ('plugin.video.jacktook', os.path.join('resources', 'skins', 'Default', '1080i', 'search_status.xml'),
     'jacktook_search_status.xml'),
) + tuple(
    # The windows a viewer meets: source list, resume, next episode, skip intro.
    ('plugin.video.jacktook', os.path.join('resources', 'skins', 'Default', '1080i', name), 'jacktook_' + name)
    for name in ('source_select.xml', 'source_select_direct.xml', 'source_pack_select.xml', 'resume_dialog.xml',
                 'playing_next.xml', 'skip_intro.xml', 'filter_type.xml', 'filter_items.xml')
)
BRANDING_DIR = os.path.join(ADDON_PATH, 'resources', 'branding')


def _addon_path(addon_id):
    try:
        return xbmcvfs.translatePath(xbmcaddon.Addon(addon_id).getAddonInfo('path'))
    except Exception:       # not there, or switched off (YouTube until it is set up)
        path = xbmcvfs.translatePath('special://home/addons/{}/'.format(addon_id))
        return path if os.path.isfile(os.path.join(path, 'addon.xml')) else None


def _write_replaced(target, text):
    if target.endswith('.py'):
        compile(text, target, 'exec')
    tmp = target + '.kodipersonal.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)
    disk.swap(tmp, target)
    if target.endswith('.py'):
        cache_dir = os.path.join(os.path.dirname(target), '__pycache__')
        stem = os.path.splitext(os.path.basename(target))[0] + '.'
        if os.path.isdir(cache_dir):
            for name in os.listdir(cache_dir):
                if name.startswith(stem):
                    try:
                        os.remove(os.path.join(cache_dir, name))
                    except Exception:
                        pass


def _python_problem(text):
    """'' when edited Python code is whole: it compiles, and every helper of
    ours (_kp_...) that is used at all is also there."""
    import ast
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError) as exc:
        return 'not valid ({})'.format(exc)
    used, made = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            (used if isinstance(node.ctx, ast.Load) else made).add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            made.add(node.name)
        elif isinstance(node, ast.alias):
            made.add((node.asname or node.name).split('.')[0])
        elif isinstance(node, ast.arg):
            made.add(node.arg)
    missing = sorted(n for n in used - made if n.lower().startswith('_kp'))
    return 'helper {} is missing'.format(', '.join(missing)) if missing else ''


def apply_branding():
    """Remove add-on names from screens the user sees. Returns the number of
    files changed in this pass (0 when everything is already clean)."""
    changed = 0
    for addon_id, swaps in BRANDING_TEXT:
        base = _addon_path(addon_id)
        if not base:
            continue
        by_file = {}
        for relpath, old, new in swaps:
            by_file.setdefault(relpath, []).append((old, new))
        for relpath, pairs in by_file.items():
            target = os.path.join(base, relpath)
            try:
                with open(target, 'r', encoding='utf-8', newline='') as fh:
                    text = fh.read()
            except Exception:
                continue
            # Released add-ons may have Windows line endings (TMDb Helper does);
            # the edits are written with plain ones.
            windows = '\r\n' in text
            text = text.replace('\r\n', '\n')
            new_text = text
            for old, new in pairs:
                new_text = new_text.replace(old, new)
            if new_text == text:
                continue
            if relpath.endswith('.py'):
                problem = _python_problem(new_text)
                if problem:
                    # An update changed part of what we build on. Leaving the
                    # file alone costs a feature; a half edited one breaks Play.
                    log('Branding: {} in {} left alone: {}.'.format(relpath, addon_id, problem),
                        xbmc.LOGWARNING)
                    continue
            try:
                _write_replaced(target, new_text.replace('\n', '\r\n') if windows else new_text)
                changed += 1
                log('Branding: cleaned {} in {}.'.format(relpath, addon_id))
            except Exception as exc:
                log('Branding: could not change {} in {}: {}'.format(relpath, addon_id, exc),
                    xbmc.LOGWARNING)
    for addon_id, relpath, ours in BRANDING_IMAGES:
        base = _addon_path(addon_id)
        data = _read_bytes(os.path.join(BRANDING_DIR, ours))
        if not base or not data:
            continue
        target = os.path.join(base, relpath)
        if not os.path.isfile(target) or _read_bytes(target) == data:
            continue
        try:
            tmp = target + '.kodipersonal.tmp'
            with open(tmp, 'wb') as fh:
                fh.write(data)
            disk.swap(tmp, target)
            changed += 1
            log('Branding: replaced {} in {}.'.format(relpath, addon_id))
        except Exception as exc:
            log('Branding: could not replace {}: {}'.format(relpath, exc), xbmc.LOGWARNING)
    return changed

# Source rules (resources/lib/kp_source_rules.py, HANDOFF Phase 4). Jacktook picks
# the first source in its list when it auto-plays, so the build re-orders the
# list with the owner's rules (usable, cached, 4K, same release group, size,
# HDR10, Atmos, Real-Debrid then TorBox, bigger, seeds) and lets auto-play
# start only a usable, cached source; with none, the source list opens.
# Three small edits plus a helper block, all or nothing:
#   lib/search.py       rank final_results before auto-play or the list,
#                       and pick from the ranked list in auto_play()
#   lib/utils/player/utils.py  same for the next episode found while watching
# Applied on every start (a Jacktook update replaces the files), idempotent
# (marker), and it stands down if any anchor is missing, leaving Jacktook stock.
# auto_play is switched on only while the patch is in place.
JT_RULES_MARKER = '# KODIPERSONAL source rules v1'
JT_RULES_HELPERS = (
    '\n\n' + JT_RULES_MARKER + '\n'
    'def _kp_rules():\n'
    '    import importlib.util\n'
    '    import sys\n'
    '    import xbmcvfs\n'
    '    mod = sys.modules.get("kp_source_rules")\n'
    '    if mod is None:\n'
    '        path = xbmcvfs.translatePath(\n'
    '            "special://home/addons/service.kodipersonal.setup/resources/lib/kp_source_rules.py")\n'
    '        spec = importlib.util.spec_from_file_location("kp_source_rules", path)\n'
    '        mod = importlib.util.module_from_spec(spec)\n'
    '        spec.loader.exec_module(mod)\n'
    '        sys.modules["kp_source_rules"] = mod\n'
    '    return mod\n'
    '\n\n'
    'def _kp_rank(results, mode="", tv_data=None):\n'
    '    try:\n'
    '        return _kp_rules().rank(results, mode, tv_data)\n'
    '    except Exception as e:\n'
    '        kodilog(f"Source rules skipped: {e}")\n'
    '        return results\n'
    '\n\n'
    'def _kp_is_ranked(results):\n'
    '    try:\n'
    '        return _kp_rules().is_ranked(results)\n'
    '    except Exception:\n'
    '        return False\n'
    '\n\n'
    'def _kp_autoplay_ok(result):\n'
    '    try:\n'
    '        return _kp_rules().autoplay_ok(result)\n'
    '    except Exception:\n'
    '        return False\n')
JT_RULES_FILES = (
    (os.path.join('lib', 'search.py'), (
        ('    if not final_results:\n        notification(translation(90358))\n',
         '    final_results = _kp_rank(final_results, mode, tv_data)  ' + JT_RULES_MARKER + '\n'
         '    if not final_results:\n        notification(translation(90358))\n'),
        # Jacktook 1.23 moved the quality filter into a helper. Each edit may
        # list alternatives; the first anchor found once wins.
        [('    preferred_quality = str(get_setting("auto_play_quality"))\n'
          '    quality_matches = filter_by_auto_play_quality(filtered_results, preferred_quality)\n',
          '    if _kp_is_ranked(results):  ' + JT_RULES_MARKER + '\n'
          '        filtered_results = _kp_rank(filtered_results, mode, tv_data)\n'
          '        quality_matches = [r for r in filtered_results if _kp_autoplay_ok(r)]\n'
          '    else:\n'
          '        preferred_quality = str(get_setting("auto_play_quality"))\n'
          '        quality_matches = filter_by_auto_play_quality(filtered_results, preferred_quality)\n'),
        ('    preferred_quality = str(get_setting("auto_play_quality"))\n'
         '    quality_matches = [\n'
         '        r for r in filtered_results if preferred_quality.lower() in r.quality.lower()\n'
         '    ]\n',
         '    if _kp_is_ranked(filtered_results):  ' + JT_RULES_MARKER + '\n'
         '        quality_matches = [r for r in filtered_results if _kp_autoplay_ok(r)]\n'
         '    else:\n'
         '        preferred_quality = str(get_setting("auto_play_quality"))\n'
         '        quality_matches = [\n'
         '            r for r in filtered_results if preferred_quality.lower() in r.quality.lower()\n'
         '        ]\n')],
    )),
    (os.path.join('lib', 'utils', 'player', 'utils.py'), (
        ('        results = raw_results\n        _extract_quality_from_titles(results)\n',
         '        results = raw_results\n        _extract_quality_from_titles(results)\n'
         '        results = _kp_rank(results, item_data.get("mode", ""), next_tv_data)  '
         + JT_RULES_MARKER + '\n'),
        [('        preferred_quality = str(get_setting("auto_play_quality", "1080p"))\n'
          '        quality_matches = filter_by_auto_play_quality(results, preferred_quality)\n'
          '        if not quality_matches:\n'
          '            quality_matches = results\n',
          '        if _kp_is_ranked(results):  ' + JT_RULES_MARKER + '\n'
          '            quality_matches = [r for r in results if _kp_autoplay_ok(r)]\n'
          '            if not quality_matches:\n'
          '                kodilog("Autoscrape: no cached source for the next episode")\n'
          '                return\n'
          '        else:\n'
          '            preferred_quality = str(get_setting("auto_play_quality", "1080p"))\n'
          '            quality_matches = filter_by_auto_play_quality(results, preferred_quality)\n'
          '            if not quality_matches:\n'
          '                quality_matches = results\n'),
        ('        preferred_quality = str(get_setting("auto_play_quality", "1080p"))\n'
         '        quality_matches = [r for r in results if preferred_quality.lower() in r.quality.lower()]\n'
         '        if not quality_matches:\n'
         '            quality_matches = results\n',
         '        if _kp_is_ranked(results):  ' + JT_RULES_MARKER + '\n'
         '            quality_matches = [r for r in results if _kp_autoplay_ok(r)]\n'
         '            if not quality_matches:\n'
         '                kodilog("Autoscrape: no cached source for the next episode")\n'
         '                return\n'
         '        else:\n'
         '            preferred_quality = str(get_setting("auto_play_quality", "1080p"))\n'
         '            quality_matches = [r for r in results if preferred_quality.lower() in r.quality.lower()]\n'
         '            if not quality_matches:\n'
         '                quality_matches = results\n')],
    )),
)


def _jacktook_changed_notice():
    """Once per Jacktook version: say plainly that our playback rules are off."""
    try:
        version = xbmcaddon.Addon(JACKTOOK_ID).getAddonInfo('version')
        home = xbmcgui.Window(10000)
        key = 'kodipersonal.jt_notice'
        if home.getProperty(key) != version:
            home.setProperty(key, version)
            note('Your source rules are paused', 'They are back with the next update of Lune', 'playback', 8000, True)
    except Exception:
        pass


def _jacktook_rules_plan(jt_path):
    """Return [(target, new_text)] for files that still need the patch, None if
    any anchor is missing (stand down), or [] when everything is in place."""
    plan = []
    for relpath, edits in JT_RULES_FILES:
        target = os.path.join(jt_path, relpath)
        if not os.path.isfile(target):
            log('Source rules: {} not found in Jacktook; standing down.'.format(relpath),
                xbmc.LOGWARNING)
            return None
        with open(target, 'r', encoding='utf-8') as fh:
            text = fh.read()
        if JT_RULES_MARKER in text:
            continue
        for edit in edits:
            options = edit if isinstance(edit, list) else [edit]
            match = next(((o, n) for o, n in options if text.count(o) == 1), None)
            if match is None:
                log('Source rules: anchor not found once in {}; Jacktook changed, '
                    'standing down.'.format(relpath), xbmc.LOGWARNING)
                _jacktook_changed_notice()
                return None
            text = text.replace(match[0], match[1], 1)
        text = text.rstrip('\n') + JT_RULES_HELPERS
        compile(text, target, 'exec')
        plan.append((target, text))
    return plan


def patch_jacktook_source_rules():
    """Apply the source rules patch, then set Jacktook's auto_play to match
    (on with the patch, off without it). Returns True when the patch is in place."""
    try:
        jt = xbmcaddon.Addon(JACKTOOK_ID)
    except Exception:
        return False
    in_place = False
    try:
        jt_path = xbmcvfs.translatePath(jt.getAddonInfo('path'))
        plan = _jacktook_rules_plan(jt_path)
        if plan is not None:
            for target, text in plan:
                tmp = target + '.kodipersonal.tmp'
                with open(tmp, 'w', encoding='utf-8') as fh:
                    fh.write(text)
                disk.swap(tmp, target)
                cache_dir = os.path.join(os.path.dirname(target), '__pycache__')
                stem = os.path.splitext(os.path.basename(target))[0] + '.'
                if os.path.isdir(cache_dir):
                    for name in os.listdir(cache_dir):
                        if name.startswith(stem):
                            try:
                                os.remove(os.path.join(cache_dir, name))
                            except Exception:
                                pass
                log('Source rules: patched {}.'.format(os.path.relpath(target, jt_path)))
            in_place = True
    except Exception as exc:
        log('Source rules patch failed: {}'.format(exc), xbmc.LOGERROR)
        in_place = False
    want = {'auto_play': 'true' if in_place else 'false'}
    if in_place:
        want['auto_play_quality'] = '4K'
    for key, value in want.items():
        if jt.getSetting(key) != value:
            jt.setSetting(key, value)
            log('Source rules: Jacktook {} set to {}.'.format(key, value))
    return in_place


def update_playing_release(player, home):
    """Keep the Home property with the playing file name current, so the next
    episode can keep the same release group (kp_source_rules.rank)."""
    try:
        name = player.getPlayingFile() if player.isPlayingVideo() else ''
    except Exception:
        name = ''
    if name and home.getProperty('kodipersonal.playing_release') != name:
        home.setProperty('kodipersonal.playing_release', name)

AF3_HOME_RELPATH = os.path.join('1080i', 'Includes_Home.xml')
AF3_HOME_BACK_MARKER = '<!-- KODIPERSONAL home back v1 -->'
AF3_HOME_BACK_OLD = (
    '            <onback condition="Player.HasMedia + ![$PARAM[multisearch]]">SetProperty(FullscreenRefocus,SetFocus(300))</onback>\n'
    '            <onback condition="Player.HasMedia + ![$PARAM[multisearch]]">309</onback>\n'
    '            <onback condition="!Player.HasMedia + ![$PARAM[multisearch]]">303</onback>\n')
AF3_HOME_BACK_NEW = (
    '            ' + AF3_HOME_BACK_MARKER + '\n'
    '            <onback condition="![$PARAM[multisearch]] + !Window.IsActive(home)">ActivateWindow(home)</onback>\n'
    '            <onback condition="![$PARAM[multisearch]] + Window.IsActive(home)">SetFocus(300)</onback>\n')


def patch_af3_home_back():
    """B on the tab bar: on another tab it goes to For You; on For You it does
    nothing. AF3 sent it to the side menu (control 303) or the now-playing
    button; the side menu now opens only from the gear icon and the Menu button
    (docs/ai/CONTROLS.md). Applies from the next skin load."""
    af3_path = resolve_af3_path()
    if not af3_path:
        return False
    path = os.path.join(af3_path, AF3_HOME_RELPATH)
    data = _read_bytes(path)
    if not data:
        return False
    text = data.decode('utf-8')
    if AF3_HOME_BACK_MARKER in text:
        return False
    if text.count(AF3_HOME_BACK_OLD) != 1:
        log('Home back: AF3 tab bar Back actions not found as expected; leaving them alone.',
            xbmc.LOGWARNING)
        return False
    tmp = path + '.kodipersonal.tmp'
    try:
        with open(tmp, 'wb') as fh:
            fh.write(text.replace(AF3_HOME_BACK_OLD, AF3_HOME_BACK_NEW, 1).encode('utf-8'))
        disk.swap(tmp, path)
    except Exception as exc:
        log('Home back: could not write {}: {}'.format(path, exc), xbmc.LOGERROR)
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False
    log('Home back: B on the tab bar now goes to For You (from the next skin load).')
    return True


def apply_splash():
    """Kodi's first picture is the still version of our start screen (owner,
    2026-12-23). Kodi looks in special://home/media before its own."""
    data = _read_bytes(os.path.join(ADDON_PATH, 'resources', 'branding', 'splash.png'))
    if data:
        dest = xbmcvfs.translatePath(SPLASH_DEST_PNG)
        if _read_bytes(dest) != data:
            _copy_if_different(data, os.path.dirname(dest), dest, 'Start picture')
    old = xbmcvfs.translatePath(LOADING_LOGO_DEST)
    if os.path.exists(old):
        try:
            os.remove(old)
        except OSError as exc:
            log('Start picture: could not remove {}: {}'.format(old, exc), xbmc.LOGWARNING)


KEYMAP_NAME = 'kodipersonal.xml'


def apply_keymap():
    """Install the build's controls (resources/config/keymap.xml, see
    docs/ai/CONTROLS.md) as special://profile/keymaps/kodipersonal.xml. Read first,
    written only when different; Kodi reloads its keymaps after a change."""
    data = _read_bytes(os.path.join(CONFIG_DIR, 'keymap.xml'))
    if not data:
        log('Keymap: resources/config/keymap.xml is missing; controls left as they are.',
            xbmc.LOGWARNING)
        return False
    dest_dir = xbmcvfs.translatePath('special://profile/keymaps/')
    dest = os.path.join(dest_dir, KEYMAP_NAME)
    if _read_bytes(dest) == data:
        return False
    try:
        os.makedirs(dest_dir, exist_ok=True)
        with open(dest, 'wb') as fh:
            fh.write(data)
    except Exception as exc:
        log('Keymap: could not write {}: {}'.format(dest, exc), xbmc.LOGERROR)
        return False
    xbmc.executebuiltin('Action(reloadkeymaps)')
    log('Keymap: controls installed ({}).'.format(dest))
    return True


def refresh_tmdbhelper_widgets():
    # Bump TMDb Helper's widget reload property, which every For You widget path
    # includes, so Kodi re-requests the lists and picks up the patched params
    # instead of serving the listing it built before the patch.
    try:
        stamp = str(int(time.time()))
        xbmcgui.Window(10000).setProperty('TMDbHelper.Widgets.Reload', stamp)
        log('TMDb Helper widgets reload requested (stamp {}).'.format(stamp))
    except Exception as exc:
        log('Widget reload request failed: {}'.format(exc), xbmc.LOGWARNING)


def needs_apply():
    if not ADDON.getSettingBool('apply_on_update'):
        last = ADDON.getSetting('last_applied_version')
        return last == ''  # only ever run once if re-apply is disabled
    return ADDON.getSetting('last_applied_version') != ADDON_VERSION


def run_setup():
    log('===== Setup pass start (addon v{}) ====='.format(ADDON_VERSION))
    # Each file is applied even if an earlier one failed, so a missing add-on only
    # holds back its own settings; the pass is recorded only when all three apply.
    results = [apply_tmdbhelper_settings(), apply_trakt_module_settings(),
               apply_jacktook_settings()]
    ok = all(results)
    if ok:
        ADDON.setSetting('last_applied_version', ADDON_VERSION)
        log('Setup pass complete; recorded version {}.'.format(ADDON_VERSION))
    else:
        log('Setup pass incomplete; will retry on next start.', xbmc.LOGWARNING)
    log('===== Setup pass end =====')


# Hourly maintenance policy (0.8.9). The menu is no longer redeployed on a timer:
# a service update restarts this service, which redeploys at startup, and menu
# files live in SkinVariables addon_data so a skin update does not remove them.
# The one event a timer can catch is an AF3 update, so each hour we only compare
# AF3's version with the version recorded at the last deploy, and redeploy once
# when it changed and the box is idle on Home. Dependency checks run daily.
AF3_VERSION_SETTING = 'af3_menu_version'
MENU_HEAL_IDLE_SECONDS = 300
DEPENDENCY_CHECK_INTERVAL = 86400  # seconds; 86400 = 24 hours
_last_dependency_check = 0.0


def _af3_version():
    try:
        return xbmcaddon.Addon(AF3_ID).getAddonInfo('version')
    except Exception:
        return ''


def record_af3_menu_version():
    # Remember which AF3 version the current menu was deployed against. Only when
    # AF3 is active, because deploy_menu skips the slot setup on any other skin.
    if xbmc.getSkinDir() != AF3_ID:
        log('AF3 is not the active skin; menu deploy baseline left unchanged.')
        return
    version = _af3_version()
    if version and ADDON.getSetting(AF3_VERSION_SETTING) != version:
        ADDON.setSetting(AF3_VERSION_SETTING, version)
        log('Recorded AF3 v{} as the menu deploy baseline.'.format(version))


def _safe_to_reload_skin():
    # A forced SkinVariables rebuild reloads the skin, so only allow it when the
    # user cannot be interrupted. Returns (ok, reason).
    try:
        if xbmc.Player().isPlaying():
            return False, 'something is playing'
    except Exception:
        pass
    if xbmc.getSkinDir() != AF3_ID:
        return False, 'AF3 is not the active skin'
    if not kstate.on_home():
        return False, 'Home is not the active window'
    if kstate.dialog_open():
        return False, 'a dialog is open'
    if not xbmc.getCondVisibility('System.IdleTime({})'.format(MENU_HEAL_IDLE_SECONDS)):
        return False, 'the remote was used in the last {} seconds'.format(MENU_HEAL_IDLE_SECONDS)
    return True, ''


def heal_menu_after_skin_update(monitor):
    current = _af3_version()
    if not current:
        log('Menu check: AF3 is not installed; skipping.', xbmc.LOGWARNING)
        return
    recorded = ADDON.getSetting(AF3_VERSION_SETTING)
    if current == recorded:
        log('Menu check: AF3 v{} unchanged since the last deploy; nothing to do.'.format(current))
        return
    ok, reason = _safe_to_reload_skin()
    if not ok:
        log('Menu check: AF3 changed ({} -> {}) but {}; retrying next hour.'.format(
            recorded or 'none', current, reason))
        return
    log('Menu check: AF3 updated ({} -> {}); redeploying the menu while idle.'.format(
        recorded or 'none', current))
    changed = deploy_menu()
    if changed:
        from resources.lib import updating
        back = updating.wait_for_reload(monitor)
        updating.hide()
        if not back:
            return
        log('Re-applying skin settings after the post-update skin reload.')
        apply_skin_settings()
    ADDON.setSetting(AF3_VERSION_SETTING, current)
    log('Menu check: baseline moved to AF3 v{}.'.format(current))


def hourly_maintenance(monitor):
    # Runs once per hour from the idle loop. Every job is idempotent and gated:
    # a pending settings pass is retried (an add-on it targets may have been
    # installed since startup), texture prune runs at most weekly (its own gate),
    # the dependency check at most daily, and the menu is redeployed only after an
    # AF3 update and only when idle on Home.
    global _last_dependency_check
    log('Hourly maintenance start.')

    # Live TV: live-only playlist, refreshed once a day, off the idle loop.
    try:
        import threading
        from resources.lib import livetv
        threading.Thread(target=livetv.daily, args=(log,), name='kodipersonal-livetv',
                         daemon=True).start()
    except Exception as exc:
        log('Live TV refresh not started: {}'.format(exc), xbmc.LOGWARNING)

    if needs_apply():
        log('Settings pass still pending for v{}; retrying.'.format(ADDON_VERSION))
        run_setup()

    prune_texture_cache()

    now = time.time()
    if now - _last_dependency_check >= DEPENDENCY_CHECK_INTERVAL:
        verify_dependencies()
        disable_official_trakt()
        _last_dependency_check = now
    else:
        log('Dependency check ran {} hour(s) ago; next one is daily.'.format(
            int((now - _last_dependency_check) // 3600)))

    check_jacktook_trakt()
    # TMDb Helper or sync.trakt can auto-update while the box stays on; re-check
    # the Trakt identifiers hotfix so a mismatched pair is repaired within the hour.
    # Run both patches before refreshing so a pass that changes both reloads once.
    trakt_ids_changed = patch_trakt_identifiers_session()
    calendar_changed = patch_trakt_calendar_limit()
    if trakt_ids_changed or calendar_changed:
        refresh_tmdbhelper_widgets()
    heal_menu_after_skin_update(monitor)
    # Picks up a new splash/logo.png from the repo without a version bump.
    apply_screensaver()
    apply_splash()
    patch_af3_loading_screen()
    patch_af3_search_back()
    patch_af3_home_back()
    apply_skin_patches()
    patch_jacktook_source_rules()
    apply_branding()
    apply_keymap()
    log('Hourly maintenance end.')


class ServiceMonitor(xbmc.Monitor):
    """Kodi monitor that also records requests sent with
    NotifyAll(service.kodipersonal.setup,<request>), for example from the
    settings buttons. The idle loop picks them up."""

    def __init__(self):
        super(ServiceMonitor, self).__init__()
        self.requests = set()
        self.pressed = False
        self.rows = None    # rows.Keeper, once it runs
        self.shelf = None   # season.Shelf, the same
        self.flight = None  # aerials.Flight, the same

    def onScreensaverDeactivated(self):
        if self.flight is not None:
            self.flight.woken()

    def onNotification(self, sender, method, data):
        if sender != ADDON_ID:
            return
        name = method.split('.', 1)[-1]
        if name.startswith('btn.'):
            # Button test page (resources/lib/buttontest.py): a button named itself.
            try:
                from resources.lib import buttontest
                buttontest.on_button(name[4:])
            except Exception as exc:
                log('Button test: {} failed: {}'.format(name, exc), xbmc.LOGERROR)
            return
        if name.startswith('row.'):
            if self.rows is not None:
                self.rows.request(name[4:])
            return
        if name == 'aerials':
            if self.flight is not None:
                self.flight.start()
            return
        if name.startswith('page.'):
            if self.shelf is not None:
                self.shelf.opened(name[5:])
            return
        if name.startswith('key.'):
            # Controller and remote buttons from the keymap: act now.
            try:
                from resources.lib import keys
                request = keys.handle(name[4:], ADDON_ID, log)
                if isinstance(request, str):
                    from resources.lib import speed
                    speed.asked(request)
                    self.requests.add(request)
                    self.pressed = True
            except Exception as exc:
                log('Keys: {} failed: {}'.format(name, exc), xbmc.LOGERROR)
            return
        if name == 'skip_intro':
            # The button in the player's controls: Jacktook says what is skipped to.
            try:
                xbmc.Player().seekTime(float(xbmcgui.Window(10000).getProperty(
                    'kodipersonal.skip').split('|')[1]))
            except (IndexError, ValueError, RuntimeError):
                pass
            return
        if name:
            if name.startswith('player_'):
                from resources.lib import speed
                speed.asked(name)
            self.requests.add(name)
            self.pressed = True

    def idle(self, seconds):
        """waitForAbort that ends as soon as a button asks for something. Kodi
        delivers notifications between the short waits, so a press is handled
        within a few hundredths of a second."""
        end = time.time() + seconds
        while time.time() < end and not self.pressed:
            if self.waitForAbort(0.04):
                return True
        self.pressed = False    # a request nobody takes must not keep the loop spinning
        return False

    def take(self, name):
        if name in self.requests:
            self.requests.discard(name)
            return True
        return False


# Fast start: the full pass (theme, menu, skin patches, branding, Kodi settings)
# only has work to do after something was updated. When every add-on it touches
# still has the version it had at the last full pass, start skips it. A full pass
# still runs at least weekly, and the hourly maintenance re-checks the patches.
# Do not add <allowempty> to the empty defaults in settings.xml to quiet Kodi's
# log: values saved so far carry default="true" and would be reset (livetv_source!).
FULL_PASS_SETTING = 'full_pass_stamp'
FULL_PASS_MAX_AGE = 7 * 86400  # seconds; 604800 = 7 days
FULL_PASS_ADDONS = (AF3_ID, 'plugin.video.themoviedb.helper', 'plugin.video.jacktook',
                    'script.skinvariables', 'script.module.tmdbhelper.sync.trakt',
                    'plugin.video.youtube')


def _full_pass_fingerprint():
    parts = [ADDON_VERSION, xbmc.getInfoLabel('System.BuildVersion'), xbmc.getSkinDir()]
    for addon_id in FULL_PASS_ADDONS:
        # Asked this way it also answers for an add-on that is switched off, so
        # switching YouTube on does not look like an update (a slow full pass).
        found = (_jsonrpc('Addons.GetAddonDetails', {'addonid': addon_id, 'properties': ['version']})
                 .get('result') or {}).get('addon') or {}
        parts.append(found.get('version') or 'missing')
    return ','.join(parts)


HOME_TAB_NAME = 'For You'       # as in resources/menu/slots.json


def home_tab_name():
    return xbmc.getInfoLabel('Skin.String(HomeSwitcher.Home.Name)')


def full_pass_due():
    if needs_apply() or xbmc.getSkinDir() != AF3_ID:
        return True
    # The skin was reinstalled (same version, our edits gone).
    af3_path = resolve_af3_path()
    data = _read_bytes(os.path.join(af3_path, AF3_LOADING_RELPATH)) if af3_path else None
    if data and AF3_LOADING_MARKER.encode('utf-8') not in data:
        return True
    # Kodi was cut off before it saved the skin's settings: the skin's own names
    # are back. (An empty answer means the skin is still loading.)
    shown = home_tab_name()
    if shown and shown != HOME_TAB_NAME:
        return True
    stamp, _, fingerprint = ADDON.getSetting(FULL_PASS_SETTING).partition('|')
    try:
        age = time.time() - float(stamp)
    except ValueError:
        return True
    return not 0 <= age < FULL_PASS_MAX_AGE or fingerprint != _full_pass_fingerprint()


def record_full_pass():
    # A step that failed gets two more starts to come right; then the box goes
    # back to fast starts and the weekly pass tries again.
    failed = int(ADDON.getSetting(FAILED_PASSES) or 0) if FAILED_STEPS else 0
    if FAILED_STEPS and failed < 2:
        ADDON.setSetting(FAILED_PASSES, str(failed + 1))
        return
    if ADDON.getSetting(FAILED_PASSES) not in ('', '0'):
        ADDON.setSetting(FAILED_PASSES, '0')
    if not needs_apply() and xbmc.getSkinDir() == AF3_ID:
        ADDON.setSetting(FULL_PASS_SETTING, '{}|{}'.format(
            int(time.time()), _full_pass_fingerprint()))


MAINTENANCE_IDLE_SECONDS = 120


def _maintenance_may_run():
    # Maintenance reads and rewrites skin and add-on files and blocks the service
    # loop, so it waits until nothing plays and nobody is pressing buttons.
    return not kstate.has_media() and \
        xbmc.getGlobalIdleTime() >= MAINTENANCE_IDLE_SECONDS


def full_pass(monitor, profile):
    """Every start step that only matters after an update. False on shutdown."""
    from resources.lib import updating
    home = xbmcgui.Window(10000)
    home.setProperty('kodipersonal.pass', 'running')        # "Updating" on Home (updates.py)
    try:
        return _full_pass(monitor, profile)
    finally:
        updating.hide()
        home.clearProperty('kodipersonal.pass')


def _full_pass(monitor, profile):
    # Clear corrupt cached addon packages first so any install the dependency
    # healer or Kodi's auto update does next fetches a fresh zip.
    purge_addon_package_cache()

    # Theme assets, skin settings, view types and the home menu self-heal on
    # every start, independent of the version gate.
    apply_colour_theme()
    apply_background()
    apply_skin_settings()
    apply_viewtypes()
    apply_advancedsettings(profile)
    clear_texture_cache_once()

    # Everything that changes the skin's files comes before the menu, so that the
    # skin loads once and with all of it (owner, 2026-12-28: it restarted twice,
    # with Home in between). The Lune screen (updating.py) covers it.
    from resources.lib import updating
    apply_splash()
    edited = [patch_af3_loading_screen(), patch_af3_search_back(), patch_af3_home_back(), bool(apply_skin_patches())]
    loads = deploy_menu()
    if not loads and any(edited) and xbmc.getSkinDir() == AF3_ID:
        loads = True
        updating.reload(lambda: xbmc.executebuiltin('ReloadSkin()'))

    # AF3's startup actions re-set some TMDb Helper skin bools when the skin
    # loads. Re-assert our skin settings once it is back so that change sticks.
    if loads:
        if not updating.wait_for_reload(monitor):
            return False
        xbmcgui.Window(10000).setProperty('kodipersonal.pass', 'running')       # a reload empties Home's properties
        log('Re-applying skin settings after the skin reload.')
        apply_skin_settings()

    # The menu now matches this AF3 version; the hourly check only acts when it changes.
    record_af3_menu_version()

    # Install the Jacktook player into TMDb Helper, the Kodi subtitle defaults,
    # and the startup splash. All three are read first and written only when
    # different.
    install_tmdbhelper_players()
    apply_subtitle_settings()
    apply_subtitle_look()
    apply_screensaver()
    patch_jacktook_source_rules()
    apply_branding()
    apply_keymap()

    # Log TMDb Helper's Trakt auth health (it drives the For You rows) so problems
    # leave a trace, after Kodi's own settings.
    apply_cache_settings()
    apply_startup_settings()
    apply_weather()
    retire_addons()
    apply_clock_once()
    apply_playback_settings()
    check_trakt_auth()
    disable_official_trakt()
    disable_unwanted_addons()
    apply_sounds()
    check_jacktook_trakt(force_notice=True)
    log_addon_inventory()

    # TMDb Helper defaults stay version-gated so they only reapply after updates.
    if needs_apply():
        run_setup()
    else:
        log('Defaults already current for v{}; nothing to do.'.format(ADDON_VERSION))
    return True


class LaterPass(object):
    """Kodi installs an update whenever it likes, also in the middle of a film,
    and starts the new service at once. The full pass rebuilds the menu and loads
    the skin again, over the picture. So when Kodi was already running, it waits
    until nothing has played for a while and no button was pressed."""
    QUIET = 20          # seconds without playback (more than the gap between episodes)
    IDLE = 20           # seconds without a button

    def __init__(self, due):
        home = xbmcgui.Window(10000)
        running = home.getProperty('kodipersonal.session') == '1'
        home.setProperty('kodipersonal.session', '1')
        self.waiting = bool(due) and (running or kstate.has_media())
        self.quiet_since = None
        if not self.waiting:            # else it may have been asked for while we started
            home.clearProperty('kodipersonal.update_now')
        if self.waiting:
            home.setProperty('kodipersonal.pass', 'waiting')

    def now(self):
        """True once, when it may run."""
        if not self.waiting:
            return False
        if kstate.has_media():
            self.quiet_since = None
            return False
        from resources.lib import updating
        home = xbmcgui.Window(10000)
        # Asked for on the update page; whoever looks at our screen waits for it.
        if updating.shown() or (home.getProperty('kodipersonal.update_now') == '1' and not kstate.dialog_open()):
            self.waiting = False
            home.clearProperty('kodipersonal.update_now')
            return True
        updating.let_go()
        self.quiet_since = self.quiet_since or time.time()
        if time.time() - self.quiet_since < self.QUIET or \
                xbmc.getGlobalIdleTime() < self.IDLE or kstate.dialog_open():
            return False
        self.waiting = False
        return True


def main():
    monitor = ServiceMonitor()
    _install_startup_timing()
    mend_settings()     # before anything reads a setting
    rotate_logfile()
    log('Service started on {} (addon v{}, service v{})'.format(
        xbmc.getInfoLabel('System.BuildVersion'), ADDON_VERSION, SERVICE_VERSION))

    # First of all, before Kodi's own update check gets going.
    enforce_addon_update_policy()

    # Patch TMDb Helper's episode params before the 20 second settle, so the
    # home widgets that load during that window already get playable calendar
    # episodes. Only touches a file; if it changes anything, ask the widgets to
    # reload after the settle in case they were built from the old code.
    episode_patch_changed = patch_tmdbhelper_episode_params()
    # Same window for the Trakt identifiers hotfix (TMDb Helper 6.22.0 with
    # sync.trakt 1.2.9), so the Trakt rows load on the first widget pass.
    trakt_ids_patch_changed = patch_trakt_identifiers_session()
    # Same window for the calendar limit patch, so New From My Shows is full on
    # the first widget pass.
    calendar_patch_changed = patch_trakt_calendar_limit()

    # Rows on disk (resources/lib/rows.py): keep every tab ready to show at once.
    try:
        from resources.lib import rows
        monitor.rows = rows.Keeper(log)
        monitor.rows.start()
        from resources.lib import season as seasons
        monitor.shelf = seasons.Shelf(log)
        monitor.shelf.start()
    except Exception as exc:
        log('Rows: could not start ({}).'.format(exc), xbmc.LOGERROR)

    # Lune, the phone app (resources/lib/phone.py). Rests until a phone is linked.
    phones = None
    try:
        from resources.lib import phone
        phones = phone.Phones(log)
        phones.start()
    except Exception as exc:
        log('Phone: could not start ({}).'.format(exc), xbmc.LOGERROR)

    # Views from the air, for the screen saver (resources/lib/aerials.py).
    try:
        from resources.lib import aerials
        monitor.flight = aerials.Flight(log)
        aerials.Fetcher(log, monitor.flight.tell).start()
    except Exception as exc:
        log('Aerial: could not start ({}).'.format(exc), xbmc.LOGERROR)

    # Xbox controller button hints on Home (resources/lib/hints.py).
    hints = None
    try:
        from resources.lib.hints import ButtonHints
        hints = ButtonHints(ADDON, log)
        hints.start(monitor)
    except Exception as exc:
        log('Button hints: could not start ({}).'.format(exc), xbmc.LOGERROR)

    # Give Kodi a moment to finish loading addons before we touch other addons.
    # A normal start only checks settings, so the menus work after a second.
    full = full_pass_due()
    later = LaterPass(full)
    if not later.waiting:
        from resources.lib import updating
        updating.hide()         # left over from a session that was cut off
    if later.waiting:
        full = False
        log('Start: updated while Kodi is in use; the full pass waits for a quiet moment.')
    if monitor.waitForAbort(20 if full else 1):
        return

    if episode_patch_changed or trakt_ids_patch_changed or calendar_patch_changed:
        refresh_tmdbhelper_widgets()

    # Detect device profile and apply appropriate settings before other steps.
    profile = detect_device_profile()

    if full:
        log('Start: full pass (first start, an update, or the weekly check).')
        if not full_pass(monitor, profile):
            return
        refresh_tabs(monitor)
        record_full_pass()
    else:
        if not later.waiting:
            log('Start: nothing was updated since the last full pass; fast start.')
        # AF3's own startup can flip a few of these, so they are always checked.
        apply_skin_settings()
        if not later.waiting:
            refresh_tabs(monitor)       # may rebuild the menu
        check_jacktook_trakt(force_notice=True)

    # After the settings pass (so the max_threads cap is live), rebuild TMDb
    # Helper's Trakt sync data once so a blank Up Next recovers.
    repair_trakt_sync(monitor)

    # Up Next autoplay fallback (resources/lib/autoplay.py). Its player
    # callbacks only record events; the idle loop below runs its work.
    autoplay = None
    try:
        from resources.lib.autoplay import UpNextAutoplay
        autoplay = UpNextAutoplay(ADDON, log, _jsonrpc, monitor)
    except Exception as exc:
        log('Autoplay: could not start ({}); the rest of the service is unaffected.'.format(
            exc), xbmc.LOGERROR)

    # Xbox check (resources/lib/diagnostics.py): a one-off report and a
    # temporary button test, shown once on the Xbox profile and on request
    # from the settings. Removes a leftover test keymap on start.
    xbox_check = None
    try:
        from resources.lib.diagnostics import XboxCheck
        xbox_check = XboxCheck(ADDON, log, ADDON_VERSION, auto_run=(profile == PROFILE_XBOX))
    except Exception as exc:
        log('Xbox check: could not start ({}).'.format(exc), xbmc.LOGERROR)

    # Setup page (resources/lib/setup_wizard.py, docs/ai/SETUP_WIZARD.md): links
    # and tests debrid, Trakt, ratings, YouTube, Live TV and subtitles. Shows
    # once on first start, from the Menu button and from the settings, and keeps
    # Arctic Fuse 3's own setup wizard from opening.
    setup = None
    try:
        from resources.lib.setup_wizard import SetupWizard
        setup = SetupWizard(ADDON, log, os.path.join(ADDON_PATH, 'resources', 'setup'))
        setup.phones = phones
        setup.suppress_af3_wizard()
    except Exception as exc:
        log('Setup page: could not start ({}).'.format(exc), xbmc.LOGERROR)

    # Idle loop. Ticks once a second for autoplay and the button hints. Hourly maintenance: pending
    # settings retry, texture prune (weekly gate), dependency check (daily gate)
    # and a menu redeploy only after an AF3 update, when idle on Home. See
    # hourly_maintenance.
    last_maintenance = time.time()
    loop_started, livetv_started, settled = time.time(), False, False
    log('Startup timing: service start steps done {:.1f} s after the service started.'.format(
        time.time() - SERVICE_STARTED_AT))
    home_ready_logged = False
    release_player = xbmc.Player()
    from resources.lib import season, speed, tickers
    from resources.lib.options import Options
    watchers = tickers.build(ADDON, log, _jsonrpc)
    from resources.lib.surprise import Surprise
    surprise = Surprise(log, _jsonrpc)
    options = Options(log, _jsonrpc, os.path.join(CONFIG_DIR, 'options.json'))
    from resources.lib.mend import Mender
    mender = Mender(log)
    xbmcgui.Window(10000).setProperty('kodipersonal.mending', '1')
    # Play straight to the player (kp_direct.py), as long as we run and it is there.
    if ADDON.getSetting('play_straight') != 'false' and _addon_path('plugin.video.jacktook'):
        xbmcgui.Window(10000).setProperty('kodipersonal.straight', '1')
    try:
        from resources.lib import ui        # noqa: F401  read now, not at the first press
        from resources.lib.player_menu import PlayerMenu
        player_menu = PlayerMenu(log)
    except Exception as exc:
        player_menu = None
        log('Playback menu: could not start ({}).'.format(exc), xbmc.LOGERROR)
    release_home = xbmcgui.Window(10000)

    def player_requests():
        """The menus over a film, before anything else and between the steps of
        the loop: a press never waits for them (owner, 2027-01-02)."""
        if player_menu is None:
            return
        for name, open_it in (('player_menu', player_menu.open), ('player_info', player_menu.info),
                              ('player_subtitles', lambda: player_menu.tracks('subtitle')),
                              ('player_audio', lambda: player_menu.tracks('audio')),
                              ('player_chapters', player_menu.chapters),
                              ('player_season', lambda: season.pick(log))):
            if monitor.take(name):
                try:
                    speed.Menu(name)
                    open_it()
                except Exception as exc:
                    log('Playback menu: failed: {}'.format(exc), xbmc.LOGERROR)

    while not monitor.abortRequested():
        if monitor.idle(1):
            break
        player_requests()
        try:
            save_kodi_settings()
            update_playing_release(release_player, release_home)
        except Exception as exc:
            log('Playing now: failed: {}'.format(exc), xbmc.LOGERROR)
        if not home_ready_logged and kstate.on_home() \
                and not kstate.dialog_open():
            home_ready_logged = True
            log('Startup timing: Home idle {:.1f} s after the service started.'.format(
                time.time() - SERVICE_STARTED_AT))
        if later.now():
            log('Start: full pass after an update, now that it is quiet.')
            if not full_pass(monitor, profile):
                break
            refresh_tabs(monitor)
            record_full_pass()
        if not settled and not later.waiting and time.time() - loop_started > 8 \
                and not kstate.has_media():
            # The skin's own startup may have put some of its defaults back
            # after our first look; by now it is done.
            settled = True
            shown = home_tab_name()
            if shown and shown != HOME_TAB_NAME:
                log('Start: the skin put its own defaults back; full pass.')
                if not full_pass(monitor, profile):
                    break
                record_full_pass()
            else:
                apply_skin_settings()
        if autoplay is not None:
            try:
                autoplay.tick()
            except Exception as exc:
                log('Autoplay: tick failed: {}'.format(exc), xbmc.LOGERROR)
        tickers.tick_all(watchers, log, player_requests)
        if monitor.take('watching_remove'):
            try:
                from resources.lib import watching
                home = xbmcgui.Window(10000)
                key = home.getProperty('KP.Remove')
                home.clearProperty('KP.Remove')
                watching.remove(key, log)
            except Exception as exc:
                log('Continue Watching: could not remove: {}'.format(exc), xbmc.LOGERROR)
        if monitor.take('youtube_search'):
            try:
                from resources.lib import youtube_search
                youtube_search.run(log)
            except Exception as exc:
                log('YouTube search: failed: {}'.format(exc), xbmc.LOGERROR)
        if monitor.take('card_menu'):
            try:
                from resources.lib import card_menu
                card_menu.open(log)
            except Exception as exc:
                log('Card menu: failed: {}'.format(exc), xbmc.LOGERROR)
        if monitor.take('surprise'):
            try:
                surprise.open()
            except Exception as exc:
                log('Surprise me: failed: {}'.format(exc), xbmc.LOGERROR)
        if phones is not None:
            try:
                if monitor.take('phones'):
                    phone.page(phones)
                if phones.tonight:
                    phone.tonight(phones)
                if phones.changed and not kstate.has_media() and not kstate.dialog_open():
                    phones.changed = False
                    refresh_tabs(monitor)       # the Watchlist tab comes or goes
            except Exception as exc:
                log('Phone: the page failed: {}'.format(exc), xbmc.LOGERROR)
        if monitor.take('send_log'):
            try:
                from resources.lib import sendlog
                sendlog.run(log)
            except Exception as exc:
                log('Send log: failed: {}'.format(exc), xbmc.LOGERROR)
        for request, mend_it in (('helper_damage', mender.damage), ('helper_error', mender.error)):
            if monitor.take(request):
                mend_it()
        for request in [r for r in list(monitor.requests) if r.startswith('options.')]:
            monitor.take(request)
            try:
                options.open(request[len('options.'):])
            except Exception as exc:
                log('Options: {} failed: {}'.format(request, exc), xbmc.LOGERROR)
        player_requests()
        if player_menu is not None:
            try:
                player_menu.tick()
            except Exception as exc:
                log('Playback menu: failed: {}'.format(exc), xbmc.LOGERROR)
        if setup is not None:
            if monitor.take('open_setup'):
                setup.request()
            try:
                if setup.tick():
                    refresh_tabs(monitor)
            except Exception as exc:
                log('Setup page: tick failed: {}'.format(exc), xbmc.LOGERROR)
        if xbox_check is not None and not (setup is not None and setup.pending):
            if monitor.take('run_xbox_check'):
                xbox_check.request()
            try:
                xbox_check.tick()
            except Exception as exc:
                log('Xbox check: tick failed: {}'.format(exc), xbmc.LOGERROR)
        if time.time() - last_maintenance >= 3600 and _maintenance_may_run():
            hourly_maintenance(monitor)
            last_maintenance = time.time()
        if not livetv_started and time.time() - loop_started > 90 \
                and not kstate.has_media():   # it restarts Live TV
            # First live-only playlist without waiting for the hourly pass.
            livetv_started = True
            try:
                import threading
                from resources.lib import livetv
                threading.Thread(target=livetv.daily, args=(log,), daemon=True,
                                 name='kodipersonal-livetv').start()
            except Exception as exc:
                log('Live TV refresh not started: {}'.format(exc), xbmc.LOGWARNING)
    if hints is not None:
        hints.stop()
    if xbox_check is not None:
        xbox_check.stop()
    xbmcgui.Window(10000).clearProperty('kodipersonal.mending')
    xbmcgui.Window(10000).clearProperty('kodipersonal.straight')
    xbmcgui.Window(10000).clearProperty('kodipersonal.shelf')
    log('Service stopping.')


if __name__ == '__main__':
    main()
