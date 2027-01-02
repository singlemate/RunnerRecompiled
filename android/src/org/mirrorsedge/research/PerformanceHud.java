package org.mirrorsedge.research;

import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.HardwarePropertiesManager;
import android.widget.TextView;
import java.util.Locale;
import java.util.function.BooleanSupplier;

final class PerformanceHud extends TextView implements Runnable {
    private BooleanSupplier ready;
    private String temperatures = "";
    private int tick;
    private boolean cpuRestricted;
    private final java.util.concurrent.ExecutorService sensors =
        java.util.concurrent.Executors.newSingleThreadExecutor();
    private java.io.File soc;
    private boolean searched;
    private volatile String chip = "SoC —";

    // Read only explicitly labelled, publicly readable chip sensors. No CPU/battery guessing.
    private String readChip() {
        if (!searched) {
            searched = true;
            java.io.File[] zones = new java.io.File("/sys/class/thermal").listFiles();
            if (zones != null) for (java.io.File zone : zones) {
                if (!zone.getName().startsWith("thermal_zone")) continue;
                try {
                    String label = line(new java.io.File(zone, "type")).toLowerCase(Locale.ROOT);
                    if (!label.matches("soc([_-](thermal|temp|therm|tsens))?[0-9]*")) continue;
                    java.io.File value = new java.io.File(zone, "temp");
                    if (value.canRead()) { soc = value; break; }
                } catch (java.io.IOException | SecurityException ignored) {}
            }
        }
        if (soc != null) {
            try {
                float c = Integer.parseInt(line(soc)) / 1000f;
                if (c >= -30 && c <= 160) return String.format(Locale.US, "SoC %.1f°C", c);
            } catch (java.io.IOException | NumberFormatException | SecurityException ignored) {}
        }
        return "SoC —";
    }

    private static String line(java.io.File file) throws java.io.IOException {
        try (java.io.BufferedReader reader = new java.io.BufferedReader(new java.io.FileReader(file))) {
            String s = reader.readLine();
            return s == null ? "" : s.trim();
        }
    }

    @Override protected void onDetachedFromWindow() {
        removeCallbacks(this);
        sensors.shutdownNow();
        super.onDetachedFromWindow();
    }

    private final java.io.File profile;
    private volatile String details = "";
    private final java.util.concurrent.atomic.AtomicBoolean reading = new java.util.concurrent.atomic.AtomicBoolean();

    PerformanceHud(Context c, java.io.File profile) {
        super(c);
        this.profile = profile;
        setTextSize(12);
        setTextColor(0xffffffff);
        setBackgroundColor(0xb0181818);
        int p = LauncherUi.dp(c, 6);
        setPadding(p, p, p, p);
        setVisibility(GONE);
    }

    void start(BooleanSupplier started) {
        ready = started;
        tick = 0;
        removeCallbacks(this);
        post(this);
    }

    void stop() {
        removeCallbacks(this);
        if (ready != null && ready.getAsBoolean()) PcGameActivity.nativeFrames(false);
        setVisibility(GONE);
    }

    private String temperatures() {
        Context c = getContext();
        Intent battery = c.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        String bat = "—", cpu = "—";
        if (battery != null && battery.hasExtra(BatteryManager.EXTRA_TEMPERATURE))
            bat = String.format(Locale.US, "%.1f°C", battery.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, 0) / 10f);
        // Android often reserves CPU readings for device owners. Never substitute battery temperature.
        HardwarePropertiesManager hp = c.getSystemService(HardwarePropertiesManager.class);
        if (!cpuRestricted && hp != null) {
            try {
                float max = -Float.MAX_VALUE;
                for (float v : hp.getDeviceTemperatures(HardwarePropertiesManager.DEVICE_TEMPERATURE_CPU,
                        HardwarePropertiesManager.TEMPERATURE_CURRENT))
                    if (Float.isFinite(v) && v > -50 && v < 180) max = Math.max(max, v);
                if (max > -50) cpu = Math.round(max) + "°C";
            } catch (SecurityException | UnsupportedOperationException denied) { cpuRestricted = true; }
        }
        return (cpu.equals("—") ? "" : "CPU " + cpu + "   ") + "BAT " + bat;
    }

    @Override public void run() {
        if (ready.getAsBoolean()) {
            long[] times = PcGameActivity.nativeFrames(true);
            if (tick++ % 5 == 0) {
                temperatures = temperatures();
                if (!sensors.isShutdown()) sensors.execute(() -> chip = readChip());
            }
            if (profile != null && !sensors.isShutdown() && reading.compareAndSet(false, true)) {
                sensors.execute(() -> {
                    try { details = GraphicsSample.latest(profile); }
                    catch (java.io.IOException | RuntimeException e) { details = "\nD3D9 / Vulkan —"; }
                    finally { reading.set(false); }
                });
            }
            if (times != null) {
                float[] stats = ControlMath.rates(times);
                String low = times.length >= 100 ? String.format(Locale.US, "%.1f", stats[1]) : "—";
                setText(String.format(Locale.US, "AVG %.1f FPS   1%% LOW %s   %s", stats[0], low, chip + "   " + temperatures) + details);
                setVisibility(VISIBLE);
            }
        }
        postDelayed(this, 1000);
    }
}
