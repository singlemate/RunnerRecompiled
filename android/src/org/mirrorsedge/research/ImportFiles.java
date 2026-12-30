package org.mirrorsedge.research;

import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.zip.CRC32;
import java.util.zip.CheckedOutputStream;

/** Per-import staging area and CRC index, outside the game's directories. */
final class ImportFiles implements Closeable {
    private static final AtomicBoolean active = new AtomicBoolean();
    private final Properties index = new Properties();
    private final File cache, staging;
    private final byte[] scratch = new byte[128 * 1024];

    ImportFiles(File pc) throws IOException {
        cache = new File(pc, "import-crc.properties");
        staging = new File(pc, "import-parts");
        if (!active.compareAndSet(false, true)) throw new IOException("Import already active");
        try {
            Files.createDirectories(staging.toPath());
            File[] leftovers = staging.listFiles();
            if (leftovers != null) {
                for (File file : leftovers) Files.deleteIfExists(file.toPath());
            }
        } catch (IOException | RuntimeException e) {
            active.set(false);
            throw e;
        }
        try (InputStream in = new BufferedInputStream(new FileInputStream(cache))) {
            index.load(in);
        } catch (IOException | IllegalArgumentException ignored) {
            index.clear(); // Older installs and damaged indexes are rebuilt from disk.
        }
    }

    private static String stamp(File file) throws IOException {
        BasicFileAttributes info = Files.readAttributes(file.toPath(), BasicFileAttributes.class);
        return info.fileKey() + "/" + info.size() + "/" + info.lastModifiedTime() + "/";
    }

    static long crc(InputStream in, byte[] buffer) throws IOException {
        CRC32 crc = new CRC32();
        for (int n; (n = in.read(buffer)) != -1; ) crc.update(buffer, 0, n);
        return crc.getValue();
    }

    // Called by the coordinator before dispatching writes to ZIP workers.
    boolean matches(File file, long size, long expected) throws IOException {
        if (expected < 0 || !file.isFile() || file.length() != size) return false;
        String prefix = stamp(file);
        String saved = index.getProperty(file.getPath(), "");
        if (saved.startsWith(prefix)) return saved.equals(prefix + expected);
        try (InputStream in = new FileInputStream(file)) {
            long actual = crc(in, scratch);
            index.setProperty(file.getPath(), prefix + actual);
            return actual == expected;
        }
    }

    interface Writer {
        void write(CheckedOutputStream out) throws Exception;
    }

    interface Validator {
        void check(File file) throws Exception;
    }

    void replace(File target, long size, long expected, Writer writer, Validator validator) throws Exception {
        File part = File.createTempFile("import-", ".part", staging);
        try {
            CRC32 crc = new CRC32();
            try (CheckedOutputStream out = new CheckedOutputStream(new FileOutputStream(part), crc)) {
                writer.write(out);
            }
            if ((size >= 0 && part.length() != size) || (expected >= 0 && crc.getValue() != expected))
                throw new IOException("Size or CRC mismatch: " + target.getName());
            // Streaming ZIP entries may only disclose their size and CRC at EOF.
            if (expected < 0 && matches(target, part.length(), crc.getValue())) {
                if (validator != null) validator.check(target);
                return;
            }
            if (validator != null) validator.check(part);
            Files.createDirectories(target.getParentFile().toPath());
            String fingerprint = stamp(part) + crc.getValue();
            Files.move(part.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE,
                       StandardCopyOption.REPLACE_EXISTING);
            index.setProperty(target.getPath(), fingerprint);
        } finally {
            Files.deleteIfExists(part.toPath());
        }
    }

    @Override public void close() {
        File temp = new File(staging, "index.tmp");
        try {
            try (OutputStream out = new BufferedOutputStream(new FileOutputStream(temp))) {
                index.store(out, null);
            }
            Files.move(temp.toPath(), cache.toPath(), StandardCopyOption.ATOMIC_MOVE,
                       StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException ignored) {
            // A missing cache only costs another read on the next import.
        } finally {
            active.set(false);
        }
    }
}
