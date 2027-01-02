#define RUNNER_TEST
#include "main.cpp"
#include <cassert>

int main(int argc, char **argv) {
    QApplication app(argc,argv);
    Builder window;
    window.show();
    assert(window.channel.count() == 2 && window.updateMode.count() == 3);
    window.mode.setCurrentIndex(2);
    assert(window.wifi.isVisible());
    window.game.setText("/tmp/no game here");
    window.terms.setChecked(true);
    window.build.click();
    assert(window.child.state() == QProcess::NotRunning);
    window.mode.setCurrentIndex(0);
    assert(!window.wifi.isVisible());
    window.build.click();
    assert(!window.build.isEnabled());
    assert(window.child.waitForFinished(10000));
    assert(window.build.isEnabled());
    assert(window.log.toPlainText().contains("MirrorsEdge.exe"));
    for (auto button : {QMessageBox::No, QMessageBox::Yes}) {
        QEventLoop loop;
        QObject::connect(&window.child, &QProcess::finished, &loop, &QEventLoop::quit);
        QTimer::singleShot(10000, &loop, &QEventLoop::quit);
        QTimer click;
        QObject::connect(&click, &QTimer::timeout, [&]{
            auto *box = dynamic_cast<QMessageBox *>(QApplication::activeModalWidget());
            if (!box) return;
            click.stop();
            assert(box->text().contains("ca-certificates"));
            box->button(button)->click();
        });
        click.start(25);
        window.child.start("/bin/bash", {"-c",
            "echo 'RB_PACKAGES apt — ca-certificates'; read -r response; echo reply-$response"});
        loop.exec();
        assert(window.child.state() == QProcess::NotRunning);
        assert(window.log.toPlainText().contains(button == QMessageBox::Yes ? "reply-yes" : "reply-no"));
    }
    window.consume("compiled 35/243");
    assert(window.progress.value() == 35 && window.progress.maximum() == 243);
    window.consume("INSTALL_REPORT install-test.txt");
    assert(window.report.isVisible() && window.reportPath.endsWith("/install-test.txt"));
    window.consume("APK_READY /tmp/Папка с пробелами");
    window.finish(false);
    assert(window.result.isVisible() && window.destination == "/tmp/Папка с пробелами");
    assert(window.status.text() == window.t("APK готов. Установка не завершена."));
    qInfo() << "Qt UI tests passed" << qVersion() << window.lang;
}
