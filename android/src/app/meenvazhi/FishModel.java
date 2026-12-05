package app.meenvazhi;

import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtSession;
import android.content.Context;
import android.graphics.Bitmap;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.util.Collections;

/**
 * The photo identification model, run on the phone. Same recipe as app/services/photoid.py:
 * temperature-scaled softmax averaged over the sizes and mirrored views chosen on validation photos.
 */
final class FishModel {
    private final OrtEnvironment env = OrtEnvironment.getEnvironment();
    private final OrtSession session;
    private final JSONObject meta;

    FishModel(Context context) throws Exception {
        meta = new JSONObject(readText(context, "model/labels.json"));
        long expected = assetLength(context, "model/fishid.onnx");
        File file = new File(context.getFilesDir(), "fishid-" + expected + ".onnx");
        if (!file.exists() || file.length() != expected) { // copied out once: the runtime reads it from a file
            File part = new File(file.getPath() + ".part");
            try (InputStream in = context.getAssets().open("model/fishid.onnx");
                 OutputStream out = new FileOutputStream(part)) {
                copy(in, out);
            }
            if (!part.renameTo(file)) throw new IOException("could not store the model");
        }
        OrtSession.SessionOptions options = new OrtSession.SessionOptions();
        options.setIntraOpNumThreads(Math.max(1, Math.min(4, Runtime.getRuntime().availableProcessors())));
        session = env.createSession(file.getPath(), options);
    }

    /** fast = one look at the training size, for the live camera; otherwise the full multi-view recipe. */
    String identify(Bitmap photo, boolean fast) throws Exception {
        int size = meta.getInt("input_size");
        double temperature = meta.getDouble("temperature");
        JSONObject inference = fast ? null : meta.optJSONObject("inference");
        JSONArray mults = inference == null ? new JSONArray().put(1.0) : inference.getJSONArray("mults");
        boolean mirror = inference != null && inference.optBoolean("mirror");
        JSONArray classes = meta.getJSONArray("classes");
        double[] total = new double[classes.length()];
        int views = mults.length() * (mirror ? 2 : 1);
        for (int m = 0; m < mults.length(); m++) {
            int side = (int) Math.round(size * mults.getDouble(m) / 4.0) * 4;
            for (int flip = 0; flip < (mirror ? 2 : 1); flip++) {
                double[] p = softmax(run(photo, side, flip == 1), temperature);
                for (int i = 0; i < total.length; i++) total[i] += p[i] / views;
            }
        }
        JSONArray top = new JSONArray();
        boolean[] used = new boolean[total.length];
        for (int n = 0; n < 5 && n < total.length; n++) {
            int best = -1;
            for (int i = 0; i < total.length; i++) if (!used[i] && (best < 0 || total[i] > total[best])) best = i;
            used[best] = true;
            top.put(new JSONObject().put("aphia", classes.getJSONObject(best).getInt("aphia_id")).put("p", total[best]));
        }
        // a single look needs more confidence than the full recipe before a species is named
        double threshold = fast ? meta.optDouble("single_view_threshold", 0.8) : meta.optDouble("answer_threshold", 0.8);
        return new JSONObject().put("top", top).put("threshold", threshold).toString();
    }

    private float[] run(Bitmap photo, int side, boolean mirrored) throws Exception {
        Bitmap scaled = Bitmap.createScaledBitmap(photo, side, side, true);
        int[] pixels = new int[side * side];
        scaled.getPixels(pixels, 0, side, 0, 0, side, side);
        float[] mean = floats(meta.getJSONArray("mean"));
        float[] std = floats(meta.getJSONArray("std"));
        FloatBuffer data = ByteBuffer.allocateDirect(3 * side * side * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
        for (int channel = 0; channel < 3; channel++) {
            int shift = 16 - 8 * channel; // red, green, blue
            for (int y = 0; y < side; y++) {
                for (int x = 0; x < side; x++) {
                    int pixel = pixels[y * side + (mirrored ? side - 1 - x : x)];
                    data.put((((pixel >> shift) & 0xFF) / 255f - mean[channel]) / std[channel]);
                }
            }
        }
        data.rewind();
        try (OnnxTensor input = OnnxTensor.createTensor(env, data, new long[]{1, 3, side, side});
             OrtSession.Result result = session.run(
                     Collections.singletonMap(session.getInputNames().iterator().next(), input))) {
            return ((float[][]) result.get(0).getValue())[0];
        }
    }

    private static double[] softmax(float[] logits, double temperature) {
        double max = -Double.MAX_VALUE;
        double sum = 0;
        for (float v : logits) max = Math.max(max, v / temperature);
        double[] p = new double[logits.length];
        for (int i = 0; i < p.length; i++) sum += p[i] = Math.exp(logits[i] / temperature - max);
        for (int i = 0; i < p.length; i++) p[i] /= sum;
        return p;
    }

    private static float[] floats(JSONArray a) throws Exception {
        float[] out = new float[a.length()];
        for (int i = 0; i < out.length; i++) out[i] = (float) a.getDouble(i);
        return out;
    }

    private static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] buffer = new byte[1 << 16];
        for (int n; (n = in.read(buffer)) > 0; ) out.write(buffer, 0, n);
    }

    private static long assetLength(Context context, String name) throws IOException {
        try (InputStream in = context.getAssets().open(name)) {
            byte[] buffer = new byte[1 << 16];
            long total = 0;
            for (int n; (n = in.read(buffer)) > 0; ) total += n;
            return total;
        }
    }

    private static String readText(Context context, String name) throws IOException {
        try (InputStream in = context.getAssets().open(name)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            copy(in, out);
            return out.toString("UTF-8");
        }
    }
}
