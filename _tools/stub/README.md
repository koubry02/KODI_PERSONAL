# Offline test harness for the setup service

`stubs.py` fakes the `xbmc`, `xbmcaddon`, `xbmcgui` and `xbmcvfs` modules well
enough to import `service.py` and run individual steps on a normal Linux box.
`run.py` is an example that exercises the device profile, playback settings,
TMDb Helper players, subtitle settings, the splash builder, the Jacktook checks
and the button hints.

Paths are hard-coded: the harness expects to live in `/tmp/stub/` and the repo at
`/home/claude/kodi_personal`. Fake Kodi data is written under `/tmp/stub/home/`.

```
mkdir -p /tmp/stub && cp _tools/stub/*.py /tmp/stub/
python3 /tmp/stub/run.py
```

Extend `stubs.COND`, `stubs.SETTINGS` and `stubs.ADDONS` to simulate other
states (for example `stubs.COND['System.Platform.UWP'] = True` for the Xbox
profile, or `stubs.COND['Player.HasMedia'] = True` for playback).

## The other tools

- `_tools/check_updates.py`: downloads the newest version of each add-on this
  build changes and checks that every edit still fits. Runs weekly on GitHub.
- `_tools/testkodi/`: the pieces used to run a real Kodi on Linux with this build.
- `_tools/draw_topbar_icons.py`: draws the icons at the top right.
- `_tools/ui/build_windows.py`: builds the Setup, Options and playback windows.
