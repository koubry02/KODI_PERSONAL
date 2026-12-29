# To do

The live list. Order is order of work. "Done when" says how we know.

## 1. Check on the real things

Tests here run on a pretend TV and pretend phones. These need the real ones.

- [ ] **iPhone:** change the name, search, type on the TV's keyboard. Then the web app taking in a new version by itself.
- [ ] **Galaxy:** the update message on For You, sharing a link to Lune, notifications.
- [ ] **Match and Who's that** with the real Trakt history: good suggestions, the right faces, "Seen in" correct.
- [ ] **Sound:** button sounds in Atmos on the soundbar, the Atmos name on real files, passthrough still untouched.
- [ ] **A fresh install on the Xbox**, from nothing. An earlier one stayed at 0% for 10 minutes.

## 2. One package, nothing from outside

Today the Xbox downloads add-ons made by others from their own places. If one goes away or breaks, Lune breaks.

- [ ] Copy every add-on Lune needs into this repo, at a version that is known to work, and install from here only.
- [ ] Keep each author's licence and credits, and check that each licence allows it.
- [ ] A way to take in a newer version of one of them: look at what changed, run the tests, then publish.
- [ ] Jacktook stays.

Done when: a fresh Xbox installs Lune with only this repo reachable.

## 3. Sources: the add-ons that find films

Jacktook plays, but it finds nothing alone. It asks the add-ons in a Stremio account (such as Torrentio), and a debrid
service streams what they find. Without at least one of those add-ons, Play has nothing to open. A new user does not know
this, and today they have to arrange it on Stremio's site first.

- [ ] Say it plainly in setup: 1. add-ons find it, 2. debrid streams it. You need both.
- [ ] Add an add-on by its address, typed or scanned, or sent from the phone app, without a Stremio account.
      Jacktook can already take one that way (kept apart from the account's own); Lune's setup only offers the login.
- [ ] Put the debrid account into the add-ons that need it, or show exactly where to do it.
- [ ] A test for each add-on in Accounts: answers, how fast, how many results for a known title. Name the one that is down.
- [ ] When Play finds nothing, say which it was: no add-on, an add-on that is down, debrid that ran out, or really nothing.
- [ ] Lune brings no films and no add-ons that find them: each person chooses their own and answers for it. Say so in the read-me.

Done when: somebody with only a debrid account plays a film within ten minutes, from the TV and the phone.

## 4. Everybody hosts their own

Nothing of theirs goes through my domain, my Cloudflare account, my signing key or my repo.

- [ ] One place for the address and the repo name. Now they are written in about a dozen files.
- [ ] The way: fork, paste a Cloudflare token, choose an address (own domain or a free workers.dev one), press Run. GitHub
      builds the relay, the web app, the Android app and the zip for the Xbox, all pointing at each other.
- [ ] Their own Android signing key, made by the first run and kept safe for later updates.
- [ ] Their own keys for Trakt and for notifications, where one is needed.
- [ ] Updates: a fork takes in new versions when its owner wants, and keeps its settings.
- [ ] Moving house: change the address later without linking every phone again, or say clearly that it is needed.
- [ ] Later: without Cloudflare, on a small computer at home (Docker).

Done when: a fresh GitHub and Cloudflare account ends with a working TV and phone, by following the guide only.

## 5. Settings for other homes

Made for one home today: Xbox Series X, 4K HDR10 TV without Dolby Vision, Atmos soundbar, fast internet.

- [ ] **Picture:** 4K or 1080p, HDR10 or none, Dolby Vision or not.
- [ ] **Sound:** TV speakers, soundbar or receiver, with a short sound test instead of names of formats.
- [ ] **Internet:** slow, normal, fast. It decides the size of files (now 15 to 80 GB for a 4K film).
- [ ] **Languages:** of the sound, of the subtitles (now French, English, Arabic), and later of Lune itself.
- [ ] **Services:** which debrid comes first; one Trakt for the home, or one each.
- [ ] Three or four questions at setup, "Skip" on each, all of it in Options later. Today's choices are the defaults.
- [ ] A home that is already set up keeps exactly what it has.

## 6. The guide

- [ ] From nothing to a playing film, in plain steps with pictures. Each step says what you should see.
- [ ] What you need and what it costs: Xbox, debrid (paid), Stremio or add-on addresses, Trakt, ratings key, Cloudflare (free, and its limits).
- [ ] What to do when it goes wrong: no sources, no sound, the phone does not link, an update that fails.

## 7. Safety

- [ ] Go back to the version before from the TV, when an update is bad.
- [ ] Save and bring back the setup (accounts and settings) after a reset or on a second Xbox, locked with a code. Never in the repo.
- [ ] Say when debrid or Trakt is about to run out, before a film night.

## Small things

- [ ] YouTube tab: keep or remove? The Xbox has the official app, and it has Premium.
- [ ] Delete old branches (`iphone-*`, `look-*` and those from before the rename).
- [ ] Run the typing test on a simulated iPhone when GitHub's Macs are free.
- [ ] Go through the old checklist in [docs/ai/HANDOFF.md](docs/ai/HANDOFF.md): tick what is done, drop what is no longer wanted.
