# Controls: Xbox controller and Xbox media remote

Decided with the owner on 2026-11-29. The build ships its own keymap so every
button does the same thing on the controller and on a media remote (the owner
uses a PDP-style Xbox media remote: View, Xbox, Menu, d-pad with OK, rewind,
play/pause, fast-forward, X Y A B, volume, back, mute, channel up/down).

## What reaches Kodi on Xbox

Kodi for Xbox does not read the controller as a game pad. It turns Xbox input
into **remote** buttons (`xbmc/platform/win10/input/RemoteControlXbox.cpp`), so
the keymap section is `<remote>`, never `<gamepad>` or `<joystick>`.

| Physical button | Kodi remote name | Notes |
|---|---|---|
| D-pad / remote ring | `up` `down` `left` `right` | |
| A, remote OK | `select` | remote OK to be confirmed by the key test |
| B, remote Back arrow | `back` | remote Back to be confirmed by the key test |
| X | `contentsmenu` | Kodi default is PreviousMenu; we remap |
| Y | `info` | |
| View (two squares) | `display` | |
| Menu (three lines) | `menu` | |
| Play/Pause (remote) | `play` / `pause` | via the media transport controls |
| Rewind / Fast-forward (remote) | `reverse` / `forward` | |
| Channel up / down (remote) | `pageplus` / `pageminus` | |
| Next / Previous track (remote, if present) | `skipplus` / `skipminus` | |
| LB, RB, LT, RT, stick clicks | none on Kodi 21 | Kodi 22 reads the controller as a game controller: see below |
| Xbox button | none | opens the Xbox guide |
| Volume, mute | none | control the TV or soundbar directly |

No long press: on Xbox, button events go straight to `CInputManager::HandleKey`
(`XBMC_BUTTON`), which skips Kodi's long-press logic, and `<remote>` keymap
entries cannot carry `mod="longpress"` (only keyboard entries can). Holding a
button just repeats it. So nothing in this build relies on holding a button.
Checked in the Kodi Omega source on 2026-11-29.

## Kodi 22: the controller is a game controller

Button test on the owner's Xbox (Kodi 22.0-RC2, 2026-11-29): every controller
button reaches Kodi as a **joystick** button (keymap profile
`game.controller.default`), not as a remote button: `a b x y back (View)
start (Menu) up down left right leftbumper rightbumper lefttrigger
righttrigger leftthumb rightthumb`. So the controller has more buttons than
the remote: LB, RB, LT, RT and the stick clicks. The keymap has a `<joystick
profile="game.controller.default">` section for the controller and `<remote>`
sections for the media remote; both give the same actions. Long press: joystick
keymaps support `holdtime`, the remote does not, so nothing relies on holding.

| Controller | Same as on the remote | Browsing | Player | Live TV |
|---|---|---|---|---|
| LB / RB | (none) | Previous / next tab | Previous / next episode | Channel down / up |
| LT / RT | Rewind / fast-forward | Page left / right along a row | 10 s back / 30 s forward | (none) |
| Left stick click | Play/Pause | Play the selected title, or pause what plays | Pause / resume | Pause / resume |
| Right stick click | (none) | Kodi default (power menu) | | |

LB / RB follow the menu order in `resources/menu/slots.json` (the tab order),
stop at the ends, and scroll lists outside the main tabs.

## Routing

Buttons whose meaning depends on state (something playing or not) send
`NotifyAll(service.kodipersonal.setup,key.<name>)`. The setup service decides
and runs the action. Fixed meanings are plain keymap actions. Keymap file:
`special://profile/keymaps/kodipersonal.xml`, written by the service, read
first and written only when different, followed by `Action(reloadkeymaps)`.

## Browsing (For You, Discover, Movies, Series, YouTube, Live TV hubs)

| Button | Action |
|---|---|
| D-pad, OK/A | Move, open. On a tab, A goes into its rows |
| B / Back | Back. From a row: up to the tab bar. On the tab bar: For You (on For You it does nothing; it never opens the side menu) |
| X | Film or series: on the Watchlist or off it, at once (the bar says which). In Continue Watching and on episodes, which A plays: a short menu (play from the beginning, choose source, all episodes, watched, details, Watchlist, remove from Continue Watching). On the page of a title: More |
| Y | Search everything (on YouTube and Live TV: search there). While something plays in the background: open it |
| View | Home: For You, on the tabs, from anywhere (owner, 2026-12-23). On Home while something plays in the corner: stop it. The screensaver starts from its icon or after 5 minutes |
| Menu | The Options menu, same as the sliders icon in the top bar: Surprise me, Playback, Accounts, Phones, Settings, Send log, Exit |
| Play/Pause | Play the selected title directly (skips details). While something plays in the background: pause or resume it |
| Rewind / Fast-forward | Page left / right along the current row |
| Channel up / down | Previous / next row in the tab (one row per press, like scrolling). In long lists and grids: page up / down |

Changing tabs: LB / RB, or press up to reach the top bar, then left or right.
Right past the last tab goes to the icons: Search, Screensaver and Settings. Up on
the tab bar does nothing: one Up too many used to land on Search.

Search: opens on the letters, ready to type. B from the results goes back to
the letters, B on the letters closes Search. Up from the letters: the text
field, for the Xbox keyboard.

## Watching a movie or episode

In full-screen playback B stops and View goes Home, with the film in the
corner. While browsing, B stays Back.


| Button | Action |
|---|---|
| OK/A | Show the controls (Pause, Subtitles, Audio, Change source, Next episode, Stop) |
| Play/Pause | Pause / resume |
| Left / Right | 10 s back / forward |
| Up / Down | Show the controls and move through them (Up goes to the time line; Skip intro is there while there is one) |
| Rewind / Fast-forward | 10 s back / 30 s forward |
| Channel up / down | Next / previous episode |
| X | The list of subtitle languages |
| Y | The on-screen prompt if one is showing (Skip intro, Play next), otherwise what is playing (4K, HDR10, Atmos) |
| View | Home; it keeps playing in the corner |
| Menu | Playback menu: Change source, Subtitles, Audio, Stop after this episode, Sleep timer |
| B / Back | Closes the controls; with nothing open, the first press asks and a second within three seconds stops (your place is saved) |

## Live TV, TiviMate style

| Button | Action |
|---|---|
| Up / Down, Channel up / down | Previous / next channel |
| OK/A | Channel list |
| Left | Groups |
| Right | Guide |
| Y | Last channel |
| X | Reminder, favourite, record (record only with a backend) |
| Play/Pause | Pause / resume (timeshift) |
| B / Back | Stop |
| View | Home; it keeps playing in the corner |
| In the guide: Channel up / down | Page up / down |
| In the guide: Y | Jump to now |

## YouTube

| Button | Action |
|---|---|
| X on a video | Play, Listen, Play next, Add to queue, Watch Later, Go to channel |
| Channel up / down while playing | Next / previous video in the queue |
| Everything else | As in Watching |

## Button bar

The bar at the bottom shows only what matters right now (see TODO Phase 2):
default A Select, B Back, X More, Y Search, also on series pages, lists and search; background play adds Y Now
playing and, on Home, View Stop (View Home on the other tabs); Live TV shows Y Last channel; the guide shows X Remind
me and Y Now; Surprise me shows Y Another one. The player shows no bar.

## Keyboard (search, sign-in codes)

Kodi draws its own keyboard; the Xbox system keyboard cannot be used by Kodi.
The buttons follow the Xbox keyboard:

| Button | Action |
|---|---|
| A | Type the key |
| B | Close the keyboard |
| X | Backspace |
| Y / left stick click | Shift |
| LB / RB, LT / RT | Move the cursor |
| Menu | Done |
| View | Symbols |

## Search

Results and suggestions change with every letter. The titles under the letters
complete what is typed (with an empty field: the last searches, then titles of
the saved rows); A on one goes straight to its results. Films and series come
from the public catalogue Stremio uses, without a key, over a connection that
stays open; people, and everything else when it does not answer, from TMDb
Helper (`resources/lib/quicksearch.py`).

Y opens this search from Movies and Series too, and searches channels in Live
TV. On YouTube,
Y asks what to look for, then Videos, Live now, Channels or Playlists, and for
videos how recent (Any time, Today, This week, This month, This year).

## Live TV guide

X on a programme opens Kodi's menu with **Add reminder**: Kodi tells you when
it starts.

