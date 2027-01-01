package org.mirrorsedge.research;

public final class ControlMathTest {
    static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }
    static void close(float a, float b) { check(Math.abs(a - b) < 0.0001f); }

    public static void main(String[] args) {
        for (int d : new int[]{0, 5, 10, 30, 40}) {
            float last = 0;
            for (int i = 0; i <= 1000; i++) {
                float v = i / 1000f;
                float remapped = ControlMath.axis(v, d, 100);
                check(remapped >= last && remapped <= 1);
                close(remapped, -ControlMath.axis(-v, d, 100));
                if (v <= d / 100f) check(remapped == 0);
                else check(remapped > .30f);
                last = remapped;
            }
            close(last, 1);
        }
        close(ControlMath.axis(.5f, 30, 100), .5f);
        close(ControlMath.axis(.9f, 5, 200), 1);
        close(ControlMath.axis(Float.NaN, 5, 100), 0);
        ControlMath.Swipe swipe = new ControlMath.Swipe();
        int[] counts = new int[2];
        ControlMath.Motion move = (dx, dy) -> { counts[0] += dx; counts[1] += dy; };
        swipe.begin(10, 10);
        for (int i = 1; i <= 100; ++i) swipe.move(10 + i, 10 - i, .25f, move);
        check(counts[0] == 25 && counts[1] == -25);
        swipe.begin(900, 200);
        swipe.move(900, 200, 1, move);
        check(counts[0] == 25 && counts[1] == -25);
        long[] samples = new long[200];
        java.util.Arrays.fill(samples, 10000000);
        samples[0] = 30000000; samples[10] = 50000000;
        float[] rates = ControlMath.rates(samples);
        close(rates[0], 200f / 2.06f);
        close(rates[1], 25);
        System.out.println("OK stick range, thresholds, gain, swipe precision, re-grab, FPS and 1% low");
    }
}
