# Install Lune on the Xbox

The same steps are in Lune on your phone, one at a time: open **https://tv.koubry.eu.org**
and choose **Put Lune on the Xbox**.

You do this once. It takes about 30 minutes, mostly waiting. There is also a
[short version](FIRST_RUN_CARD.md) to keep next to you.

Made and tested on a Series X. The steps are the same on a Series S or an Xbox
One, but nobody has tried Lune there yet.

## Before you start

- Kodi from the Xbox Store, version 21 or newer.
- Xbox Settings > General > TV & display options > Video modes: turn on **Allow
  24 Hz**, **Allow 50 Hz** and **HDR10** (the ones your Xbox and TV have).
- Xbox Settings > General > Volume & audio output: HDMI audio **Bitstream out**,
  format **Dolby Atmos for home theater**.
- Have ready: your Stremio login, your debrid login, your Trakt login, a ratings
  key (below), and your Live TV links if you use them.

**Long keys are easier from a phone.** In Kodi: Settings > Services > Control >
turn on **Allow remote control via HTTP** and set a password. Install **Kore** on
Android or **Official Kodi Remote** on iPhone, on the same Wi-Fi, and add the
address and login. After the install, Lune's own phone app can type on the TV too.

## Install

1. Settings > System > Add-ons: turn on **Unknown sources**. On the same page set
   **Update official add-ons from** to **Any repositories** (if you do not see
   it, switch the level at the bottom left to Expert).
2. Settings > File manager > **Add source** > `<None>`, and type exactly, with the
   slash at the end:
   ```
   https://koubry02.github.io/Lune/
   ```
   Name it `lune`, OK.
3. Settings > Add-ons > **Install from zip file** > `lune` > `repo.zip`.
4. Settings > Add-ons > **Install from repository** > **Updates**. Install these
   **one at a time**. Wait for the "installed" message before the next one:

   | Order | Where | Add-on |
   |---|---|---|
   | 1 | Look and feel > Skin | **Arctic Fuse 3** (the biggest: it waits at 77% while it unpacks about 4,500 files, 15 minutes or more is possible; asked to switch, choose No for now) |
   | 2 | Video add-ons | **TMDbHelper** |
   | 3 | Video add-ons | **Jacktook** |
   | 4 | Services | **Lune** (last) |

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

After the second restart the setup opens by itself. There is one page per account:
what it is for, what to do, and a code that opens the right website on your phone.
Choose **Later** for anything you want to skip.

| Step | Do you need it? | What it does |
|---|---|---|
| **Your phone** | Recommended | Search and save titles, remote control, and pasting long keys in the steps below |
| **Stremio** | Needed | Finds films and series, through the add-ons in your account |
| **Debrid** | Recommended | Streams what your add-ons find, fast. A paid account at Real-Debrid, TorBox, AllDebrid or Premiumize |
| **Trakt** | Recommended | Remembers what you watched and where you stopped. Free, two short codes |
| **Ratings** | Recommended | IMDb and Rotten Tomatoes scores, with a free key from mdblist.com |
| **Subtitles** | Optional | They work already. An OpenSubtitles account finds more |
| **Live TV** | Optional | Your own channels, from a playlist (M3U) link |
| **YouTube** | Optional | Needs your own free Google keys. With YouTube Premium, use the YouTube app of the Xbox |

Everything is also in **Options > Accounts**, to change later or test again. Trakt
allows a free account only a few apps, so do not authorise the official Trakt
add-on.

A key is like a password: never post one in a chat or in this repo. If you did,
make a new one on the same page and use that.

## Check it worked

- Tabs: For You, Discover, Movies, Series. YouTube, Live TV and Watchlist appear
  once their account, playlist or phone is linked.
- Play a movie: the best ready source starts by itself. If none is ready, the list
  opens.
- A TrueHD Atmos source shows Atmos on the soundbar, and a 24p film switches the
  TV to 24 Hz.

## The Options menu

The sliders icon in the top bar, or the Menu button:

- **Surprise me:** something you have not watched, from what you like.
- **Playback:** next episode, "Still watching?", skip intros.
- **Subtitles:** language and look.
- **Picture and sound:** HDR, film motion, button sounds.
- **Screen saver:** what it shows, when it starts, and how long it goes on.
  - **Your sources:** the views of Lune, Apple TV and Fire TV, a folder with videos or
    photos (USB or network), a link to a video, a live stream or a list.
  - **Look:** what stands in each corner (what you see, clock, weather, date, your own
    words, days to a date), the size, the letters and the brightness.
  - **Playing:** how long a view or photo stays, dark at night, and how much is played
    from the internet.
  - Left and right go to the view before and the next. Any other button ends it.
- **Accounts:** link and test your accounts again.
- **Phones:** link Lune on your phone, unlink a phone, or use another remote app.
- **System:** new episodes at start, Send log, the settings of Kodi, Exit.

The picture icon next to the sliders starts the screensaver.

While something plays, Menu opens the playback menu instead: Change source,
Subtitles, Audio, Stop after this episode, Sleep timer.

## If something is off

- **No sources:** Accounts > Sources (Stremio) again, and check that Torrentio in your
  Stremio account has your debrid key.
- **Nothing reaches Trakt:** Accounts > Trakt again. In trakt.tv > Settings >
  Connected Apps, remove apps you do not use.
- **No Atmos:** check the Xbox audio setting above, and on an LG TV set Digital
  Sound Out to Pass Through with eARC on.
- **Look or menu wrong:** restart Kodi once more. Lune puts itself back.
- **Anything else:** Options > System > **Send log** shows a short link to the log.
