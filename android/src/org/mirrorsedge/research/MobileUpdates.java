package org.mirrorsedge.research;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.view.View;
import android.widget.*;
import java.io.*;
import java.math.BigInteger;
import java.net.*;
import java.security.*;
import org.json.JSONObject;
import static org.mirrorsedge.research.LauncherUi.*;

final class MobileUpdates {
    static final String FEED = "https://raw.githubusercontent.com/singlemate/RunnerRecompiled/runner-updates/android-";
    static final String RELEASE = "https://github.com/singlemate/RunnerRecompiled/releases/download/";
    final PcLauncherActivity a;
    final SharedPreferences prefs;
    final DownloadManager dm;
    final Handler timer = new Handler(Looper.getMainLooper());
    final TextView status;
    final Btn action;
    final TextView lastCheck, channelHint;
    final int installed;
    boolean active, started, busy, manual, asked, checkingPermission;
    JSONObject update;
    String envelope;
    long id;

    MobileUpdates(PcLauncherActivity owner) {
        a = owner;
        prefs = a.getSharedPreferences("updates", 0);
        dm = a.getSystemService(DownloadManager.class);
        status = text(a,t("Проверка не выполнялась","Not checked yet"),15,INK,true);
        lastCheck = text(a,"",12,NAV,false);
        channelHint = text(a,"",13,NAV,false);
        action = cta(a,"",v -> { if (!busy) { manual=true; asked=false; offer(); } });
        try { installed = a.getPackageManager().getPackageInfo(a.getPackageName(),0).versionCode; }
        catch (Exception e) { throw new IllegalStateException(e); }
        id = prefs.getLong("id",-1);
    }

    String t(String ru,String en) { return BuilderActivity.tr(a,ru,en); }
    boolean opt(String name) { return prefs.getBoolean(name, name.equals("startup") || name.equals("download") || name.equals("wifi")); }
    String channel() { return opt("preview") ? "prerelease" : "stable"; }
    private LinearLayout stack() {
        LinearLayout group = new LinearLayout(a);
        group.setOrientation(LinearLayout.VERTICAL);
        return group;
    }

    private void section(LinearLayout box, String title) {
        TextView heading = kicker(a,title);
        heading.setPadding(0,dp(a,18),0,dp(a,7));
        box.addView(heading);
    }

    private void option(LinearLayout box, String key, String title, String hint) {
        LinearLayout label = stack();
        label.addView(text(a,title,15,INK,true));
        label.addView(text(a,hint,12,NAV,false));
        Toggle toggle = new Toggle(a,opt(key),on -> {
            prefs.edit().putBoolean(key,on).apply();
            if (key.equals("wifi")) resetPolicy();
        });
        box.addView(row(a,label,toggle));
    }

    private void resetPolicy() {
        clear();
        status.setText(t("Проверьте обновления","Check for updates"));
        refreshDetails();
    }

    private void refreshDetails() {
        long when = prefs.getLong("checked-"+channel(),0);
        lastCheck.setText(when == 0 ? t("Нет успешных проверок","No successful checks yet") :
            t("Последняя проверка · ","Last checked · ") +
            android.text.format.DateFormat.getDateFormat(a).format(new java.util.Date(when)) + "  " +
            android.text.format.DateFormat.getTimeFormat(a).format(new java.util.Date(when)));
        channelHint.setText(opt("preview")
            ? t("Ранние сборки для тестирования. Возможны ошибки.", "Early builds for testing. Expect occasional issues.")
            : t("Только стабильные выпуски.", "Stable releases only."));
    }

    View page() {
        ScrollView scroll = new ScrollView(a);
        LinearLayout c = new LinearLayout(a) {
            @Override protected void onMeasure(int width, int height) {
                int limit = Math.min(MeasureSpec.getSize(width), dp(a,660));
                super.onMeasure(MeasureSpec.makeMeasureSpec(limit,MeasureSpec.EXACTLY),height);
            }
        };
        c.setOrientation(LinearLayout.VERTICAL);
        int p = dp(a,20);
        c.setPadding(p,p,p,p);
        scroll.addView(c,new FrameLayout.LayoutParams(-1,-2,android.view.Gravity.CENTER_HORIZONTAL));
        String version = SessionLog.version(a);
        c.addView(text(a,t("Обновления","Updates"),23,INK,true));
        LinearLayout card = stack();
        card.setBackground(activePanel(a));
        card.setPadding(p,dp(a,12),p,dp(a,12));
        card.addView(kicker(a,"RUNNERBUILDER  /  "+version+"  ·  "+installed));
        status.setPadding(0,dp(a,5),0,dp(a,2));
        card.addView(status);
        card.addView(lastCheck);
        LinearLayout.LayoutParams panel = new LinearLayout.LayoutParams(-1,-2);
        panel.topMargin = dp(a,12);
        c.addView(card,panel);
        Btn check = cta(a,t("Проверить обновления","Check for updates"),v -> {
            if (!busy) { manual=true; asked=false; check(); }
        });
        check.setGravity(android.view.Gravity.CENTER);
        action.setGravity(android.view.Gravity.CENTER);
        c.addView(check,new LinearLayout.LayoutParams(-1,-2));
        action.setVisibility(View.GONE);
        c.addView(action,new LinearLayout.LayoutParams(-1,-2));

        section(c,t("КАНАЛ ОБНОВЛЕНИЙ","UPDATE CHANNEL"));
        LinearLayout channels = segments(a,new String[]{t("Стабильный","Stable"),t("Тестовый","Preview")},
            opt("preview") ? 1 : 0, i -> {
                if (opt("preview") == (i == 1)) return;
                prefs.edit().putBoolean("preview",i == 1).apply();
                resetPolicy();
            });
        for (int i=0; i<channels.getChildCount(); i++) {
            TextView item=(TextView)channels.getChildAt(i);
            item.setGravity(android.view.Gravity.CENTER);
            item.setMinHeight(dp(a,44));
            item.setPadding(dp(a,4),0,dp(a,4),0);
            item.setLayoutParams(new LinearLayout.LayoutParams(0,-1,1));
        }
        c.addView(channels,new LinearLayout.LayoutParams(-1,-2));
        channelHint.setPadding(0,dp(a,6),0,0);
        c.addView(channelHint);
        refreshDetails();
        section(c,t("АВТОМАТИЧЕСКИЕ ОБНОВЛЕНИЯ","AUTOMATIC UPDATES"));
        option(c,"startup",t("Проверять при запуске","Check at startup"),
            t("Искать новую версию при открытии приложения.", "Look for updates when the app opens."));
        option(c,"download",t("Скачивать автоматически","Download automatically"),
            t("Загружать APK после проверки.", "Download the APK when an update is found."));
        option(c,"wifi",t("Только по Wi-Fi","Wi-Fi only"),
            t("Загружать APK только в безлимитной сети Wi-Fi.", "Download over unmetered Wi-Fi only."));
        option(c,"install",t("Устанавливать автоматически","Install automatically"),
            t("Android может запросить подтверждение.", "Android may ask for confirmation."));
        return scroll;
    }

    void clear() {
        if (id >= 0) {
            try { dm.remove(id); } catch (RuntimeException ignored) { }
        }
        id=-1;
        update=null;
        asked=false;
        ready=false;
        prefs.edit().remove("id").remove("feed").apply();
        action.setVisibility(View.GONE);
    }

    void resume() {
        active=true;
        if (!started) {
            started=true;
            try {
                envelope=prefs.getString("feed","");
                if (!envelope.isEmpty()) update=verify(envelope,channel());
                if (update==null || update.getInt("versionCode")<=installed) clear();
            } catch (Exception bad) { clear(); }
            if (opt("startup")) check();
        }
        if (checkingPermission) {
            checkingPermission=false;
            if (a.getPackageManager().canRequestPackageInstalls()) { manual=true; asked=false; }
        }
        poll();
    }
    void pause() { active=false; timer.removeCallbacksAndMessages(null); }

    JSONObject verify(String body,String channel) throws Exception {
        JSONObject wrapper=new JSONObject(body);
        String key;
        try (BufferedReader r=new BufferedReader(new InputStreamReader(a.getAssets().open("update-key.txt")))) {
            key=r.readLine();
        }
        byte[] data=SignedUpdate.verify(key,wrapper.getString("data"),wrapper.getString("signature"));
        JSONObject u=new JSONObject(new String(data,"UTF-8"));
        if (!"android".equals(u.getString("platform")) || !channel.equals(u.getString("channel"))
            || !u.getString("tag").matches("[A-Za-z0-9._-]+")
            || !u.getString("file").matches("RunnerBuilder-[0-9.]+\\.apk")
            || !u.getString("sha256").matches("[0-9a-f]{64}")
            || u.getLong("size")<=0 || u.getLong("size")>1073741824L) throw new SecurityException();
        return u;
    }

    void check() {
        if (busy) return;
        busy=true;
        String ch=channel();
        status.setText(t("Проверка…","Checking…"));
        new Thread(() -> {
            try {
                HttpURLConnection c=(HttpURLConnection)new URL(FEED+ch+".json").openConnection();
                c.setConnectTimeout(12000);
                c.setReadTimeout(12000);
                c.setUseCaches(false);
                ByteArrayOutputStream bytes=new ByteArrayOutputStream();
                try (InputStream in=c.getInputStream()) {
                    byte[] buf=new byte[4096];
                    for (int n;(n=in.read(buf))>0;) {
                        if (bytes.size()+n>65536) throw new IOException();
                        bytes.write(buf,0,n);
                    }
                } finally { c.disconnect(); }
                String feed=bytes.toString("UTF-8");
                JSONObject u=verify(feed,ch);
                int code=u.getInt("versionCode");
                a.runOnUiThread(() -> {
                    busy=false;
                    if (a.isDestroyed() || !ch.equals(channel())) return;
                    prefs.edit().putLong("checked-"+ch,System.currentTimeMillis()).apply();
                    refreshDetails();
                    if (code<=installed) {
                        clear();
                        status.setText(t("Установлена актуальная версия","Up to date"));
                        return;
                    }
                    if (update!=null && code<update.optInt("versionCode")) { poll(); return; }
                    if (!feed.equals(envelope)) clear();
                    if (manual) prefs.edit().remove("skip-"+ch).apply();
                    if (!manual && prefs.getInt("skip-"+ch,0)==code) {
                        status.setText(t("Версия пропущена","Version skipped"));
                        return;
                    }
                    envelope=feed;
                    update=u;
                    prefs.edit().putString("feed",feed).apply();
                    if (id<0 && opt("download")) download();
                    poll();
                });
            } catch (Exception e) {
                a.runOnUiThread(() -> {
                    busy=false;
                    if (a.isDestroyed() || !ch.equals(channel())) return;
                    status.setText(e instanceof FileNotFoundException ?
                        t("В этом канале ещё нет публикаций","No releases in this channel yet") :
                        t("Канал недоступен или подпись неверна","Feed unavailable or invalid signature"));
                    if (update!=null) poll();
                });
            }
        },"update-check").start();
    }

    void download() {
        if (update==null || id>=0) return;
        action.setVisibility(View.GONE);
        try {
            DownloadManager.Request r=new DownloadManager.Request(Uri.parse(RELEASE+update.getString("tag")+"/"+update.getString("file")));
            r.setTitle("RunnerBuilder "+update.getString("versionName"));
            if (opt("wifi")) r.setAllowedNetworkTypes(DownloadManager.Request.NETWORK_WIFI).setAllowedOverMetered(false);
            r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE);
            id=dm.enqueue(r);
            prefs.edit().putLong("id",id).apply();
            asked=false;
            poll();
        } catch (Exception e) { status.setText(t("Не удалось начать загрузку","Download unavailable")); }
    }

    boolean ready;
    void poll() {
        timer.removeCallbacksAndMessages(null);
        if (!active || update==null || busy) return;
        ready=false;
        String label=update.optString("versionName")+" · "+(update.optLong("size")/1048576)+" MiB";
        if (id>=0) {
            try (Cursor c=dm.query(new DownloadManager.Query().setFilterById(id))) {
                if (c==null || !c.moveToFirst()) throw new IOException();
                int state=c.getInt(c.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS));
                if (state==DownloadManager.STATUS_FAILED) throw new IOException();
                ready=state==DownloadManager.STATUS_SUCCESSFUL;
                if (!ready) {
                    long bytes=c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR));
                    status.setText(label+" · "+bytes*100/update.optLong("size")+"%"+
                        (state==DownloadManager.STATUS_PAUSED?t(" · ожидание сети"," · waiting for network"):""));
                    action.setVisibility(View.GONE);
                    timer.postDelayed(this::poll,1100);
                    return;
                }
            } catch (Exception e) {
                clear();
                status.setText(t("Загрузка прервана. Проверьте снова.","Download failed. Check again."));
                return;
            }
        }
        status.setText(label);
        action.setText(ready?t("Установить","Install"):t("Скачать","Download"));
        action.setVisibility(View.VISIBLE);
        if (!asked) {
            if (a.installAllowed()) offer();
            else timer.postDelayed(this::poll,1500);
        }
    }

    void offer() {
        if (update==null || !a.installAllowed()) return;
        asked=true;
        if (ready && opt("install") && !manual && a.getPackageManager().canRequestPackageInstalls()) {
            install();
            return;
        }
        String id=update.optString("buildId");
        String current=BuilderActivity.buildId(a);
        String hint=current.equals(id)?t("Пересборка не нужна.","No rebuild required."):
            id.startsWith(current.split("/")[0]+"/")?t("Соберите игру с кешем.","Build game again using cached modules."):
            t("Нужна полная пересборка.","Full rebuild required.");
        new AlertDialog.Builder(a).setTitle("RunnerBuilder "+status.getText())
            .setMessage(update.optString("ru".equals(Tr.code()) ? "notesRu" : "notes",update.optString("notes"))+"\n"+hint)
            .setPositiveButton(action.getText(),(d,w)->{ if (ready) install(); else download(); })
            .setNegativeButton(t("Позже","Later"),null)
            .setNeutralButton(t("Пропустить","Skip"),(d,w)->{
                prefs.edit().putInt("skip-"+channel(),update.optInt("versionCode")).apply();
                clear();
                status.setText(t("Версия пропущена","Version skipped"));
            }).show();
    }



    void install() {
        if (busy || !ready || update==null) return;
        if (!a.getPackageManager().canRequestPackageInstalls()) {
            checkingPermission=true;
            try { a.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+a.getPackageName()))); }
            catch (ActivityNotFoundException e) {
                checkingPermission=false;
                status.setText(t("Разрешите установку в настройках Android","Allow installs in Android settings"));
            }
            return;
        }
        final JSONObject u=update;
        final long download=id;
        busy=true;
        status.setText(t("Проверка APK…","Verifying APK…"));
        new Thread(() -> {
            File tmp=null;
            PackageInstaller pi=a.getPackageManager().getPackageInstaller();
            int session=-1;
            try {
                tmp=File.createTempFile("update-", ".apk",a.getCacheDir());
                MessageDigest hash=MessageDigest.getInstance("SHA-256");
                byte[] buf=new byte[131072];
                long size=u.getLong("size");
                try (InputStream in=new ParcelFileDescriptor.AutoCloseInputStream(dm.openDownloadedFile(download));
                     OutputStream out=new FileOutputStream(tmp)) {
                    for (int n;(n=in.read(buf))>0;) {
                        if (tmp.length()+n>size) throw new IOException();
                        hash.update(buf,0,n);
                        out.write(buf,0,n);
                    }
                }
                if (tmp.length()!=size || !String.format("%064x",new BigInteger(1,hash.digest())).equals(u.getString("sha256")))
                    throw new SecurityException();
                PackageManager pm=a.getPackageManager();
                PackageInfo apk=pm.getPackageArchiveInfo(tmp.getPath(),PackageManager.GET_SIGNING_CERTIFICATES);
                PackageInfo old=pm.getPackageInfo(a.getPackageName(),PackageManager.GET_SIGNING_CERTIFICATES);
                if (apk==null || !old.packageName.equals(apk.packageName) ||
                    apk.getLongVersionCode()!=u.getInt("versionCode") || apk.getLongVersionCode()<=old.getLongVersionCode() ||
                    !java.util.Arrays.equals(apk.signingInfo.getApkContentsSigners(),old.signingInfo.getApkContentsSigners()))
                    throw new SecurityException();
                PackageInstaller.SessionParams params=new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                params.setAppPackageName(old.packageName);
                if (Build.VERSION.SDK_INT>=31 && opt("install"))
                    params.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
                session=pi.createSession(params);
                try (PackageInstaller.Session s=pi.openSession(session)) {
                    try (InputStream in=new FileInputStream(tmp); OutputStream out=s.openWrite("base.apk",0,size)) {
                        for (int n;(n=in.read(buf))>0;) out.write(buf,0,n);
                        s.fsync(out);
                    }
                }
                final int sid=session;
                a.runOnUiThread(() -> {
                    busy=false;
                    boolean committed=false;
                    try (PackageInstaller.Session s=pi.openSession(sid)) {
                        if (active && u==update && a.installAllowed()) {
                            int flags=PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT>=31?PendingIntent.FLAG_MUTABLE:0);
                            Intent callback=new Intent(a,UpdateReceiver.class);
                            s.commit(PendingIntent.getBroadcast(a,sid,callback,flags).getIntentSender());
                            committed=true;
                        }
                    } catch (Exception e) { android.util.Log.w("RunnerUpdate","commit",e); }
                    finally { if (!committed) pi.abandonSession(sid); }
                    status.setText(committed?t("Установка…","Installing…"):t("Повторите установку","Retry installation"));
                });
            } catch (Exception failure) {
                if (session>=0) pi.abandonSession(session);
                a.runOnUiThread(() -> {
                    busy=false;
                    if (failure instanceof SecurityException && u==update) clear();
                    status.setText(t("Не удалось проверить или установить APK","APK verification or installation failed"));
                });
            } finally { if (tmp!=null) tmp.delete(); }
        },"update-install").start();
    }
}
