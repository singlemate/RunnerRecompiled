package org.mirrorsedge.research;

import android.content.Context;
import android.os.Environment;
import java.io.*;
import java.nio.channels.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

final class GameStorage {
    static final String DEFAULT = "pc";
    static final class Volume {
        final File base;
        final boolean primary;
        Volume(File base, boolean primary) { this.base = base; this.primary = primary; }
        File root(String name) {
            return DEFAULT.equals(name) ? new File(base, DEFAULT) : new File(new File(base, "installs"), name);
        }
    }

    static List<Volume> volumes(Context c) {
        List<Volume> result = new ArrayList<>();
        File[] dirs = c.getExternalFilesDirs(null);
        for (int i = 0; i < dirs.length; i++) {
            File dir = dirs[i];
            if (dir != null && Environment.MEDIA_MOUNTED.equals(Environment.getExternalStorageState(dir))
                    && dir.isDirectory() && dir.canWrite()) result.add(new Volume(dir, i == 0));
        }
        return result;
    }

    // The launcher and :pc process must observe the same complete selection.
    private static File pointer(Context c) { return new File(c.getNoBackupFilesDir(), "game-location"); }
    static File selected(Context c) {
        File location = pointer(c);
        if (!location.exists()) return new File(c.getExternalFilesDir(null), DEFAULT);
        try {
            return new File(new String(Files.readAllBytes(location.toPath()), StandardCharsets.UTF_8));
        } catch (IOException e) {
            // Fail closed rather than treating an unreadable selection as a new primary install.
            return location;
        }
    }

    static boolean available(Context c, File path) {
        try {
            String name = GameTransfer.folder(path.getName());
            for (Volume volume : volumes(c)) {
                if (volume.root(name).equals(path) && path.getCanonicalFile().equals(path)) return true;
            }
        } catch (IOException | SecurityException ignored) {}
        return false;
    }

    static void select(Context c, File path) throws IOException {
        if (!available(c, path)) throw new IOException("Storage unavailable");
        File tmp = new File(c.getNoBackupFilesDir(), "game-location.tmp");
        try (FileOutputStream stream = new FileOutputStream(tmp)) {
            stream.write(path.getPath().getBytes(StandardCharsets.UTF_8));
            stream.getFD().sync();
        }
        Files.move(tmp.toPath(), pointer(c).toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }

    static final class Lease implements AutoCloseable {
        private final RandomAccessFile handle;
        private final FileLock lock;
        Lease(Context c) throws IOException {
            handle = new RandomAccessFile(new File(c.getNoBackupFilesDir(), "game-files.lock"), "rw");
            try {
                lock = handle.getChannel().tryLock();
                if (lock == null) throw new IOException("Game files in use");
            } catch (IOException | RuntimeException e) {
                handle.close();
                throw new IOException(BuilderActivity.tr(c, "Закройте игру и дождитесь завершения импорта или сборки.",
                    "Close the game and wait for any import or build to finish."), e);
            }
        }
        public void close() throws IOException {
            try { lock.release(); } finally { handle.close(); }
        }
    }
}
