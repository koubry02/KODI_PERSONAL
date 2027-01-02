# The quick checks, without Kodi

```
python3 _tools/check.py            # everything, side by side, about 25 seconds
python3 _tools/check.py weather    # only those with this in their name
```

`stubs.py` stands in for Kodi's own modules, so the code of the TV runs on any computer. Each file in `tests/` is one
subject and says "all fine" at the end. `xbox38.py` refuses what the Xbox refuses (Python 3.8, no `os.fsync`, no `ctypes`).
`check.py` also looks at published skin edits (they may never change), runs the edits of the add-ons twice over, as a fresh
install and as an upgrade, and reads every settings and window file.

A new fault gets a test first. To pretend something: `stubs.COND['System.Platform.UWP'] = True`, `stubs.SETTINGS`,
`stubs.ADDONS`.

## The other tools

| | |
|---|---|
| `_tools/testkodi/` | the same Lune in a real Kodi: [the test TV](../testkodi/README.md) |
| `phone/test/run.sh` | the phone app against a TV made of paper |
| `_tools/release.sh "what is new"` | checks, number, zips, push, and a look whether what is out is what is here |
| `_tools/check_updates.py` | do our edits still fit the newest version of each add-on; weekly on GitHub |
| `_tools/check_published_edits.py` | nothing published was changed |
| `_tools/ui/build_windows.py` | builds the setup, options, player and screen saver windows |
| `_tools/ui/add_scripts.py` | puts Arabic and Hebrew letters into the fonts |
