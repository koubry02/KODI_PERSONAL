# Changing the build

Edit once and push once. The TV then shows "Update ready".

## Where things are

Everything on the TV is under `src/service.kodipersonal.setup/`:

| To change | Edit |
|---|---|
| Tabs and rows | `resources/config/lists.json` |
| Options pages | `resources/config/options.json` |
| Subtitle languages | `resources/config/subtitle_settings.json` |
| Audio and refresh rate | `resources/config/playback_settings.json`, profile `xbox` |
| Source defaults | `resources/config/jacktook_settings.json` |
| How sources are ranked | `resources/lib/kp_source_rules.py` |
| Changes to the skin | `resources/skinpatches/` |

The phone app is in [`phone/`](../phone/README.md).

## Publish a new version of the TV build

1. Raise `version` in `addon.xml` and `SERVICE_VERSION` in `service.py`. Add a line to `<news>`: it is what the TV shows as "What's new".
2. Run the generators, then the checks (Python 3):
   ```
   python3 _tools/generate_menu.py
   python3 _tools/generate_repo.py
   python3 _tools/check_updates.py
   python3 _tools/check_published_edits.py
   for t in _tools/stub/tests/*.py; do python3 "$t" || break; done
   ```
3. Commit and push to `main`.

A change to documents only needs no new version.

## Rules that keep it working

- **Kodi on the Xbox runs Python 3.8** and refuses `ctypes`, `os.fsync`, `platform` and `Path.resolve()`.
- **A skin edit that was published never changes.** Add a new one on top. `check_published_edits.py` watches over this.
- **No secrets in the repo.** Keys and logins are typed on the Xbox and stay there.
- **No real posters** in pictures you add. The ones in `docs/images/` are drawn for this.

## Use your own copy

Fork the repo and turn on GitHub Pages for `main`. Then replace `koubry02/Lune` with your own address in:

- `src/repository.aanotherworld/addon.xml`
- `src/service.kodipersonal.setup/resources/lib/updates.py`
- `phone/app/js/main.js` and `phone/android/app/src/main/java/com/koubry/lune/Updater.java`

The phone app also needs your own Cloudflare account and address: see [phone/README.md](../phone/README.md).

## The checks

| Tool | What it does |
|---|---|
| `_tools/check_updates.py` | Tries every edit against the newest version of each add-on. Runs weekly on GitHub |
| `_tools/check_published_edits.py` | Makes sure published skin edits did not change |
| [`_tools/stub/`](../_tools/stub/README.md) | Runs the service without Kodi, with tests |
| `phone/test/` | Checks the phone app, the relay and the encryption |
