package org.mirrorsedge.research;

import java.io.File;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;

public class BugExcerptTest {
    static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }
    static void put(File dir, String file, String text) throws Exception {
        Files.write(new File(dir, file).toPath(), text.getBytes(StandardCharsets.UTF_8));
    }
    public static void main(String[] args) throws Exception {
        File dir = Files.createTempDirectory("excerpt").toFile();
        try {
            check(BugExcerpt.collect(dir, false).isEmpty());
            put(dir, "vulkan-system.log", "Vulkan: Mali-G68 MC4: Vulkan 1.1 < 1.3\nElapsed ms: 166\n");
            put(dir, "vulkan-custom.log", "VK_ERROR_DEVICE_LOST\n");
            put(dir, "pc-runtime.log", "SIGILL\n" + new String(new char[70000]) +
                "\nhost signal 11 at host address 0xff /data/alice/private\nalice@example.com");
            put(dir, "app_process64_d3d9.log", "err: VK_ERROR_OUT_OF_DEVICE_MEMORY token=secret\n"
                + "warn: http://private\ninfo:  Draw stats 988 89 123 0 123 0\n");
            String result = BugExcerpt.collect(dir, false);
            check(result.contains("Vulkan 1.1 < 1.3") && result.contains("host signal 11"));
            check(result.contains("VK_ERROR_OUT_OF_DEVICE_MEMORY") && result.contains("errors 1, warnings 1"));
            check(result.contains("Draw stats: 89 123") && !result.contains("SIGILL"));
            for (String value : new String[]{"alice","private","secret","0xff","DEVICE_LOST","http"})
                check(!result.contains(value));
            check(BugExcerpt.collect(dir, true).contains("VK_ERROR_DEVICE_LOST"));
            if (args.length > 0) System.out.println(BugExcerpt.collect(new File(args[0]), false));
            System.out.println("BugExcerpt OK");
        } finally {
            for (File file : dir.listFiles()) file.delete();
            dir.delete();
        }
    }
}
