# RunnerBuilder 0.5.4 for macOS

The universal launcher targets Apple Silicon and Intel Macs running macOS 12 or later. The app is ad hoc signed and has no Apple notarization. macOS may block it. If that happens, record the exact message and macOS version. Keep system security settings enabled.

Для тестовой версии с выбором ADB см. [Skyline preview](#skyline-preview).

## Проверка на Mac (стабильная версия)

1. [Скачайте DMG](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-1-macOS.dmg), откройте его и перетащите **RunnerBuilder** на значок **Программы** (Applications). Дождитесь окончания копирования и извлеките образ.
2. Запустите RunnerBuilder из папки «Программы» и проверьте номер 0.5.4-1. Для проверки обновлений нужен Python 3. До публикации первого канала сообщение **No published feed yet** ожидаемо. Проверьте Stable и Pre-release кнопкой **Check for updates**.
3. Нажмите **Launch builder**. Нужны Homebrew, Python 3.10+, LLVM и Android NDK. Для передачи на устройство также нужен ADB. При первом запуске сборщик предложит установить недостающие зависимости. Оставьте Terminal открытым.
4. Выберите установленную папку GOG, ZIP или папку с EXE и тремя BIN версии 41238. После размещения источника оставьте соответственно 16, 28 или 37 ГиБ. Для первого теста выберите **APK + ZIP**. Для установки через ADB доступны USB и Wi-Fi.
5. Проверьте повторную сборку с тем же источником. Ключ и кэш хранятся в `~/Library/Application Support/RunnerBuilder`. Сохраните исходный ключ перед переходом с другого компьютера. Не отправляйте ключ, APK или игру вместе с отчётом.

При ошибке укажите модель и процессор Mac, версию macOS, тип источника и последний этап. Удалите личные пути из фрагмента ошибки.

## Quick start (stable release)

Open the [DMG](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.5.4/RunnerBuilder-0.5.4-1-macOS.dmg), drag RunnerBuilder to Applications and eject the image. Launch the app from Applications. The PKG and ZIP are alternatives. Choose **Launch builder** and keep Terminal open. The launcher can install missing build dependencies through Homebrew after confirmation. Use an installed GOG folder, an installed ZIP or the four-part 41238 installer. Choose **APK + ZIP**, USB or Wi-Fi. Keep your original personal key in `~/Library/Application Support/RunnerBuilder` when switching hosts. Keep all personal builds private.

Automatic checks use the stable channel by default. Choose **Notify**, **Auto-download** or **Auto-install**. Click **Check for updates** to apply the selected mode now. The installer asks for administrator approval. Quit and reopen RunnerBuilder after installation. Automatic updates target Applications, so replace any older copy you still open from Downloads.

The GitHub runner checks the universal binary, package installation and launcher self-test. A full build from a private GOG copy on Mac still needs device testing.

## Skyline preview

### Проверка устройств и компонентов

Откройте **Устройства и сборка**. В этой версии журнал отображается в приложении. Выбор режима и проверка компонентов не запускают сборку. При поиске устройств команда `adb devices -l` может запустить локальную службу ADB.

1. В режиме **Установить через ADB** подключите планшет по USB и подтвердите отладку. Список обновляется каждые три секунды. Выберите строку нужной модели и проверьте серийный номер. Устройства без разрешения и без связи выбрать нельзя.
2. Для Wi-Fi нажмите **Wi-Fi…**. Для первого сопряжения введите адрес с портом и код из диалога сопряжения Android. Затем подключитесь с адресом и портом с главного экрана беспроводной отладки, оставив код пустым.
3. Для сборки без устройства выберите **Только APK + ZIP**. В этом режиме ADB не требуется.
4. Укажите папку игры, ZIP или папку с установщиком GOG и выберите папку результата. Проверка учитывает источник и режим. Нажмите **Установить…**, чтобы просмотреть список недостающих пакетов Homebrew и подтвердить установку. На Apple Silicon без Homebrew приложение предложит установить его вместе с компонентами. Подтвердите установку Command Line Tools, если macOS попросит, и завершите установку Homebrew в системном окне. Закройте установщик, чтобы RunnerBuilder продолжил автоматически. «Не продолжать» отменяет следующие шаги, само окно установщика нужно закрыть отдельно. На Intel нужен ранее установленный Homebrew или готовые инструменты.
5. Нажмите **Собрать и установить** или **Собрать APK + ZIP**. В первом режиме перед сборкой повторно проверяется выбранный серийный номер. Если устройство отключилось, выберите его заново. Не публикуйте журнал с личными путями и идентификаторами.

### Обновление личного APK с другого компьютера

При ошибке `INSTALL_FAILED_UPDATE_INCOMPATIBLE` с текстом `signatures do not match` сохраните установленное приложение и его данные. Нужен прежний ключ подписи. Если исходная установка делалась на Windows, проверьте `%LOCALAPPDATA%\RunnerBuilder` и `C:\RunnerBuilder`. Сверьте SHA-256 сертификата установленного APK и APK, собранного с исходным ключом, через [apksigner verify --print-certs](https://developer.android.com/tools/apksigner).

На Mac закройте сборщик и сохраните резервную копию текущих ключей в отдельной личной папке. Перенесите подтверждённый ключ через защищённый локальный носитель в `~/Library/Application Support/RunnerBuilder/`. Оставьте там только нужный файл ключа. При наличии обоих файлов сборщик предпочитает `personal-key.p12` перед `personal-key.json`. Выберите **Build** для новой подписи. **Retry** использует уже собранный APK. Никому не отправляйте файлы ключей.

### Testing on Mac

Use **Devices and build** in the preview. Select a ready device by serial or choose **APK + ZIP only**. Scanning may start the local ADB server. Select a source and output folder, review missing components and confirm Homebrew installation of the listed packages. On Apple Silicon, approve setup of missing Command Line Tools and Homebrew, then close Installer to continue automatically. RunnerBuilder checks the official Homebrew 7.0.25 package digest and signature before opening Installer. Use an existing Homebrew installation or preinstalled tools on Intel Macs. Only the final build button starts work. The app displays progress and output in the window. The separate command-line launcher remains available.

The preview uses the same version number as stable. Sign in to GitHub and download the temporary [test-macos artifact](https://github.com/singlemate/RunnerRecompiled/actions/runs/53263574372/artifacts/18452475480) from commit `7363978`. Extract the outer ZIP and open the DMG. Preview SHA-256 is `39811d30e849d10d4bba901b9af76ecfe826c4c7d025250c254a1224f3c6c1dc`.

Check icon alignment, localized captions and the arrow in Finder. To keep the installed version, copy the app to a separate folder. Open it and check the header, launch button, channel selector, update mode and status text. The preview shares preferences and signing keys with stable. Avoid installing updates during visual checks.

For development, check out `release/mac-design-preview` and open `packaging/Launcher.swift` (app), `packaging/Devices.swift` (device selection, dependencies and build progress), `DiskLayout.swift` and `dmg-settings.py` (Finder). The artwork is `packaging/Skyline.svg`. Export it to `packaging/Skyline.png` at 1520 × 880 after edits. The README image is a mockup. The actual icons and captions come from Finder.
