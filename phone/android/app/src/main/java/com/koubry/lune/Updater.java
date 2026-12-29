package com.koubry.lune;

import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.os.Build;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * New versions come from the releases on GitHub. The app only says that there is
 * one; nothing is downloaded or installed before its owner taps Update (owner,
 * 2026-12-28: it installed by itself and interrupted him). Android checks that it
 * carries the same signature.
 */
final class Updater {
    private static final String LATEST = "https://api.github.com/repos/koubry02/Lune/releases/latest";
    static volatile String url = "";

    /** The newer version's name, or "". Not on the main thread. */
    static String look() { String name = ask(); return name == null ? "" : name; }

    /** The same, and null when GitHub did not answer. */
    static String ask() {
        try {
            JSONObject release = new JSONObject(new String(read(LATEST), java.nio.charset.StandardCharsets.UTF_8));
            String tag = release.getString("tag_name");
            if (!tag.startsWith("lune-1.") || Integer.parseInt(tag.substring(7)) <= BuildConfig.VERSION_CODE) return "";
            JSONArray files = release.getJSONArray("assets");
            for (int i = 0; i < files.length(); i++) {
                if (files.getJSONObject(i).getString("name").equals("Lune.apk")) { url = files.getJSONObject(i).getString("browser_download_url"); return tag.substring(5); }
            }
        } catch (Exception e) { return null; }
        return "";
    }

    private static HttpURLConnection get(String from) throws IOException {
        for (int hop = 0; hop < 5; hop++) {
            if (!from.startsWith("https://")) throw new IOException("not safe");
            HttpURLConnection c = (HttpURLConnection) new URL(from).openConnection();
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(10_000);
            c.setReadTimeout(20_000);
            c.setRequestProperty("User-Agent", "Lune");
            if (c.getResponseCode() / 100 == 3) { from = new URL(new URL(from), c.getHeaderField("Location")).toString(); c.disconnect(); continue; }
            if (c.getResponseCode() != 200) throw new IOException("answer " + c.getResponseCode());
            return c;
        }
        throw new IOException("round and round");
    }
    private static byte[] read(String from) throws IOException {
        try (InputStream in = get(from).getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            in.transferTo(out);
            return out.toByteArray();
        }
    }

    /** Hand it to Android, which asks when it has to. */
    static void install(Context c) throws IOException {
        if (url.isEmpty()) look();          // put off with Later, before the app was closed
        PackageInstaller box = c.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams how = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        how.setAppPackageName(c.getPackageName());
        HttpURLConnection from = get(url);
        int id = box.createSession(how);
        try (PackageInstaller.Session session = box.openSession(id)) {
            try (InputStream in = from.getInputStream(); OutputStream out = session.openWrite("lune", 0, from.getContentLengthLong())) {
                in.transferTo(out);
                session.fsync(out);
            }
            session.commit(PendingIntent.getBroadcast(c, id, new Intent(c, Answer.class), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_MUTABLE).getIntentSender());
        } catch (IOException | RuntimeException e) {
            box.abandonSession(id);
            throw e;
        }
    }

    public static final class Answer extends BroadcastReceiver {
        @Override public void onReceive(Context c, Intent i) {
            if (i.getIntExtra(PackageInstaller.EXTRA_STATUS, -1) != PackageInstaller.STATUS_PENDING_USER_ACTION) return;
            Intent ask = Build.VERSION.SDK_INT >= 33 ? i.getParcelableExtra(Intent.EXTRA_INTENT, Intent.class) : (Intent) i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (ask != null) c.startActivity(ask.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        }
    }
}
