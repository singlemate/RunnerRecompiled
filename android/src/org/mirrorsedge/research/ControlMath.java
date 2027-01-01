package org.mirrorsedge.research;

final class ControlMath {
    // DefaultInput.ini applies a 0.30 dead zone separately to each GBA gamepad axis.
    // Invert it after applying the user's threshold. Full travel stays at 1.
    static float axis(float value, int dead, int gain) {
        if (!Float.isFinite(value)) return 0;
        float d = Math.max(0, Math.min(50, dead)) / 100f;
        float amount = Math.abs(value) - d;
        if (amount <= 0) return 0;
        float scaled = Math.min(1, amount / (1 - d) * gain / 100f);
        return Math.copySign(.30f + .70f * scaled, value);
    }

    // Keep fractional mouse counts, so slow swipes work at high touch sample rates.
    static final class Swipe {
        float x, y, fx, fy;
        void begin(float x, float y) {
            this.x = x; this.y = y; fx = fy = 0;
        }
        void move(float nx, float ny, float gain, Motion output) {
            fx += (nx - x) * gain;
            fy += (ny - y) * gain;
            x = nx; y = ny;
            int dx = Math.round(fx), dy = Math.round(fy);
            fx -= dx; fy -= dy;
            if (dx != 0 || dy != 0) output.move(dx, dy);
        }
    }
    interface Motion { void move(int dx, int dy); }

    // Mean FPS and reciprocal of the mean duration of the slowest 1% of frames.
    static float[] rates(long[] ns) {
        if (ns.length == 0) return new float[]{0, 0};
        java.util.Arrays.sort(ns);
        long total = 0, slow = 0;
        int count = (ns.length + 99) / 100;
        for (int i = 0; i < ns.length; ++i) {
            total += ns[i];
            if (i >= ns.length - count) slow += ns[i];
        }
        return new float[]{1e9f * ns.length / total, 1e9f * count / slow};
    }
}
