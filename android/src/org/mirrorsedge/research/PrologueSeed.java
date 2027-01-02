package org.mirrorsedge.research;

import java.io.*;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.util.Locale;

// The APK contains only state descriptors and offsets, never SM3 bytecode.
final class PrologueSeed {
    private static final int PREFIX = 40 + 435 * 544 + 4;
    private static final int SIZE = 814172;
    private static final String DIGEST = "8425a9f70decfaaa98b5ae13df77137bff8f31b12b29e7063a87ee032e067ace";

    private static boolean verified(byte[] data) throws Exception {
        byte[] hash = MessageDigest.getInstance("SHA-256").digest(data);
        StringBuilder text = new StringBuilder();
        for (byte b : hash) text.append(String.format(Locale.US, "%02x", b & 255));
        return DIGEST.equals(text.toString());
    }

    static File prepare(File game, File cache, InputStream index) throws Exception {
        File source = new File(game, "TdGame/CookedPC/RefShaderCache-PC-D3D-SM3.upk");
        if (source.length() != 121288938L) return null;
        File dest = new File(cache, "prologue-v1.bin");
        if (dest.length() == SIZE && verified(Files.readAllBytes(dest.toPath()))) return dest;
        byte[] profile = new byte[PREFIX + 460 * 8];
        new DataInputStream(index).readFully(profile);
        ByteBuffer offsets = ByteBuffer.wrap(profile).order(ByteOrder.LITTLE_ENDIAN);
        offsets.position(PREFIX);
        ByteBuffer out = ByteBuffer.allocate(SIZE).order(ByteOrder.LITTLE_ENDIAN);
        out.put(profile, 0, PREFIX);
        try (RandomAccessFile file = new RandomAccessFile(source, "r")) {
            while (offsets.hasRemaining()) {
                int pos = offsets.getInt(), length = offsets.getInt();
                if (pos < 0 || length < 12 || length > 4096 || length % 4 != 0
                        || length + 4 > out.remaining()) return null;
                file.seek(pos);
                out.putInt(length);
                file.readFully(out.array(), out.position(), length);
                out.position(out.position() + length);
            }
        }
        if (out.hasRemaining() || !verified(out.array())) return null;
        File tmp = File.createTempFile("prologue-", ".tmp", cache);
        try {
            Files.write(tmp.toPath(), out.array());
            Files.move(tmp.toPath(), dest.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } finally {
            tmp.delete();
        }
        return dest;
    }
}
