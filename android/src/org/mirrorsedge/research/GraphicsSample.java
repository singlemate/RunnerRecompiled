package org.mirrorsedge.research;

import java.io.*;
import java.util.Locale;

final class GraphicsSample {
    static String latest(File file) throws IOException {
        try (RandomAccessFile in = new RandomAccessFile(file, "r")) {
            long pos = Math.max(0, in.length() - 1536);
            in.seek(pos);
            if (pos > 0) in.readLine();
            String row, result = "\nD3D9 / Vulkan …";
            while ((row = in.readLine()) != null) {
                if (row.startsWith("elapsed_ms,")) continue;
                String[] fields = row.split(",");
                if (fields.length == 29) result = format(fields);
            }
            return result;
        }
    }

    private static String format(String[] f) {
        double frames = Double.parseDouble(f[1]);
        double gpu = Double.parseDouble(f[7]);
        String time = gpu < 0 || !f[9].equals("0") ? "—" : String.format(Locale.US, "%.1f", gpu);
        return String.format(Locale.US,
            "\nCPU Σ %.1f   GPU Σ %s   Wait %.2f   Present %.1f ms" +
            "\nD3D9 %.0f   VK %.0f   States %.0f   Binds %.0f   Mem %.0f MiB" +
            "\nShader %.1f   Pipe %.1f ms   Upload %.2f MiB / %.1f s",
            Double.parseDouble(f[5]), time, Double.parseDouble(f[23])/frames, Double.parseDouble(f[24]),
            Double.parseDouble(f[10])/frames, Double.parseDouble(f[11])/frames,
            (Double.parseDouble(f[12])+Double.parseDouble(f[13])+Double.parseDouble(f[14]))/frames,
            Double.parseDouble(f[15])/frames, Double.parseDouble(f[25])/1048576,
            Double.parseDouble(f[17]), Double.parseDouble(f[19]), Double.parseDouble(f[21])/1048576,
            Double.parseDouble(f[2])/1000);
    }
}
