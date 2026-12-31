package org.mirrorsedge.research;

import java.io.*;
import java.nio.file.Files;

/** Run without arguments for transaction tests, or supply installer directory and innoextract. */
public class GogInstallerTest implements GogInstaller.Progress {
    boolean stop;
    public void update(int part,long bytes,long total) {
        if (bytes==total) System.out.println("Verified length: "+part);
    }
    public boolean cancelled() { return stop; }

    public static void main(String[] args) throws Exception {
        File pc=Files.createTempDirectory(new File(".").toPath(),"gog-test-").toFile();
        try { new GogInstallerTest().test(pc,args); }
        finally { GogInstaller.remove(pc); }
        System.out.println("OK");
    }

    void test(File pc,String[] args) throws Exception {
        File old=new File(pc,".gog-previous"),game=new File(pc,"MirrorsEdge");
        Files.createDirectory(old.toPath());
        Files.createFile(new File(old,"marker").toPath());
        GogInstaller.recover(pc);
        File stage=new File(pc,"stage");
        try { GogInstaller.publish(pc,stage); throw new AssertionError(); }
        catch (IOException expected) {}
        if (!new File(game,"marker").exists()) throw new AssertionError("rollback");
        for (int i=0;i<3;i++) {
            stop=i==0;
            byte[] data=new byte[i==1?1:(int)GogInstaller.SIZES[0]];
            try { GogInstaller.copy(new ByteArrayInputStream(data),pc,0,this); throw new AssertionError(); }
            catch (IOException e) {
                if (stop!=(e instanceof InterruptedIOException)) throw e;
            }
            Files.delete(new File(pc,GogInstaller.PARTS[0]).toPath());
        }
        Files.createDirectory(stage.toPath());
        try { GogInstaller.verify(stage); throw new AssertionError(); }
        catch (IOException expected) {}
        if (args.length==2) {
            for (int i=0;i<4;i++)
                GogInstaller.copy(new FileInputStream(new File(args[0],GogInstaller.PARTS[i])),pc,i,this);
            GogInstaller.extract(new File(args[1]),pc,stage,"",this);
        }
        GogInstaller.publish(pc,stage);
        if (!game.isDirectory() || new File(game,"marker").exists() || old.exists()) throw new AssertionError();
        if (args.length==2) GogInstaller.verify(game);
    }
}
