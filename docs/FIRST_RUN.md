# First run: set up the build on the Xbox

The do-it-once guide for Kodi on Xbox Series X. About 30 minutes, mostly waiting.
Short version: [FIRST_RUN_CARD.md](FIRST_RUN_CARD.md).

## Before you start

- Kodi from the Xbox Store, version 21 or newer.
- Xbox Settings > General > TV & display options > Video modes: turn on **Allow
  24 Hz**, **Allow 50 Hz** and **HDR10**.
- Xbox Settings > General > Volume & audio output: HDMI audio **Bitstream out**,
  format **Dolby Atmos for home theater**.
- Have ready: your Stremio login, your debrid login, your Trakt login, a ratings
  key (below), and your Live TV links if you use them.

**Phone as a remote and keyboard (recommended).** In Kodi: Settings > Services >
Control > turn on **Allow remote control via HTTP** and set a password. Install
**Kore** on Android (or Official Kodi Remote on iPhone), on the same Wi-Fi, and add
the address and login. Now you can paste long keys from the phone. After the
install, the same switch is in Options > **Phones** > Other remote apps, and Lune, our own
phone app, is linked there too.

## Install

1. Settings > System > Add-ons: turn on **Unknown sources**. On the same page set
   **Update official add-ons from** to **Any repositories** (if you do not see
   it, switch the level at the bottom left to Expert).
2. Settings > File manager > **Add source** > `<None>`, and type exactly, with the
   slash at the end:
   ```
   https://koubry02.github.io/KODI_PERSONAL/
   ```
   Name it `kodipersonal`, OK.
3. Settings > Add-ons > **Install from zip file** > `kodipersonal` > `repo.zip`.
4. Settings > Add-ons > **Install from repository** > **Updates**. Install these
   **one at a time**. Wait for the "installed" message before the next one:

   | Order | Where | Add-on |
   |---|---|---|
   | 1 | Look and feel > Skin | **Arctic Fuse 3** (the biggest: it waits at 77% while it unpacks about 4,500 files, 15 minutes or more is possible; asked to switch, choose No for now) |
   | 2 | Video add-ons | **TMDbHelper** |
   | 3 | Video add-ons | **Jacktook** |
   | 4 | Subtitles | **a4kSubtitles** |
   | 5 | Services | **Lune** (last) |

   Lune alone also works, because it asks for all the others. It then fetches
   about 30 add-ons (60 MB or more) behind one line that stays at 0%, so you cannot
   see which one is slow.
5. If the look did not change: Settings > Interface > Skin > **Arctic Fuse 3**.
   For "Keep this change?", press Right, then A. If a **Welcome** wizard opens,
   close it with B: the build has its own setup page.
6. **Restart Kodi twice** (Xbox button, highlight Kodi, Menu, Quit, open again).
   The first start applies everything, the second runs with it.

### If the install gets stuck

The number counts finished parts, not time, so it can stand still while Kodi works:

- **Arctic Fuse 3 at 77%**: all its parts are in, and it is unpacking the skin.
- **Lune at 0%**: it is still on the first add-on it needs, the skin.

Stay in Kodi, because the Xbox pauses it when you go to the Xbox home. Quitting
during the unpacking starts it over. Give the skin 20 minutes and any other
add-on 5. After that:

1. Look for a question waiting on the screen.
2. Quit Kodi completely (Xbox button, highlight Kodi, Menu, **Quit**) and open it
   again. What already installed stays.
3. Install the parts one at a time, as in step 4.
4. "Version could not be satisfied" means **Any repositories** is not set (step 1).
5. The one that stops is the culprit. Try it again later, or on another network.

## Set up your accounts (once)

After the second restart the **setup page** opens by itself. Open it again any
time with the **Menu** button > Setup. Each line shows where it stands, and comes
back tested.

- **Sources (Stremio):** log in to Stremio. Your Stremio add-ons, such as Torrentio
  with your debrid key, are then used here.
- **Debrid:** Real-Debrid, TorBox, AllDebrid or Premiumize. A code for your phone.
- **Trakt:** two short codes, one for lists and history, one for watch progress.
  Trakt allows a free account only a few apps, so do not authorise the official
  Trakt add-on.
- **Ratings (IMDb, Rotten Tomatoes):** a free key. Sign in at mdblist.com, open
  Preferences, and copy the key under API Access. An OMDb key still works, without
  the audience score.
- **YouTube:** optional. It needs your own free Google API key, client ID and
  secret (YouTube Data API v3 in Google Cloud), pasted from your phone at the
  address the page shows, then a sign-in. With YouTube Premium, skip this and use
  the official YouTube app on the Xbox.
- **Live TV:** your playlist (M3U) link and guide (XMLTV) link.
- **Subtitles:** ready as they are. An OpenSubtitles account is optional.

Finish with **Test everything**. The lines you use should say Ready.

A key is like a password: never post one in a chat or in this repo. If you did,
make a new one on the same page and use that.

## Check it worked

- Tabs: For You, Discover, Movies, Series, YouTube, Live TV.
- Play a movie: the best ready source starts by itself. If none is ready, the list
  opens.
- A TrueHD Atmos source shows Atmos on the soundbar, and a 24p film switches the
  TV to 24 Hz.

## The Options menu

The sliders icon in the top bar, or the Menu button:

- **Surprise me:** a well-rated movie or series you have not watched.
- **Setup:** link and test your accounts again.
- **Picture icon:** start the screensaver.
- **Playback:** subtitle language, find missing subtitles, next episode and its
  countdown, "Still watching?", next show when caught up, skip intro, YouTube
  autoplay, pause when minimised, new episodes notice.
- **Phones:** link Lune on your phone, unlink a phone, or use another remote app.
- **Settings, Send log, Exit.**

While something plays, Menu opens the playback menu instead: Change source,
Subtitles, Audio, Stop after this episode, Sleep timer.

## If something is off

- **No sources:** Setup > Sources (Stremio) again, and check that Torrentio in your
  Stremio account has your debrid key.
- **Nothing reaches Trakt:** Setup > Trakt again. In trakt.tv > Settings >
  Connected Apps, remove apps you do not use.
- **No Atmos:** check the Xbox audio setting above, and on an LG TV set Digital
  Sound Out to Pass Through with eARC on.
- **Look or menu wrong:** restart Kodi once more; the build reapplies itself.
- **Anything else:** Options > **Send log** shows a short link to the log.
