package org.mirrorsedge.research;

import java.io.*;
import java.nio.file.Files;
import java.util.Arrays;

public class ImportFilesTest {
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    private static void fails(ImportFiles files, File target, ImportFiles.Writer writer,
                              ImportFiles.Validator validator) throws Exception {
        byte[] before = Files.readAllBytes(target.toPath());
        try {
            files.replace(target, 9, 0xcbf43926L, writer, validator);
            throw new AssertionError("Accepted invalid input");
        } catch (IOException expected) {
            check(Arrays.equals(before, Files.readAllBytes(target.toPath())));
        }
    }

    public static void main(String[] args) throws Exception {
        File root = Files.createTempDirectory("import-test").toFile();
        File file = new File(root, "data");
        File staging = new File(root, "import-parts");
        File cache = new File(root, "import-crc.properties");
        byte[] data = "123456789".getBytes("US-ASCII");
        long crc = 0xcbf43926L;
        try {
            Files.write(file.toPath(), new byte[9]);
            try (ImportFiles files = new ImportFiles(root)) {
                check(!files.matches(file, 9, crc));
                fails(files, file, out -> { out.write(1); throw new EOFException(); }, null);
                fails(files, file, out -> out.write(1), null);
                fails(files, file, out -> out.write(new byte[9]), null);
                fails(files, file, out -> out.write(data), part -> { throw new IOException("wrong EXE"); });
                check(staging.list().length == 0);
                files.replace(file, 9, crc, out -> out.write(data), null);
                check(Arrays.equals(data, Files.readAllBytes(file.toPath())));
            }
            check(cache.isFile());
            File stale = File.createTempFile("interrupted-", ".part", staging);
            try (ImportFiles files = new ImportFiles(root)) {
                check(!stale.exists());
                check(files.matches(file, 9, crc));
                check(!files.matches(file, 9, crc + 1));
                check(!files.matches(file, 9, -1));
                files.replace(file, -1, -1, out -> out.write(data), candidate -> check(candidate.equals(file)));
                check(files.matches(file, 9, crc));
                Files.write(file.toPath(), new byte[9]);
                check(file.setLastModified(1000000000L));
                check(!files.matches(file, 9, crc));
            }
            System.out.println("ImportFiles OK");
        } finally {
            Files.deleteIfExists(file.toPath());
            Files.deleteIfExists(cache.toPath());
            Files.deleteIfExists(staging.toPath());
            Files.deleteIfExists(root.toPath());
        }
    }
}
