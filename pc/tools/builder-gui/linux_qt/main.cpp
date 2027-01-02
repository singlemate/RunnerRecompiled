#include <QtWidgets>
#include <QtNetwork>
#include <csignal>
#include <sys/stat.h>
#include <unistd.h>

constexpr auto packageVersion = "0.6.2-1";
constexpr auto releases = "https://github.com/singlemate/RunnerRecompiled/releases";

class Builder : public QWidget {
public:
    const QString tools = QCoreApplication::applicationDirPath() + "/pc/tools/";
    const QString home = QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/RunnerBuilder";
    QString lang = QLocale::system().name().section('_', 0, 0);
    QHash<QString, QString> messages;
    QProcess child;
    QProcess updater;
    QSettings prefs{"singlemate", "RunnerBuilder"};
    QComboBox channel, updateMode;
    QPushButton releaseLink, refresh;
    QLabel updateState;

    QByteArray pending;
    // Parent widgets must outlive the member widgets in their layouts.
    QWidget inputs, wifi;
    QLineEdit game, out, address, pair, code;
    QComboBox mode;
    QCheckBox terms;
    QPushButton build, install, result, report;
    QLabel status;
    QProgressBar progress;
    QPlainTextEdit log;
    QString destination, reportPath, failure;

    QString t(const QString &key) const { return messages.value(key, key); }

    Builder() {
        if (!QStringList{"ru","en","de","fr","es","pt","pl","zh"}.contains(lang)) lang = "en";
        QFile table(tools + "builder-gui/i18n/" + lang + ".txt");
        if (table.open(QIODevice::ReadOnly | QIODevice::Text)) {
            while (!table.atEnd()) {
                auto fields = QString::fromUtf8(table.readLine()).trimmed().split('\t');
                if (fields.size() == 2) messages.insert(fields[0], fields[1]);
            }
        }
        setWindowTitle(QString("RunnerBuilder %1  •  Linux Qt 6").arg(packageVersion));
        setWindowIcon(QIcon(QCoreApplication::applicationDirPath() + "/runner.png"));
        resize(820, 620);
        setStyleSheet(R"(
            QWidget {font-size: 14px;}
            QLabel#title {font-size: 25px; font-weight: bold;}
            QLineEdit, QComboBox {padding: 6px;}
            QPushButton {padding: 7px 12px;}
            QPushButton#build:enabled {background: #bd313a; color: white; border-radius: 5px; font-weight: bold;}
            QPushButton#build:hover:enabled {background: #a4262e;}
            QPlainTextEdit {background: #152134; color: #e0edff; padding: 8px; border-radius: 6px;}
            QProgressBar {background: #c3ceda; border: 0px; border-radius: 3px; max-height: 7px;}
            QProgressBar::chunk {background: #d34149; border-radius: 3px;}
        )");
        auto layout = new QVBoxLayout(this);
        layout->setContentsMargins(22,18,22,18);
        layout->setSpacing(12);
        auto banner = new QHBoxLayout;
        auto icon = new QLabel;
        icon->setPixmap(windowIcon().pixmap(54,54));
        banner->addWidget(icon);
        auto heading = new QVBoxLayout;
        auto title = new QLabel("RunnerBuilder");
        title->setObjectName("title");
        heading->addWidget(title);
        heading->addWidget(new QLabel("Mirror’s Edge   /   GOG PC   →   Android ARM64"));
        banner->addLayout(heading, 1);
        auto updates = new QVBoxLayout;
        auto buttons = new QHBoxLayout;
        releaseLink.setText("GitHub ↗");
        refresh.setIcon(style()->standardIcon(QStyle::SP_BrowserReload));
        refresh.setToolTip(lang == "ru" ? "Проверить обновления" : "Check for updates");
        refresh.setAccessibleName(refresh.toolTip());
        buttons->addWidget(&releaseLink);
        buttons->addWidget(&refresh);
        updates->addLayout(buttons);
        channel.addItems({"Stable", "Pre-release"});
        updateMode.addItems({"Notify", "Auto-download", "Auto-install"});
        for (auto *box : {&channel, &updateMode}) {
            QString key = box == &channel ? "channel" : "mode";
            box->setCurrentIndex(qBound(0, prefs.value(key, key == "mode" ? 1 : 0).toInt(), box->count()-1));
            connect(box, &QComboBox::currentIndexChanged, this, [this,key](int index){ prefs.setValue(key,index); });
            updates->addWidget(box);
        }
        connect(&updater, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error){
            if (error == QProcess::FailedToStart) {
                updateState.setText(updater.errorString());
                refresh.setEnabled(true);
                build.setEnabled(true);
                install.setEnabled(true);
            }
        });
        connect(&updater, &QProcess::finished, this, [this]{
            updateState.setText(QString::fromUtf8(updater.readAllStandardOutput()).trimmed());
            refresh.setEnabled(true);
            if (child.state() == QProcess::NotRunning) { build.setEnabled(true); install.setEnabled(true); }
        });
        updateState.setAlignment(Qt::AlignRight);
        updates->addWidget(&updateState);
        banner->addLayout(updates);
        connect(&refresh, &QPushButton::clicked, this, &Builder::checkUpdates);
        connect(&releaseLink, &QPushButton::clicked, this, [this]{
            if (!QDesktopServices::openUrl(QUrl(releases)))
                QMessageBox::information(this, "RunnerBuilder", QUrl(releases).toString());
        });
        layout->addLayout(banner);

        auto form = new QGridLayout(&inputs);
        form->setContentsMargins(0,0,0,0);
        form->setColumnStretch(1,1);
        auto folder = [&](int row, QLineEdit *field, QString label) {
            form->addWidget(new QLabel(label), row, 0);
            form->addWidget(field, row, 1);
            auto browse = new QPushButton(t("Обзор…"));
            form->addWidget(browse, row, 2);
            connect(browse, &QPushButton::clicked, this, [this, field, label] {
                bool zip = field == &game && QMessageBox::question(this, "GOG",
                    lang == "ru" ? "Открыть ZIP? Для папки или установщика выберите Нет." :
                    "Open a ZIP? Choose No for a game or installer folder.") == QMessageBox::Yes;
                auto path = zip ? QFileDialog::getOpenFileName(this, label, field->text(), "ZIP (*.zip)") :
                                  QFileDialog::getExistingDirectory(this, label, field->text());
                if (!path.isEmpty()) field->setText(path);
            });
        };
        folder(0, &game, t("Папка игры:"));
        folder(1, &out, t("Сохранить в:"));
        game.setPlaceholderText("Binaries  /  Engine  /  TdGame");
        out.setText(QDir::homePath() + "/RunnerOutput");
        mode.addItems({"APK + ZIP", t("По кабелю USB"), t("По Wi-Fi")});
        form->addWidget(new QLabel("Android"),2,0);
        form->addWidget(&mode,2,1,1,2);
        auto net = new QFormLayout(&wifi);
        net->setContentsMargins(0,0,0,0);
        net->addRow(t("Адрес подключения (IP:порт):"), &address);
        net->addRow(t("Адрес сопряжения (IP:порт):"), &pair);
        net->addRow(t("Код сопряжения:"), &code);
        code.setEchoMode(QLineEdit::Password);
        wifi.hide();
        form->addWidget(&wifi,3,0,1,3);
        connect(&mode, &QComboBox::currentIndexChanged, this, [this](int i){ wifi.setVisible(i == 2); });
        terms.setText(t("Принимаю условия Android SDK"));
        form->addWidget(&terms,4,0,1,2);
        auto read = new QPushButton(t("Прочитать"));
        form->addWidget(read,4,2);
        connect(read, &QPushButton::clicked, this, []{
            QDesktopServices::openUrl(QUrl("https://developer.android.com/studio/terms"));
        });
        layout->addWidget(&inputs);
        auto actions = new QHBoxLayout;
        build.setObjectName("build");
        build.setText(t("Собрать"));
        install.setText(t("Установить на устройство…"));
        report.setText(t("Отчёт об установке"));
        result.setText(t("Открыть папку с результатом"));
        report.hide();
        result.hide();
        actions->addWidget(&build);
        actions->addWidget(&install);
        actions->addStretch();
        actions->addWidget(&report);
        layout->addLayout(actions);
        status.setWordWrap(true);
        status.setText(t("Выберите папку, куда установлена игра из GOG"));
        layout->addWidget(&status);
        progress.setTextVisible(false);
        progress.setValue(0);
        layout->addWidget(&progress);
        log.setReadOnly(true);
        log.setMaximumBlockCount(4000);
        log.setFont(QFontDatabase::systemFont(QFontDatabase::FixedFont));
        layout->addWidget(&log,1);
        layout->addWidget(&result);
        connect(&build, &QPushButton::clicked, this, [this]{ start(false); });
        connect(&install, &QPushButton::clicked, this, [this]{ start(true); });
        connect(&report, &QPushButton::clicked, this, [this]{ QDesktopServices::openUrl(QUrl::fromLocalFile(reportPath)); });
        connect(&result, &QPushButton::clicked, this, [this]{ QDesktopServices::openUrl(QUrl::fromLocalFile(destination)); });

        child.setProcessChannelMode(QProcess::MergedChannels);
        child.setChildProcessModifier([]{ ::setsid(); });
        connect(&child, &QProcess::readyReadStandardOutput, this, [this]{ drain(false); });
        connect(&child, &QProcess::finished, this, [this](int rc, QProcess::ExitStatus how){
            drain(true);
            finish(rc == 0 && how == QProcess::NormalExit);
        });
        connect(&child, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error){
            if (error == QProcess::FailedToStart) {
                log.appendPlainText(child.errorString());
                finish(false);
            }
        });
    }

    void checkUpdates() {
        if (child.state() != QProcess::NotRunning || updater.state() != QProcess::NotRunning) return;
        QString action = QStringList{"notify","download","install"}.at(updateMode.currentIndex());
        updateState.setText(lang == "ru" ? "Проверка обновлений…" : "Checking for updates…");
        refresh.setEnabled(false);
        if (action == "install") {
            build.setEnabled(false);
            install.setEnabled(false);
        }
        updater.start("/usr/bin/python3", {"-I", QCoreApplication::applicationDirPath()+"/updates/client.py",
                      channel.currentIndex() ? "prerelease" : "stable", action});
    }

    void consume(const QString &line) {
        log.appendPlainText(line);
        if (line.startsWith("RB_PACKAGES ")) {
            const QString question = lang == "ru"
                ? "Установить недостающие системные пакеты и продолжить?\n\n"
                : "Install missing system packages and continue?\n\n";
            auto answer = QMessageBox::question(this, "RunnerBuilder", question + line.mid(12),
                QMessageBox::Yes | QMessageBox::No, QMessageBox::No);
            child.write(answer == QMessageBox::Yes ? "yes\n" : "no\n");
            return;
        }
        static const QRegularExpression count("^(compiled|lifted) (\\d+)/(\\d+)");
        auto match = count.match(line);
        if (match.hasMatch()) {
            progress.setRange(0, match.captured(3).toInt());
            progress.setValue(match.captured(2).toInt());
            status.setText(line);
        } else if (line.startsWith("== ") || line.mid(2,3) == "/6]") {
            progress.setRange(0,0);
            status.setText(line.startsWith("== ") ? line.mid(3) : line);
        } else if (line.startsWith("APK_READY ") || line.startsWith("DONE ")) {
            if (line.startsWith("APK_READY ")) failure = t("APK готов. Установка не завершена.");
            destination = line.section(' ',1);
            result.show();
        } else if (line.startsWith("INSTALL_REPORT ")) {
            reportPath = home + "/" + QFileInfo(line.mid(15)).fileName();
            report.show();
        }
    }

    void drain(bool final) {
        pending += child.readAllStandardOutput();
        if (final && !pending.isEmpty() && !pending.endsWith('\n')) pending += '\n';
        int pos;
        while ((pos = pending.indexOf('\n')) >= 0) {
            consume(QString::fromUtf8(pending.left(pos)));
            pending.remove(0,pos+1);
        }
    }

    void finish(bool ok) {
        inputs.setEnabled(true);
        build.setEnabled(true);
        install.setEnabled(true);
        progress.setRange(0,100);
        progress.setValue(ok ? 100 : 0);
        status.setText(ok ? t("Готово") : failure);
    }

    void start(bool retry) {
        if (game.text().trimmed().isEmpty()) return status.setText(t("Выберите папку, куда установлена игра из GOG"));
        if (out.text().trimmed().isEmpty()) return status.setText(t("Укажите, куда сохранить результат."));
        if (!terms.isChecked()) return status.setText(t("Для скачивания инструментов Google нужно принять условия Android SDK."));
        auto path = [](QString s) {
            if (s.startsWith("~/")) s.replace(0,1,QDir::homePath());
            return QFileInfo(s).absoluteFilePath();
        };
        QStringList args{"-I","-X","utf8","-u", tools + (retry ? "device.py" : "builder.py"),
                         "--home",home,"--game",path(game.text()),"--lang",lang};
        QString target = path(out.text());
        if (retry) {
            QString apk = target + "/RunnerBuilder.apk";
            if (!QFileInfo(apk).isFile()) return status.setText("APK_NOT_FOUND • " + apk);
            if (!QFileInfo(target + "/RunnerRuntime.rr").isFile()) return status.setText("RunnerRuntime.rr missing");
            args << "--apk" << apk;
        } else {
            args << "--out" << target << "--accept-android-terms";
            if (mode.currentIndex()) args << "--device";
        }
        if (mode.currentIndex() == 2) {
            auto addr = address.text().trimmed(), host = pair.text().trimmed(), pin = code.text().trimmed();
            if (addr.isEmpty()) return status.setText(t("Укажите адрес подключения с экрана «Отладка по Wi-Fi»."));
            if (host.isEmpty() != pin.isEmpty()) return status.setText(t("Для сопряжения нужны и адрес, и код."));
            args << "--connect" << addr;
            if (!host.isEmpty()) args << "--pair" << host << "--code" << pin;
        }
        failure = t(retry ? "Установка не удалась. Причина в журнале." : "Сборка не удалась. Причина в журнале.");
        result.hide();
        report.hide();
        log.clear();
        pending.clear();
        inputs.setEnabled(false);
        build.setEnabled(false);
        install.setEnabled(false);
        status.setText(t("Подготовка"));
        progress.setRange(0,0);
        args.prepend(retry ? "retry" : "build");
        args.prepend(QCoreApplication::applicationDirPath()+"/prepare");
        child.start("/bin/bash",args);
    }

    void closeEvent(QCloseEvent *event) override {
        if (child.state() != QProcess::NotRunning) {
            if (QMessageBox::question(this,"RunnerBuilder",lang == "ru" ? "Остановить сборку и выйти?" :
                    "Stop the current task and quit?") != QMessageBox::Yes) return event->ignore();
            auto pid = child.processId();
            if (pid > 0) ::kill(-pid,SIGTERM);
            child.waitForFinished(2000);
        }
        event->accept();
    }
};

#ifndef RUNNER_TEST
int main(int argc, char **argv) {
    ::umask(0077);
    QApplication app(argc,argv);
    app.setApplicationName("RunnerBuilder");
    app.setDesktopFileName("runnerbuilder");
    Builder window;
    window.show();
    window.checkUpdates();
    return app.exec();
}
#endif
