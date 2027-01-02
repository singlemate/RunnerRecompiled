"""Native Linux frontend for the shared RunnerBuilder scripts."""
import locale
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "RunnerBuilder"
APK = "RunnerRecompiled-pc-personal.apk"
TERMS = "https://developer.android.com/studio/terms"


def missing_tk(error):
    # A virtual environment or pyenv may hide the distro's Tk-enabled Python.
    system = Path("/usr/bin/python3")
    if system.exists() and not system.samefile(sys.executable):
        probe = [str(system), "-I", "-c", "import sys, tkinter; sys.exit(sys.version_info < (3, 10))"]
        if subprocess.run(probe, stderr=subprocess.DEVNULL).returncode == 0:
            os.execv(system, [str(system), "-I", "-X", "utf8", __file__])

    ru = (locale.getlocale()[0] or "").startswith("ru")
    msg = ("Для окна RunnerBuilder нужен модуль Tkinter." if ru else
           "RunnerBuilder needs Tkinter for its graphical interface.")
    msg += f"\n{sys.executable} — {error}\n\n"
    if shutil.which("apt"):
        msg += "Debian / Ubuntu:\nsudo apt install python3-tk"
    elif shutil.which("dnf"):
        msg += "Fedora:\nsudo dnf install python3-tkinter"
    elif shutil.which("pacman"):
        msg += "Arch Linux:\nsudo pacman -S tk"
    else:
        msg += ("Установите Tkinter для Python 3." if ru else "Install Tkinter for Python 3.")
    print(msg, file=sys.stderr)
    if os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"):
        for cmd in (["zenity", "--error", "--no-markup", "--title=RunnerBuilder", "--text", msg],
                    ["kdialog", "--title", "RunnerBuilder", "--error", msg],
                    ["xmessage", "-center", msg]):
            if shutil.which(cmd[0]) and subprocess.run(cmd).returncode == 0:
                break
    raise SystemExit(1)


def main():
    python = [sys.executable, "-I", "-X", "utf8", "-u"]
    if sys.argv[1:]:
        os.execv(sys.executable, python + [TOOLS / "builder.py", "--home", HOME, *sys.argv[1:]])
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        from tkinter.scrolledtext import ScrolledText
    except ImportError as error:
        missing_tk(error)

    sys.path.insert(0, str(TOOLS))
    from builder import set_language, t
    lang = (locale.getlocale()[0] or "en").split("_")[0]
    if lang not in ("ru", "de", "fr", "es", "pt", "pl", "zh"):
        lang = "en"
    set_language(lang)
    root = tk.Tk()
    root.title("RunnerBuilder · Linux x86_64")
    root.minsize(690, 510)
    panel = ttk.Frame(root, padding=18)
    panel.pack(fill="both", expand=True)
    panel.columnconfigure(1, weight=1)
    ttk.Label(panel, text="RunnerRecompiled", font=("Sans", 18, "bold")).grid(sticky="w", columnspan=3)
    ttk.Label(panel, text="Mirror’s Edge  /  GOG PC   →   Android ARM64").grid(sticky="w", columnspan=3, pady=(0, 14))

    def folder(row, title, default=""):
        value = tk.StringVar(value=default)

        def browse():
            path = filedialog.askdirectory(title=title)
            if path:
                value.set(path)

        ttk.Label(panel, text=title).grid(row=row, column=0, sticky="w")
        ttk.Entry(panel, textvariable=value).grid(row=row, column=1, sticky="ew", padx=8)
        ttk.Button(panel, text=t("Обзор…"), command=browse).grid(row=row, column=2, pady=3)
        return value

    game = folder(2, t("Папка игры:"))
    out = folder(3, t("Сохранить в:"), str(Path.home() / "RunnerOutput"))
    mode = tk.IntVar()
    modes = ttk.Frame(panel)
    modes.grid(row=4, columnspan=3, sticky="w", pady=10)
    wifi = ttk.Frame(panel)
    for i, title in enumerate(("APK + ZIP", t("По кабелю USB"), t("По Wi-Fi"))):
        ttk.Radiobutton(modes, text=title, variable=mode, value=i,
                        command=lambda: wifi.grid() if mode.get() == 2 else wifi.grid_remove()).pack(side="left", padx=5)
    wifi.grid(row=5, columnspan=3, sticky="ew")
    fields = []
    for i, label in enumerate((t("Адрес подключения (IP:порт):"), t("Адрес сопряжения (IP:порт):"), t("Код сопряжения:"))):
        ttk.Label(wifi, text=label, wraplength=230).grid(row=0, column=i, sticky="w")
        e = ttk.Entry(wifi, width=24 if i != 2 else 9, show="*" if i == 2 else "")
        e.grid(row=1, column=i, sticky="ew", padx=(0, 8))
        fields.append(e)
    wifi.grid_remove()
    accepted = tk.BooleanVar()
    terms = ttk.Frame(panel)
    terms.grid(row=6, columnspan=3, sticky="w", pady=6)
    ttk.Checkbutton(terms, text=t("Принимаю условия Android SDK"), variable=accepted).pack(side="left")
    ttk.Button(terms, text=t("Прочитать"), command=lambda: webbrowser.open(TERMS)).pack(side="left", padx=8)
    actions = ttk.Frame(panel)
    actions.grid(row=7, columnspan=3, sticky="w", pady=6)
    status = tk.StringVar(value=t("Выберите папку, куда установлена игра из GOG"))
    ttk.Label(panel, textvariable=status, wraplength=650).grid(row=8, columnspan=3, sticky="w", pady=4)
    bar = ttk.Progressbar(panel, mode="indeterminate")
    bar.grid(row=9, columnspan=3, sticky="ew", pady=(0, 8))
    log = ScrolledText(panel, height=10, width=78, wrap="word", state="disabled", bg="#152134", fg="#edf4ff")
    log.grid(row=10, columnspan=3, sticky="nsew")
    panel.rowconfigure(10, weight=1)
    events = queue.Queue()
    process = None
    report = None
    failure = ""

    def open_path(path):
        if shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", str(path)])
        else:
            webbrowser.open(path.absolute().as_uri())

    def read(child):
        with child.stdout:
            for line in child.stdout:
                events.put(line)
        events.put(child.wait())

    def poll():
        nonlocal process, report, failure
        for _ in range(150):
            try:
                line = events.get_nowait()
            except queue.Empty:
                break
            if isinstance(line, int):
                process = None
                bar.stop()
                bar.configure(mode="determinate", maximum=100, value=100 if line == 0 else 0)
                for button in (build, install):
                    button.configure(state="normal")
                status.set(t("Готово") if line == 0 else failure)
                return
            progress = re.match(r"(compiled|lifted) (\d+)/(\d+)", line)
            if progress:
                _, done, total = progress.groups()
                bar.stop()
                bar.configure(mode="determinate", maximum=max(1, int(total)), value=int(done))
                status.set(line.strip())
            elif line.startswith("== ") or line.startswith("[time]"):
                bar.stop()
                bar.configure(mode="indeterminate", maximum=100)
                bar.start()
            if line.startswith("APK_READY "):
                failure = t("APK готов. Установка не завершена.")
            if line.startswith(("DONE ", "APK_READY ")):
                destination = Path(line.split(maxsplit=1)[1].strip())
                result.configure(state="normal", command=lambda: open_path(destination))
            if line.startswith("== ") or re.match(r"\[\d/6\]", line):
                status.set(line.removeprefix("== ").strip())
            if line.startswith("INSTALL_REPORT "):
                report = HOME / Path(line.split(maxsplit=1)[1].strip()).name
                show.configure(state="normal")
            log.configure(state="normal")
            log.insert("end", line)
            log.see("end")
            log.configure(state="disabled")
        root.after(100, poll)

    def start(retry=False):
        if not game.get().strip():
            return status.set(t("Выберите папку, куда установлена игра из GOG"))
        if not out.get().strip():
            return status.set(t("Укажите, куда сохранить результат."))
        if not accepted.get():
            return status.set(t("Для скачивания инструментов Google нужно принять условия Android SDK."))
        args = ["--lang", lang, "--game", Path(game.get()).expanduser(), "--home", HOME]
        target = Path(out.get()).expanduser()
        if retry:
            if not (target / APK).is_file():
                return status.set(f"APK_NOT_FOUND • {target / APK}")
            args += ["--apk", target / APK]
        else:
            args += ["--out", target, "--accept-android-terms"]
            if mode.get():
                args.append("--device")
        if mode.get() == 2:
            address, pair, code = [e.get().strip() for e in fields]
            if bool(pair) != bool(code):
                return status.set(t("Для сопряжения нужны и адрес, и код."))
            if not address:
                return status.set(t("Укажите адрес подключения с экрана «Отладка по Wi-Fi»."))
            args += ["--connect", address]
            if pair:
                args += ["--pair", pair, "--code", code]
        nonlocal process, failure
        failure = t("Установка не удалась. Причина в журнале." if retry else "Сборка не удалась. Причина в журнале.")
        script = TOOLS / ("device.py" if retry else "builder.py")
        try:
            process = subprocess.Popen(python + [script, *args], stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                                       start_new_session=True)
        except OSError as exc:
            return status.set(str(exc))
        for button in (build, install, show, result):
            button.configure(state="disabled")
        threading.Thread(target=read, args=(process,), daemon=True).start()
        bar.configure(mode="indeterminate", maximum=100)
        status.set(t("Подготовка"))
        bar.start()
        poll()

    def close():
        if process and process.poll() is None:
            if not messagebox.askyesno("RunnerBuilder", "Остановить сборку и закрыть окно?" if lang == "ru" else "Stop and close?"):
                return
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        root.destroy()

    build = ttk.Button(actions, text=t("Собрать"), command=start)
    install = ttk.Button(actions, text=t("Установить на устройство…"), command=lambda: start(True))
    show = ttk.Button(actions, text=t("Отчёт об установке"), state="disabled", command=lambda: open_path(report))
    result = ttk.Button(actions, text=t("Открыть папку с результатом"), state="disabled")
    for button in (build, install, show, result):
        button.pack(side="left", padx=(0, 8))
    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()


if __name__ == "__main__":
    os.umask(0o077)
    main()
