# -*- coding: utf-8 -*-
# KODI_PERSONAL build: menu generator.
# Reads service.kodipersonal.setup/resources/config/lists.json and writes the
# AF3 skinvariables files into service.kodipersonal.setup/resources/menu/:
#   - the home (For You) widget file (rows shown on the home section)
#   - one widget file per home slot (rows shown on that section)
#   - optionally a submenu file for a 'submenu' section (AF3 native
#     Custom_Submenu subgroups); no section uses this since AF3 3.4.x
#   - the Search hub widget file (search_widgets in lists.json)
#   - slots.json (the slot manifest the setup service applies)
#
# AF3 3.4.x renders widget rows on home plus eight custom hub slots (1101 to
# 1104 and 1106 to 1109; 1105 is Search), so each provider gets its own page.
# The old five slot cap that forced a More Providers submenu no longer applies.
#
# A widget row may define its TMDb Helper query in one of three ways:
#   - "params": an ordered map of query keys to values (used for the bespoke
#               Discover and For You rows, e.g. trakt calendars with date ranges)
#   - "info" + "tmdb_type": the lean Trakt list form
#   - neither: a provider discover row, built from the section provider_id
#
# Run:  python3 _tools/generate_menu.py
# Verbose logging by design so a later monitoring agent can parse the output.

import os
import sys
import re
import json
import hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ADDON = os.path.join(REPO, "src", "service.kodipersonal.setup")
# Fall back to a flat layout (addon at repo root) if src/ is not present.
if not os.path.isdir(ADDON):
    ADDON = os.path.join(REPO, "service.kodipersonal.setup")
CONFIG_DIR = os.path.join(ADDON, "resources", "config")
MENU_DIR = os.path.join(ADDON, "resources", "menu")
LISTS_FILE = os.path.join(CONFIG_DIR, "lists.json")

SKIN_ID = "skin.arctic.fuse.3"
FILE_PREFIX = "skinvariables-shortcut-"


def log(message):
    print("[generate_menu] {}".format(message))


def guid_for(*parts):
    # Deterministic so regenerating does not churn guids in git.
    raw = "|".join(str(p) for p in parts)
    return "guid-{}".format(hashlib.md5(raw.encode("utf-8")).hexdigest()[:8])


def load_lists():
    with open(LISTS_FILE, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    log("Loaded blueprint {}".format(LISTS_FILE))
    return data


def widget_tail(cfg, as_widget):
    # Tail appended to widget rows: an optional per-row item limit (caps how many
    # posters a row loads, to ease memory on low-RAM devices) plus the reload and
    # widget token. Navigation (folder) paths get nothing.
    if not as_widget:
        return ""
    limit = cfg.get("widget_limit")
    prefix = "&limit={}".format(limit) if limit else ""
    return prefix + cfg["widget_suffix"]


def params_path(cfg, params, as_widget):
    # Build a TMDb Helper query from an ordered params map. Insertion order is
    # preserved so the generated path reads the same way every run.
    query = "&".join("{}={}".format(k, v) for k, v in params.items())
    url = "{tmdbh}?{query}".format(tmdbh=cfg["tmdbh"], query=query)
    return url + widget_tail(cfg, as_widget)


def discover_path(cfg, tmdb_type, provider_id, sort_by, as_widget, extra=None):
    # Standard TMDb Helper discover URL for a watch provider. as_widget adds the
    # item limit + widget reload token for home rows; navigation items omit it.
    # extra is an ordered map of further discover params (for example relative
    # date windows like primary_release_date.gte=t-30) appended before sort_by.
    extra_query = "".join("&{}={}".format(k, v) for k, v in (extra or {}).items())
    url = (
        "{tmdbh}?info=discover&tmdb_type={t}&with_watch_providers={pid}"
        "&watch_region={region}&with_watch_monetization_types={monet}"
        "{extra}&sort_by={sort}"
    ).format(
        tmdbh=cfg["tmdbh"], t=tmdb_type, pid=provider_id,
        region=cfg["watch_region"], monet=cfg["monetization"],
        extra=extra_query, sort=sort_by,
    )
    return url + widget_tail(cfg, as_widget)


def info_path(cfg, info, tmdb_type, as_widget):
    # TMDb Helper info list (the lean Trakt row form).
    url = "{tmdbh}?info={info}&tmdb_type={t}".format(
        tmdbh=cfg["tmdbh"], info=info, t=tmdb_type)
    return url + widget_tail(cfg, as_widget)


def widget_path(cfg, w, section, as_widget=True):
    # Resolve a single widget row's path from params, info/tmdb_type, or a
    # provider discover fallback.
    if "path" in w:
        return w["path"]  # raw plugin path (for example YouTube rows), used as is
    if "params" in w:
        return params_path(cfg, w["params"], as_widget)
    if "info" in w:
        return info_path(cfg, w["info"], w["tmdb_type"], as_widget)
    return discover_path(cfg, w["tmdb_type"], section.get("provider_id", ""),
                         w.get("sort_by", "popularity.desc"), as_widget)


def saved_row(path, tab, label, saved):
    # TMDb Helper rows are drawn from a copy on disk (resources/lib/rows.py):
    # remember the real source under an id and point the row at our plugin. The
    # reload part makes Trakt rows ask again after you watched something, the v
    # part redraws a row once its newer copy is ready. YouTube rows stay as they
    # are: their context menus only exist on the add-on's own items.
    if path.startswith("plugin://service.kodipersonal.setup/?row=surprise"):
        source = "surprise:" + ("tv" if "type=tv" in path else "movie")
    elif path == "plugin://service.kodipersonal.setup/?row=watching":
        source = "watching:info=trakt_ondeck"       # resources/lib/watching.py
    elif path.startswith("plugin://plugin.video.themoviedb.helper/"):
        source = path.replace("&reload=$INFO[Window(Home).Property(TMDbHelper.Widgets.Reload)]", "")
    else:
        return path
    row_id = re.sub(r"[^a-z0-9]+", "-", "{} {}".format(tab, label).lower()).strip("-")
    if row_id in saved:
        raise ValueError("two rows share the id " + row_id)
    saved[row_id] = source
    return ("plugin://service.kodipersonal.setup/?row=saved&id={0}"
            "&reload=$INFO[Window(Home).Property(TMDbHelper.Widgets.Reload)]"
            "&v=$INFO[Window(Home).Property(KP.Row.{0})]").format(row_id)


def row(label, path, guid, target="videos", icon=""):
    return {"label": label, "icon": icon, "path": path, "target": target, "guid": guid}


def write_menu(name, items):
    path = os.path.join(MENU_DIR, name)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(items, handle, indent=4)
    log("Wrote {} ({} item(s))".format(name, len(items)))


def build():
    if not os.path.isdir(MENU_DIR):
        os.makedirs(MENU_DIR, exist_ok=True)
        log("Created menu output folder {}".format(MENU_DIR))

    cfg = load_lists()
    slots = []
    written = set()
    saved = {}

    for section in cfg["sections"]:
        slot = section["slot"]
        name = section["name"]
        kind = section.get("type", "provider")
        # The home slot is always present in AF3, so it is never toggled. The
        # custom slots are toggled on.
        slots.append({
            "slot": slot,
            "name": name,
            "toggle": "" if slot == "home" else "true",
            # AF3 hub type the service writes: Custom (our widget rows), or one of
            # AF3's own hub types for a 'stock' section (for example LiveTV).
            "hub_type": section.get("hub_type", "Custom") if slot != "home" else "",
            "mode": section.get("mode", "Standard"),
        })

        if kind == "widgets":
            items = []
            for w in section["widgets"]:
                p = saved_row(widget_path(cfg, w, section, as_widget=True),
                              section["name"], w["label"], saved)
                items.append(row(w["label"], p, guid_for(slot, w["label"]),
                                 target=w.get("target", "videos")))
            fname = "{}{}widgets.json".format(FILE_PREFIX, slot)
            write_menu(fname, items)
            written.add(fname)

        elif kind == "stock":
            # AF3 renders this hub itself (hub_type); no widget file is shipped.
            log("Slot {} ({}) uses AF3's own {} hub.".format(slot, name, section.get("hub_type")))

        elif kind == "provider":
            pid = section["provider_id"]
            items = []
            for r in cfg["full_provider_rows"]:
                p = discover_path(cfg, r["tmdb_type"], pid, r["sort_by"], as_widget=True,
                                  extra=r.get("extra"))
                items.append(row(r["label"], p, guid_for(slot, r["label"])))
            fname = "{}{}widgets.json".format(FILE_PREFIX, slot)
            write_menu(fname, items)
            written.add(fname)

        elif kind == "submenu":
            # 1) Landing rows for the slot itself: a "New Movies on <provider>"
            #    and a "New Series on <provider>" row per provider, so the section
            #    shows newest movies and series without the memory cost of merging
            #    both types into one list (kept light for low-RAM devices). The
            #    per-provider submenu still offers Latest Series / Latest Movies.
            landing = []
            for prov in section["submenu"]:
                pm = discover_path(cfg, "movie", prov["provider_id"],
                                   "primary_release_date.desc", as_widget=True)
                landing.append(row("New Movies on {}".format(prov["name"]), pm,
                                   guid_for(slot, "landing-movie", prov["name"])))
                pt = discover_path(cfg, "tv", prov["provider_id"],
                                   "first_air_date.desc", as_widget=True)
                landing.append(row("New Series on {}".format(prov["name"]), pt,
                                   guid_for(slot, "landing-series", prov["name"])))
            fname = "{}{}widgets.json".format(FILE_PREFIX, slot)
            write_menu(fname, landing)
            written.add(fname)

            # 2) Submenu using AF3 native Custom_Submenu subgroups. Each provider
            #    is a Custom_Submenu whose nested submenu carries that provider's
            #    rows (Latest Series, Latest Movies). The skinvariables generator
            #    compiles this into the SubGroup.IsVisible show/hide wiring, which
            #    is how the build's working submenu is structured.
            submenu = []
            for prov in section["submenu"]:
                children = []
                for r in cfg["provider_rows"]:
                    p = discover_path(cfg, r["tmdb_type"], prov["provider_id"],
                                      r["sort_by"], as_widget=True)
                    children.append(row(r["label"], p,
                                        guid_for(prov["name"], r["label"])))
                submenu.append({
                    "label": prov["name"],
                    "path": "Custom_Submenu",
                    "icon": "special://skin/extras/icons/bars.png",
                    "target": "",
                    "guid": guid_for(slot, "submenu", prov["name"]),
                    "submenu": children,
                })
            sname = "{}{}submenu.json".format(FILE_PREFIX, slot)
            write_menu(sname, submenu)
            written.add(sname)
        else:
            log("WARNING: unknown section type '{}' for slot {}".format(kind, slot))

    # Search hub rows. Written under AF3's own node name so it replaces the
    # skin's default search set (see search_widgets in lists.json).
    if cfg.get("search_widgets"):
        items = []
        for w in cfg["search_widgets"]:
            item = row(w["label"], w["path"], guid_for("search", w["label"]),
                       target=w.get("target", "videos"), icon=w.get("icon", ""))
            if w.get("widget_style"):
                item["widget_style"] = w["widget_style"]
            items.append(item)
        sname = "{}searchwidgets.json".format(FILE_PREFIX)
        write_menu(sname, items)
        written.add(sname)

    with open(os.path.join(CONFIG_DIR, "rows.json"), "w", encoding="utf-8") as handle:
        json.dump(saved, handle, indent=4)
    log("Wrote rows.json ({} saved row(s))".format(len(saved)))

    # Slot manifest the setup service consumes. Recording the full known slot
    # range lets the service switch off any slot a previous layout used. The
    # range comes from lists.json known_slots (every AF3 custom hub slot).
    known = cfg.get("known_slots") or ["1101", "1102", "1103", "1104",
                                       "1106", "1107", "1108", "1109"]
    for entry in slots:
        if entry["slot"] != "home" and entry["slot"] not in known:
            log("WARNING: slot {} is active but not in known_slots".format(entry["slot"]))
    manifest = {
        "active_slots": slots,
        "known_slots": known,
    }
    with open(os.path.join(MENU_DIR, "slots.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=4)
    log("Wrote slots.json ({} active slot(s))".format(len(slots)))

    # Hubs menu for AF3 3.4.16+. AF3 moved hub definitions from the
    # HomeSwitcher.110x.* skin strings to a SkinVariables menu named "hubs"; the
    # hub bar shows each entry's label and icon, and disabled="True" hides a slot.
    # AF3 can migrate this file from the skin strings itself, but only when the
    # file does not exist yet, so once we ship it, it must carry the real section
    # names. Active slots take name and icon from their lists.json section (icon
    # is optional per section); inactive slots keep AF3's own stock entry, as in
    # the skin's default skinvariables-shortcut-hubs.json, and stay disabled.
    icon_dir = "special://skin/extras/icons/"
    sections_by_slot = {s["slot"]: s for s in cfg["sections"] if s["slot"] != "home"}
    stock_hubs = {
        "1101": ("$LOCALIZE[636]", "shapes.png"),
        "1102": ("$LOCALIZE[636]", "shapes.png"),
        "1103": ("$LOCALIZE[636]", "shapes.png"),
        "1104": ("$LOCALIZE[636]", "shapes.png"),
        "1106": ("$LOCALIZE[31605]", "calendar.png"),
        "1107": ("$LOCALIZE[31085] / PVR", "livetv.png"),
        "1108": ("$LOCALIZE[24001]", "addon.png"),
        "1109": ("$LOCALIZE[31639]", "shapes.png"),
    }
    hubs_items = []
    # The bar shows them in this order: ours first, as in lists.json.
    ours = [s["slot"] for s in cfg["sections"] if s["slot"] != "home"]
    for slot_id in ours + [k for k in known if k not in ours]:
        if slot_id == "home" or slot_id == "1105":
            continue  # Home is fixed; 1105 is Search (not a custom slot)
        section = sections_by_slot.get(slot_id)
        if section:
            label = section["name"]
            icon = icon_dir + section.get("icon", "shapes.png")
        else:
            stock_label, stock_icon = stock_hubs.get(slot_id, ("$LOCALIZE[636]", "shapes.png"))
            label, icon = stock_label, icon_dir + stock_icon
        hubs_items.append({
            "label": label,
            "icon": icon,
            "path": "",
            "target": "",
            "window": slot_id,
            "slot": slot_id[-2:],
            "disabled": "" if section else "True",
            "guid": guid_for("hubs", slot_id),
        })
        log("Hub {}: {} ({}).".format(slot_id, label, "on" if section else "off"))
    fname = "{}hubs.json".format(FILE_PREFIX)
    write_menu(fname, hubs_items)
    written.add(fname)

    # Options menu (AF3 window 1170: gear icon in the top bar, Menu button).
    if cfg.get("powermenu"):
        fname = "{}powermenu.json".format(FILE_PREFIX)
        items = [{"label": i["label"], "icon": i.get("icon", ""), "path": i["path"],
                  "target": i.get("target", ""), "guid": guid_for("powermenu", i["label"])}
                 for i in cfg["powermenu"]]
        write_menu(fname, items)
        written.add(fname)
        log("Options menu: {} item(s).".format(len(items)))

    # Remove any stale generated menu files no longer in the blueprint.
    for existing in os.listdir(MENU_DIR):
        if existing.startswith(FILE_PREFIX) and existing.endswith(".json"):
            if existing not in written:
                os.remove(os.path.join(MENU_DIR, existing))
                log("Removed stale menu file {}".format(existing))

    log("Done. {} menu file(s) + slots.json written.".format(len(written)))


if __name__ == "__main__":
    try:
        build()
    except Exception as error:  # noqa: BLE001
        log("FAILED: {}".format(error))
        sys.exit(1)
