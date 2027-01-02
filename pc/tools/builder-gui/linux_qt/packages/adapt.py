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
