<p align="center">
  <img src="docs/images/icon.png" width="96" alt="Lune icon, a full moon over dark hills">
</p>

<h1 align="center">Lune</h1>

<p align="center">
  A calm, fast Kodi build for Xbox, with an app for your phone.<br>
  Your Stremio sources, Trakt, subtitles and Live TV on one screen made for the couch.
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#the-phone-app">Phone app</a> ·
  <a href="docs/CONTROLS.md">Buttons</a> ·
  <a href="#questions">Questions</a>
</p>

![The For You page: the selected episode in large type above a row of cards](docs/images/foryou.jpg)

*Every title and poster in these pictures is invented.*

## Highlights

- **Press Play and it plays.** Lune picks the best source that is ready: 4K first, HDR10, Atmos, a sensible size.
- **One home page.** Continue Watching, this week's episodes, your Watchlist and what you watched last.
- **Search with every letter.** Results change as you type.
- **A phone app** for iPhone and Android: search, save to the TV's Watchlist, mark as watched, remote control.
- **Match**: swipe on the phone until you find something to watch, alone or together. It opens on the TV.
- **Who's that**: the phone shows the cast of what plays, and what you have seen them in.
- **The next episode follows by itself**, with Skip Intro and a note when there is a scene after the credits.
- **Your subtitles, your way.** The same language and look everywhere, on or off as you left them.
- **Easy on the eyes at night.** Black pages, large text, no white loading screens.

## Why

I wanted something as simple as Stremio on the Xbox under my TV, with HDR10 and Dolby Atmos.

Stremio has no Xbox app. Kodi does run on the Xbox and plays these files well, but out of the box it was slow, crowded and full of menus nobody else at home wanted to learn.

So Lune keeps Kodi as the engine and changes everything you see and touch:

- **It has to be fast.** Rows are kept on the Xbox and show at once, then refresh quietly.
- **It has to be readable from the couch**, at night, without squinting.
- **It has to need no explanation.** One clear thing to do on each screen, and the buttons that work are shown at the bottom.
- **It has to survive updates.** Lune changes other add-ons in small, checked steps. If an update breaks one step, only that step is left out.

## What it looks like

| | |
|---|---|
| ![Film page](docs/images/film.jpg) **A film**, with its cast below | ![Movies tab](docs/images/movies.jpg) **Movies** |
| ![Search](docs/images/search.jpg) **Search** | ![Player](docs/images/player.jpg) **Player** |
| ![Options](docs/images/options.jpg) **Options** | ![Accounts](docs/images/accounts.jpg) **Accounts**, linked once |

## What you need

- **An Xbox with Kodi 21 or newer**, free in the Microsoft Store. Lune is made and tested on a **Series X**. It should also work on the Series S, One, One S and One X, but I have not tried them.
- **A Stremio account** with the add-ons you use.
- **A debrid account** if your add-ons use one: Real-Debrid, TorBox, AllDebrid or Premiumize.
- Optional: a free Trakt account, a free MDBList key for IMDb and Rotten Tomatoes scores, and your own Live TV playlist.

Lune hosts no films, series or channels and comes with none. It plays what your own accounts give you, so what you watch and whether you may watch it is up to you.

## Install

It takes about 30 minutes, mostly waiting. The [full guide](docs/FIRST_RUN.md) goes screen by screen. In short:

1. In Kodi: Settings > System > Add-ons. Turn on **Unknown sources** and set **Update official add-ons from** to **Any repositories**.
2. Settings > File manager > **Add source**, and type this address with the slash at the end:
   ```
   https://koubry02.github.io/Lune/
   ```
3. Settings > Add-ons > **Install from zip file** and choose `repo.zip` there.
4. **Install from repository** > **Updates**. Install the parts one at a time, **Lune** last.
5. Restart Kodi twice. The setup then opens by itself and takes you through your accounts, one page each.

Does it stay at 0% or 77%? That is usually normal: see [If the install gets stuck](docs/FIRST_RUN.md#if-the-install-gets-stuck).

## The phone app

![Four screens of the phone app: For You, Match, what plays with its cast, and the remote](docs/images/lune.jpg)

A friend tells you about a series. Search it, tap the heart, and it is on the TV when you get home, even if the Xbox was off.

| Phone | How to get it |
|---|---|
| **iPhone** | Open [tv.koubry.eu.org](https://tv.koubry.eu.org) in Safari, then Share > **Add to Home Screen** |
| **Android** | Download [Lune.apk](https://github.com/koubry02/Lune/releases/latest/download/Lune.apk) and open it |

Then link it to the TV: **Options > Phones > Add a phone**, and scan the code. Up to eight phones.

What a phone and the TV say to each other is encrypted from end to end. The server in between passes it on and cannot read it. [How it works](phone/README.md).

## Buttons

A controller and a media remote do the same things.

| Button | While browsing | While watching |
|---|---|---|
| **A** | Open or play | Show the controls |
| **B** | Back | Close the controls, then stop |
| **X** | Add to or remove from the Watchlist | Subtitles |
| **Y** | Search | Skip Intro, Play Next, or what is playing |
| **Menu** | Options | Change source, audio, sleep timer |
| **View** | Home | Home, with the film in the corner |

[All buttons](docs/CONTROLS.md)

## Updates

**On the TV**, "Update ready" shows at the top right of Home. Press it when it suits you, then **Install now**. There is no restart, and nothing installs by itself or while you watch.

**On the phone**, the iPhone app is always the newest one. The Android app tells you when there is a new version and waits for your tap.

The other add-ons stay on the version you have, because a new version can undo what Lune changes. A weekly check on GitHub tries Lune against their newest versions.

## Questions

**Is anything of mine stored online?**
Your accounts and keys stay on the Xbox. The server for the phone app only holds sealed messages it cannot open, such as a heart waiting for the TV to come on.

**Does it show Dolby Vision?**
No. Kodi on the Xbox plays the HDR10 layer of those files. Lune skips files that only have Dolby Vision, because their colours come out wrong.

**Where is the YouTube tab?**
A tab shows once its account is linked. YouTube needs your own free Google keys. With YouTube Premium, the official YouTube app is simpler.

**A film does not start, or there are no sources.**
Open Options > Accounts > Sources (Stremio), and check that your add-ons are on. In Stremio, check that they have your debrid key.

**Something else is wrong.**
Options > System > **Send log** gives a short link to Kodi's log. Put it in a [new issue](https://github.com/koubry02/Lune/issues).

## Made with AI

Most of the code, tests and documents here were written by an AI assistant (Claude, by Anthropic). I decide what gets built and how it should look and feel, and I use it at home on my own TV and phones.

That means:

- Nobody has reviewed all of the code by hand. Read it before you rely on it, and use it at your own risk.
- It is checked by automatic tests and in a test copy of Kodi, then on one Xbox.
- The notes written for the assistant are kept in [docs/ai](docs/ai), apart from the documents for people.

## Change it or build on it

[Changing the build](docs/CHANGING_THE_BUILD.md) shows where the tabs, rows and settings are and how to publish your own version. The phone app has [its own page](phone/README.md). What comes next is in the [to-do list](TODO.md).

## Thanks

Lune started as a fork of [AANOTHERWORLD/KODI_PERSONAL](https://github.com/AANOTHERWORLD/KODI_PERSONAL) and stands on the work of others:

- [Kodi](https://kodi.tv)
- [Arctic Fuse 3](https://github.com/jurialmunkey/skin.arctic.fuse.3) and [TMDb Helper](https://github.com/jurialmunkey/plugin.video.themoviedb.helper), by jurialmunkey
- [Jacktook](https://github.com/Sam-Max/plugin.video.jacktook), by Sam-Max
- The views of the screen saver are by Jetson Creative and Robin Fourcade, given for screen savers through [Aerial](https://github.com/glouel/AerialCommunity)
- Its look, and the lists of the Apple TV and Fire TV views, come from the open project [Aerial Views](https://github.com/theothernt/AerialViews), by theothernt. Those videos belong to Apple and Amazon: none are in this repo, they play from their servers, and only when you switch them on
- Weather from [Open-Meteo](https://open-meteo.com)
- Letters: Figtree, Plus Jakarta Sans, Inter, IBM Plex Sans Arabic and Noto Sans Hebrew (Open Font License)
- [Stremio](https://www.stremio.com), [Trakt](https://trakt.tv), [TMDB](https://www.themoviedb.org) and [MDBList](https://mdblist.com)

Lune is a personal project. It is not made, approved or supported by any of them, nor by Microsoft. The add-ons made here are MIT licensed; everything they build on keeps its own licence.
