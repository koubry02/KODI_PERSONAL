# The test TV

A real Kodi on Linux with this repo's Lune, made-up films and no internet. It opens every page, presses buttons and
measures, so most faults show up here and not on the sofa.

```
python3 _tools/testkodi/box.py start          # the working copy, about 10 seconds
python3 _tools/testkodi/box.py start --full   # as on a TV right after an update
python3 _tools/testkodi/box.py tour           # every page: faults, milliseconds, pictures in /tmp/shots
python3 _tools/testkodi/box.py tour seasons options
python3 _tools/testkodi/box.py mood fails     # the film service: slow, fails, empty, odd, fine
python3 _tools/testkodi/box.py press 303 90   # random buttons for 90 seconds; the same number presses the same again
python3 _tools/testkodi/box.py menus 10       # how fast the player's menus open
python3 _tools/testkodi/box.py stop
```

Before a release: a tour in `fine`, then one in `fails` or `odd`, then some random buttons.

## What it cannot tell

Dolby Atmos, HDR, hardware decoding, the speed of the console, real sources, and anything that needs the internet.
Those need the Xbox: Options, System, Send log.

## Making the box

It is a folder with a small Ubuntu 25.04 in it (`LUNE_BOX`, `/tmp/r2` when nothing is said), used through `chroot`.

1. An Ubuntu 25.04 base system in the folder, with `kodi` (21.2), `xvfb`, `imagemagick` and `python3` from its own packages.
2. Kodi's first start, then its web server on: port 8080, no password. Only this computer can reach it.
3. `install.py` puts in the real skin (Arctic Fuse 3), SkinVariables, TMDb Helper and Jacktook, the same versions as on the TV.
4. `box.py start` does the rest each time: it copies Lune and puts the made-up film service and sources from `fake/` in place.

The pictures in `fake/art` are drawn here. Never commit a picture that shows a real poster.
