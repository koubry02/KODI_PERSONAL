# TODO: Kodi on Xbox, the approved design and how to build it

This file is the hand-off for whoever continues this work, human or AI. It
describes the project, every decision the owner has made, the approved design,
and a detailed checklist. Read it top to bottom before changing anything.

Repo convention: no em dashes in docs, messages or UI strings.

---

## 1. What this project is

A self-updating personal Kodi build for an **Xbox Series X** (Kodi 21 or 22,
UWP). The goal is a Stremio-like experience on the Xbox: open a movie or series,
press Play, and it plays from the owner's debrid service, with Trakt history,
subtitles, YouTube and Live TV, all in one calm, minimal UI driven by the Xbox
controller.

- Repo: https://github.com/koubry02/Lune (public, fork of
  AANOTHERWORLD/KODI_PERSONAL).
- Kodi source URL on the Xbox: `https://koubry02.github.io/Lune/`.
- Stack: Arctic Fuse 3 (AF3) skin, TMDb Helper (metadata, lists, players),
  Trakt (one shared account, also linked to Stremio), Jacktook (source layer,
  runs Stremio add-ons such as Torrentio with debrid). Only when wanted: the
  YouTube add-on (anxdpanic), SponsorBlock, PVR IPTV Simple. Subtitles (`subs.py`),
  weather (`weather.py`, open-meteo.com) and the screen saver (`screensaver.py`,
  `aerials.py`) are Lune's own; a4kSubtitles and weather.openmeteo are removed
  from a TV that had them (`retire_addons`).
- How it works: `repository.aanotherworld` aggregates upstream repos plus this
  repo's own zips. `service.kodipersonal.setup` is a self-healing service that
  runs on every Kodi start and hourly. It asserts settings, deploys the menu,
  patches AF3 files it owns, installs TMDb Helper players, builds the splash and
  so on. Everything is idempotent: read first, write only when different.

The approved design is **`docs/design/kodi_xbox_screens.pdf`** (47 pages). The
scripts that drew it are in `_tools/design/` (see the README there). When this
file and the PDF disagree, the latest owner message wins, then this file, then
the PDF.

---

## 2. State of `main` right now

- Service `service.kodipersonal.setup` **1.0.80**, repository add-on **2.0.3**,
  `resource.images.arctic.splash` stand-in **9.0.0** (empty, so the skin does not
  download a 78 MB pack).
- Tested against Arctic Fuse 3 3.8.7, SkinVariables 2.3.24, TMDb Helper 6.22.9 and
  Jacktook 1.24.0 (`python3 _tools/check_updates.py`, weekly on GitHub).
- The owner's Xbox runs **Kodi 21.2, Python 3.8.15** since the reinstall of 2026-12-22 (it ran
  22.0-RC2 before). Check every Python line against 3.8 (`_tools/stub`, run with 3.8). Kodi on the
  Xbox also refuses `ctypes`, `os.fsync`, `platform.*` (it starts a program) and `Path.resolve()`.
- What it does for the user: `README.md`. Each version: `<news>` in the service's
  `addon.xml`.
- How it holds together:
  - every start runs a quick pass; a full pass runs after an update or once a week;
  - skin changes are JSON files in `resources/skinpatches/`, applied in name order.
    A `group` goes in whole or not at all, so an update can only cost the page it
    broke;
  - rows are saved on disk and drawn by `rowdraw.py`, then refreshed when idle;
  - search asks the public catalogue Stremio uses (`quicksearch.py`);
  - nothing updates by itself: Lune only from "Update ready" on Home, the others stay
    on their version (owner decisions);
  - the word at the top right of Home (`updates.py`, `update_page.py`) says when there is an update;
    its page reads `<news>`, so keep the lines as `- Title: more`;
  - Lune, the phone app: `phone/` (app, relay, Android) and `phone.py`, `hearts.py`, `phoneseal.py`,
    `wsline.py`, `qr.py` on the TV. The relay runs on the owner's Cloudflare at `tv.koubry.eu.org`
    (Worker `lune`). `phone/README.md` says how it is kept private. Tests: `phone/test/`;
  - `filefacts.py` reads the start of the playing file: Atmos, chapters, kinds of subtitles.

### Open now

- [ ] Fresh install on the Xbox (owner, 2026-12-22): **Setup** stayed at 0% for 10
      minutes. Likely the skin unpacking (4,468 files): Kodi's list does not move
      during that step, so Setup shows 0% and Arctic Fuse 3 shows 77%. The guide
      says so and installs the parts one at a time. Waiting for the owner to
      confirm that it finishes, and how long it takes.
- [ ] Owner's check of 1.0.40 to 1.0.80 on the real Xbox: startup, speed, search,
      top corner, ratings with an MDBList key.
- [ ] Owner's check of 1.0.58 with real files: the Atmos name, credits of a show (TheIntroDB, chapters, or
      learned from the show's other episodes), scenes after the credits, styled subtitles.
- [ ] Lune on real phones (owner's iPhone and Galaxy, his wife's iPhone): feel, linking, hearts, remote,
      Android's lock screen, widget and tile. Volume: the only way is Microsoft's own service (xccs.xboxlive.com, command Audio/Volume),
      with a sign-in through an app registered in Azure. Since 2025 that needs an Azure
      sign-up (often a card), which only the owner can do. Waiting for his choice.
- [x] Repo renamed to `koubry02/Lune` on 2026-12-29, all addresses changed (TV 1.0.63, repository 2.0.3, app 1.14). The TV uses
      `raw.../Lune/refs/heads/main/`: the short form had an old "not found" stuck in one GitHub cache. Never make a new KODI_PERSONAL repo.
- [x] His name on all past commits of `main` (2026-12-29). Old branches and tags still have the old ones.
- Plans and what is next: [TODO.md](../../TODO.md), the live list. Keep it there, in plain words.
  Where the fixed choices of section 5 live: `kp_source_rules.py` (`SIZE_RULES`, order), `config/playback_settings.json`
  (profile `xbox`), `tickers.py` (languages), `config/phone.json`, `updates.py`, `phone/relay/`, `Updater.java` (addresses).
- [ ] YouTube tab: the owner has YouTube Premium and uses the official app. Ask
      before removing the tab.

Replaced by later decisions: chapters in the player (removed), "Search movies" and
"Search series" (Y searches everything, with suggestions), gear icon (now sliders),
the OMDb key (MDBList first), `splash/logo.png` (Kodi's own logo).

---

## 3. Owner decisions and constraints (do not revisit without asking)

Product:
- Layout is **Cinema**: black background with a soft glow in the hue of the
  selected poster; selected title large on the left; one row of cards at the
  bottom. Same layout on every tab.
- Tab order: **For You, Discover, Movies, Series, YouTube, Live TV**. For You is
  the first and home tab. Minimal and breathy: at most three rows per tab.
- Button bar: the **"alternative" style**: no pill, just coloured A/B/X/Y
  circles and labels, hidden after 8 s idle, and it **changes with context**
  (background play, Live TV, Surprise me, player).
- Top bar order on the right: **now-playing pill (only when something plays),
  search, Aerial, divider, clock, weather icon and temperature**.
- Subtitles: French and English in the UI (subtitle panel offers French,
  English, French + English, Off). **Arabic stays in the a4kSubtitles search
  languages** (owner, 2026-11-29: "Leave arabic its ok"). No Arabic genre chip.
- **No profiles.**
- Do **not** show "No ads" or SponsorBlock anywhere in the UI. They run
  silently in the background.
- Live TV follows **TiviMate** design and features.
- YouTube gets all features: Home, Subscriptions, Watch Later, Playlists,
  History, Liked, Channels, Search, autoplay, Listen mode.
- Auto next episode and YouTube autoplay each have their **own on/off switch**.
- Source auto-pick follows the owner's rules (Section 5, Play). Seeds are shown
  in the source list and used as the second tie-breaker.

UI rules (owner, 2026-11-29):
- **No branding.** Nothing on screen names an add-on, a tool or the build:
  no Jacktook, TMDb Helper, a4kSubtitles, Arctic Fuse, IPTV Simple,
  SkinVariables, KODI_PERSONAL, version numbers or add-on logos. Use plain
  words: Sources, Ratings, Subtitles, Live TV, Setup, Options. Names of
  accounts the user signs in to (Real-Debrid, TorBox, Trakt, Stremio, YouTube,
  OMDb) stay, because the user must know which account a code is for.
  Technical names may appear only in logs and in the Xbox check report.
- **Every interaction is smart and well thought out:** one clear thing to do
  per screen, sensible defaults, no dead ends, B always gets out, no duplicate
  prompts (one next-episode countdown, one "Still watching?").
- **Top bar right side:** now-playing pill (only while something plays),
  Search, Aerial, **Settings** (sliders icon, opens Options: accounts and setup, playback
  switches, source rules, phone remote, Kodi settings), divider, clock, weather.

Hard limits and facts:
- Do not add or commit the Microsoft/Xbox logo, or real posters and stills.
- Never commit secrets (debrid tokens, Trakt tokens, OMDb key, API keys). They
  are entered on the Xbox and stay there.
- Kodi on Xbox **pauses when you go to the Xbox Home screen** and resumes when
  you come back. Background play therefore exists only inside Kodi.
- Kodi on Xbox plays the **HDR10 layer** of Dolby Vision files. Dolby
  Vision-only files (profile 5, no HDR10 fallback) show wrong colours, so the
  rules skip them. Show "HDR10", never "Dolby Vision", in the UI.
- Owner preferences for messages: direct and concise, no filler, no em dashes.

---

## 4. Working practices for this repo

- Branch per feature, open a PR, the owner merges. Push straight to `main` only
  when the owner asks.
- GitHub: GraphQL is blocked in this environment, so `gh pr create` fails. Use
  REST:
  `gh api repos/koubry02/KODI_PERSONAL/pulls -f title=... -f head=BRANCH -f base=main -F body=@body.md`.
  The Pages API is blocked too; Pages already serves `main`.
- Release flow for any change to a shipped add-on:
  1. bump the add-on version in its `addon.xml` and add a `<news>` entry;
  2. `python3 _tools/generate_menu.py` if menu or lists changed;
  3. delete `__pycache__` folders under `src/` (stub runs create them and the
     generator would zip them), then `python3 _tools/generate_repo.py`;
  4. `git checkout` the font and splash zips if they changed without a source
     change (the generator re-zips them and creates byte churn);
  5. commit, push, PR.
- Version floors in the service `addon.xml` imports are `0.0.1`
  (presence only) so no pin can be unsatisfiable.
- Upstream sources aggregated by the repository add-on: koubry02 raw zips;
  jurialmunkey repo (nexus, omega); Sam-Max Jacktook
  (`https://raw.githubusercontent.com/Sam-Max/repository.jacktook/master/repo/zips/`);
  a4kSubtitles (verbatim dir block).
- Xbox install gotchas already solved (keep in `docs/FIRST_RUN.md`):
  SkinVariables needs "Update official add-ons from: Any repositories";
  install stuck means install dependencies one by one; the "Keep skin?" dialog
  needs Right then A; skip AF3's own setup wizard.
- Testing: `_tools/check.py` (all quick checks), `_tools/testkodi/box.py` (a real Kodi),
  `phone/test/run.sh` (the app). Publishing: `_tools/release.sh`. Each has a README.
- Commits are by the owner, without a co-author line (his wish).

---

## 5. Checklist

Legend: `[ ]` to do, `[x]` done, `[?]` needs a feasibility test on the Xbox
first. Each item says where the work goes and how to know it is done. Page
numbers refer to `docs/design/kodi_xbox_screens.pdf`.

### Phase 0: housekeeping

- [x] Approved design PDF and its generator scripts committed
      (`docs/design/`, `_tools/design/`).
- [x] Offline stub harness committed (`_tools/stub/`).
- [x] Arabic decision: keep Arabic in the a4kSubtitles search languages (no
      change to `subtitle_settings.json`).
- [x] Controls decided and documented in `docs/CONTROLS.md` (controller and
      media remote, every context).
- [x] Startup logo: Kodi's own, still, with a turning circle bottom right (owner, 2026-12-22). `splash/logo.png` is no longer used.

### Phase 1: feasibility tests on the Xbox (do these first, they decide scope)

- [x] Diagnostic shipped in service 1.0.6 (`resources/lib/diagnostics.py`,
      branch `xbox-check`): one-off report (Kodi, PIL, add-on versions) shown
      on the Xbox profile, then an optional 3 minute button test (temporary
      keymap `special://profile/keymaps/kodipersonal_keytest.xml` that names
      each remote button, including long presses). Re-run from the service
      settings. The report is also saved to the service profile as
      `xbox_check.txt` and logged. Waiting for the owner's results; record them
      below and update `docs/CONTROLS.md`. The owner has ordered the media remote
      (not arrived yet on 2026-11-29): first run is controller only; ask for a
      second run with the remote when it arrives. Until then, remote-only
      mappings in `docs/CONTROLS.md` stay as planned but unconfirmed.

- [x] Poster colour for the glow (PIL confirmed on the Xbox). TMDb Helper's colour extraction needs PIL.
      Kodi Omega's win10-x64 (Xbox) build dependencies include
      `pillow-6.2.1-win10-x64` (`project/BuildDependencies/scripts/0_package.target-win10-x64.list`),
      so it should be available; the Xbox check confirms it. Test whether
      `TMDbHelper.ListItem.*Color*` properties fill on Xbox. Fallback: glow
      colour by genre (map in a JSON: sci-fi blue, drama amber, and so on).
- [?] Skip intro: pick an approach (remembered intro end per show, stored by the
      service, or chapters). Drop it if unreliable.
- [?] Dual subtitles (French + English at once) on Xbox. Kodi shows one subtitle
      stream; the usual trick is merging two SRTs into one ASS with two styles.
      Drop it if unreliable.
- [?] Dolby Vision-only detection from release names (titles with DV and no
      HDR/HDR10 tag) is good enough for the "skip DV-only" rule.
- [x] YouTube search filters: add-on 7.4 passes `publishedAfter` and
      `videoDuration` (short under 4 min, medium 4 to 20 min, long over 20 min)
      through search URLs. Chips: Any time, This week, 4 to 20 min, Over 20 min.
- [?] The screensaver running for a long time keeps the Xbox and TV awake.
- [x] LB/RB: impossible. Kodi for Xbox maps the controller to remote buttons
      and drops bumpers, triggers and stick clicks (RemoteControlXbox.cpp).
      Channel up/down on the remote scroll rows instead; tabs are reached by
      pressing up.
- [x] Long press: impossible on Xbox (remote keymaps have no `mod`; Xbox button
      events skip Kodi's long-press handling). "Hold B to stop" became "View =
      Stop while something plays in the background" and a Stop button in the
      player controls. Design and `docs/CONTROLS.md` updated.
- [~] Key test on the Xbox (controller and media remote): which buttons
      arrive and under which name. First run (2026-11-29, controller): the
      keymap test confused the owner (buttons also acted on the screen, B could
      not go back). Replaced in 1.0.9 by a dedicated page
      (`resources/lib/buttontest.py`) that asks for one button at a time; tap B
      three times to close. Results go to the log and `xbox_check.txt`.
- [x] (confirmed by test 1.0.10: all 16 buttons arrive as joystick.*; layout in docs/CONTROLS.md) Controller input path on Kodi 22: during the 1.0.9 test, Y arrived as
      action FullScreen with no remote code, which matches Kodi's default
      game-controller keymap (`joystick.xml`, profile game.controller.default:
      Y FullScreen, View ActivateWindow(Home), Menu PlayerControls, LB/RB and
      triggers ScrollUp/ScrollDown). So Kodi 22 on Xbox likely reads the
      controller as a **joystick**, not as remote buttons. Then
      `resources/config/keymap.xml` (remote sections only) does not apply to the
      controller, and LB/RB/triggers may work. Test 1.0.10 maps every joystick
      and remote button to NotifyAll so each reports its own name. Next: add a
      `<joystick profile="game.controller.default">` section to keymap.xml from
      the results, and update docs/CONTROLS.md (LB/RB may become available).
      Done in service 1.0.11: joystick sections in keymap.xml, LB/RB tab
      switching in keys.py (menu order from slots.json).
- [x] Xbox check results (2026-11-29): Kodi 22.0-RC2 (21.90.902), UWP, Python
      3.14.10; PIL available (script.module.pil 5.1.0), so the poster-colour
      glow can use real poster colours. AF3 3.5.12, TMDb Helper 6.22.7, Trakt
      module 1.3.6, Jacktook 1.22.0, YouTube 7.4.4, IPTV Simple 22.6.5,
      Aerial 3.0.3, a4kSubtitles 3.26.1. **The Xbox runs Kodi 22 (Piers)**:
      check every Kodi-version assumption (keymaps, window names, PVR instance
      settings) against Kodi 22, not 21. Shipped as a 2-minute test mode that shows a
      notification per button (see Phase 1 diagnostic).
- [?] Kore pairing by QR code. If Kore cannot scan a QR, show IP and port with
      steps instead (or suggest Yatse).

### Phase 1b: setup wizard (owner request, 2026-11-29)

Spec: `docs/SETUP_WIZARD.md`. One setup page that links and tests everything,
replacing Arctic Fuse 3's own setup wizard.

- [x] Stop the AF3 wizard: `Skin.Reset(SetupWizard.Pending)`, close window
      11130 if it opens.
- [x] (service 1.0.8; select-dialog look for now, custom window later) Setup page (`resources/lib/setup_wizard.py`): Sources (Stremio), Debrid, Trakt, Ratings
      (OMDb), YouTube, Live TV, Subtitles, Test everything, Done. Each step runs
      the add-on's own flow, then tests it.
- [x] Opens once on first start (`setup_done`), from Menu (Options) and from the
      service settings.
- [x] `docs/FIRST_RUN.md` and `docs/FIRST_RUN_CARD.md`: replace the manual
      sign-in steps with "follow the setup page".

### Phase 1c: faster startup (owner request, 2026-11-29)

Cut what the build does not need so Kodi reaches a usable For You quickly.
Measure before and after; remove only what nothing in the design uses.

- [x] (1.0.15; baseline still needed from the owner's log) Measure: the service logs how long each startup step takes, and the time
      from Kodi start (first log line) to Home ready and to the service idle
      loop. Get a baseline from the owner's Xbox log (Kodi Logfile Uploader).
- [x] (1.0.39, `full_pass_due`: version fingerprint, weekly full pass) Service: at startup do only cheap, read-first asserts; move heavy work
      (dependency check, texture prune, menu redeploy, splash rebuild, AF3
      patches) to after Home is idle or to the hourly pass, and skip it when the
      inputs did not change (hashes or version stamps).
- [~] (1.0.15 logs the inventory once per version as 'Add-on inventory:') Add-ons: list everything installed (service log), then disable or
      uninstall what the design never uses: the official Trakt script (already
      disabled), OpenWizard (disabled), unused PVR clients, weather providers
      other than Open-Meteo, visualisations, unused resource packs and leftover
      script modules. Keep a list in this file of what was removed and why.
- [x] (1.0.15) Kodi settings: no music or video library scan on startup, no UPnP or
      AirPlay, EPG and PVR loading in the background; keep the web server and
      Zeroconf only if the phone remote (Kore) needs them.
- [ ] Arctic Fuse 3: fewer widgets loaded at start (For You first, other tabs
      load when opened), no SkinVariables rebuild on every start, no background
      slideshow or extra artwork fetching the design does not show.
- [ ] TMDb Helper, Jacktook, YouTube: no startup refreshes the user does not
      see (widget preloads, Stremio add-on list refresh, update checks); ratings
      and reviews fetched for the focused item only.
- [ ] Target and result: write the before and after times here.

### Phase 1d: plain words and one flow per job (owner, 2026-11-29)

- [ ] Our own text: setup page, notifications, test pages, settings labels,
      add-on names (service "Setup", repository "Updates"): no add-on or build
      names (see UI rules in section 3).
- [x] (service 1.0.18, `apply_branding`) Third-party screens: text swaps,
      re-applied after updates, skipped when the text changed upstream.
      Jacktook: notification heading "Playback" with a plain info icon (was
      the add-on name and logo), the search progress line, the scraper
      dialog heading, and its logo/fanart fallback images replaced with blank
      and dark ones (loading screen, source list). TMDb Helper: the "finding
      players" progress dialog shown on every play, library and window
      notifications, maintenance messages. AF3: "arctic.fuse v..." footer and
      search fallback, and "Kodi .. AF3 v.." labels in settings and dialogs.
      YouTube notifications say "YouTube" (an account name, allowed).
      Left as is, not seen in normal use: Jacktook's own settings texts and
      root menu (donation prompt only shows there), its self-updater dialogs
      (updates come from the repo), TMDb Helper's player chooser (one player
      is installed, so it never opens), skin ids on AF3's internal backup
      settings page. Check on the Xbox for anything missed.
- [x] (service 1.0.17) One next-episode flow: Jacktook owns the next episode
      of the same show (its card, countdown, "Still watching?"). autoplay.py
      now only plays the next show in Up Next when a show is caught up, never
      when an aired next episode exists (even if its card was cancelled), and
      stands down when it cannot tell. It uses Jacktook's countdown length,
      limit and in-a-row counter (Home property
      `jacktook_consecutive_autoplays`), so there is one prompt. It is on only
      while Jacktook's `playnext_dialog_enabled` is on (one Auto next switch).
      The "next show" part stays off by default (`autoplay_enabled`); its own
      countdown and limit settings were removed. Owner to decide if it should
      be on.
- [x] (service 1.0.14) Settings button in the top bar: AF3's power button now
      shows a gear and opens the Options menu (Setup, Aerial, Settings, Exit),
      also on the Menu button. B on the tab bar no longer opens the side menu
      (goes to For You), Up on the tab bar does nothing.

### Phase 2: shared chrome (top bar, button bar, layout tokens)

Done in 1.0.28 to 1.0.29 (owner asked for the whole design in one pass, tested
on the Xbox at the end):
- Our own screens share one look: `resources/lib/ui.py` with windows generated
  from design tokens by `_tools/ui/build_windows.py` (Setup, Options, playback
  menu side panel, Surprise me card). Press glow on every handled button.
- Smart button bar (hints.py): A says Play / Open / Watch, B hidden where it does
  nothing, follows focus 4x a second, Y/View/Menu glow when pressed.
- Cinema layout from AF3's own Simple mode (lists.json `mode` per tab): For You,
  Discover, Movies, Series; the row names act as the chip menu. YouTube stays
  Standard. Search icon in the top bar (AF3's own). Live TV hub: square logos,
  no recordings/music/picture/game. Player controls show title and time.
- 1.0.34 alignment pass (owner photos): top bar always shown, dimmed outside the
  tabs (own KP.InRows flag), one info block under the bar (meta + plot, no extra
  line, no NFO flag, year not date, no stars), brighter poster glow with a warm
  default, no TMDB Next page card, no red unaired labels, one button bar only
  (ghost labels), Live TV empty hint. Skin edits that supersede earlier ones keep
  the earlier marker so nothing re-applies.
- Still AF3 stock: details page layout, source list (Jacktook), Live TV guide
  look, YouTube listen/screen-off modes, Your year. Check photos first.

All AF3 changes are applied by the service as patches to files it owns, with a
marker comment and a backup, re-applied after AF3 updates (see
`patch_af3_loading_screen()` and `heal_menu_after_skin_update()` for the
pattern). Design pages: 2 (top bar), 3 (controls), every page for the button bar.

- [ ] Top bar (page 2):
  - tabs at 29 px, current tab underlined; tab under focus becomes a white pill;
  - right cluster: now-playing pill (only while something plays), search icon,
    Aerial icon, Settings icon, thin divider, clock, moon or sun icon,
    temperature;
  - soft dark fade behind the bar.
  Done when every hub window shows the same bar and the focus states match page 2.
- [x] Keymap `special://profile/keymaps/kodipersonal.xml` written by the
      service from `docs/CONTROLS.md`, `<remote>` sections only; state-dependent
      buttons go through `NotifyAll(service.kodipersonal.setup,key.<name>)`.
- [x] (default and background-play sets, service 1.0.7; Live TV, guide and
      Surprise me sets still to do) Button bar without pill in `resources/lib/hints.py`: remove the bar caps,
      keep glyphs plus labels, centred, 32 px glyphs. Add context sets:
      default (A Select, B Back, X Options, Y Search); background play (adds Y Now
      playing, View Stop); Live TV (Y Last channel, guide: X Remind me,
      Y Now); Surprise me (Y Another one); player (no bar).
- [ ] Cinema layout tokens: hero title 84 px, meta 29 px, plot 27 px, one row of
      cards, "Below:" peek line, glow background. Apply to For You, Discover,
      Movies, Series, YouTube.
- [x] (1.0.23, tickers.PosterGlow + skinpatches/40_poster_glow.json) Poster-hue glow from Kodi's cached poster (PIL), no download.

### Phase 3: Browse (pages 5 to 16)

- [x] (service 1.0.12; This Week is a row for now, the by-day look comes with the Cinema layout) For You first and home. Rows: Continue Watching, This week (Trakt
      calendar, by day), Up Next, Watchlist. Remove the other rows from
      `lists.json`.
- [x] (1.0.20, `tickers.NewEpisodesNotice`, once a day, 15 s after Home) New episode notice when Kodi starts (Trakt calendar, shows the user
      follows, aired since last start). One small toast, top right.
- [ ] Aerial button in the top bar: `ActivateScreensaver`. Tooltip "Start Aerial
      now". Aerial does not start by itself while something plays.
- [~] (1.0.23: genre rows Action, Sci-Fi, Comedy, Drama, Thriller on Discover; real chips need the skin seen) Discover: genre chips (For you, Action, Sci-Fi, Drama, Comedy, Thriller,
      Animation, Documentary, French cinema, Surprise me). French cinema means
      original language French. Rows under a genre sort by IMDb and can hide
      watched. Below: Because you watched X, Trending, New this week, Hidden
      gems (IMDb 7.5+, few votes).
- [~] (1.0.21, `resources/lib/surprise.py`, Options menu) Surprise me: movie or series, unwatched, 7+, card with Play / Another one / Close. Still to do: from the Discover tab, current genre. Was: random unwatched title, IMDb 7+, current genre; card with
      Play, Another one (Y), Trailer.
- [x] (1.0.12) Movies: Trending, Sci-Fi, Top Rated. Series: Trending, Sci-Fi and
      Fantasy, Top Rated.
- [~] (1.0.21, skin_settings customrating: IMDb, Rotten Tomatoes, Metacritic/Trakt; needs the OMDb key from Setup) Rating badges on heroes and IMDb score on every poster: OMDb (IMDb,
      Rotten Tomatoes critics and audience, Metacritic) via TMDb Helper's
      `omdb_apikey`; Trakt rating. The OMDb key is entered on the Xbox
      (first-run card), never committed.
- [ ] Most liked review under the selected title while browsing: TMDb Helper
      Trakt comments, sorted by likes, limit 1, in a hidden list keyed on the
      focused item. One line: likes, user, quote.
- [ ] Details page: muted trailer in the background after a short delay (AF3
      has trailer support via TMDb Helper `info=videos`); badges; Play, Trailer,
      Watchlist, Rate; three top reviews; below: Trailers and teasers, Cast,
      More like this, Collection.
- [~] (1.0.23: AF3's reviews row on the details page is back on) Reviews page: Most liked, Newest, Highest rated, Critics (TMDb); spoilers
      hidden until A.
- [ ] Actor page: photo, facts, filmography sorted by IMDb with Best rated,
      Newest, Movies, Series, Not watched chips.

### Phase 4: Play (pages 18 to 27)

- [ ] First-run card: link debrid with QR and device code (Real-Debrid, TorBox,
      AllDebrid, Premiumize) using Jacktook's own auth actions. Login stays on
      the Xbox. Also asks for the OMDb key.
- [ ] Source rules (Options > Sources), page 19. Map to Jacktook settings where
      they exist and add a small ranking step where they do not:
  - Quality 4K first, then 1080p: `auto_play_quality`, fallback to the next quality.
  - Picture HDR10 first, skip DV-only: `hdr10_enabled`, `hdr_enabled`,
    `dolby_vision_enabled` plus build ranking.
  - Sound Atmos/TrueHD, then DTS-HD, then DD: build ranking (Jacktook has no
    audio ranking).
  - Cached only (owner rule, 2026-11-29): a cached source always beats an
    uncached one, before quality (a cached 1080p wins over an uncached 4K).
    Auto-play only ever starts a cached source; when none is cached the
    source list opens instead, uncached ones shown last and marked.
    Cached = Jacktook's debrid check, or the Stremio add-on's marker
    ([RD+], [TB+], the lightning sign); "[RD download]" counts as uncached.
    Also `show_uncached = false`.
  - Size by type: 4K movies 15 to 80 GB, 1080p movies 4 to 20 GB, episodes 1 to
    15 GB. Jacktook has one global `minimum_size`/`maximum_size`; per-type
    ranges are build-added.
  - Tie-break: bigger file first, then more seeds.
  - Skip CAM and screeners: `cam_screener_enabled = false`.
  - Same release for the next episode: Jacktook `preferred_group`.
  - Services: Real-Debrid, then TorBox as backup.
  - Debrid expiry warning a week before: `debrid_expiration_enabled`,
    `debrid_expiration_threshold = 7`.
  Applied in 1.0.8: `cam_screener_enabled = false`, debrid expiry 7 days.
  Applied in 1.0.16: the ranking (`resources/lib/kp_source_rules.py`, order:
  usable, cached, 4K, same release group, size by type, HDR10, Atmos/TrueHD,
  Real-Debrid then TorBox, bigger, seeds) patched into Jacktook
  (`patch_jacktook_source_rules`: `lib/search.py` final list and auto_play,
  `lib/utils/player/utils.py` next-episode autoscrape). `auto_play` is on
  only while the patch is in place; auto-play starts only usable cached
  sources, otherwise the list opens. The playing file name is kept in Home
  property `kodipersonal.playing_release` for the same-group rule.
  Verified against Jacktook 1.22.0's unit tests (same results as stock).
  Change source: Menu while watching (service 1.0.19, `resources/lib/player_menu.py`)
  opens Jacktook's source list for what is playing (force_select).
  Still to do: DTS-HD/DD sound tiers.
  Superseded (1.0.16): `auto_play` stayed false until Change source and the ranking existed
  and are tested (Stremio/Torrentio results with `show_uncached = false`
  must be checked first, or sources may disappear).
  The build ranking is a patch to Jacktook's auto-play selection
  (`lib/search.py`, `auto_play()` picks `quality_matches[0]`). Re-apply it
  after Jacktook updates, with a marker and a version check, exactly like the
  AF3 patches. If Jacktook changes that function, skip the patch and log it.
- [ ] "Getting it ready" loading screen and "Choose a source" list restyled to
      match (pages 20, 21): badges, release type, seeds, size, Ready; Ready
      now, 4K, 1080p, All chips. These are Jacktook windows
      (`resources/skins/Default/1080i/`), patched by the service.
- [ ] When nothing is ready: offer 1080p or "show all sources", never a bare
      error.
- [ ] Player OSD (page 22): nothing on screen while watching; A shows title,
      episode, chapter progress, time and "Ends at", badges for what is really
      playing (4K, HDR10, Atmos), buttons Pause, Subtitles, Audio, Change
      source, Next episode, Stop. Left/right seek 10 s, up/down bigger steps.
      No seek thumbnails.
- [~] (1.0.23, Options > Playback: French, English, Original, Off + auto find; French + English together is not possible in Kodi) Subtitles panel (page 23): French, English, French + English, Off;
      Remember for this show (per-show language memory kept by the service);
      Subtitle timing; Find more subtitles; Stop after this episode; Sleep timer.
- [x] (1.0.23, skinpatches/20_pause_screen.json) Pause screen (page 24): dims after a few seconds; title, episode plot, time
      left, ends at, clock and weather.
- [x] (1.0.23) Skip intro button (page 25): Jacktook's skip intro on by default; auto-skip in Options > Playback.
- [ ] Subtitle nudge bubble (page 26): left/right shift by 0.5 s while the
      subtitle panel is open; dual subtitles per Phase 1.
- [x] (settings in service 1.0.8; dialog restyle still to do) Auto next episode (page 27) via Jacktook: `playnext_dialog_enabled`,
      `playnext_auto_timeout = 10`, `playnext_threshold = 3` (Still watching?),
      `autoscrape_next_episode = true` (source ready early). Restyle its dialog
      to the card on page 27.
- [ ] In full-screen playback (player and Live TV): B stops (place saved), View
      shrinks to the mini player (Phase 5). Owner's choice.

### Phase 5: background play (pages 28 to 30, 34 to 37)

Kodi keeps playing when you leave full screen; this phase makes it visible and
controllable. Nothing plays once the user leaves Kodi for the Xbox Home screen.

- [~] (1.0.22, `resources/skinpatches/10_mini_player.json` via the skin patch engine `resources/lib/skinpatch.py`: new skin edits are JSON files) Mini player, not focusable yet (Y/View control it): AF3 VideoWindow in the empty top-right area of hub windows
      while `Player.HasVideo` and not full screen. Title and "Ends at" under it.
      Focusable (move up to it): Full screen, Pause, Stop.
- [x] (1.0.20, `tickers.PauseWhenMinimised`, off by default) Switch: "Pause movies and series when minimised" (YouTube and Live TV
      always keep playing).
- [ ] Button bar switches to the background-play set (Y Now playing, View
      Stop). View stops playback from any hub; a toast confirms ("Stopped.
      Glass Coast is in Continue Watching, at 47:10.") and the bar returns to
      normal.
- [~] (1.0.19, playback menu) Sleep timer (15/30/60/90 min, Kodi alarm that
      stops playback, so background play too) and Stop after this episode (closes
      the next-episode card when it opens). Still to do: in the subtitles panel too.
- [x] (1.0.23, skinpatches/30_now_playing.json) Now playing in the top bar for audio-only playback (title before the clock).

### Phase 6: YouTube (pages 32 to 38)

- [ ] YouTube tab rows: Home (recommendations), Subscriptions, Watch Later,
      Playlists, History, Liked, Channels. Paths in `lists.json` use the 7.x
      add-on routes (`special/recommendations/`, `special/my_subscriptions/`,
      `kodion/watch_later/list/`, `kodion/playback_history/`). Note: add-on
      8.0 (beta in Nov 2026) renames routes (`browse`, `related`, `search`, ...)
      with a compat map; re-check paths when 8.0 ships.
- [ ] Context menu on a video (X): Play, Listen (audio only,
      `play/?video_id=...&audio_only=1`), Play next, Add to queue, Save to Watch
      Later, Go to channel.
- [x] (1.0.20, `tickers.YouTubeAutoplay`: next item of the row you started from, 8 s countdown, B cancels) Autoplay (the add-on has none): service listens for YouTube playback
      ending, takes the first related video
      (`special/related_videos/?video_id=...`), shows the countdown card (8 s,
      A play now, B cancel), plays it. Own switch and countdown setting. Uses
      the queue first if the user queued something.
- [ ] Listen mode screen: now playing, queue beside it, Pause, Watch video,
      Screen off.
- [ ] Screen off: black window with a faint drifting clock and title (OLED safe);
      any button wakes; audio stops when the queue ends.
- [ ] SponsorBlock stays enabled, never mentioned in the UI.

### Phase 7: Live TV, TiviMate style (pages 40, 41)

- [ ] Channels screen: groups list (Favourites, All channels, playlist groups),
      numbered channels with logos and now-playing progress, live preview,
      now/next, catch-up flag.
- [ ] Guide: full EPG grid with a red now line; X Remind me (Kodi PVR
      reminders); Y jumps to now.
- [ ] Y = last channel in Live TV (verify the Kodi action; number 0 toggles to
      the previous channel in Kodi Live TV).
- [ ] Daily playlist and EPG refresh in the background (silent).
- [ ] Recordings only with a PVR backend; hide if none.

### Phase 8: search (pages 38, 43)

- [x] (1.0.23, keys.SCOPED_SEARCH: Y in Movies, Series, YouTube, Live TV) Search inside a tab searches only that tab (YouTube, Movies, Series, Live
      TV channels and programmes). An "Everywhere" chip switches to global.
- [ ] Global search from For You and Discover: All, Movies, Series, YouTube,
      Live TV, People; IMDb badge on every card.
- [ ] YouTube filters: Videos, Channels, Playlists, Live; Any time, This week,
      4 to 20 min, Over 20 min.

### Phase 9: comfort (pages 44 to 46)

- [x] (1.0.20) Options > Playback, built from data (`resources/config/options.json`,
      engine `resources/lib/options.py`; new pages are JSON only): Auto next episode,
      Countdown, Still watching?, next episode ready early, next show when caught up,
      Skip intro button, Skip intros by themselves, YouTube autoplay, Pause when
      minimised, New episodes notice. In the Options menu (gear or Menu).
- [x] (1.0.20) Options > Phone remote: switch (Kodi web server + zeroconf, makes a
      6-digit password on first use), address, login, which app to install.
- [ ] Your year: Trakt stats (hours, movies, series, top genre, most watched,
      busiest month, longest binge).

### Phase 10: docs and release

- [x] (2026-12-22) `README.md` with pictures (`docs/images/`, invented sample
      artwork), `docs/FIRST_RUN.md`, card, controls and setup page brought up to
      date.
- [ ] Bump versions, regenerate the repo, restore zip churn, PR per phase.
- [ ] After each merge, ask the owner to restart Kodi twice on the Xbox and
      report back; read the Kodi log if something fails.

---

### 1.0.70: the player, six bugs of 2027-01-02

- **An open window costs a wait per question.** Every `getControl`, `setProperty`, `setFocus` waits for Kodi's drawing
  thread, hundreds of ms over a film when the box is busy. The side menus (`kp_side.xml`) therefore get all their words
  with the first row and make three calls. Keep it so.
- The player's requests are done first and between the steps of the main loop (`player_requests`). `speed.py` logs what
  the real console does.
- `season.py`: one list per season, for the row under the player and for the next episode in Continue Watching.
  An episode is over when the credits begin, else at 90 percent; between 80 and 90 Trakt gets a pause, not a stop.
- `starting.py`: the start screen shows what is started (Home property `kodipersonal.starting_what`), not what is selected.
- `mend.py`: a damaged database of TMDb Helper starts afresh by itself.
- A film in HDR is held behind black for 2.5 s (`PlayStartCover.HDR_SETTLE`), then goes back to where it began: during
  the change Kodi's picture stands still while its clock runs, and the film ran fast afterwards (1.0.71).

### 1.0.73 to 1.0.77

- **Subtitles:** Kodi asks the first plugin entry of an add-on, so the search window comes in through `plugin.py`.
- **Pages:** seasons and episodes come from `season.Shelf` through `kp_direct.page()`; the old list shows at once and the
  new one replaces it only when it differs. `LostPage` brings back a page that could not open.
- **Surprise me** (`taste.py`) uses the brain of Match. "Anything goes" switches that off.
- **Screen saver:** a film that starts ends Kodi's screen saver and its script, so the service flies the views
  (`aerials.Flight`) and the script only asks for it. `aerials.Fetcher` takes one view at a time while nothing plays:
  eight soon, then one every six hours, 3 GB at most (Space for views). With fewer than six on the disk the rest plays from
  the internet; when nothing plays at all, pictures of titles.
  The window is written from the options (`sky.py` makes `kp_sky.xml` in the profile; letters `kp_sky_*` come with a skin patch).
  Look and lists after Aerial Views (GPLv3: no code was copied; the lists of Apple TV and Fire TV are read at run time from a
  pinned commit, never stored here, off until switched on; always the SDR link, since Apple's HDR ones cannot be decoded).
  sylvan.apple.com is signed by Apple's own root: `config/apple_root_ca.txt` for Python, `|verifypeer=false` for Kodi.
  It goes round until somebody wants the TV (Options, Screen saver, Goes on for). Own sources: `viewsources.py` (folders play
  in place, links are fetched, theirs before Lune's). A view is not a film: `kstate` leaves it out of everything.
- **Dolby Vision** (`kp_reach.py`): the start of the file says the profile. 5 has no HDR10 picture, so the next source is taken;
  7 and 8 play. The order of the list (`kp_source_rules.usable`) only has the name to go by.
- **Edits to add-ons run at every start:** an edit must not hold the text it looks for (`tests/edits.py`).
- **Never switch a Python add-on off while Kodi runs** (`addonswitch.py`; 1.0.76 froze the owner's Xbox). Kodi holds its
  list of add-ons and waits for Python, a script holds Python and waits for the list. It is written for the next start.
- **The update screen** has a picture (skin setting, gone after four minutes) and a window that takes the buttons (1196).
  Both must go together: `updating.let_go()`.
- **Another source** (1.0.78): `kp_reach.py` asks the server for two bytes before Kodi gets the address (Kodi asks in its
  drawing thread and waits 30 s; some servers send a clip "not ready"). Auto-play tries four, then the list. The film goes
  on at its own second: Kodi forgets `StartOffset` as soon as `StartPercent` exists, whatever its value.
- **Sound after a switch:** Kodi tells the tracks of the film before for a moment, so `AudioAuto` looks for 15 seconds.
- **Early HDR** (`tvpicture.py`, Options, Picture and sound, off): `Action(hdrtoggle)` while the start screen is up.
  Kodi does not say how the TV stands; its log does ("Toggle Windows HDR On/Off"). Kodi puts back what it found, so the TV
  stays in HDR between episodes and Lune changes it back after two seconds of nothing. Not tried on a real Xbox yet.

## 6. Where things live

| Thing | Path |
|---|---|
| Approved design | `docs/design/kodi_xbox_screens.pdf` |
| Controls (controller and remote) | `docs/CONTROLS.md` |
| Setup wizard spec | `docs/SETUP_WIZARD.md` |
| Mockup generators | `_tools/design/` |
| Offline harness | `_tools/stub/` |
| Setup service | `src/service.kodipersonal.setup/service.py` |
| Button hints | `src/service.kodipersonal.setup/resources/lib/hints.py` |
| Skin edits (JSON, checked on skins 3.7.4 to 3.8.7) | `src/service.kodipersonal.setup/resources/skinpatches/` |
| Fast search and suggestions | `src/service.kodipersonal.setup/resources/lib/quicksearch.py` |
| Top bar icons | `_tools/draw_topbar_icons.py` |
| Saved rows, dates and scores | `src/service.kodipersonal.setup/resources/lib/rows.py`, `ratings.py`; drawn by `rowdraw.py` (keep it free of imports) |
| Rows and menu | `src/service.kodipersonal.setup/resources/config/lists.json`, `resources/menu/` |
| Add-on settings asserted | `resources/config/*_settings.json` |
| TMDb Helper player | `resources/players/jacktook.select.json` |
| Repository add-on | `src/repository.aanotherworld/addon.xml` |
| Test against the newest add-on versions | `_tools/check_updates.py`, weekly in `.github/workflows/check-updates.yml` |
| Generators | `_tools/generate_menu.py`, `_tools/generate_repo.py` |
| Older specs | `docs/BUILD_SPEC.md`, `docs/PHASE2_SCOPE.md` (AF3 fork sizing) |
