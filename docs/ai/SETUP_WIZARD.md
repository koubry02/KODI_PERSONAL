# Setup wizard

On screen it is called **Accounts** now. Since 1.0.65 the first time goes through one
page per step (`ui.guide`, `Step.why/lines/address/need` in `setup_wizard.py`); the
list comes after it.

Decided with the owner on 2026-11-29: one simple setup page that links and
tests everything. It replaces Arctic Fuse 3's own setup wizard.

## Replacing the Arctic Fuse 3 wizard

AF3 opens its wizard (window `Custom_1130_Dialog_SetupWizard.xml`, Kodi id
11130) by itself when the skin setting `SetupWizard.Pending` is set (set by
AF3's SkinVariables startup on first run; `Home.xml` onload opens it). The
setup service clears it: `Skin.Reset(SetupWizard.Pending)` at start and on
every idle tick while it is set, and closes window 11130 if it opened anyway.
The build already applies its own AF3 look, so the AF3 wizard has nothing left
to do.

## When it shows

- By itself once, on the first start after the build is installed, when Home
  is idle (setting `setup_done` is false). Before the Xbox check.
- From **Setup** in the Options menu (sliders icon in the top bar, or the Menu
  button) at any time.
- From the setup service settings: "Open the setup page".

## The page

One list, one row per step. Each row shows its status on the right:
"Ready", "Not set", "Needs attention" (with why). Select a row to run that
step; when it finishes the page comes back with the new status. At the
bottom: **Test everything** (re-runs every test and shows a short summary) and
**Done**. A step can be skipped; the page can be opened again later.

| Step | What it does | Test |
|---|---|---|
| Sources (Stremio) | Log in to Stremio in Jacktook (`RunPlugin(plugin://plugin.video.jacktook/?action=stremio_login)`), then refresh the add-on list (`stremio_update`). Jacktook then uses your Stremio add-ons, such as Torrentio with your debrid key. | `stremio_loggedin` is true and an auth key is saved. |
| Debrid | Pick Real-Debrid, TorBox, AllDebrid or Premiumize (Real-Debrid first). Enables it in Jacktook and runs Jacktook's own QR and code screen (`RunPlugin(plugin://plugin.video.jacktook/?action=rd_auth)`, `tb_auth`, `ad_auth`, `pm_auth`). A second service can be added as backup. | Real-Debrid `GET /rest/1.0/user`, TorBox `GET /v1/api/user/me` with the saved token: premium and expiry date. AllDebrid, Premiumize: token present. |
| Trakt | Two short codes: TMDb Helper (lists, history: `RunScript(script.module.tmdbhelper.sync.trakt,action=authenticate)`) and Jacktook (watch progress: `RunPlugin(plugin://plugin.video.jacktook/?action=trakt_auth)`). | Token saved in both, not expired. |
| Ratings | Paste a free MDBList key (mdblist.com, Preferences, API Access): IMDb and Rotten Tomatoes, critics and audience. An OMDb key (omdbapi.com) is accepted too, without the audience score. | One known title comes back with scores. |
| YouTube | The add-on needs your own free Google API key, client ID and secret. Shows the address of the YouTube add-on's own key page (`http://XBOX-IP:50152/youtube/api`) to paste them from a phone, then runs its sign-in (`RunPlugin(plugin://plugin.video.youtube/sign/in/)`). | Keys present and an access token for the current user in `access_manager.json`. |
| Live TV | Playlist (M3U) link and guide (XMLTV) link, typed or pasted. Writes PVR IPTV Simple instance 1 (`addon_data/pvr.iptvsimple/instance-settings-1.xml`: `m3uPathType` 1, `m3uUrl`, `epgPathType` 1, `epgUrl`, daily refresh) and restarts the add-on. | Downloads the playlist head and counts channels; guide link answers. |
| Subtitles | French, English, Arabic search languages are already set. Optional OpenSubtitles account for more results (a4kSubtitles `opensubtitles.username`, `opensubtitles.password`). | a4kSubtitles is the default service. |

Never store any of these values in the repo or the logs: tokens, keys and
links stay in the add-ons' own settings on the Xbox. Logs say only "set" or
"missing".

## Look

A window of its own, in the build's style: the steps on the left with a status
icon and word (Ready, To do, Check), and the selected step explained on the
right.

![Accounts](../images/accounts.jpg)
