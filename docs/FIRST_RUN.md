# First run: set up the build on the Xbox

The do-it-once guide for Kodi on Xbox Series X. About 15 minutes, mostly
waiting. You install one zip; it pulls in everything else and configures it.

## Before you start

- Kodi 21 (Omega) or newer from the Xbox Store.
- On the Xbox: Settings > General > TV & display options > Video modes: turn on
  **Allow 24 Hz**, **Allow 50 Hz**, **HDR10 for video**. Settings > General >
  Volume & audio output: HDMI audio **Bitstream out**, format **Dolby Atmos for
  home theater**.
- Easiest with the Kodi web interface on (Settings > Services > Control > Allow
  remote control via HTTP) and Yatse on your phone, so you can type and paste.

## Install

1. Kodi: Settings > System > Add-ons > turn on **Unknown sources**, confirm.
   On the same page set **Update official add-ons from** to **Any
   repositories** (switch the settings level to Expert, bottom left, if you
   do not see it). Without this, Kodi refuses the newer Skin Variables that
   Arctic Fuse 3 needs ("version 2.3.15 could not be satisfied").
2. Settings > File manager > **Add source** > `<None>`, type exactly, with the
   slash at the end:
   ```
   https://koubry02.github.io/KODI_PERSONAL/
   ```
   Name it `kodipersonal`, OK.
3. Settings > Add-ons > **Install from zip file** > `kodipersonal` > `repo.zip`.
4. Settings > Add-ons > **Install from repository** > KODI_PERSONAL Xbox
   Repository > Services > **KODI Personal Setup (Xbox)** > Install. Say yes to
   the extra add-ons. This pulls Arctic Fuse 3, TMDb Helper and its Trakt
   provider, Jacktook, a4kSubtitles, YouTube, SponsorBlock and the rest.
5. If the skin did not switch, Settings > Interface > Skin > **Arctic Fuse 3**.
   Back out of AF3's setup wizard if it opens; the build supplies the menu.
6. **Restart Kodi twice.** The first start applies the theme, menu, Xbox audio
   and refresh-rate settings, subtitles and the startup splash; the second runs
   with everything active.

## Sign in (once)

Trakt allows a free account only a few connected apps, so the build uses two:
TMDb Helper reads, Jacktook writes. Do not authorise the official Trakt add-on;
the build disables it.

- **Stremio in Jacktook** (your sources): Jacktook settings > Sources > Stremio
  > **Login** with your Stremio account. Jacktook then uses the add-ons you
  already have in Stremio, including Torrentio with your debrid key.
- **Trakt in Jacktook** (marks what you watch): Jacktook settings > Trakt >
  **Authorise**, enter the code at trakt.tv/activate.
- **Trakt in TMDb Helper** (For You, Up Next, Continue Watching): TMDb Helper
  settings > Accounts > Trakt > authorise the same account.
- **Debrid in Jacktook** (only if you do not use Torrentio from Stremio): Jacktook
  settings > Debrid > Real-Debrid or TorBox > Authorise.
- **YouTube**: open YouTube once and sign in with the TV code.
- **Live TV**: Add-ons > My add-ons > PVR clients > PVR IPTV Simple Client >
  Configure: paste your M3U playlist URL and your EPG (XMLTV) URL, restart Kodi.
- **Subtitles**: a4kSubtitles settings > OpenSubtitles: enter a free
  opensubtitles.com account.

## Check it worked

- Tabs: Discover, For You, Movies, Series, YouTube, Live TV.
- A bar at the bottom of Home shows the controller buttons; it hides after a few
  seconds without input and comes back on the next press.
- Pick a movie: Jacktook shows the source list, you pick one, it plays.
- A TrueHD Atmos source shows Atmos on the soundbar; a 24p film switches the TV
  to 24 Hz.
- The next Kodi start shows the black splash.

## Change the startup logo

Upload a PNG as `splash/logo.png` in the GitHub repo (github.com, Add file >
Upload files). Transparent parts become black and the logo is centred. The
Xbox picks it up on its next start (or within the hour), and shows it from the
start after that. No version bump needed.

## If something is off

- **No sources:** Stremio is not logged in inside Jacktook, or Torrentio in your
  Stremio account has no debrid configured. Jacktook settings > Sources >
  Stremio > Login, then Update.
- **Nothing reaches Trakt:** the service checks Jacktook on every start and
  hourly, shows a TV notification and logs `Jacktook Trakt problem`. Authorise
  Trakt in Jacktook. If Trakt refuses a new authorisation, trakt.tv > Settings >
  Connected Apps should list only TMDb Helper and Jacktook.
- **No Atmos / soundbar shows PCM:** Xbox bitstream setting, LG Digital Sound
  Out = Passthrough with eARC on. The build sets Kodi's side.
- **TMDb Helper will not update (InfoTagger):** the build sets Settings >
  System > Add-ons > Update official add-ons from = Any repositories on every
  start; Check for updates afterwards.
- **Menu or theme wrong:** restart Kodi once more; the build reapplies itself.
- **Details:** `addon_data/service.kodipersonal.setup/kodipersonal.log`.
