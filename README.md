# Lune

A Kodi build for **Xbox Series X**: one calm, fast screen for your
Stremio sources, Trakt, YouTube and Live TV, made to be read from the couch and
driven with a controller or a media remote. With an app for your phone.

![For You](docs/images/foryou.jpg)

*The titles and posters in these pictures are invented sample artwork.*

| | |
|---|---|
| ![Discover](docs/images/discover.jpg) **Discover** | ![Movies](docs/images/movies.jpg) **Movies** |
| ![Search](docs/images/search.jpg) **Search**, results with every letter | ![Player](docs/images/player.jpg) **Player** |
| ![Playback options](docs/images/options.jpg) **Playback options** | ![Accounts](docs/images/setup.jpg) **Accounts**, every account on one page |

Forked from [AANOTHERWORLD/KODI_PERSONAL](https://github.com/AANOTHERWORLD/KODI_PERSONAL).
It is a thin layer on top of Arctic Fuse 3, TMDb Helper and Jacktook. It hosts no
films, series or channels, and stores nothing secret: you sign in to your own
accounts on the Xbox, and they stay there.

## Install on the Xbox

Follow [docs/FIRST_RUN.md](docs/FIRST_RUN.md), about 30 minutes. In short:

1. Turn on **Unknown sources**, and set **Update official add-ons from** to
   **Any repositories**.
2. Add the source `https://koubry02.github.io/KODI_PERSONAL/` and install
   `repo.zip` from it.
3. Install the parts from the **Updates** repository, one at a time, **Lune** last.
4. Restart Kodi twice, then follow the setup page that opens.

If the install stays at 0%, see
[If the install gets stuck](docs/FIRST_RUN.md#if-the-install-gets-stuck).

## What you get

**Tabs**

| Tab | Rows |
|---|---|
| For You | Continue Watching (with the next episode of each series), This Week, Recently Watched, Watchlist, Popular right now |
| Watchlist | Series, Movies. Shows once a phone is linked |
| Discover | Surprise me, Trending Series, Trending Movies, Recommended Shows, Recommended Movies, Hidden Gems, Action, Sci-Fi, Comedy, Drama, Thriller |
| Movies | Trending, Sci-Fi, Top Rated, In cinemas, Coming soon |
| Series | Trending, Sci-Fi and Fantasy, Top Rated |
| YouTube | Your YouTube, once signed in (optional) |
| Live TV | Your own playlist and guide |

**Browsing**

- Rows are saved on the Xbox and drawn from there, then refreshed quietly.
- Search answers with every letter and suggests titles while you type.
- Release dates, and IMDb and Rotten Tomatoes scores (critics and audience).
- A title that is not out yet carries a tag, and says so before any search.

**Playing**

- Play starts the best ready source by itself: cached first, then 4K, a sensible
  size, HDR10, then Atmos. If nothing is ready, the list opens instead.
- **Choose source** (X on a card) or **Change source** (Menu while playing) to
  pick it yourself.
- Audio in English, or in the original language of the film or series.
- Subtitles in French, English and Arabic.
- The next episode is offered when the credits start and opens without leaving the player. A scene after the credits is announced.
- "Still watching?", skip intro, sleep timer, mini player.
- Subtitles stay on or off as you left them, always in your own style.
- Dolby Digital, Dolby Digital Plus and TrueHD (Atmos) go to the soundbar
  untouched, and the TV follows the film's frame rate.

**On your phone: Lune**

![Lune on the phone](docs/images/lune.jpg)

- Search a title and tap its heart: it is on the TV's Watchlist, at once or when the
  TV is switched on.
- Continue Watching and the Watchlist, also when the TV is off.
- A notification when a series you follow has a new episode.
- The same watch history: tick an episode or a film on the phone and the TV and Trakt have it.
- Start anything on the TV, pause, skip, change subtitles and audio, move around.
- iPhone: open `tv.koubry.eu.org` in Safari, Share, Add to Home Screen. Android: the
  app from the releases page, with lock screen buttons, a widget and a quick
  settings tile. The iPhone app is always the newest; the Android app says when there
  is a new version and waits for your tap.
- Link it on the TV: Options, Phones, Add a phone, then scan the code. Up to eight
  phones. How it is made and kept private: [phone/README.md](phone/README.md).

**Buttons:** the controller and a media remote do the same things, and a bar at
the bottom shows what each button does right now. Full list in
[docs/CONTROLS.md](docs/CONTROLS.md).

**YouTube:** the tab is optional and needs your own free Google keys. With YouTube
Premium, the official YouTube app on the Xbox is simpler.

## Updates

When there is a new version, **Update ready** shows at the top right of Home.
Press it, then **Install now**: the moon says where it is, and Home comes back
with the new version. No restart. Nothing installs by itself.

Every other add-on stays on the version you have until you update it (Add-ons >
My add-ons), because a new version can undo changes this build makes. If one does
change, the build checks each of its edits first and leaves out only the ones that
no longer fit. A weekly check on GitHub also tries the build against the newest
versions. The switch is in Setup's own settings, General.

## Changing the build

Edit once, push once, and every device follows.

1. Edit under `src/service.kodipersonal.setup/`:

   | What | Where |
   |---|---|
   | Tabs and rows | `resources/config/lists.json` |
   | Subtitle languages | `resources/config/subtitle_settings.json` |
   | Audio and refresh rate | `resources/config/playback_settings.json` (profile `xbox`) |
   | Source defaults | `resources/config/jacktook_settings.json` |
   | Skin changes | `resources/skinpatches/` |

2. Raise the `version` in that add-on's `addon.xml` (and `SERVICE_VERSION` in
   `service.py`), and add a line to `<news>`.
3. Run the generators and the checker (Python 3):
   ```
   python3 _tools/generate_menu.py
   python3 _tools/generate_repo.py
   python3 _tools/check_updates.py
   python3 _tools/check_published_edits.py
   ```
4. Commit and push to `main`.

A docs-only change needs no new version. Decisions, open items and working rules
are in [TODO.md](TODO.md).

## Troubleshooting

- **The source looks empty in Kodi:** the address needs the slash at the end.
  Remove it and add it again, or restart Kodi.
- **"Version could not be satisfied":** set **Update official add-ons from** to
  **Any repositories**.
- **The look or the menu did not change after an update:** restart Kodi once more.
- **Something else:** Options (Menu button) > **Send log** gives a short link to
  the log. The build's own log is `addon_data/service.kodipersonal.setup/kodipersonal.log`.
