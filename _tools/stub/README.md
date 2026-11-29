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
