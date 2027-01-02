package org.mirrorsedge.research;

import java.io.*;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.security.*;
import java.util.*;

/** Only the imported tree moves. Never traverse the parent containing profiles. */
final class GameTransfer {
    interface Progress {
        void update(long done, long total) throws IOException;
    }
    interface Commit { void select() throws IOException; }

    static String folder(String name) throws IOException {
        name = name.trim();
        if (!name.matches("[\\p{L}\\p{N}_-][\\p{L}\\p{N}_ .-]{0,47}") || name.endsWith("."))
            throw new IOException("Invalid folder name");
        return name.equalsIgnoreCase("pc") ? "pc" : name;
    }

    private static void removeStage(Path stage) throws IOException {
        if (Files.notExists(stage, LinkOption.NOFOLLOW_LINKS)) return;
        Files.walkFileTree(stage, new SimpleFileVisitor<Path>() {
            public FileVisitResult visitFile(Path file, BasicFileAttributes a) throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }
            public FileVisitResult postVisitDirectory(Path dir, IOException error) throws IOException {
                if (error != null) throw error;
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    private static byte[] stream(Path path, OutputStream out, byte[] buf, MessageDigest digest,
                                 long offset, long total, Progress progress) throws IOException {
        digest.reset();
        try (InputStream in = Files.newInputStream(path)) {
            for (int n; (n = in.read(buf)) != -1;) {
                if (out != null) out.write(buf, 0, n);
                digest.update(buf, 0, n);
                progress.update(offset += n, total);
            }
        }
        return digest.digest();
    }

    // Returns false if the new copy is live but cleanup of the old one was incomplete.
    static boolean move(File from, File to, Commit commit, Progress progress) throws IOException {
        Path source = from.toPath().resolve("MirrorsEdge");
        Files.createDirectories(to.toPath());
        Path target = to.toPath().resolve("MirrorsEdge");
        if (Files.isSameFile(from.toPath(), to.toPath())) return true;
        if (!Files.notExists(target, LinkOption.NOFOLLOW_LINKS))
            throw new IOException("Destination already contains MirrorsEdge");
        if (!Files.isDirectory(source, LinkOption.NOFOLLOW_LINKS)) throw new IOException("Invalid game root");
        Path stage = to.toPath().resolve(".runner-move-part");
        removeStage(stage);
        final List<Path> dirs = new ArrayList<>(), files = new ArrayList<>();
        final long[] bytes = {0};
        Files.walkFileTree(source, new SimpleFileVisitor<Path>() {
            public FileVisitResult preVisitDirectory(Path dir, BasicFileAttributes a) throws IOException {
                dirs.add(dir);
                return FileVisitResult.CONTINUE;
            }
            public FileVisitResult visitFile(Path file, BasicFileAttributes a) throws IOException {
                if (!a.isRegularFile()) throw new IOException("Unsupported file: " + file.getFileName());
                files.add(file);
                bytes[0] += a.size();
                return FileVisitResult.CONTINUE;
            }
        });
        if (to.getUsableSpace() < bytes[0] + (256L << 20))
            throw new IOException("Insufficient space: " + ((bytes[0] >> 20) + 257) + " MiB");
        MessageDigest sha;
        try { sha = MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IOException(e); }
        byte[] buffer = new byte[512 * 1024];
        long done = 0, total = 2 * bytes[0];
        boolean published = false;
        try {
            for (Path dir : dirs) Files.createDirectory(stage.resolve(source.relativize(dir)));
            for (Path file : files) {
                Path copy = stage.resolve(source.relativize(file));
                long size = Files.size(file);
                byte[] original;
                try (OutputStream out = Files.newOutputStream(copy, StandardOpenOption.CREATE_NEW)) {
                    original = stream(file, out, buffer, sha, done, total, progress);
                }
                done += size;
                if (Files.size(copy) != size || Files.size(file) != size ||
                    !MessageDigest.isEqual(original, stream(copy, null, buffer, sha, done, total, progress)))
                    throw new IOException("Verification failed: " + file.getFileName());
                done += size;
                copy.toFile().setLastModified(file.toFile().lastModified());
            }
            progress.update(total, total);
            Files.move(stage, target, StandardCopyOption.ATOMIC_MOVE);
            published = true;
            commit.select();
        } catch (IOException | RuntimeException e) {
            try { removeStage(published ? target : stage); }
            catch (IOException cleanup) { e.addSuppressed(cleanup); }
            throw e;
        }
        try {
            for (Path file : files) {
                if (!Files.isRegularFile(target.resolve(source.relativize(file)))) return false;
                Files.delete(file);
            }
            Collections.reverse(dirs);
            for (Path dir : dirs) Files.delete(dir);
            Files.deleteIfExists(from.toPath().resolve("import-crc.properties"));
            return true;
        } catch (IOException | SecurityException e) { return false; }
    }
}
