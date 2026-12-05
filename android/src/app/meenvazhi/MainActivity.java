package app.meenvazhi;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ContentValues;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
import android.util.Base64;
import android.util.Log;
import android.webkit.JavascriptInterface;
import android.webkit.JsResult;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Calendar;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * MeenVazhi for Android. Everything is carried inside the app and runs on the phone: harbours, months,
 * species, photos, search, identification by features and from a photo, and sighting notes. The pages
 * are served to the WebView from a private address. Only the map background and sea weather use the
 * internet, when there is a connection.
 */
public class MainActivity extends Activity {
    private static final String HOST = "app.meenvazhi.local";
    private static final String HOME = "https://" + HOST + "/";
    private static final int PICK_PHOTO = 1;
    private static final int ASK_CAMERA = 2;
    private PermissionRequest pendingCamera;

    private WebView web;
    private SharedPreferences prefs;
    private ValueCallback<Uri[]> fileCallback;
    private Uri cameraUri;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private FishModel model; // loaded on first use, only touched on the worker thread

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("meenvazhi", MODE_PRIVATE);
        getWindow().setStatusBarColor(0xFF0B5D7A);
        web = new WebView(this);
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setMediaPlaybackRequiresUserGesture(false); // the live camera preview starts by itself
        web.addJavascriptInterface(new Bridge(), "MeenVazhiApp");
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Chrome());
        if (state == null || web.restoreState(state) == null) web.loadUrl(HOME);
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    private String lang() {
        return prefs.getString("lang", "ta");
    }

    /** What the pages may ask the phone to do. */
    private final class Bridge {
        @JavascriptInterface
        public void identify(final String dataUrl, final boolean fast, final String tag) {
            worker.execute(() -> {
                String result;
                try {
                    if (model == null) model = new FishModel(MainActivity.this);
                    byte[] jpeg = decode(dataUrl);
                    result = model.identify(BitmapFactory.decodeByteArray(jpeg, 0, jpeg.length), fast);
                } catch (Throwable e) { // includes running out of memory: tell the page instead of crashing
                    Log.e("MeenVazhi", "photo identification failed", e);
                    result = "{\"error\":true}";
                }
                final String script = "window.mvPhotoResult && window.mvPhotoResult(" + result + ",'"
                        + tag.replaceAll("[^A-Za-z0-9]", "") + "')";
                runOnUiThread(() -> web.evaluateJavascript(script, null));
            });
        }

        @JavascriptInterface
        public void share(final String text, final String photoDataUrl) {
            runOnUiThread(() -> {
                Intent send = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text);
                if (Build.VERSION.SDK_INT >= 29 && photoDataUrl.indexOf(',') > 0) {
                    try {
                        Uri photo = newPicture();
                        try (OutputStream out = getContentResolver().openOutputStream(photo)) {
                            out.write(decode(photoDataUrl));
                        }
                        send.setType("image/jpeg").putExtra(Intent.EXTRA_STREAM, photo)
                                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    } catch (Exception e) {
                        Log.w("MeenVazhi", "sharing without the photo", e);
                    }
                }
                startActivity(Intent.createChooser(send, "MeenVazhi"));
            });
        }
    }

    private static byte[] decode(String dataUrl) {
        return Base64.decode(dataUrl.substring(dataUrl.indexOf(',') + 1), Base64.DEFAULT);
    }

    private Uri newPicture() {
        ContentValues values = new ContentValues();
        values.put(MediaStore.Images.Media.DISPLAY_NAME, "meenvazhi_" + System.currentTimeMillis() + ".jpg");
        values.put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg");
        return getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values);
    }

    private final class Client extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri uri = request.getUrl();
            if (HOST.equals(uri.getHost())) return false;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, uri)); // outside links open in the browser
            } catch (ActivityNotFoundException e) {
                Toast.makeText(MainActivity.this, "No app can open this link", Toast.LENGTH_SHORT).show();
            }
            return true;
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri uri = request.getUrl();
            if (!HOST.equals(uri.getHost())) return null; // map tiles and sea weather, when there is internet
            return respond(uri);
        }
    }

    /** Map a request on the private address to a file inside the app. */
    private WebResourceResponse respond(Uri uri) {
        String path = uri.getPath() == null ? "/" : uri.getPath();
        if (path.startsWith("/static/")) return asset("site" + path, mime(path));
        if (path.equals("/search.json") || path.equals("/identify.json")) return asset("site" + path, "application/json");
        if (path.equals("/local.js")) return asset("site/local.js", "application/javascript");

        if (path.startsWith("/lang/")) {
            String code = path.endsWith("/en") ? "en" : "ta";
            prefs.edit().putString("lang", code).apply();
            String next = uri.getQueryParameter("next");
            return forward(next != null && next.startsWith("/") && !next.startsWith("//")
                    ? next.replaceAll("([?&])lang=[a-z]+&?", "$1").replaceAll("[?&]$", "") : "/");
        }
        if (path.equals("/go")) {
            String slug = uri.getQueryParameter("location");
            String month = uri.getQueryParameter("month");
            return forward("/location/" + Uri.encode(slug == null ? "karaikal" : slug) + "?month=" + month(month));
        }

        String page;
        if (path.matches("/(map|sources|about|search|identify|photo-id|sighting|offline)")) page = path.substring(1);
        else if (path.matches("/species/\\d+")) page = path.substring(1);
        else if (path.matches("/location/[a-z0-9-]+"))
            page = path.substring(1) + "/" + month(uri.getQueryParameter("month"));
        else page = "index";
        return asset("site/" + lang() + "/" + page + ".html", "text/html");
    }

    private static String month(String requested) {
        try {
            int m = Integer.parseInt(requested);
            if (m >= 1 && m <= 12) return String.valueOf(m);
        } catch (NumberFormatException ignored) {
        }
        return String.valueOf(Calendar.getInstance().get(Calendar.MONTH) + 1);
    }

    private static WebResourceResponse forward(String path) {
        String safe = ("https://" + HOST + path).replace("\"", "%22").replace("<", "%3C");
        String html = "<!doctype html><meta charset=utf-8><meta http-equiv=\"refresh\" content=\"0;url=" + safe + "\">";
        return new WebResourceResponse("text/html", "utf-8",
                new ByteArrayInputStream(html.getBytes(StandardCharsets.UTF_8)));
    }

    private WebResourceResponse asset(String name, String type) {
        try {
            InputStream in = getAssets().open(name);
            return new WebResourceResponse(type, type.startsWith("image") || type.startsWith("font") ? null : "utf-8", in);
        } catch (IOException e) {
            return new WebResourceResponse("text/html", "utf-8", 404, "Not found", null,
                    new ByteArrayInputStream("<h3>Not in this copy of the app</h3><a href=\"/\">Home</a>"
                            .getBytes(StandardCharsets.UTF_8)));
        }
    }

    private static String mime(String path) {
        if (path.endsWith(".css")) return "text/css";
        if (path.endsWith(".js")) return "application/javascript";
        if (path.endsWith(".json")) return "application/json";
        if (path.endsWith(".svg")) return "image/svg+xml";
        if (path.endsWith(".png")) return "image/png";
        if (path.endsWith(".webp")) return "image/webp";
        if (path.endsWith(".woff2")) return "font/woff2";
        return "application/octet-stream";
    }

    private boolean cameraAllowed() {
        return checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        if (code != ASK_CAMERA || pendingCamera == null) return;
        if (cameraAllowed()) pendingCamera.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
        else pendingCamera.deny();
        pendingCamera = null;
    }

    /** The live camera, and "choose a photo": gallery, files, or a new camera picture. */
    private final class Chrome extends WebChromeClient {
        @Override
        public void onPermissionRequest(final PermissionRequest request) {
            runOnUiThread(() -> {
                boolean ours = HOST.equals(request.getOrigin().getHost());
                boolean video = java.util.Arrays.asList(request.getResources()).contains(PermissionRequest.RESOURCE_VIDEO_CAPTURE);
                if (!ours || !video) {
                    request.deny();
                } else if (cameraAllowed()) {
                    request.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
                } else {
                    pendingCamera = request;
                    requestPermissions(new String[]{Manifest.permission.CAMERA}, ASK_CAMERA);
                }
            });
        }

        @Override
        public boolean onJsAlert(WebView view, String url, String message, JsResult result) {
            Toast.makeText(MainActivity.this, message, Toast.LENGTH_LONG).show();
            result.confirm();
            return true;
        }

        @Override
        public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
            if (fileCallback != null) fileCallback.onReceiveValue(null);
            fileCallback = callback;
            Intent pick = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*");
            Intent chooser = Intent.createChooser(pick, "Photo");
            cameraUri = null;
            if (Build.VERSION.SDK_INT >= 29 && cameraAllowed()) { // saving the picture needs no storage permission
                cameraUri = newPicture();
                Intent camera = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, cameraUri)
                        .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{camera});
            }
            try {
                startActivityForResult(chooser, PICK_PHOTO);
            } catch (ActivityNotFoundException e) {
                fileCallback = null;
                return false;
            }
            return true;
        }
    }

    @Override
    protected void onActivityResult(int code, int result, Intent data) {
        if (code != PICK_PHOTO || fileCallback == null) return;
        Uri chosen = null;
        if (result == RESULT_OK) chosen = data != null && data.getData() != null ? data.getData() : cameraUri;
        if (cameraUri != null && !cameraUri.equals(chosen)) getContentResolver().delete(cameraUri, null, null);
        fileCallback.onReceiveValue(chosen == null ? null : new Uri[]{chosen});
        fileCallback = null;
        cameraUri = null;
    }
}
