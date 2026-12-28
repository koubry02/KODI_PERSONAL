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
 * New versions come from the releases on GitHub and go in by themselves while the
 * app is closed (Keep). Android checks that they carry the same signature. The
 * first time it wants its owner's word that Lune may install: that is asked in
 * the app.
 */
final class Updater {
    private static final String LATEST = "https://api.github.com/repos/koubry02/KODI_PERSONAL/releases/latest";
    static volatile String url = "";

    /** The newer version's name, or "". Not on the main thread. */
    static String look() {
        try {
            JSONObject release = new JSONObject(new String(read(LATEST), java.nio.charset.StandardCharsets.UTF_8));
            tag = release.getString("tag_name");
            if (!tag.startsWith("lune-1.") || Integer.parseInt(tag.substring(7)) <= BuildConfig.VERSION_CODE) return "";
            JSONArray files = release.getJSONArray("assets");
            for (int i = 0; i < files.length(); i++) {
                if (files.getJSONObject(i).getString("name").equals("Lune.apk")) { url = files.getJSONObject(i).getString("browser_download_url"); return tag.substring(5); }
            }
        } catch (Exception e) { /* next time */ }
        return "";
    }

    private static android.content.SharedPreferences store(Context c) { return c.getSharedPreferences("update", Context.MODE_PRIVATE); }

    /** Does Android let us do it without asking? ASKED: a version it did want to ask about. */
    static boolean alone(Context c) {
        return Build.VERSION.SDK_INT >= 31 && c.getPackageManager().canRequestPackageInstalls() && !store(c).getString("asked", "").equals(tag);
    }
    static volatile String tag = "";

    static void quietly(Context c) {
        if (MainActivity.visible || Tv.of(c).playing() || look().isEmpty() || !alone(c)) return;
        // A version that does not take is not tried for ever.
        String key = "tries " + tag;
        int tries = store(c).getInt(key, 0);
        if (tries >= 4) return;
        store(c).edit().putInt(key, tries + 1).apply();
        try { install(c, true); } catch (IOException | RuntimeException e) { /* next time */ }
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
    static void install(Context c, boolean quiet) throws IOException {
        PackageInstaller box = c.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams how = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        how.setAppPackageName(c.getPackageName());
        if (Build.VERSION.SDK_INT >= 31) how.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
        HttpURLConnection from = get(url);
        int id = box.createSession(how);
        try (PackageInstaller.Session session = box.openSession(id)) {
            try (InputStream in = from.getInputStream(); OutputStream out = session.openWrite("lune", 0, from.getContentLengthLong())) {
                in.transferTo(out);
                session.fsync(out);
            }
            session.commit(PendingIntent.getBroadcast(c, id, new Intent(c, Answer.class).putExtra("quiet", quiet).putExtra("tag", tag), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_MUTABLE).getIntentSender());
        } catch (IOException | RuntimeException e) {
            box.abandonSession(id);
            throw e;
        }
    }

    public static final class Answer extends BroadcastReceiver {
        @Override public void onReceive(Context c, Intent i) {
            if (i.getIntExtra(PackageInstaller.EXTRA_STATUS, -1) != PackageInstaller.STATUS_PENDING_USER_ACTION) return;
            if (i.getBooleanExtra("quiet", false)) {
                // Not over whatever is on the screen: the app asks when it is opened.
                store(c).edit().putString("asked", i.getStringExtra("tag")).apply();
                int id = i.getIntExtra(PackageInstaller.EXTRA_SESSION_ID, 0);
                try { c.getPackageManager().getPackageInstaller().abandonSession(id); } catch (RuntimeException e) { /* gone */ }
                return;
            }
            Intent ask = Build.VERSION.SDK_INT >= 33 ? i.getParcelableExtra(Intent.EXTRA_INTENT, Intent.class) : (Intent) i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (ask != null) c.startActivity(ask.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        }
    }
}
