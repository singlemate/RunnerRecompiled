package org.mirrorsedge.research;

import java.io.*;
import java.nio.file.*;
import java.util.*;

public final class GameTransferTest {
    interface Action { void run() throws IOException; }
    static void fails(Action action) throws IOException {
        try { action.run(); throw new AssertionError("Expected failure"); }
        catch (IOException expected) {}
    }
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    public static void main(String[] args) throws Exception {
        Path tmp = Files.createTempDirectory("runner-move-");
        Path other = args.length == 0 ? tmp.resolve("other") : Files.createTempDirectory(Paths.get(args[0]), "runner-dest-");
        try {
            for (String invalid : new String[]{"", "..", "F:/games", ".runner-move-part", "/sdcard", "a/b", "a\\b", "abc."})
                fails(() -> GameTransfer.folder(invalid));
            check(GameTransfer.folder("Моя игра 2").equals("Моя игра 2"));
            File src = tmp.resolve("pc").toFile(), dst = tmp.resolve("card").toFile();
            Path game = src.toPath().resolve("MirrorsEdge");
            Path save = src.toPath().resolve("user/save.dat");
            Files.createDirectories(save.getParent());
            Files.write(save, new byte[]{42});
            Path file = game.resolve("TdGame/CookedPC/map.xxx");
            Files.createDirectories(file.getParent());
            byte[] data = new byte[1200000];
            new Random(7).nextBytes(data);
            Files.write(file, data);
            Files.createDirectory(game.resolve("Engine"));
            Path copied = dst.toPath().resolve("MirrorsEdge/TdGame/CookedPC/map.xxx");
            int[] commits = {0};
            GameTransfer.Commit commit = () -> { commits[0]++; };
            GameTransfer.Progress noop = (n,t) -> {};
            fails(() -> GameTransfer.move(src, dst, commit, (n,t) -> {throw new InterruptedIOException();}));
            check(!Files.exists(copied) && Files.exists(file) && commits[0]==0);
            fails(() -> GameTransfer.move(src,dst,() -> { throw new IOException("commit"); },noop));
            check(!Files.exists(copied) && Files.exists(file));
            Path stage = dst.toPath().resolve(".runner-move-part");
            fails(() -> GameTransfer.move(src,dst,commit,(n,t) -> {
                if (n==t/2) Files.write(stage.resolve("TdGame/CookedPC/map.xxx"),new byte[]{0}, StandardOpenOption.WRITE);
            }));
            check(!Files.exists(stage) && Arrays.equals(Files.readAllBytes(file),data) && commits[0]==0);
            Files.createDirectories(copied.getParent());
            Files.write(copied,new byte[]{77});
            fails(() -> GameTransfer.move(src,dst,commit,noop));
            check(Files.readAllBytes(copied)[0]==77 && Files.exists(file));
            File another = other.toFile();
            System.out.println("Source " + tmp.getRoot() + " destination " + other.getRoot());
            Files.createDirectories(another.toPath().resolve(".runner-move-part/cache"));
            check(GameTransfer.move(src,another,commit,noop));
            check(!Files.exists(game) && Files.isDirectory(another.toPath().resolve("MirrorsEdge/Engine")));
            check(GameTransfer.move(another,src,commit,noop));
            check(Arrays.equals(data, Files.readAllBytes(file)) && Files.readAllBytes(save)[0]==42 && commits[0]==2);
            check(GameTransfer.move(src,src,commit,noop) && commits[0]==2);
            System.out.println("OK path validation, cancellation, rollback, corruption, occupied destination, interrupted staging, round trip and saves");
        } finally {
            if (args.length != 0) Files.deleteIfExists(other);
            try (java.util.stream.Stream<Path> paths=Files.walk(tmp)) {
                for (Path path : (Iterable<Path>)paths.sorted(Comparator.reverseOrder())::iterator) Files.delete(path);
            }
        }
    }
}
