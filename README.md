# KODI_PERSONAL (Xbox build)

A self-updating Kodi build for **Kodi on Xbox Series X**, forked from
[AANOTHERWORLD/KODI_PERSONAL](https://github.com/AANOTHERWORLD/KODI_PERSONAL).
It is a thin personal layer on top of Arctic Fuse 3 + TMDb Helper + Trakt,
installed and kept in sync from this one repo, with **Jacktook** as the source
layer so your Stremio add-ons (Torrentio with debrid) play inside Kodi. Nothing
secret is stored here; accounts are signed in on the device.

What the setup service applies on every start:

- **Menu:** Discover, For You (Trakt: Continue Watching, Up Next, New From My
  Shows, Watchlist), Movies, Series, YouTube, Live TV (AF3's own hub over PVR
  IPTV Simple), plus Search.
- **Playback:** Jacktook in TMDb Helper's player slot (you pick the source).
- **Xbox profile:** passthrough for Dolby Digital, Dolby Digital Plus and TrueHD
  (Atmos over eARC), DTS decoded by Kodi, refresh rate switching on start/stop,
  Kodi default texture sizes.
- **Subtitles:** a4kSubtitles as the default service, French, English, Arabic.
- **Controls:** one mapping for the Xbox controller and a media remote, every
  context, in [docs/CONTROLS.md](docs/CONTROLS.md) (keymap installed by the
  service). A button bar on the main tabs shows what the buttons do right now.
- **Extras:** YouTube + SponsorBlock, PVR IPTV Simple enabled, Kodi's own
  startup logo with a turning circle, the ThoughtStream look and AF3 settings.

## Install on the Xbox

Follow [docs/FIRST_RUN.md](docs/FIRST_RUN.md). In short: enable Unknown
sources, add the source `https://koubry02.github.io/KODI_PERSONAL/`, install
`repo.zip`, install **Setup** from the repository, restart
twice, then follow the setup page that opens (Stremio, debrid, Trakt, ratings,
YouTube, Live TV) and press Test everything. The Menu button opens it again.

## Updates

This build updates itself. Every other add-on stays on the version you have
until you update it (Add-ons, My add-ons), because a new version can undo the
changes this build makes. Switch: Setup's own settings, General.

## Change languages, rows or settings

- Rows: `src/service.kodipersonal.setup/resources/config/lists.json`
- Subtitle languages: `.../config/subtitle_settings.json`
- Audio and refresh rate: `.../config/playback_settings.json` (profile `xbox`)
- Jacktook defaults: `.../config/jacktook_settings.json`

Then follow the maintainer workflow below.

## Updating devices

Nothing to do by hand. Devices update add-ons from the repo on Kodi's normal
schedule; to pull immediately use Settings > Add-ons > **Check for updates**.
When the setup service updates, it reapplies the theme and rebuilds the menu on
the next start, including migrating away from any old menu slots.

## Changing the build (maintainer workflow)

Edit once, push once, and every device follows.

1. Edit the blueprint or assets under `src/` (the menu lives in
   `src/service.kodipersonal.setup/resources/config/lists.json`).
2. Bump the `version` in that add-on's `addon.xml`.
3. Run the two generators (Python 3):
   ```
   python3 _tools/generate_menu.py
   python3 _tools/generate_repo.py
   ```
4. Commit and push to `main`. Devices pick it up on their next update check.

## Troubleshooting

- **Repo will not install in step 3**: use the folder URL with the trailing
  slash, and if Kodi shows the source empty, remove and re-add it (it caches the
  old listing), or restart Kodi.
- **Menu or theme did not change after an update**: make sure the add-on actually
  updated, then restart Kodi once. The setup service forces a SkinVariables
  rebuild only when something changed.
- **A required add-on is missing**: the setup service retries the dependency
  check on every start; you can also install it by hand from the repository.
- **Logs**: the setup service writes to its own profile folder,
  `addon_data/service.kodipersonal.setup/kodipersonal.log`. Look there to see
  what it applied, or for a dependency or copy warning.
