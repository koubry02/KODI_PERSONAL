# Lune, the phone app

Search, Watchlist, Continue Watching, what you have watched, and a remote for the TV, on
iPhone and Android. How to get it and link it is in the [main README](../README.md#the-phone-app);
this page is about how it is made.

```
phone (web app or Android app)  <->  relay on Cloudflare  <->  the TV (Kodi, resources/lib/phone.py)
```

| Folder | What |
|---|---|
| `app/` | the app itself, plain JavaScript, no build step. iPhone: Safari, Share, Add to Home Screen |
| `relay/` | a Worker with one Durable Object per TV; it serves `app/` and carries sealed messages |
| `android/` | the same app inside an Android app, with lock screen controls, widget, quick settings tile, share and updates |
| `safe/` | a second, tiny Worker that keeps the key the Android app is signed with. It opens only for the Lune build of this repo, which proves itself with GitHub's signed note; there is no password |
| `tools/draw.py` | draws the moon: icons, the opening picture for each iPhone, Android's icons |
| `test/iphone/` | the app on simulated iPhones, screen by screen: push to the branch `iphone-test` |
| `test/` | `run.sh` starts the app against a TV made of paper: `cases` (one story each), `tour` (every page on three phones, measured), `press` (random taps, a cut line). Also `seal.sh` (all sides understand each other), `line.py` (what must be refused), `safe.mjs` (who the safe opens for) |

## Safety

- The TV shows a code; the phone's camera reads it. The key in it goes from screen to camera
  and nowhere else. One key per phone. Unlink a phone on the TV and it is cut off at once.
- Everything on the line is hidden and signed with that key (HKDF and HMAC, SHA-256). The relay
  sees that a phone and the TV talk, not what they say, and it cannot make a message.
- Each line starts with fresh numbers from both sides and every message counts up: a copy of an
  old message does nothing.
- The TV only knows a short list of things a phone may ask (`phone.py`). Titles are numbers,
  never addresses.
- Accounts (debrid, Trakt) stay on the TV. Nothing secret is in this repo.
- Hearts and watched ticks saved while the TV is off wait on the relay, sealed, until it is on.

## Notifications

The TV works out which episodes come out in the next six weeks (`news.py`) and gives the relay a
sealed note per phone with an hour on it. At that hour the relay passes it on through Apple
(`relay/push.js`); Apple and the relay cannot read it. The Android app fetches the notes itself
every few hours and shows them without Google. It also works while the TV is off.

## New versions

- Web app: taken in the background, shown the next time the app is out of sight.
- Android: the app looks when it is opened and says when there is one. It downloads and
  installs only after a tap on Update.
- **Match** (on the Watchlist): swipe through titles that fit you, alone or with everybody whose phone is
  linked. The page is `js/match.js`; choosing the cards, narrowing down and ending within a minute or two
  is the TV's work (`resources/lib/match.py`, tested by `_tools/stub/tests/match.py`).
- **Who's that**, under what plays and on every title's page: faces, roles and what of your own history you
  know them from (`js/people.js`, `resources/lib/people.py`, `_tools/stub/tests/people.py`).
- **Shared links** (IMDb, TMDb, Trakt, Letterboxd, JustWatch, YouTube): `js/links.js` finds the title. Android has
  Lune in its share menu; an iPhone gives web apps no place there, so Search has **Paste**.
- Before a TV is linked, **Put Lune on the Xbox** walks through the install, one step to a page (`js/setup.js`).
  When the steps in docs/FIRST_RUN.md change, change them there too.
- **Settings > About** has "Check for update". An update put off with Later stays there.
- Links are kept: the phone, the TV and the relay each hold their own part (`test/` has old
  against new). A new Android signature would be the one thing to break it.

## The Android signature

Made by the first build and kept in `safe/`. It must not be lost: without it Android refuses
updates and the app has to be removed and installed again. So do not delete the Worker
`lune-safe` on Cloudflare.

## Putting it online

By itself, with the secrets `CLOUDFLARE_API_TOKEN` (template "Edit Cloudflare Workers") and
`CLOUDFLARE_ACCOUNT_ID` in the repo's Actions secrets (set since 1.13), or by hand:
unzip `lune-cloudflare.zip` from the releases page and run `npx wrangler deploy` in it.
The address is in `relay/wrangler.jsonc`, `app/_headers` and the TV's `resources/config/phone.json`.
