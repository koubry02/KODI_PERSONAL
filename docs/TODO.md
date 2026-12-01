
## Next: everything automatic (owner, 2026-11-29)
- After Stremio sign-in, select every imported stream add-on in Jacktook (no manual "Select Stream Addons").
- After the Live TV step, refresh IPTV Simple: remote M3U URL, M3U cache off, clear PVR data once, so channels and group-title groups appear without a restart by hand.
- Live TV tab: show the M3U groups as rows.
- Setup checks each step end to end (sign-in, add-ons selected, a test search returns sources) and fixes what it can by itself.
- Live TV first load sat on "PVR manager is starting up 0%": the Xtream m3u_plus link also carries all VOD and series, so the playlist is huge. Setup should feed IPTV Simple a live-only playlist (fetch, keep live channels, write locally), with a progress line and a time limit.
- Subtitles do not load by themselves: our "auto find" switch maps to Kodi's subtitles.downloadfirst, which only picks the first result once the subtitle dialog is open. Nothing starts a search at playback. Turn on a4kSubtitles' own auto search at playback start (and check the OpenSubtitles login is set).
- Pink and white picture on some titles: Dolby Vision profile 5 releases (DV only, no HDR10 base). Kodi on Xbox cannot decode DV, so the colours come out pink/green. Source ranking should drop DV-only releases and prefer HDR10, DV with HDR10 fallback, or SDR.
- Subtitles rule: if the file has an embedded track in a preferred language, enable it; search online only when it has none.
- Aerial screensaver pink and white: Apple's HDR aerials are Dolby Vision only, which Xbox Kodi cannot decode. Set the Aerial add-on to SDR videos (4K SDR, or 1080p H.264 as the safe fallback) from the build's settings.
- TV has no Dolby Vision, and no add-on can convert DV on Xbox. Two layers: (1) Duck Streams (AIOStreams) config excludes "DV Only", keeps HDR+DV, HDR10, SDR; then Jacktook "Update Addons". (2) Our Jacktook ranking drops DV-only releases (DV/DoVi without HDR/HDR10 in the name) so they never auto-play.
