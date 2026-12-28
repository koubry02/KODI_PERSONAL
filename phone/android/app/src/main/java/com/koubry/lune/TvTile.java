package com.koubry.lune;

import android.annotation.SuppressLint;
import android.content.Intent;
import android.graphics.drawable.Icon;
import android.os.Build;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;

/** Quick settings: pause the TV, or open the remote when nothing plays. */
public final class TvTile extends TileService implements Tv.Watcher {
    @Override public void onStartListening() {
        Tv tv = Tv.of(this);
        tv.watchers.add(this);
        tv.follow(20_000);
        changed(tv);
    }
    @Override public void onStopListening() { Tv.of(this).watchers.remove(this); }

    @Override public void changed(Tv tv) {
        Tile tile = getQsTile();
        if (tile == null) return;
        boolean on = tv.playing();
        tile.setState(on && tv.running() ? Tile.STATE_ACTIVE : Tile.STATE_INACTIVE);
        tile.setLabel(on ? tv.title() : "TV");
        tile.setSubtitle(!on ? "Remote" : tv.running() ? "Playing" : "Paused");
        tile.setIcon(Icon.createWithResource(this, !on ? R.drawable.ic_note : tv.running() ? R.drawable.ic_pause : R.drawable.ic_play));
        tile.updateTile();
    }

    @SuppressLint("StartActivityAndCollapseDeprecated")
    @Override public void onClick() {
        Tv tv = Tv.of(this);
        if (tv.playing()) { tv.ask(tv.running() ? "{\"c\":\"pause\"}" : "{\"c\":\"play\"}"); return; }
        if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(TvService.open(this, "remote"));
        else startActivityAndCollapse(new Intent(this, MainActivity.class).setAction("com.koubry.lune.remote").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
    }
}
