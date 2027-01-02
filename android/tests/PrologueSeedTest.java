package org.mirrorsedge.research;

import java.io.*;
import java.nio.file.Files;
import java.util.Arrays;

public final class PrologueSeedTest {
    private static File prepare(File game, File cache, byte[] index) throws Exception {
        return PrologueSeed.prepare(game, cache, new ByteArrayInputStream(index));
    }

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    public static void main(String[] args) throws Exception {
        byte[] index = Files.readAllBytes(new File("android/assets/prologue-v1.idx").toPath());
        check(index.length == 240364);
        File tmp = Files.createTempDirectory("seed-test").toFile();
        File file = new File(tmp, "prologue-v1.bin");
        try {
            check(prepare(tmp, tmp, index) == null);
            if (args.length == 0) return; // Real GOG data is optional and never bundled.
            File game = new File(args[0]);
            byte[] wrong = index.clone();
            wrong[236684] ^= 1;
            check(prepare(game, tmp, wrong) == null && !file.exists());
            check(file.equals(prepare(game, tmp, index)));
            byte[] valid = Files.readAllBytes(file.toPath());
            check(valid.length == 814172);
            byte[] damaged = valid.clone();
            damaged[damaged.length - 1] ^= 1;
            Files.write(file.toPath(), damaged);
            check(file.equals(prepare(game, tmp, index)));
            check(Arrays.equals(valid, Files.readAllBytes(file.toPath())));
            check(file.equals(prepare(game, tmp, index)));
            System.out.println("Prologue seed verified, mismatched source rejected, corrupt cache rebuilt");
        } finally {
            Files.deleteIfExists(file.toPath());
            Files.deleteIfExists(tmp.toPath());
        }
    }
}
