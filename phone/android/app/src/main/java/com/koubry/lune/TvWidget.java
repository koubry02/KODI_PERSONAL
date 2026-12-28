package com.koubry.lune;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.view.View;
import android.widget.RemoteViews;

/** What plays on the TV, on the home screen, with pause and skip. */
public final class TvWidget extends AppWidgetProvider {
    @Override public void onUpdate(Context context, AppWidgetManager manager, int[] ids) { draw(context); }

    static void draw(Context c) {
        AppWidgetManager manager = AppWidgetManager.getInstance(c);
        ComponentName us = new ComponentName(c, TvWidget.class);
        if (manager == null || manager.getAppWidgetIds(us).length == 0) return;
        Tv tv = Tv.of(c);
        boolean on = tv.playing();
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget);
        v.setTextViewText(R.id.title, on ? tv.title() : "Lune");
        v.setTextViewText(R.id.sub, on ? tv.line().isEmpty() ? "On the TV now" : tv.line() : tv.linked() ? "Nothing is playing" : "Open it to link your TV");
        if (on && tv.art != null) v.setImageViewBitmap(R.id.art, tv.art); else v.setImageViewResource(R.id.art, R.mipmap.ic_front);
        for (int id : new int[] {R.id.less, R.id.pause, R.id.more}) v.setViewVisibility(id, on ? View.VISIBLE : View.GONE);
        v.setViewVisibility(R.id.find, on ? View.GONE : View.VISIBLE);
        v.setImageViewResource(R.id.pause, tv.running() ? R.drawable.ic_pause : R.drawable.ic_play);
        v.setContentDescription(R.id.pause, tv.running() ? "Pause" : "Play");
        v.setOnClickPendingIntent(R.id.less, TvService.button(c, "{\"c\":\"seek\",\"by\":-10}"));
        v.setOnClickPendingIntent(R.id.pause, TvService.button(c, tv.running() ? "{\"c\":\"pause\"}" : "{\"c\":\"play\"}"));
        v.setOnClickPendingIntent(R.id.more, TvService.button(c, "{\"c\":\"seek\",\"by\":30}"));
        v.setOnClickPendingIntent(R.id.find, TvService.open(c, "find"));
        v.setOnClickPendingIntent(android.R.id.background, TvService.open(c, on ? "remote" : "home"));
        manager.updateAppWidget(us, v);
    }
}
