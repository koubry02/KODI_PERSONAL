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
4. Settings > Add-ons > **Install from repository** > Updates > Services > **Setup** > Install. Say yes to
   the extra add-ons. This pulls Arctic Fuse 3, TMDb Helper and its Trakt
   provider, Jacktook, a4kSubtitles, YouTube, SponsorBlock and the rest.
5. If the skin did not switch, Settings > Interface > Skin > **Arctic Fuse 3**.
   AF3's own setup wizard no longer opens; the build has its own setup page.
6. **Restart Kodi twice.** The first start applies the theme, menu, Xbox audio
   and refresh-rate settings, subtitles and the startup splash; the second runs
   with everything active.

## Set up your accounts (once)

After the second restart the **setup page** opens by itself on For You. Open it
again any time with the **Menu** button, or from the KODI Personal Setup
settings. Each row shows its status; select it, follow the add-on's own screen
(a QR code or a short code for your phone), and it comes back tested:

- **Sources (Stremio)**: log in to Stremio; Jacktook then uses your Stremio
  add-ons, such as Torrentio with your debrid key.
- **Debrid**: Real-Debrid or TorBox (AllDebrid, Premiumize also work), for
  instant sources and the expiry check.
- **Trakt**: two short codes. The first is for lists and history (TMDb
  Helper), the second for watch progress (Jacktook). Trakt allows a free account
  only a few apps, so do not authorise the official Trakt add-on; the build
  disables it.
- **Ratings**: a free OMDb key from omdbapi.com for IMDb and Rotten Tomatoes
  scores.
- **YouTube**: your own free Google API key, client ID and secret (YouTube Data
  API v3), pasted from your phone at the address the page shows, then sign in.
- **Live TV**: your playlist (M3U) link and guide (XMLTV) link. The page sets up
  PVR IPTV Simple with a daily refresh and counts your channels.
- **Subtitles**: ready as is; an OpenSubtitles account is optional.

Finish with **Test everything**: every row should say OK.

## Check it worked

- Tabs: Discover, For You, Movies, Series, YouTube, Live TV.
- A bar at the bottom of every main tab shows the buttons; it hides after a few
  seconds without input and comes back on the next press.
- Pick a movie: Jacktook shows the source list, you pick one, it plays.
- A TrueHD Atmos source shows Atmos on the soundbar; a 24p film switches the TV
  to 24 Hz.
- The next Kodi start shows the black splash.

## The Options menu

The gear icon in the top bar, or Menu on the controller:

- **Surprise me**: a random well-rated movie or series you have not watched.
  Play, Another one, or Close. Discover also starts with a Surprise me row:
  20 random picks, new each time it loads.
- **Setup**: link and test your accounts again.
- **Aerial**: start the screensaver.
- **Playback**:
  - Auto next episode, its countdown, and when to ask "Still watching?".
  - Skip intro.
  - YouTube autoplay.
  - Pause movies and series when you leave full screen.
  - New episodes notice.
- **Phone remote**: turn it on, then add the address and login it shows in
  Kore (Android) or Official Kodi Remote (iPhone).

While watching, Menu opens the playback menu: Change source, Subtitles, Audio,
Stop after this episode, Sleep timer.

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
