package org.mirrorsedge.research;

import android.content.SharedPreferences;
import android.graphics.RectF;

final class PadLayout {
    final int[] size;
    final RectF[] bounds;
    private final float[] x, y;

    PadLayout(int count, SharedPreferences prefs) {
        size = new int[count];
        x = new float[count]; y = new float[count];
        bounds = new RectF[count];
        for (int i = 0; i < count; ++i) {
            bounds[i] = new RectF();
            size[i] = prefs.getInt("size." + i, 100);
            x[i] = prefs.getFloat("cx." + i, -1);
            y[i] = prefs.getFloat("cy." + i, -1);
        }
    }

    void reset() {
        java.util.Arrays.fill(size, 100);
        java.util.Arrays.fill(x, -1);
        java.util.Arrays.fill(y, -1);
    }

    void save(SharedPreferences prefs) {
        SharedPreferences.Editor e = prefs.edit();
        for (int i = 0; i < size.length; ++i)
            e.putInt("size." + i, size[i]).putFloat("cx." + i, x[i]).putFloat("cy." + i, y[i]);
        e.apply();
    }

    void move(int i, float cx, float cy, int w, int h) {
        x[i] = Math.max(0, Math.min(1, cx / w));
        y[i] = Math.max(0, Math.min(1, cy / h));
    }

    RectF place(int i, float cx, float cy, float width, float height, int w, int h) {
        float factor = Math.min(size[i] / 100f, Math.min(w / width, h / height));
        float dx = factor * width / 2, dy = factor * height / 2;
        if (x[i] >= 0) cx = x[i] * w;
        if (y[i] >= 0) cy = y[i] * h;
        cx = Math.max(dx, Math.min(w - dx, cx));
        cy = Math.max(dy, Math.min(h - dy, cy));
        bounds[i].set(cx - dx, cy - dy, cx + dx, cy + dy);
        return bounds[i];
    }
}
