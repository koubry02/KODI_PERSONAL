package com.koubry.lune;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.util.ArrayDeque;
import java.util.concurrent.CopyOnWriteArraySet;
import org.json.JSONObject;

/**
 * The TV as Android's own parts see it (lock screen, widget, quick settings),
 * over a line of its own: the app's page may not be open. The line is only up
 * while somebody asked for it (follow).
 */
final class Tv {
    interface Watcher { void changed(Tv tv); }

    private static Tv one;
    static synchronized Tv of(Context context) {
        if (one == null) one = new Tv(context.getApplicationContext());
        return one;
    }

    private final Context context;
    private final SharedPreferences store;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ArrayDeque<JSONObject> waiting = new ArrayDeque<>();
    final CopyOnWriteArraySet<Watcher> watchers = new CopyOnWriteArraySet<>();
    private volatile long until;
    private volatile Wire wire;
    private Thread thread;
    private String up = "", down = "";
    private long said, heard;
    private Seal seal;

    volatile boolean on;                    // the TV answers
    volatile JSONObject play = new JSONObject();
    volatile long since;                    // when "play" was true (elapsedRealtime)
    volatile Bitmap art;
    private String artOf = "";

    private Tv(Context context) { this.context = context; store = context.getSharedPreferences("tv", Context.MODE_PRIVATE); }

    // ---- linked or not ----
    boolean linked() { return store.contains("key"); }

    void link(JSONObject what) {
        store.edit().putString("host", what.optString("host")).putString("room", what.optString("room"))
                .putString("phone", what.optString("phone")).putString("key", what.optString("key")).apply();
    }

    void unlink() {
        store.edit().clear().apply();
        News.forget(context);
        until = 0;
        drop();
        set(new JSONObject(), false);
    }

    /** Our key, or null while not linked. */
    Seal seal() {
        String text = store.getString("key", "");
        if (text.isEmpty()) return null;
        byte[] key = new byte[text.length() / 2];
        for (int i = 0; i < key.length; i++) key[i] = (byte) Integer.parseInt(text.substring(i * 2, i * 2 + 2), 16);
        try { return new Seal(key); } catch (java.security.GeneralSecurityException e) { return null; }
    }

    // ---- what is coming up (News) ----
    private volatile boolean news;
    boolean wantsNews() { return news; }
    void fetchNews() {
        news = true;
        follow(14_000);
        Wire w = wire;
        if (w != null) try { w.send("{\"ask\":\"news\"}"); } catch (IOException e) { /* the next line asks */ }
    }

    // ---- what plays ----
    boolean playing() { return play.optString("t").length() > 0; }
    boolean running() { return play.optInt("on") == 1; }
    long length() { return play.optLong("of") * 1000; }
    long place() {
        long at = play.optLong("at") * 1000 + (running() ? SystemClock.elapsedRealtime() - since : 0);
        return length() > 0 ? Math.min(at, length()) : at;
    }
    String title() { return play.optString("t"); }
    String line() {
        if (!play.has("s")) return play.optString("et");
        return play.optInt("s") + "x" + String.format(java.util.Locale.ROOT, "%02d", play.optInt("e")) + (play.optString("et").isEmpty() ? "" : "  " + play.optString("et"));
    }

    /** From our own line, or from the app's page, which hears the same. */
    void set(JSONObject now, boolean there) {
        play = now;
        since = SystemClock.elapsedRealtime();
        on = there;
        String url = now.optString("w", now.optString("p"));
        if (!url.equals(artOf)) {
            artOf = url;
            art = null;
            if (url.startsWith("https://")) new Thread(() -> picture(url), "lune-art").start();
        }
        tell();
    }

    private void tell() { main.post(() -> { for (Watcher w : watchers) w.changed(this); }); }

    private void picture(String url) {
        try {
            HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
            c.setConnectTimeout(8000);
            c.setReadTimeout(8000);
            try (InputStream in = c.getInputStream()) {
                BitmapFactory.Options small = new BitmapFactory.Options();
                small.inSampleSize = 2;
                Bitmap got = BitmapFactory.decodeStream(in, null, small);
                if (got != null && url.equals(artOf)) { art = got; tell(); }
            }
        } catch (IOException e) { /* without a picture then */ }
    }

    // ---- the line ----
    /** Keep the line up for this long at least. */
    synchronized void follow(long ms) {
        if (!linked()) return;
        until = Math.max(until, SystemClock.elapsedRealtime() + ms);
        if (thread == null || !thread.isAlive()) {
            thread = new Thread(this::run, "lune-line");
            thread.start();
        }
    }

    void drop() { Wire w = wire; if (w != null) new Thread(w::close).start(); }

    /** Sent now, or as soon as the TV is there. */
    void ask(String json) {
        try {
            synchronized (waiting) {
                if (waiting.size() > 20) waiting.clear();
                waiting.add(new JSONObject(json));
            }
        } catch (org.json.JSONException e) { throw new IllegalArgumentException(e); }
        follow(12_000);
        new Thread(this::flush, "lune-ask").start();
    }

    private void flush() {
        Wire w = wire;
        if (w == null) return;
        synchronized (waiting) {
            try {
                while (!up.isEmpty() && !waiting.isEmpty()) {
                    w.send(new JSONObject().put("m", seal.seal(up, ++said, waiting.peek())).toString());
                    waiting.poll();
                }
            } catch (Exception e) { w.close(); }
        }
    }

    private void run() {
        long wait = 300;
        while (SystemClock.elapsedRealtime() < until && linked()) {
            try {
                talk();
                wait = 300;
            } catch (Exception e) {
                Wire w = wire;
                if (w != null && w.code == 4003) { unlink(); return; }
            } finally {
                Wire w = wire;
                wire = null;
                up = "";
                if (w != null) w.close();
                if (on) { on = false; tell(); }
            }
            if (SystemClock.elapsedRealtime() >= until) break;
            try { Thread.sleep(wait); } catch (InterruptedException e) { return; }
            wait = Math.min(wait * 2, 20_000);
        }
        synchronized (waiting) { waiting.clear(); }
    }

    private void talk() throws Exception {
        seal = seal();
        if (seal == null) throw new IOException("not linked");
        Wire w = wire = new Wire(store.getString("host", ""), "lune1, " + store.getString("room", "") + ", " + store.getString("phone", "") + ", " + seal.pass);
        w.patience(5000);
        if (news) w.send("{\"ask\":\"news\"}");
        String mine = "";
        long pinged = SystemClock.elapsedRealtime(), answered = pinged;
        while (SystemClock.elapsedRealtime() < until) {
            long now = SystemClock.elapsedRealtime();
            if (now - pinged > 25_000) { w.send("p"); pinged = now; }
            if (pinged > answered && now - pinged > 12_000) throw new IOException("silent");
            String got;
            try { got = w.read(); } catch (SocketTimeoutException e) { continue; }
            answered = SystemClock.elapsedRealtime();
            if (got.equals("o")) continue;
            JSONObject msg = new JSONObject(got);
            if (msg.has("news")) { news = false; News.take(context, msg.getJSONArray("news")); }
            if (msg.has("tv")) {
                up = "";
                if (msg.getInt("tv") == 1) {
                    mine = Seal.b64(Seal.random(16));
                    w.send(new JSONObject().put("m", seal.seal("hi", 0, new JSONObject().put("a", mine).put("v", 1).put("quiet", 1))).toString());
                } else set(new JSONObject(), false);
            }
            if (!msg.has("m")) continue;
            if (up.isEmpty()) {
                Seal.Opened hello = seal.open("hello:" + mine, msg.getString("m"));
                if (hello == null) continue;
                String b = hello.what.getString("b");
                synchronized (waiting) { said = heard = 0; down = "down:" + mine + ":" + b; up = "up:" + mine + ":" + b; }
                on = true;
                flush();
                continue;
            }
            Seal.Opened news = seal.open(down, msg.getString("m"));
            if (news == null || news.n <= heard) continue;
            heard = news.n;
            JSONObject playing = news.what.optJSONObject("play");
            if (playing != null) set(playing, true);
        }
    }
}
