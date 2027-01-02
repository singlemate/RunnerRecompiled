package org.mirrorsedge.research;

import android.app.*;
import android.content.DialogInterface;
import android.os.storage.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;

final class StorageDialog {
    static final AtomicBoolean moving = new AtomicBoolean();
    private final PcLauncherActivity a;
    private String t(String ru, String en) { return BuilderActivity.tr(a, ru, en); }
    private final Runnable changed;
    StorageDialog(PcLauncherActivity owner, Runnable changed) { a = owner; this.changed = changed; }

    void open() {
        if (moving.get() || a.storageBusy()) return;
        File current = a.gameRoot();
        List<GameStorage.Volume> choices = GameStorage.volumes(a);
        if (choices.isEmpty()) { Toast.makeText(a, t("Нет доступных накопителей", "No writable storage"), Toast.LENGTH_LONG).show(); return; }
        List<String> labels = new ArrayList<>();
        int index = 0;
        StorageManager sm = a.getSystemService(StorageManager.class);
        for (GameStorage.Volume v : choices) {
            if (v.root(current.getName()).equals(current)) index = labels.size();
            StorageVolume sv = sm.getStorageVolume(v.base);
            String label = v.primary ? t("Память устройства", "Device storage")
                : sv == null ? v.base.getPath() : sv.getDescription(a);
            labels.add(label + String.format(Locale.getDefault(), t(" · свободно %.1f ГиБ", " · %.1f GiB free"), v.base.getUsableSpace()/1073741824.0));
        }
        LinearLayout form = new LinearLayout(a);
        form.setOrientation(LinearLayout.VERTICAL);
        int p = LauncherUi.dp(a, 20);
        form.setPadding(p, p/2, p, p/2);
        Spinner volumes = new Spinner(a);
        volumes.setAdapter(new ArrayAdapter<>(a, android.R.layout.simple_spinner_dropdown_item, labels));
        volumes.setSelection(index);
        form.addView(volumes);
        EditText name = new EditText(a);
        name.setSingleLine();
        name.setHint(t("Имя папки", "Folder name"));
        name.setText(current.getName());
        name.setSelectAllOnFocus(true);
        form.addView(name);
        TextView note = new TextView(a);
        note.setText(t("Папка внутри каталога приложения. Сохранения и компилятор останутся на устройстве. Удаление приложения удалит и его файлы на карте.",
            "Choose a folder inside app storage. Saves and the compiler stay on the device. Uninstalling also removes app files on the card."));
        form.addView(note);
        ScrollView scroll = new ScrollView(a);
        scroll.addView(form);
        AlertDialog dialog = new AlertDialog.Builder(a).setTitle(t("Папка игры", "Game folder"))
            .setView(scroll).setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton(t("Далее", "Next"), null).create();
        dialog.show();
        dialog.getButton(DialogInterface.BUTTON_POSITIVE).setOnClickListener(v -> {
            File dest;
            try {
                dest = choices.get(volumes.getSelectedItemPosition()).root(GameTransfer.folder(name.getText().toString()));
            } catch (IOException e) {
                name.setError(t("1–48 символов. Используйте буквы, цифры, пробел, точку, _ или -.",
                    "Use 1–48 letters, digits, spaces, dots, _ or -.")); return;
            }
            if (dest.equals(current)) { dialog.dismiss(); changed.run(); return; }
            if (new File(dest, "MirrorsEdge").exists() && new File(current, "MirrorsEdge").exists()) {
                name.setError(t("В этой папке уже есть игра. Выберите другую папку.", "This folder already contains a game. Choose another folder."));
                return;
            }
            boolean online = GameStorage.available(a, current);
            boolean copy = online && new File(current, "MirrorsEdge").exists();
            String message = copy ? t("Скопировать игру, проверить SHA-256 и удалить исходные файлы после проверки?",
                "Copy the game, verify SHA-256, then remove the originals?")
                : online ? t("Установить игру в эту папку при следующем импорте?", "Use this folder for the next import?")
                : t("Текущий накопитель недоступен. Сменить папку без переноса? Файлы на карте останутся.",
                    "Current storage is unavailable. Switch without moving? Files on the card will remain.");
            new AlertDialog.Builder(a).setTitle(copy ? t("Перенос игры", "Move game") : t("Выбор папки", "Select folder"))
                .setMessage(message + "\n\n" + dest).setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(copy ? t("Перенести", "Move") : t("Выбрать", "Select"), (d, i) -> {
                    dialog.dismiss(); transfer(current, dest, online, copy);
                }).show();
        });
    }

    private void transfer(File current, File dest, boolean online, boolean copy) {
        if (a.storageBusy() || !moving.compareAndSet(false, true)) return;
        AtomicBoolean cancel = new AtomicBoolean();
        ProgressBar bar = new ProgressBar(a, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(1000);
        bar.setIndeterminate(true);
        int p = LauncherUi.dp(a, 22);
        bar.setPadding(p, p, p, p);
        AlertDialog dialog = new AlertDialog.Builder(a).setTitle(t("Подготовка…", "Preparing…"))
            .setView(bar).setCancelable(false).setNegativeButton(android.R.string.cancel, null).show();
        dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        dialog.getButton(DialogInterface.BUTTON_NEGATIVE).setOnClickListener(v -> {
            cancel.set(true); v.setEnabled(false);
        });
        new Thread(() -> {
            String result;
            try (GameStorage.Lease lease = new GameStorage.Lease(a)) {
                if (!GameStorage.available(a, dest) || !current.equals(a.gameRoot()) ||
                        (online && !GameStorage.available(a, current))) throw new IOException("Storage unavailable");
                if (!dest.isDirectory() && !dest.mkdirs()) throw new IOException(dest.toString());
                boolean clean = true;
                if (copy) {
                    if (!new File(current, "MirrorsEdge").isDirectory()) throw new IOException("Source unavailable");
                    long[] last = {0};
                    clean = GameTransfer.move(current, dest, () -> {
                        if (cancel.get() || !new File(dest,"MirrorsEdge").isDirectory()) throw new InterruptedIOException();
                        GameStorage.select(a, dest);
                    }, (done, total) -> {
                        if (cancel.get()) throw new InterruptedIOException();
                        if (done == total || done - last[0] >= 32L * 1024 * 1024) {
                            last[0] = done;
                            int n = (int)(1000 * done / Math.max(1, total));
                            a.runOnUiThread(() -> {
                                if (a.isDestroyed()) return;
                                bar.setIndeterminate(false); bar.setProgress(n);
                                dialog.setTitle(t("Копирование и проверка · ", "Copy and verify · ") + n/10 + "%");
                                if (done == total) dialog.getButton(DialogInterface.BUTTON_NEGATIVE).setEnabled(false);
                            });
                        }
                    });
                } else {
                    if (cancel.get()) throw new InterruptedIOException();
                    if (new File(dest,"MirrorsEdge").exists() && !PcSetup.gameReady(dest, a.pcDir()))
                        throw new IOException(t("Папка уже занята", "Folder already in use"));
                    GameStorage.select(a, dest);
                }
                result = clean ? t("Папка игры выбрана", "Game folder selected")
                    : t("Игра перенесена. Не все исходные файлы удалось удалить.", "Game moved. Some original files remain.");
            } catch (Exception e) {
                result = e instanceof InterruptedIOException ? t("Перенос отменён", "Move cancelled")
                    : t("Не удалось сменить папку. ", "Could not switch folders. ") + e.getMessage();
            } finally { moving.set(false); }
            String text = result;
            a.runOnUiThread(() -> {
                if (a.isDestroyed()) return;
                dialog.dismiss();
                changed.run();
                a.refresh();
                Toast.makeText(a, text, Toast.LENGTH_LONG).show();
            });
        }, "game-storage").start();
    }
}
