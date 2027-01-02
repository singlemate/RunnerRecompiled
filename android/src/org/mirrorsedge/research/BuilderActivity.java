package org.mirrorsedge.research;

import android.app.Activity;
import android.content.Context;
import android.graphics.Color;
import android.os.Bundle;
import android.os.SystemClock;
import android.system.Os;
import android.util.Log;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.nio.file.Files;
import java.util.*;
import java.util.zip.*;
import static org.mirrorsedge.research.LauncherUi.*;

/** Foreground single-APK compiler. The activity is not exported and never accepts input paths. */
public final class BuilderActivity extends Activity {
    private static final String TAG = "RunnerBuild";
    private static String identity;
    static synchronized String buildId(Context c) {
        if (identity == null) {
            try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getAssets().open("build-id")))) {
                identity = r.readLine();
            } catch (IOException e) { throw new IllegalStateException(e); }
        }
        return identity;
    }
    static volatile boolean running;
    private static volatile String stage, error;
    private static volatile float fraction;
    private static long start;
    private TextView title, info, action;
    private LauncherUi.Bar bar;
    private boolean test;

    static boolean enabled(Context c) {
        return new File(c.getApplicationInfo().nativeLibraryDir, "librrpython.so").isFile();
    }
    private static File root(Context c) {
        return new File(c.getNoBackupFilesDir(), buildId(c).split("/")[0]);
    }
    static File library(Context c) {
        File desktop = DesktopRuntime.active(c);
        if (desktop != null) return desktop;
        return new File(enabled(c) ? root(c) : new File(c.getApplicationInfo().nativeLibraryDir), enabled(c) ? "libmepc-" + buildId(c).split("/")[1] + ".so" : "libmepc.so");
    }
    static String tr(Context c, String ru, String en) {
        String lang = c.getSharedPreferences("pc", MODE_PRIVATE).getString("lang", PcLauncherActivity.defaultLanguage());
        return "rus".equals(lang) ? ru : en;
    }
    private String t(String ru, String en) { return tr(this, ru, en); }

    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        test = getIntent().getBooleanExtra("test", false);
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(0xffedf2f5);
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        int p = dp(this, 24);
        card.setPadding(p,p,p,p);
        card.setBackgroundColor(Color.WHITE);
        card.addView(wordmark(this, 17));
        String heading = "RUNNERBUILDER   /   ANDROID ARM64";
        try {
            heading += "   ·   " + getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
        } catch (android.content.pm.PackageManager.NameNotFoundException ignored) {}
        add(card, kicker(this, heading), 20);
        title = text(this,"",24,INK,true);
        add(card,title,10);
        bar = new LauncherUi.Bar(this);
        add(card,bar,18);
        info = text(this,"",15,MUTED,false);
        add(card,info,12);
        action = cta(this,t("Вернуться","Back"),v -> finish());
        add(card,action,18);
        FrameLayout frame = new FrameLayout(this);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
            Math.min(dp(this,610),getResources().getDisplayMetrics().widthPixels-2*p),-2,Gravity.CENTER);
        frame.addView(card,lp);
        scroll.setFillViewport(true);
        scroll.addView(frame);
        setContentView(scroll);
        if (!running && b == null) {
            start = SystemClock.elapsedRealtime();
            running = true;
            error = null;
            stage = t("Подготовка инструментов","Preparing tools");
            fraction = 0;
            final Context app = getApplicationContext();
            final boolean check = test;
            new Thread(() -> runBuild(app,check),"runner-compiler").start();
        }
        tick.run();
    }
    private void add(LinearLayout c, View v, int margin) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1,-2);
        lp.topMargin = dp(this,margin);
        c.addView(v,lp);
    }
    private final Runnable tick = new Runnable() {
        public void run() {
            if (isFinishing() || isDestroyed()) return;
            boolean busy = running;
            long seconds = (SystemClock.elapsedRealtime()-start)/1000;
            title.setText(busy ? stage : error != null ? t("Сборка остановлена","Build stopped")
                : test ? t("Проверка пройдена","Toolchain ready") : t("Игра собрана","Build complete"));
            bar.set(busy || error != null ? fraction : 1);
            action.setVisibility(busy ? View.GONE : View.VISIBLE);
            String elapsed = String.format(Locale.ROOT,"%02d:%02d",seconds/60,seconds%60);
            info.setText(elapsed + "\n\n" + (busy ?
                t("Оставьте приложение открытым и подключите питание. Готовые модули сохраняются.",
                  "Keep this screen open and connect power. Completed modules are cached.")
                : error != null ? error : test ? "LLVM x86  ·  Clang  ·  LLD  ·  dlopen"
                : t("Вернитесь в меню и нажмите «Играть».","Return to the menu and tap Play.")));
            if (busy) {
                getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                title.postDelayed(this,500);
            } else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        }
    };
    @Override public void onBackPressed() {
        if (!running) super.onBackPressed();
        else Toast.makeText(this,t("Идёт сборка","Build in progress"),Toast.LENGTH_SHORT).show();
    }

    private static void prepare(Context c, File dir, File bin) throws Exception {
        File marker = new File(dir,"installed");
        String version = bin.getAbsolutePath() + ":" + buildId(c);
        if (marker.exists() && version.equals(new String(Files.readAllBytes(marker.toPath()),"UTF-8"))) return;
        Files.deleteIfExists(marker.toPath());
        try (ZipInputStream zip = new ZipInputStream(new BufferedInputStream(c.getAssets().open("compiler.zip")))) {
            byte[] buf = new byte[65536];
            for (ZipEntry e; (e=zip.getNextEntry())!=null;) {
                File f = new File(dir,e.getName());
                if (!f.getCanonicalPath().startsWith(dir.getCanonicalPath()+"/")) throw new IOException("Invalid asset");
                f.getParentFile().mkdirs();
                try (OutputStream out = new FileOutputStream(f)) {
                    for (int n; (n=zip.read(buf))>0;) out.write(buf,0,n);
                }
            }
        }
        for (String line: Files.readAllLines(new File(dir,"links.txt").toPath())) {
            String[] parts=line.split(" ");
            File dst = new File(dir,parts[0]);
            dst.getParentFile().mkdirs();
            Files.deleteIfExists(dst.toPath());
            Os.symlink(new File(bin,parts[1]).getAbsolutePath(),dst.getAbsolutePath());
        }
        Files.write(marker.toPath(),version.getBytes("UTF-8"));
    }

    private static void update(Context c,String line) {
        String[] x = line.split(" ");
        if (line.startsWith("@catalog ")) {
            stage = tr(c,"Анализ","Analyzing")+" · "+x[3]+"   "+x[1]+"/"+x[2];
            fraction = .04f+.13f*Integer.parseInt(x[1])/Integer.parseInt(x[2]);
        } else if (line.startsWith("lifted ") || line.startsWith("compiled ")) {
            boolean gen = line.startsWith("lifted ");
            String[] v=x[1].split("/");
            float f=Float.parseFloat(v[0])/Math.max(1,Float.parseFloat(v[1]));
            stage = (gen ? tr(c,"Перевод x86","Translating x86")+" · "+x[2] :
                tr(c,"Компиляция ARM64","Compiling ARM64"))+"   "+x[1];
            fraction = gen ? ("game".equals(x[2]) ? .20f+.15f*f : .18f) : .35f+.63f*f;
        } else if (line.equals("@verify")) stage = tr(c,"Проверка библиотеки","Checking runtime");
        else if (line.equals("@inputs")) stage = tr(c,"Проверка GOG","Checking GOG files");
    }

    private static boolean matches(File file, String hash) throws Exception {
        if (!file.isFile()) return false;
        java.security.MessageDigest md = java.security.MessageDigest.getInstance("SHA-256");
        byte[] buf = new byte[131072];
        try (InputStream in = new FileInputStream(file)) {
            for (int n; (n=in.read(buf))!=-1;) md.update(buf,0,n);
        }
        return String.format(Locale.ROOT,"%064x",new java.math.BigInteger(1,md.digest())).equals(hash);
    }

    private static void download(Context c, File dir, File pc, String vendor) throws Exception {
        String url, hash;
        boolean ready = true;
        try (BufferedReader in = new BufferedReader(new InputStreamReader(c.getAssets().open(vendor+".txt")))) {
            url = in.readLine();
            hash = in.readLine();
            for (String line; (line=in.readLine())!=null;) {
                String[] pair = line.split(" ");
                ready &= matches(new File(pc,"deps/"+pair[0]),pair[1]);
            }
        }
        if (ready) return;
        File dest = new File(dir,vendor+".bin");
        if (matches(dest,hash)) return;
        String label = tr(c,"Загрузка","Downloading")+" · "+vendor;
        stage = label;
        File tmp = new File(dir,vendor+".part");
        javax.net.ssl.HttpsURLConnection conn = (javax.net.ssl.HttpsURLConnection)new java.net.URL(url).openConnection();
        conn.setConnectTimeout(20000);
        conn.setReadTimeout(60000);
        conn.setRequestProperty("User-Agent","RunnerBuilder");
        try {
            if (conn.getResponseCode()!=200) throw new IOException("HTTP "+conn.getResponseCode());
            try (InputStream in=conn.getInputStream(); OutputStream out=new FileOutputStream(tmp)) {
                byte[] buf = new byte[131072];
                long total=0;
                for (int n; (n=in.read(buf))!=-1;) {
                    total+=n;
                    if (total>128L*1024*1024) throw new IOException("Unexpected file size");
                    out.write(buf,0,n);
                    stage=label+" · "+total/1048576+" MiB";
                }
            }
            if (!matches(tmp,hash)) throw new IOException("SHA-256 mismatch");
            Os.rename(tmp.getPath(),dest.getPath());
            Log.i(TAG,vendor+" SHA-256 OK");
        } catch(IOException e) {
            throw new IOException(vendor+" · "+e.getMessage()+tr(c,
                ". Проверьте подключение и повторите сборку.",". Check your connection and retry Build game."),e);
        } finally {
            conn.disconnect();
            tmp.delete();
        }
    }

    private static void runBuild(Context c, boolean test) {
        File dir=root(c), bin=new File(c.getApplicationInfo().nativeLibraryDir);
        File tmp=new File(dir,"tmp");
        tmp.mkdirs();
        try (GameStorage.Lease lease = new GameStorage.Lease(c)) {
            if (dir.getUsableSpace() < (test ? 512L : 3072L)*1024*1024)
                throw new IOException(tr(c,"Для сборки нужно 3 ГиБ свободного места","Allow 3 GiB free for compilation"));
            prepare(c,dir,bin);
            List<String> args = new ArrayList<>(Arrays.asList(new File(bin,"librrpython.so").getPath(),
                "-s","-P","-u","runner.py"));
            if (!test) {
                File pc = new File(c.getExternalFilesDir(null),"pc");
                File content = GameStorage.selected(c);
                if (!GameStorage.available(c, content) || !PcSetup.gameReady(content, pc)) throw new IOException("Incomplete GOG import");
                download(c,dir,pc,"Microsoft");
                download(c,dir,pc,"NVIDIA");
                stage=tr(c,"Извлечение Visual C++ и PhysX","Extracting Visual C++ and PhysX");
                args.add(pc.getPath());
                args.add(Integer.toString(Math.min(4,Math.max(1,Runtime.getRuntime().availableProcessors()/2))));
            }
            ProcessBuilder pb = new ProcessBuilder(args).directory(dir).redirectErrorStream(true);
            Map<String,String> env=pb.environment();
            if (!test) env.put("RUNNER_GAME_ROOT", GameStorage.selected(c).getPath());
            env.put("HOME",dir.getPath());
            env.put("TMPDIR",tmp.getPath());
            env.put("PYTHONHOME",new File(dir,"usr").getPath());
            env.put("PYTHONDONTWRITEBYTECODE","1");
            env.put("RUNNER_APK_NATIVE",bin.getPath());
            env.put("LD_LIBRARY_PATH",bin.getPath()+":"+new File(dir,"usr/lib").getPath());
            Process child = pb.start();
            String last="",firstError=null;
            try (BufferedReader in=new BufferedReader(new InputStreamReader(child.getInputStream()));
                 PrintWriter log=new PrintWriter(new File(dir,"build.log"))) {
                for (String line; (line=in.readLine())!=null;) {
                    log.println(line);
                    log.flush();
                    if (line.trim().isEmpty()) continue;
                    update(c,line);
                    if (line.contains("error:") && firstError==null) firstError=line;
                    last=line;
                    Log.i(TAG,line);
                }
            }
            int result=child.waitFor();
            if (result!=0 || (!test && !library(c).isFile()) || (test && !last.contains("dlopen OK")))
                throw new IOException("Exit "+result+" · "+(firstError!=null ? firstError : last));
        } catch(Exception e) {
            Log.e(TAG,"Build failed",e);
            error=e.toString();
        } finally { running=false; }
    }
}
