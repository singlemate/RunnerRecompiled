package org.mirrorsedge.research;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Only known diagnostic fragments may enter a browser URL. Never copy a raw line. */
final class BugExcerpt {
    private static final Pattern EVENTS = Pattern.compile(
        "\\b(?:host signal \\d{1,2}|trap at guest 0x[0-9a-fA-F]{1,8}|cannot reserve 4 GB of guest address space"
        + "|SIGSEGV|SIGBUS|SIGABRT|SIGILL|SIGFPE|OutOfMemoryError|No space left on device"
        + "|Vulkan \\d\\.\\d(?:\\.\\d{1,3})?(?: < 1\\.3)?|VK_ERROR_(?:DEVICE_LOST|OUT_OF_HOST_MEMORY"
        + "|OUT_OF_DEVICE_MEMORY|INITIALIZATION_FAILED|INCOMPATIBLE_DRIVER|FEATURE_NOT_PRESENT"
        + "|EXTENSION_NOT_PRESENT|SURFACE_LOST_KHR|OUT_OF_DATE_KHR|UNKNOWN))\\b");
    private static final Pattern METRICS = Pattern.compile(
        "(?:Elapsed ms: \\d{1,7}|Framebuffer sample mask: \\d{1,3}|TU_DEBUG=sysmem: (?:true|false))");
    private static final Pattern STATS = Pattern.compile("info: +Draw stats \\d+ (\\d{1,3}) (\\d{1,7}) .*");

    static String collect(File dir, boolean custom) {
        StringBuilder text = new StringBuilder();
        for (String name : new String[]{"pc-runtime.log", custom ? "vulkan-custom.log" : "vulkan-system.log",
                                        "app_process64_d3d9.log"}) {
            File file = new File(dir, name);
            if (!file.isFile()) continue;
            try (RandomAccessFile in = new RandomAccessFile(file, "r")) {
                long length = in.length();
                byte[] bytes = new byte[(int)Math.min(65536, length)];
                in.seek(length - bytes.length);
                in.readFully(bytes);
                String[] lines = new String(bytes, StandardCharsets.UTF_8).split("\\r?\\n");
                Set<String> events = new LinkedHashSet<>();
                String stats = null;
                int errors = 0, warnings = 0;
                for (int i = lines.length - 1; i >= 0; i--) {
                    String line = lines[i];
                    if (line.startsWith("err:")) errors++;
                    if (line.startsWith("warn:")) warnings++;
                    if (events.size() < 5) {
                        Matcher event = EVENTS.matcher(line);
                        if (event.find()) events.add(event.group());
                        else if (METRICS.matcher(line).matches()) events.add(line);
                    }
                    Matcher sample = STATS.matcher(line);
                    if (stats == null && sample.matches())
                        stats = "Draw stats: " + sample.group(1) + " " + sample.group(2);
                }
                if (stats != null) events.add(stats);
                if (errors + warnings > 0) events.add("errors " + errors + ", warnings " + warnings);
                if (!events.isEmpty())
                    text.append(name).append(" (tail): ").append(String.join(", ", events)).append('\n');
            } catch (IOException | SecurityException ignored) {
                // A game process may rotate its log while the form opens.
            }
        }
        return text.toString().trim();
    }
}
