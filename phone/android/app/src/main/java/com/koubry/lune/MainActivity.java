package com.koubry.lune;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.view.ViewTreeObserver;
import android.view.WindowInsets;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.window.OnBackInvokedDispatcher;
import java.io.IOException;
import java.util.Map;
import org.json.JSONObject;

/** The app: the same screens as on the iPhone, carried inside, with Android's own things around them. */
public final class MainActivity extends Activity {
    private static final String HOME = "https://lune.local/";      // never leaves the phone: answered from the app's files
    private static final int CAMERA = 7, NEWS = 8;
    private volatile long looked;
    private static final Map<String, String> KINDS = Map.of("html", "text/html", "css", "text/css", "js", "text/javascript", "svg", "image/svg+xml",
            "png", "image/png", "woff2", "font/woff2", "txt", "text/plain");
    private WebView web;
    private PermissionRequest asked;
    private volatile boolean ready;
    private int top, bottom, keyboard;

    @SuppressLint("SetJavaScriptEnabled")
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        web = new WebView(this);
        web.setBackgroundColor(Color.BLACK);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.setVerticalScrollBarEnabled(false);
        web.setHapticFeedbackEnabled(false);                        // ours come from the page
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setTextZoom(100);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.addJavascriptInterface(new Page(), "LuneAndroid");
        web.setWebViewClient(new Files());
        web.setWebChromeClient(new WebChromeClient() {
            /** Android's own grey play sign, before a video has its first picture. */
            @Override public Bitmap getDefaultVideoPoster() { return Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888); }
            @Override public void onPermissionRequest(PermissionRequest request) { runOnUiThread(() -> camera(request)); }
        });
        setContentView(web);
        web.setOnApplyWindowInsetsListener((v, all) -> { room(all); return Build.VERSION.SDK_INT >= 30 ? WindowInsets.CONSUMED : all.consumeSystemWindowInsets(); });
        // The moon stays until the first screen is drawn.
        web.getViewTreeObserver().addOnPreDrawListener(new ViewTreeObserver.OnPreDrawListener() {
            final long since = System.currentTimeMillis();
            @Override public boolean onPreDraw() {
                if (!ready && System.currentTimeMillis() - since < 2500) return false;
                web.getViewTreeObserver().removeOnPreDrawListener(this);
                return true;
            }
        });
        if (Build.VERSION.SDK_INT >= 33) getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::goBack);
        web.loadUrl(HOME + start(getIntent()));
        Keep.plan(this);
    }

    /** Is there a newer version? Only said; the page asks, and update() does it. */
    private void lookForNewer() {
        if (System.currentTimeMillis() - looked < 30 * 60_000L) return;
        looked = System.currentTimeMillis();
        new Thread(() -> {
            String name = Updater.ask();
            if (name == null) { looked = 0; return; }           // no answer: at the next opening again
            if (!name.isEmpty()) web.postDelayed(() -> js("newer(" + JSONObject.quote(name) + ")"), 2500);
        }, "lune-newer").start();
    }

    /** Where to begin: a tab, a text to look up, or a code from the TV. */
    private String start(Intent i) {
        String action = String.valueOf(i.getAction());
        if (Intent.ACTION_VIEW.equals(action) && i.getData() != null && i.getData().getPath() != null) {
            String code = i.getData().getPath().substring(1);
            return code.matches("[\\w-]{22}\\.[\\w-]{6}\\.[\\w-]{43}") ? "#p=" + code : "";
        }
        CharSequence text = Intent.ACTION_SEND.equals(action) ? i.getCharSequenceExtra(Intent.EXTRA_TEXT)
                : Intent.ACTION_PROCESS_TEXT.equals(action) ? i.getCharSequenceExtra(Intent.EXTRA_PROCESS_TEXT) : null;
        if (text != null) {                 // YouTube puts the name of the video in the subject
            String said = (i.getStringExtra(Intent.EXTRA_SUBJECT) != null ? i.getStringExtra(Intent.EXTRA_SUBJECT) + " " : "") + text;
            return "?q=" + Uri.encode(said.substring(0, Math.min(600, said.length())));
        }
        if (action.equals("com.koubry.lune.title")) return "?open=" + Uri.encode(title(i));
        return action.startsWith("com.koubry.lune.") ? "?tab=" + action.substring(16) : "";
    }

    /** The series of a tapped notification, as JSON and nothing else. */
    private static String title(Intent i) {
        try { return new JSONObject(String.valueOf(i.getStringExtra("title"))).toString(); } catch (org.json.JSONException e) { return "{}"; }
    }

    @Override protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        String where = start(i);
        if (where.startsWith("#")) web.loadUrl(HOME + "?again=" + System.currentTimeMillis() + where);
        else if (where.startsWith("?q=")) js("look(" + JSONObject.quote(Uri.decode(where.substring(3))) + ")");
        else if (where.startsWith("?open=")) js("open(" + title(i) + ")");
        else if (where.startsWith("?tab=")) js("show(" + JSONObject.quote(where.substring(5)) + ")");
    }

    private void js(String what) { web.evaluateJavascript("window.lune&&lune." + what, null); }

    private void room(WindowInsets all) {
        float d = getResources().getDisplayMetrics().density;
        if (Build.VERSION.SDK_INT >= 30) {
            Insets bars = all.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            top = Math.round(bars.top / d);
            bottom = Math.round(bars.bottom / d);
            keyboard = Math.round(all.getInsets(WindowInsets.Type.ime()).bottom / d);
        } else {
            top = Math.round(all.getSystemWindowInsetTop() / d);
            int under = Math.round(all.getSystemWindowInsetBottom() / d);
            keyboard = under > 120 ? under : 0;
            if (keyboard == 0) bottom = under;
        }
        js("room(" + top + "," + bottom + "," + keyboard + ")");
    }

    private void goBack() {
        web.evaluateJavascript("window.lune?lune.back():false", used -> { if (!"true".equals(used)) moveTaskToBack(true); });
    }
    @SuppressLint("GestureBackNavigation")
    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() { goBack(); }

    @Override protected void onStart() { super.onStart(); lookForNewer(); }
    @Override protected void onResume() { super.onResume(); web.onResume(); js("wake()"); }
    @Override protected void onPause() { web.onPause(); super.onPause(); }
    @Override protected void onDestroy() { web.destroy(); super.onDestroy(); }

    // ---- the camera, for the code on the TV ----
    private void camera(PermissionRequest request) {
        if (!request.getOrigin().toString().startsWith("https://lune.local")) { request.deny(); return; }
        if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            request.grant(new String[] {PermissionRequest.RESOURCE_VIDEO_CAPTURE});
            return;
        }
        asked = request;
        requestPermissions(new String[] {Manifest.permission.CAMERA}, CAMERA);
    }
    @Override public void onRequestPermissionsResult(int code, String[] names, int[] results) {
        super.onRequestPermissionsResult(code, names, results);
        if (code == NEWS) {
            if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) turnNews();
            else if (Build.VERSION.SDK_INT >= 33 && !shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS)) newsPage();
            return;
        }
        if (code != CAMERA || asked == null) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) asked.grant(new String[] {PermissionRequest.RESOURCE_VIDEO_CAPTURE}); else asked.deny();
        asked = null;
    }

    // ---- new episodes ----
    private void turnNews() {
        if (!News.may(this)) { newsPage(); return; }
        News.turn(this, true);
        js("newsState()");
    }
    private void newsPage() {
        startActivity(new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, getPackageName()));
    }

    // ---- the app's files, and nothing else ----
    private final class Files extends WebViewClient {
        @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri at = request.getUrl();
            if (!"lune.local".equals(at.getHost())) return null;
            String name = at.getPath() == null || at.getPath().equals("/") ? "/index.html" : at.getPath();
            try {
                String kind = KINDS.getOrDefault(name.substring(name.lastIndexOf('.') + 1), "application/octet-stream");
                return new WebResourceResponse(kind, kind.startsWith("text") || kind.contains("svg") ? "utf-8" : null, getAssets().open("app" + name));
            } catch (IOException e) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not here", Map.of(), null);
            }
        }
        @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            if ("lune.local".equals(request.getUrl().getHost())) return false;
            try { startActivity(new Intent(Intent.ACTION_VIEW, request.getUrl())); } catch (RuntimeException e) { /* nothing opens it */ }
            return true;
        }
        @Override public void onPageFinished(WebView view, String url) { js("room(" + top + "," + bottom + "," + keyboard + ")"); }
        @Override public boolean onRenderProcessGone(WebView view, android.webkit.RenderProcessGoneDetail detail) { recreate(); return true; }
    }

    // ---- what the page may ask of Android ----
    private final class Page {
        @JavascriptInterface public String model() {
            String name = android.provider.Settings.Global.getString(getContentResolver(), "device_name");
            return name == null || name.isEmpty() ? Build.MODEL : name;
        }
        @JavascriptInterface public void ready() { ready = true; web.postInvalidate(); }
        @JavascriptInterface public void tick(String kind) {
            int what = "hold".equals(kind) ? HapticFeedbackConstants.LONG_PRESS : "done".equals(kind) && Build.VERSION.SDK_INT >= 30 ? HapticFeedbackConstants.CONFIRM : HapticFeedbackConstants.CONTEXT_CLICK;
            runOnUiThread(() -> getWindow().getDecorView().performHapticFeedback(what));
        }
        @JavascriptInterface public void linked(String json) {
            try { Tv.of(MainActivity.this).link(new JSONObject(json)); } catch (org.json.JSONException e) { /* the page made it */ }
            runOnUiThread(() -> TvWidget.draw(MainActivity.this));
        }
        @JavascriptInterface public void unlinked() {
            Tv.of(MainActivity.this).unlink();
            runOnUiThread(() -> { stopService(new Intent(MainActivity.this, TvService.class)); TvWidget.draw(MainActivity.this); });
        }
        /** Something plays: it goes on the lock screen from here. */
        @JavascriptInterface public void playing(String json) {
            Tv tv = Tv.of(MainActivity.this);
            try { tv.set(new JSONObject(json), true); } catch (org.json.JSONException e) { return; }
            if (tv.playing()) runOnUiThread(() -> { if (hasWindowFocus()) TvService.follow(MainActivity.this); });
        }
        @JavascriptInterface public String newsState() { return News.on(MainActivity.this) ? "on" : "off"; }
        @JavascriptInterface public void askNews() {
            runOnUiThread(() -> {
                if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                    requestPermissions(new String[] {Manifest.permission.POST_NOTIFICATIONS}, NEWS);
                } else turnNews();
            });
        }
        @JavascriptInterface public void stopNews() { News.turn(MainActivity.this, false); }
        @JavascriptInterface public void news(String list) {
            try { News.take(getApplicationContext(), new org.json.JSONArray(list)); } catch (org.json.JSONException e) { /* the page made it */ }
        }
        /** "Check for update" in About. Null when nobody could be asked. */
        @JavascriptInterface public void check() {
            new Thread(() -> {
                String name = Updater.ask();
                web.post(() -> js("checked(" + (name == null ? "null" : JSONObject.quote(name)) + ")"));
            }, "lune-check").start();
        }
        @JavascriptInterface public void update() {
            new Thread(() -> {
                try { Updater.install(MainActivity.this); } catch (IOException | RuntimeException e) { web.post(() -> js("say('The download did not work. Try again later.')")); }
            }, "lune-update").start();
        }
    }
}
