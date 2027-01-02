# RunnerBuilder for Linux x86_64

[Stable packages and commands](../README.md#linux-x86_64) · [Установка стабильной версии](../README.ru.md#linux-x86_64)

## 0.6.0 preview

Sign in to GitHub, extract `test-linux` from the [test run](https://github.com/singlemate/RunnerRecompiled/actions/runs/53269587311) and verify the files against `test-checksums` from the same run. Choose one format. Run these commands in the extracted directory.

| Format | Install or run |
|---|---|
| Debian / Ubuntu | `sudo apt install ./runnerbuilder_0.6.0-1_amd64.deb` |
| Fedora | `sudo dnf install ./runnerbuilder-0.6.0-1.x86_64.rpm` |
| Arch Linux | `sudo pacman -U ./runnerbuilder-0.6.0-1-x86_64.pkg.tar.zst` |
| AppImage | `chmod +x RunnerBuilder-0.6.0-1-x86_64.AppImage` then `./RunnerBuilder-0.6.0-1-x86_64.AppImage` |
| TAR.XZ | `tar -xJf RunnerBuilder-0.6.0-1-x86_64.tar.xz` then `./RunnerBuilder-0.6.0-1-x86_64/runnerbuilder` |

Run the builder as a regular user. Only DEB supports automatic installation of updates. Use the shared APK and follow [save migration](BUILDER.md#save-migration) for older personal APKs. Keep your old signing key.

## 0.5.4-2 packages

[Installation commands for all five formats](../README.md#linux-x86_64) · [Linux SHA-256](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/SHA256SUMS-linux-0.5.4-2.txt)

Select an installed GOG folder, a ZIP of an installed copy or the four-part offline installer (41238). Allow 16, 28 or 37 GiB respectively in addition to the source. Choose APK + ZIP, USB or Wi-Fi. Read and accept the Android SDK terms before the first tool download. The command line is available through `runnerbuilder --help`.

The original signing key and build cache live in `$XDG_DATA_HOME/RunnerBuilder` or `~/.local/share/RunnerBuilder`. Keep your personal APK, game files and key private. RPM, Arch, AppImage and TAR.XZ only notify you about updates. On DEB, the updater checks the stable feed by default. Select **Pre-release** for previews. **Notify** only checks, **Auto-download** saves the package under Downloads/RunnerBuilder and **Auto-install** requests system authorization via pkexec. Restart the application after installation. On desktops without a policy agent use the APT command in the README.

## Установка

[DEB](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/runnerbuilder_0.5.4-2_amd64.deb) · [RPM](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/runnerbuilder-0.5.4-2.x86_64.rpm) · [Arch](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/runnerbuilder-0.5.4-2-x86_64.pkg.tar.zst) · [AppImage](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-2-x86_64.AppImage) · [TAR.XZ](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-2-x86_64.tar.xz) · [Linux SHA-256](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/SHA256SUMS-linux-0.5.4-2.txt)

Для перехода с 0.5.4-1 установите 0.5.4-2 вручную. Канал обновлений считает обе ревизии одной версией.

Выберите один вариант. Команды выполняются в каталоге со скачанным файлом.
Это сборщик персонального APK для Android ARM64. Игровые файлы в комплект не входят.

### Ubuntu 24.04, Debian 12 и совместимые системы

    sudo apt install ./runnerbuilder_0.5.4-2_amd64.deb

Qt 6 внутри, остальные зависимости установит APT.
Поддерживает подписанные обновления DEB, загрузку и установку с подтверждением.

### Fedora 44

    sudo dnf install ./runnerbuilder-0.5.4-2.x86_64.rpm

### Arch Linux

    sudo pacman -U ./runnerbuilder-0.5.4-2-x86_64.pkg.tar.zst

Для RPM и Arch используются системные Qt 6, Python и LLVM. Пакеты не подписаны
ключами дистрибутивов. После установки запустите RunnerBuilder из меню приложений
или командой runnerbuilder без sudo.

### AppImage без установки

    chmod +x RunnerBuilder-0.5.4-2-x86_64.AppImage
    ./RunnerBuilder-0.5.4-2-x86_64.AppImage

Если нет FUSE, попробуйте запуск с временной распаковкой

    ./RunnerBuilder-0.5.4-2-x86_64.AppImage --appimage-extract-and-run

Запускайте без sudo. Если при распаковке появляется Permission denied после
запуска от другого пользователя, используйте отдельный временный каталог.

    TMPDIR="$(mktemp -d)" ./RunnerBuilder-0.5.4-2-x86_64.AppImage --appimage-extract-and-run

### Переносимый архив без FUSE и прав администратора

    tar -xJf RunnerBuilder-0.5.4-2-x86_64.tar.xz
    cd RunnerBuilder-0.5.4-2-x86_64
    ./runnerbuilder

Оставьте каталог целиком. AppImage и TAR.XZ включают Qt 6, Python 3.11 и LLVM 15.
Нужен современный Linux x86_64 с glibc 2.36+, стандартными библиотеками рабочего
стола X11 или Wayland, системными сертификатами и OpenSSL 3. Выберите диск,
на котором разрешено выполнение программ. Alpine/musl и ARM-хосты не поддерживаются.

### Подготовка компонентов

Нажмите «Собрать». Если для сборки не хватает системных пакетов, подтвердите
список в окне и авторизацию через polkit. Поддерживаются APT, DNF и pacman.
В терминале для этого нужен sudo. Только пакетный менеджер получает права
администратора. После установки проверка и сборка продолжатся автоматически.
Установка пакетов из репозиториев требует актуальных индексов.
Если окно не открывается, запустите программу из терминала. Для установки
графических библиотек до старта окна нужен zenity, kdialog, xmessage или терминал.

NDK, библиотеки игры и инструменты импорта загружаются по мере необходимости
в личный кэш. ADB нужен только для установки на устройство. Перед рекомпиляцией
проверяется запуск компилятора, компоновщика и выбранных инструментов.

### Первый запуск

Выберите установленную GOG-версию Mirror’s Edge, ZIP с установленной игрой или
офлайн-установщик GOG 41238 из четырёх частей. Оставьте 16, 28 или 37 ГиБ
соответственно сверх размера источника. Укажите папку результата и режим
APK + ZIP, USB или Wi-Fi. Прочитайте условия Android SDK и примите их для
загрузки инструментов. Для сборки понадобится интернет.

Справка по командной строке открывается с параметром --help. Кэш и личный ключ
сохраняются в ~/.local/share/RunnerBuilder или $XDG_DATA_HOME/RunnerBuilder.
Сделайте резервную копию ключа. Не публикуйте личный APK, ZIP игры или ключ.

RPM, Arch, AppImage и TAR.XZ получают уведомления через подписанный канал.
Обновляйте их вручную в том же формате. Ссылка GitHub открывает страницу релизов.
Для проверки скачанного файла из каталога с SHA256SUMS-linux-0.5.4-2.txt выполните
`sha256sum --check --ignore-missing SHA256SUMS-linux-0.5.4-2.txt`
