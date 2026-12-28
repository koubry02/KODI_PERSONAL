package com.koubry.lune;

import android.Manifest;
import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.Build;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * "A new episode is out". The TV writes the notes, sealed, with an hour on each
 * (resources/lib/news.py). This phone fetches them from the relay now and then
 * (Keep) and says them itself at their hour: nothing goes through Google.
 */
final class News {
    private static final String CHANNEL = "news";
    private static final long LATE = 12 * 3600_000L;

    private static SharedPreferences store(Context c) { return c.getSharedPreferences("news", Context.MODE_PRIVATE); }

    static boolean may(Context c) {
        return (Build.VERSION.SDK_INT < 33 || c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED)
                && c.getSystemService(NotificationManager.class).areNotificationsEnabled();
    }
    static boolean on(Context c) { return store(c).getBoolean("on", false) && may(c); }

    static void turn(Context c, boolean on) {
        store(c).edit().putBoolean("on", on).putLong("said", System.currentTimeMillis()).apply();
        if (on) say(c, new JSONObject(), 1, "Lune", "Notifications are on", null);
        arm(c);
    }
    static void forget(Context c) {
        store(c).edit().clear().apply();
        c.getSystemService(AlarmManager.class).cancel(bell(c));
    }

    /** [[time, sealed], ...] as the relay has them: all that is coming. */
    static void take(Context c, JSONArray list) {
        store(c).edit().putString("list", list.toString()).apply();
        arm(c);
    }

    private static PendingIntent bell(Context c) {
        return PendingIntent.getBroadcast(c, 0, new Intent(c, Bell.class), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private static List<JSONObject> notes(Context c) {
        List<JSONObject> out = new ArrayList<>();
        Seal seal = Tv.of(c).seal();
        if (seal == null) return out;
        try {
            JSONArray list = new JSONArray(store(c).getString("list", "[]"));
            for (int i = 0; i < list.length(); i++) {
                Seal.Opened one = seal.open("news", list.getJSONArray(i).getString(1));
                if (one != null) out.add(one.what);
            }
        } catch (JSONException e) { /* nothing then */ }
        return out;
    }

    /** Wake us for the next one. */
    static synchronized void arm(Context c) {
        AlarmManager clock = c.getSystemService(AlarmManager.class);
        clock.cancel(bell(c));
        if (!on(c)) return;
        long now = System.currentTimeMillis(), next = Long.MAX_VALUE;
        for (JSONObject n : notes(c)) {
            long at = n.optLong("at") * 1000;
            if (at > now) next = Math.min(next, at);
        }
        if (next < Long.MAX_VALUE) clock.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, next, bell(c));
    }

    /** Say what is due and was not said yet. Not on the main thread. */
    static void due(Context c) {
        long now = System.currentTimeMillis(), said = store(c).getLong("said", now);
        store(c).edit().putLong("said", now).apply();
        if (on(c)) {
            for (JSONObject n : notes(c)) {
                long at = n.optLong("at") * 1000;
                if (at > now || at <= said || now - at > LATE) continue;
                say(c, n, (n.optString("id") + n.optInt("s") + "." + n.optInt("e")).hashCode(), n.optString("t"), words(n), picture(n.optString("p")));
            }
        }
        arm(c);
    }

    /** The same words as app/js/words.js. */
    static String words(JSONObject n) {
        if (n.optInt("n") > 1) return n.optInt("e") == 1 ? "Season " + n.optInt("s") + " is out" : n.optInt("n") + " new episodes are out";
        String title = n.optString("et");
        return String.format(Locale.ROOT, "%dx%02d is out", n.optInt("s"), n.optInt("e")) + (title.isEmpty() || title.matches("(?i)(episode|tba|tbd)\\b.*") ? "" : ": " + title);
    }

    private static Bitmap picture(String url) {
        if (!url.startsWith("https://")) return null;
        try {
            HttpURLConnection from = (HttpURLConnection) new URL(url).openConnection();
            from.setConnectTimeout(3000);
            from.setReadTimeout(3000);
            try (InputStream in = from.getInputStream()) { return BitmapFactory.decodeStream(in); }
        } catch (IOException e) { return null; }
    }

    private static void say(Context c, JSONObject n, int id, String title, String text, Bitmap art) {
        NotificationManager board = c.getSystemService(NotificationManager.class);
        board.createNotificationChannel(new NotificationChannel(CHANNEL, "New episodes", NotificationManager.IMPORTANCE_DEFAULT));
        Intent open = new Intent(c, MainActivity.class).setAction("com.koubry.lune." + (n.has("id") ? "title" : "home")).putExtra("title", n.toString())
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        Notification.Builder b = new Notification.Builder(c, CHANNEL).setSmallIcon(R.drawable.ic_note).setContentTitle(title).setContentText(text).setAutoCancel(true)
                .setCategory(Notification.CATEGORY_RECOMMENDATION).setContentIntent(PendingIntent.getActivity(c, id, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT));
        if (art != null) b.setLargeIcon(art);
        try { board.notify("news", id, b.build()); } catch (SecurityException e) { /* taken away just now */ }
    }

    /** The hour has come, the phone started, or a new version is in. */
    public static final class Bell extends BroadcastReceiver {
        @Override public void onReceive(Context c, Intent i) {
            PendingResult busy = goAsync();
            Context app = c.getApplicationContext();
            new Thread(() -> { try { due(app); Keep.plan(app); } finally { busy.finish(); } }, "lune-bell").start();
        }
    }
}
