package org.mirrorsedge.research;

import android.app.AlertDialog;
import android.content.Context;
import android.widget.TextView;
import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.concurrent.*;

final class DesktopRuntime {
    private static final String[] NAMES = {"libmepc.so", "deps/msvcr80.dll", "deps/msvcp80.dll",
        "deps/rebased/PhysXCore.dll", "deps/rebased/PhysXCooking.dll"};
    private static final String[][] DLL = {{"a74e18c475e7853d6158ae668dcc3f6c30c7b9eb7bb2360a8b58d945c1e81fbb", "c3ac989c8489a23bb96400b1856f5325ffc67e844f04651ea5d61bc20a991c6d"},
        {"ba5b61eb652f28cda1a80e2ee6839bd0bb043a098d0748f4817fb006b6887949", "372af797353f9335915cd06d4076bab8410775dcaf2dac0593197d7c41bbffb2"},
        {"7811b7010a272e308b678655897bd177255a0df7cc63ae181ed1b06ac6bce5d2"},
        {"43ce2d8c15a8aa7ae7db4979702ade1959558c3a0c5b2944c6b20ed4ca679d5d"}};
    private static final String SAVE = "user/other/C/Documents and Settings/Runner/My Documents/EA Games/Mirror's Edge/TdGame/Savefiles/Runner.dat";

    static File active(Context c) {
        try {
            File base = c.getNoBackupFilesDir();
            String[] ref = new String(Files.readAllBytes(new File(base, "desktop").toPath()), "UTF-8").split(":");
            if (ref.length != 2 || !ref[0].matches("runtime-[a-f0-9-]{36}") || !BuilderActivity.buildId(c).equals(ref[1])) return null;
            File dir = new File(base, ref[0]);
            for (String name : NAMES) if (!new File(dir, name).isFile()) return null;
            return new File(dir, NAMES[0]);
        } catch (IOException e) { return null; }
    }

    static boolean isDesktop(File f) {
        return f.getParentFile().getName().startsWith("runtime-");
    }

    static boolean ready(Context c, File game, File pc) {
        return active(c) != null ? PcSetup.gameReady(game, pc) : PcSetup.filesReady(game, pc);
    }

    private static byte[] hash(DataInputStream in) throws IOException {
        byte[] bytes = new byte[32];
        in.readFully(bytes);
        return bytes;
    }

    static void receive(PcLauncherActivity a, DataInputStream source, byte[] buf) throws Exception {
        byte[] expected = hash(source);
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        DataInputStream in = new DataInputStream(new DigestInputStream(source, sha));
        String id = BuilderActivity.buildId(a);
        if (in.readInt() != 0x52523036 || !id.equals(in.readUTF()) || in.readUnsignedByte() > 2)
            throw new IOException("Incompatible runtime");
        File base = a.getNoBackupFilesDir();
        File old = active(a);
        File stage = Files.createDirectory(new File(base, "runtime-" + java.util.UUID.randomUUID()).toPath()).toFile();
        boolean committed = false;
        try {
            int pair = -1;
            for (int i = 0; i < NAMES.length; i++) {
                long n = in.readLong();
                if (n < 1 || n > (i == 0 ? 512L : 32L) * 1048576) throw new IOException(NAMES[i]);
                File f = new File(stage, NAMES[i]);
                Files.createDirectories(f.getParentFile().toPath());
                try (FileOutputStream stream = new FileOutputStream(f)) {
                    android.system.Os.chmod(f.getPath(), 0400);
                    while (n > 0) {
                        int count = (int)Math.min(n, buf.length);
                        in.readFully(buf, 0, count);
                        stream.write(buf, 0, count);
                        n -= count;
                    }
                    stream.getFD().sync();
                }
                if (i == 0) {
                    try (DataInputStream elf = new DataInputStream(new FileInputStream(f))) {
                        if (elf.readInt() != 0x7f454c46 || elf.readUnsignedShort() != 0x0201 ||
                            elf.skipBytes(10) != 10 || elf.readInt() != 0x0300b700) throw new IOException("Expected arm64 ELF");
                    }
                } else {
                    int column = java.util.Arrays.asList(DLL[i-1]).indexOf(PcSetup.sha256(f));
                    if (column < 0 || (i == 2 && column != pair)) throw new IOException(NAMES[i]);
                    pair = column;
                }
            }
            if (!MessageDigest.isEqual(expected, sha.digest())) throw new IOException("Runtime SHA-256");
            int size = source.readInt();
            if (size < 0 || size > (16 << 20)) throw new IOException("Runner.dat size");
            byte[] save = new byte[size];
            source.readFully(save);
            if (!MessageDigest.isEqual(hash(source), sha.digest(save))) throw new IOException("Runner.dat SHA-256");
            for (String[] row : PcSetup.REBASE) {
                String path = "deps/rebased/" + row[0];
                File dest = new File(stage, path);
                Files.copy(new File(a.pcDir(), path).toPath(), dest.toPath());
                if (!row[2].equals(PcSetup.sha256(dest))) throw new IOException(row[0]);
            }
            File target = new File(a.pcDir(), SAVE);
            if (confirm(a, PcSetup.hex(expected).substring(0,16), size > 0 && !target.exists())) {
                restore(target, save);
            }
            Path ref = new File(base, "desktop.tmp").toPath();
            Files.write(ref, (stage.getName() + ":" + id).getBytes("UTF-8"));
            Files.move(ref, new File(base, "desktop").toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            committed = true;
            File[] files = base.listFiles();
            if (files != null) for (File f : files)
                if (f.getName().matches("runtime-[a-f0-9-]{36}") && !stage.equals(f) && (old == null || !old.getParentFile().equals(f)))
                    PcSetup.deleteAll(f);
        } finally { if (!committed) PcSetup.deleteAll(stage); }
    }

    private static void restore(File target, byte[] save) throws IOException {
        if (save.length == 0 || save.length > (16 << 20)) throw new IOException("Runner.dat size");
        Files.createDirectories(target.getParentFile().toPath());
        Path tmp = Files.createTempFile(target.getParentFile().toPath(), "save", ".tmp");
        try {
            Files.write(tmp, save);
            Files.move(tmp, target.toPath()); // No REPLACE_EXISTING
        } finally { Files.deleteIfExists(tmp); }
    }

    static void document(PcLauncherActivity a, android.net.Uri uri, boolean exporting) {
        File target = new File(a.pcDir(), SAVE);
        new Thread(() -> {
            String message;
            try {
                if (exporting) {
                    if (!target.isFile()) throw new FileNotFoundException("Runner.dat");
                    try (OutputStream out = a.getContentResolver().openOutputStream(uri, "wt")) {
                        Files.copy(target.toPath(), out);
                    }
                } else {
                    try (InputStream in = a.getContentResolver().openInputStream(uri)) {
                        ByteArrayOutputStream data = new ByteArrayOutputStream();
                        byte[] block = new byte[65536];
                        for (int n; (n = in.read(block)) > 0;) {
                            if (data.size() + n > (16 << 20)) throw new IOException("Runner.dat size");
                            data.write(block, 0, n);
                        }
                        restore(target, data.toByteArray());
                    }
                }
                message = BuilderActivity.tr(a, "Готово", "Done");
            } catch (FileAlreadyExistsException e) {
                message = BuilderActivity.tr(a, "Сохранение уже есть. Оно осталось без изменений.", "Existing save kept.");
            } catch (Exception e) {
                message = "Runner.dat · " + e.getMessage();
            }
            final String result = message;
            a.runOnUiThread(() -> android.widget.Toast.makeText(a, result, android.widget.Toast.LENGTH_LONG).show());
        }, "save-transfer").start();
    }

    private static boolean confirm(PcLauncherActivity a, String code, boolean offer) throws Exception {
        CountDownLatch done = new CountDownLatch(1);
        boolean[] result = new boolean[2];
        AlertDialog[] dialog = new AlertDialog[1];
        a.runOnUiThread(() -> {
            if (a.isFinishing() || a.isDestroyed()) { done.countDown(); return; }
            LauncherUi.Toggle restore = new LauncherUi.Toggle(a, false, value -> {});
            TextView title = new TextView(a);
            title.setText(BuilderActivity.tr(a, "Перенести сохранение Runner.dat", "Import previous Runner.dat"));
            AlertDialog.Builder b = new AlertDialog.Builder(a)
                .setTitle(BuilderActivity.tr(a, "Разрешить запуск кода с ПК?", "Allow code from this computer?"))
                .setMessage(BuilderActivity.tr(a, "Подтвердите только для своей сборки, если код совпадает с журналом на ПК.",
                    "Only accept your own build if the code matches the computer log.") + "\nSHA-256 · " + code)
                .setPositiveButton(android.R.string.ok, (d,w) -> { result[0] = true; result[1] = offer && restore.isChecked(); })
                .setNegativeButton(android.R.string.cancel, null);
            if (offer) {
                int pad = LauncherUi.dp(a, 22);
                android.widget.LinearLayout option = LauncherUi.row(a, title, restore);
                option.setPadding(pad, 0, pad, 0);
                b.setView(option);
            }
            dialog[0] = b.create();
            dialog[0].setOnDismissListener(d -> done.countDown());
            dialog[0].show();
        });
        if (!done.await(180, TimeUnit.SECONDS) || !result[0]) {
            a.runOnUiThread(() -> { if (dialog[0] != null) dialog[0].dismiss(); });
            throw new IOException("Runtime import cancelled");
        }
        return result[1];
    }
}
