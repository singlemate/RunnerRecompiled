package org.mirrorsedge.research;

import java.io.*;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.TimeUnit;

/** Import one verified offline GOG release. Never run or trust a selected executable. */
final class GogInstaller {
    static final String BASE="setup_mirrors_edge_1.01_jpfix_(41238)";
    static final String[] PARTS={BASE+".exe",BASE+"-1.bin",BASE+"-2.bin",BASE+"-3.bin"};
    static final long[] SIZES={1415808L,4293558782L,4294967294L,847316843L};
    static final long OUTPUT=11480445440L;
    static final long RESERVE=1L<<30;
    private static final String[] SHA={
        "6d93d5708af603ba71f2c02b25f65879179808ed5849e0e696a83151b47eac3c",
        "18d822ebd70d6bf8bc39e3806259e0c77e1ec6e5cd1cccc9705d30150a803f82",
        "265e1fd9c9e71d02bd0915aef0ec86044fe28231cba5473fc1d0595b6f88031b",
        "d0d9e56a38c127ffc29fc0dc94fac751897ea44ade662eebf253d2885c24301b"
    };

    interface Progress {
        void update(int part, long bytes, long total);
        boolean cancelled();
    }

    static long required() {
        long sum=OUTPUT+RESERVE;
        for (long size:SIZES) sum+=size;
        return sum;
    }

    static void copy(InputStream input,File dir,int part,Progress progress) throws Exception {
        File file=new File(dir,PARTS[part]);
        MessageDigest hash=MessageDigest.getInstance("SHA-256");
        long count=0,last=0;
        try (InputStream in=input; OutputStream out=Files.newOutputStream(file.toPath(),java.nio.file.StandardOpenOption.CREATE_NEW)) {
            byte[] buf=new byte[1024*1024];
            for (int n;(n=in.read(buf))!=-1;) {
                if (progress.cancelled()) throw new InterruptedIOException();
                if ((count+=n)>SIZES[part]) throw new IOException(PARTS[part]+" size");
                hash.update(buf,0,n);
                out.write(buf,0,n);
                if (count-last>=16777216L || count==SIZES[part]) {
                    progress.update(part,count,SIZES[part]);
                    last=count;
                }
            }
        }
        String digest=String.format(Locale.ROOT,"%064x",new java.math.BigInteger(1,hash.digest()));
        if (count!=SIZES[part] || !SHA[part].equals(digest))
            throw new IOException("GOG 41238 SHA-256 / "+PARTS[part]);
    }

    static void extract(File tool,File inputs,File output,String libraries,Progress progress) throws Exception {
        File log=new File(inputs,"extract.log");
        ProcessBuilder pb=new ProcessBuilder(tool.getAbsolutePath(),"--extract","--silent","--exclude-temp",
                "--language","en-US","--include","Binaries","--include","Engine","--include","TdGame",
                "--output-dir",output.getAbsolutePath(),new File(inputs,PARTS[0]).getAbsolutePath());
        pb.directory(inputs).redirectErrorStream(true).redirectOutput(log);
        pb.environment().put("LD_LIBRARY_PATH",libraries);
        pb.environment().put("TMPDIR",inputs.getAbsolutePath());
        pb.environment().put("HOME",inputs.getAbsolutePath());
        Process proc=pb.start();
        int ticks=0;
        try {
            while (!proc.waitFor(1,TimeUnit.SECONDS)) {
                if (progress.cancelled()) throw new InterruptedIOException();
                if (ticks++%8!=0) continue;
                long[] totals=new long[2];
                scan(output,totals);
                progress.update(4,totals[0],OUTPUT);
                if (output.getUsableSpace()<RESERVE || log.length()>1048576L)
                    throw new IOException("GOG 41238 / "+output.getUsableSpace()/1048576+" MiB");
            }
            if (proc.exitValue()!=0) {
                try (BufferedReader r=new BufferedReader(new FileReader(log))) {
                    String line=r.readLine();
                    throw new IOException("innoextract ("+proc.exitValue()+") "+
                            (line==null?"":line.substring(0,Math.min(240,line.length()))));
                }
            }
        } finally {
            if (proc.isAlive()) { proc.destroyForcibly(); proc.waitFor(); }
        }
        verify(output);
    }

    static void verify(File output) throws IOException {
        long[] totals=new long[2];
        scan(output,totals);
        if (totals[0]!=OUTPUT || totals[1]!=4237 || !new File(output,"Binaries/MirrorsEdge.exe").isFile()
                || !new File(output,"Engine").isDirectory() || !new File(output,"TdGame/CookedPC").isDirectory())
            throw new IOException("GOG 41238 / "+totals[1]+" / 4237");
    }

    private static void scan(File file,long[] totals) throws IOException {
        if (Files.isSymbolicLink(file.toPath())) throw new IOException("GOG link");
        if (file.isDirectory()) {
            File[] files=file.listFiles();
            if (files==null) throw new IOException("GOG directory");
            for (File child:files) scan(child,totals);
        } else {
            totals[0]+=file.length();
            if (!file.isFile() || ++totals[1]>5000 || totals[0]>OUTPUT) throw new IOException("GOG content");
        }
    }

    static void remove(File f) throws IOException {
        if (!Files.isSymbolicLink(f.toPath()) && f.isDirectory()) {
            File[] children=f.listFiles();
            if (children==null) throw new IOException("GOG cleanup");
            for (File child:children) remove(child);
        }
        Files.deleteIfExists(f.toPath());
    }

    static void recover(File pc) throws IOException {
        File game=new File(pc,"MirrorsEdge"), old=new File(pc,".gog-previous");
        if (old.exists() && !game.exists()) Files.move(old.toPath(),game.toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE);
    }

    static void publish(File pc,File staged) throws IOException {
        recover(pc);
        File game=new File(pc,"MirrorsEdge"), old=new File(pc,".gog-previous");
        if (old.exists()) remove(old);
        if (game.exists()) Files.move(game.toPath(),old.toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE);
        try { Files.move(staged.toPath(),game.toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE); }
        catch (IOException e) { recover(pc); throw e; }
        try { remove(old); } catch (IOException ignored) { /* retry on next import */ }
    }
}
