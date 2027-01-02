"""Adapt the verified Linux payload for non-APT package managers."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
app = root / 'usr/lib/runnerbuilder'
doc = root / 'usr/share/doc/runnerbuilder'
def replace(path, changes):
    text = path.read_text()
    for before, after in changes:
        assert before in text, before
        text = text.replace(before, after)
    path.write_text(text)

replace(doc/'main.cpp', [
    ('    QProcess updater;', '''    QProcess updater;
    QString python() const {
        const auto local = QCoreApplication::applicationDirPath() + "/bin/python3.11";
        return QFileInfo(local).isExecutable() ? local : "/usr/bin/python3";
    }'''),
    ('updateMode.addItems({"Notify", "Auto-download", "Auto-install"});',
     '''updateMode.addItem(lang == "ru" ? "Только уведомления" : "Notify only");
        updateMode.setEnabled(false);'''),
    ('QString action = QStringList{"notify","download","install"}.at(updateMode.currentIndex());',
     'const QString action = "notify";'),
    ('.start("/usr/bin/python3",', '.start(python(),')
])
replace(doc/'test.cpp', [('window.updateMode.count() == 3','window.updateMode.count() == 1 && !window.updateMode.isEnabled()')])
replace(app/'updates/client.py', [('choices=("notify", "download", "install")', 'choices=("notify",)')])
replace(app/'pc/tools/x86cfg.py', [
    ('        from ctypes.util import find_library','''        local = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../lib/libLLVM-15.so.1"))
        if os.path.isfile(local):
            return local
        from ctypes.util import find_library'''),
    ('        raise FileNotFoundError("Install libLLVM (Ubuntu 24.04: sudo apt install libllvm18)")',
     '''        # Some distributions expose only a versioned SONAME, e.g. libLLVM.so.22.1.
        for directory in ("/usr/lib64", "/usr/lib", "/usr/lib/x86_64-linux-gnu"):
            for pattern in ("libLLVM.so.*", "libLLVM-*.so*"):
                for path in sorted(glob.glob(os.path.join(directory, pattern)), reverse=True):
                    if os.path.isfile(path):
                        return path
        raise FileNotFoundError("Install llvm-libs")''')])
