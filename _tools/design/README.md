# Design mockup generators

These scripts draw the approved mockups in `docs/design/kodi_xbox_screens.pdf`
with Pillow and assemble the PDF with ReportLab. They are design tools only;
nothing here ships to the Xbox.

Paths are hard-coded for the original work session:

- the repo is expected at `/home/claude/kodi_personal` (fonts from
  `src/resource.font.thoughtstream/resources/`, hint glyphs and the dark
  background from `src/service.kodipersonal.setup/resources/`);
- images and the PDF are written to `/tmp/design/`;
- Inter OTF fonts are read from `/usr/share/fonts/opentype/inter/`.

Copy the scripts to `/tmp/design/` (or change the paths), then run them in this
order, because later scripts open images made by earlier ones:

```
python3 cinema.py      # cin_0..6.jpg (For You, Discover base, Movies, Series, YouTube, Live TV base, Search base)
python3 smart.py       # smart_discover, smart_details, smart_reviews
python3 nextup.py      # next_episode, next_youtube, playback_settings, search_yt
python3 search2.py     # search_global, search_youtube
python3 tivi.py        # tv_channels, tv_guide
python3 aerial.py      # aerial_button, aerial_running
python3 debrid.py      # d_link, d_rules, d_loading, d_sources
python3 player.py      # p_osd, p_options, p_pause, p_skip, p_sync
python3 qol.py         # q_week, q_toast, q_surprise, q_person, q_phone, q_year
python3 bgplay.py      # bg_mini, bg_mini_focus, bg_stopped, bg_pill, bg_listen, bg_dim, bg_ctx
python3 topbar.py      # topbar_spec
python3 build_full_pdf.py   # kodi_xbox_screens.pdf
```

`mock.py` holds the shared drawing helpers and the top bar (`header()`) and
button bar (`hints2()`); `common2.py` adds panels, toggles, setting rows, a fake
QR code and quality badges. The scripts chain with `exec()` on purpose, so a
change to a helper flows into every screen.
