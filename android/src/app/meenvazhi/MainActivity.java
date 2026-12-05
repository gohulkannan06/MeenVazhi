package app.meenvazhi;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ContentValues;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
import android.text.InputType;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.Toast;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Calendar;

/**
 * MeenVazhi for Android. The whole catalogue (harbours, months, species, photos, search) is carried
 * inside the app and served to the WebView from a private address, so it works with no connection.
 * Features that need computation on a server open that server once its address has been entered.
 */
public class MainActivity extends Activity {
    private static final String HOST = "app.meenvazhi.local";
    private static final String HOME = "https://" + HOST + "/";
    private static final int PICK_PHOTO = 1;

    private WebView web;
    private SharedPreferences prefs;
    private ValueCallback<Uri[]> fileCallback;
    private Uri cameraUri;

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

    private String server() {
        return prefs.getString("server", "");
    }

    private String lang() {
        return prefs.getString("lang", "ta");
    }

    /** Called from the page that explains a feature needs a server. */
    private final class Bridge {
        @JavascriptInterface
        public void connect() {
            runOnUiThread(MainActivity.this::askServer);
        }
    }

    private void askServer() {
        final EditText input = new EditText(this);
        input.setInputType(InputType.TYPE_TEXT_VARIATION_URI);
        input.setHint("https://yourname.pythonanywhere.com");
        input.setText(server().isEmpty() ? "http://localhost:5000" : server());
        new AlertDialog.Builder(this)
                .setTitle("MeenVazhi server address")
                .setView(input)
                .setPositiveButton("Connect", (d, w) -> {
                    String url = input.getText().toString().trim().replaceAll("/+$", "");
                    if (!url.startsWith("http://") && !url.startsWith("https://")) {
                        Toast.makeText(this, "The address must start with http:// or https://", Toast.LENGTH_LONG).show();
                        return;
                    }
                    prefs.edit().putString("server", url).apply();
                    web.loadUrl(url + "/photo-id?lang=" + lang());
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    private final class Client extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri uri = request.getUrl();
            if (HOST.equals(uri.getHost())) return false;
            if (!server().isEmpty() && uri.toString().startsWith(server())) return false;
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
            if (!HOST.equals(uri.getHost())) return null; // map tiles, weather, the optional server
            return respond(uri);
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame() && !HOST.equals(request.getUrl().getHost())) {
                Toast.makeText(MainActivity.this, "Server not reachable. Showing the built-in copy.", Toast.LENGTH_LONG).show();
                prefs.edit().remove("server").apply();
                view.loadUrl(HOME);
            }
        }
    }

    /** Map a request on the private address to a file inside the app. */
    private WebResourceResponse respond(Uri uri) {
        String path = uri.getPath() == null ? "/" : uri.getPath();
        if (path.startsWith("/static/")) return asset("site" + path, mime(path));
        if (path.equals("/search.json")) return asset("site/search.json", "application/json");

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
        if (path.equals("/")) page = "index";
        else if (path.equals("/map") || path.equals("/sources") || path.equals("/about") || path.equals("/search"))
            page = path.substring(1);
        else if (path.matches("/species/\\d+")) page = path.substring(1);
        else if (path.matches("/location/[a-z0-9-]+"))
            page = path.substring(1) + "/" + month(uri.getQueryParameter("month"));
        else if (path.equals("/photo-id") || path.equals("/identify") || path.equals("/sighting") || path.equals("/offline")) {
            if (!server().isEmpty()) return forwardAbsolute(server() + path + "?lang=" + lang());
            page = "needs-server";
        } else page = "index";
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

    private WebResourceResponse forward(String path) {
        return forwardAbsolute("https://" + HOST + path);
    }

    private static WebResourceResponse forwardAbsolute(String url) {
        String safe = url.replace("\"", "%22").replace("<", "%3C");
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

    /** Lets "choose a photo" work: gallery, files, or a new camera picture. */
    private final class Chrome extends WebChromeClient {
        @Override
        public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
            if (fileCallback != null) fileCallback.onReceiveValue(null);
            fileCallback = callback;
            Intent pick = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*");
            Intent chooser = Intent.createChooser(pick, "Photo");
            cameraUri = null;
            if (Build.VERSION.SDK_INT >= 29) { // saving a camera picture needs no permission from Android 10
                ContentValues values = new ContentValues();
                values.put(MediaStore.Images.Media.DISPLAY_NAME, "meenvazhi_" + System.currentTimeMillis() + ".jpg");
                values.put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg");
                cameraUri = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values);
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
