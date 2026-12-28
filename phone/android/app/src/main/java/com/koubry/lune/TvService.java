package com.koubry.lune;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.graphics.Bitmap;
import android.graphics.drawable.Icon;
import android.media.MediaMetadata;
import android.media.session.MediaSession;
import android.media.session.PlaybackState;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;

/** What plays on the TV, on the lock screen and with the headset's buttons. */
public final class TvService extends Service implements Tv.Watcher {
    static final String FOLLOW = "follow", DO = "do", WHAT = "what";
    private static final String CHANNEL = "tv";
    private static final int ID = 1;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Runnable end = this::finish;
    private MediaSession session;
    private Tv tv;
    private Bitmap shownArt;

    /** From the app while it is open: Android lets a service start then. */
    static void follow(Context c) { start(c, new Intent(c, TvService.class).setAction(FOLLOW)); }

    static Intent intent(Context c, String what) {
        return new Intent(c, TvService.class).setAction(DO).putExtra(WHAT, what).setData(android.net.Uri.parse("lune:" + what.hashCode()));
    }
    static PendingIntent button(Context c, String what) {
        return PendingIntent.getForegroundService(c, 0, intent(c, what), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }
    private static void start(Context c, Intent i) {
        try { c.startForegroundService(i); } catch (IllegalStateException e) { /* the app just went away */ }
    }
    static PendingIntent open(Context c, String tab) {
        return PendingIntent.getActivity(c, tab.hashCode(), new Intent(c, MainActivity.class).setAction("com.koubry.lune." + tab), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    @Override public void onCreate() {
        super.onCreate();
        tv = Tv.of(this);
        NotificationChannel channel = new NotificationChannel(CHANNEL, "On the TV", NotificationManager.IMPORTANCE_LOW);
        channel.setShowBadge(false);
        channel.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        getSystemService(NotificationManager.class).createNotificationChannel(channel);
        session = new MediaSession(this, "Lune");
        session.setSessionActivity(open(this, "remote"));
        session.setCallback(new MediaSession.Callback() {
            @Override public void onPlay() { tv.ask("{\"c\":\"play\"}"); }
            @Override public void onPause() { tv.ask("{\"c\":\"pause\"}"); }
            @Override public void onStop() { tv.ask("{\"c\":\"pause\"}"); }
            @Override public void onSeekTo(long pos) { tv.ask("{\"c\":\"seek\",\"to\":" + pos / 1000 + "}"); }
            @Override public void onRewind() { tv.ask("{\"c\":\"seek\",\"by\":-10}"); }
            @Override public void onFastForward() { tv.ask("{\"c\":\"seek\",\"by\":30}"); }
            @Override public void onSkipToNext() { tv.ask(tv.play.has("s") ? "{\"c\":\"next\"}" : "{\"c\":\"seek\",\"by\":30}"); }
            @Override public void onSkipToPrevious() { onRewind(); }
            @Override public void onCustomAction(String action, Bundle extras) { tv.ask(action); }
        });
        tv.watchers.add(this);
        show();
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        show();                                 // Android wants it within seconds, every time
        if (intent != null && DO.equals(intent.getAction())) tv.ask(intent.getStringExtra(WHAT));
        tv.follow(30_000);
        later();
        return START_NOT_STICKY;
    }

    @Override public void changed(Tv tv) {
        if (tv.playing()) tv.follow(60_000);
        show();
        later();
    }

    /** Nothing plays, or the TV is gone: leave the lock screen after a while. */
    private void later() {
        main.removeCallbacks(end);
        if (tv.playing()) main.postDelayed(this::again, 40_000);
        else main.postDelayed(end, 25_000);
    }
    private void again() {
        main.removeCallbacksAndMessages(null);
        if (tv.playing() && tv.on) tv.follow(60_000);
        later();
        if (!tv.on) main.postDelayed(end, 90_000);
    }
    private void finish() {
        if (tv.playing() && tv.on) return;
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    private void show() {
        boolean on = tv.playing(), going = tv.running();
        long can = PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_PLAY_PAUSE | PlaybackState.ACTION_REWIND | PlaybackState.ACTION_FAST_FORWARD;
        if (tv.length() > 0) can |= PlaybackState.ACTION_SEEK_TO;
        PlaybackState.Builder state = new PlaybackState.Builder()
                .setState(!on ? PlaybackState.STATE_NONE : going ? PlaybackState.STATE_PLAYING : PlaybackState.STATE_PAUSED, tv.place(), going ? 1f : 0f)
                .addCustomAction("{\"c\":\"seek\",\"by\":-10}", "Back 10 seconds", R.drawable.ic_less)
                .addCustomAction("{\"c\":\"seek\",\"by\":30}", "Forward 30 seconds", R.drawable.ic_more);
        if (tv.play.has("s")) state.addCustomAction("{\"c\":\"next\"}", "Next episode", R.drawable.ic_next);
        session.setPlaybackState(state.setActions(can).build());
        MediaMetadata.Builder about = new MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE, on ? tv.title() : "Lune")
                .putString(MediaMetadata.METADATA_KEY_ARTIST, on ? tv.line() : "Joining your TV").putLong(MediaMetadata.METADATA_KEY_DURATION, tv.length());
        if (tv.art != null) about.putBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART, tv.art);
        session.setMetadata(about.build());
        session.setActive(on);

        Notification.Builder n = new Notification.Builder(this, CHANNEL).setSmallIcon(R.drawable.ic_note).setContentTitle(on ? tv.title() : "Lune")
                .setContentText(on ? tv.line() : "Joining your TV").setContentIntent(open(this, "remote")).setVisibility(Notification.VISIBILITY_PUBLIC)
                .setOngoing(true).setShowWhen(false).setOnlyAlertOnce(true).setCategory(Notification.CATEGORY_TRANSPORT);
        if (tv.art != null) n.setLargeIcon(tv.art);
        n.addAction(action(R.drawable.ic_less, "Back 10 seconds", "{\"c\":\"seek\",\"by\":-10}"));
        n.addAction(going ? action(R.drawable.ic_pause, "Pause", "{\"c\":\"pause\"}") : action(R.drawable.ic_play, "Play", "{\"c\":\"play\"}"));
        n.addAction(action(R.drawable.ic_more, "Forward 30 seconds", "{\"c\":\"seek\",\"by\":30}"));
        n.setStyle(new Notification.MediaStyle().setMediaSession(session.getSessionToken()).setShowActionsInCompactView(0, 1, 2));
        startForeground(ID, n.build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
        TvWidget.draw(this);
    }
    private Notification.Action action(int icon, String name, String what) {
        return new Notification.Action.Builder(Icon.createWithResource(this, icon), name, button(this, what)).build();
    }

    @Override public void onDestroy() {
        tv.watchers.remove(this);
        main.removeCallbacksAndMessages(null);
        session.release();
        TvWidget.draw(this);
        super.onDestroy();
    }
    @Override public IBinder onBind(Intent intent) { return null; }
}
