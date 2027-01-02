# RunnerBuilder 0.5.4 for macOS

The universal launcher targets Apple Silicon and Intel Macs running macOS 12 or later. The test package is ad hoc signed and has no Apple notarization. macOS may block it. If that happens, record the exact message and macOS version. Keep system security settings enabled.

## Проверка на Mac

1. Распакуйте артефакт **test-macos** из GitHub Actions. Установите PKG или распакуйте внутренний ZIP и скопируйте RunnerBuilder.app в «Программы». Достаточно одного варианта.
2. Запустите RunnerBuilder и проверьте номер 0.5.4-1. Для проверки обновлений нужен Python 3. До публикации первого канала сообщение **No published feed yet** ожидаемо. Проверьте Stable и Pre-release кнопкой **Check for updates**.
3. Нажмите **Launch builder**. Нужны Homebrew, Python 3.10+, LLVM и Android NDK. Для передачи на устройство также нужен ADB. При первом запуске сборщик предложит установить недостающие зависимости. Оставьте Terminal открытым.
4. Выберите установленную папку GOG, ZIP или папку с EXE и тремя BIN версии 41238. После размещения источника оставьте соответственно 16, 28 или 37 ГиБ. Для первого теста выберите **APK + ZIP**. Для установки через ADB доступны USB и Wi-Fi.
5. Проверьте повторную сборку с тем же источником. Ключ и кэш хранятся в `~/Library/Application Support/RunnerBuilder`. Сохраните исходный ключ перед переходом с другого компьютера. Не отправляйте ключ, APK или игру вместе с отчётом.

При ошибке укажите модель и процессор Mac, версию macOS, тип источника и последний этап. Удалите личные пути из фрагмента ошибки.

## Quick start

Install the PKG or copy the app from the ZIP into Applications. Choose **Launch builder** and keep Terminal open. The launcher can install missing build dependencies through Homebrew after confirmation. Use an installed GOG folder, an installed ZIP or the four-part 41238 installer. Choose **APK + ZIP**, USB or Wi-Fi. Keep your original personal key in `~/Library/Application Support/RunnerBuilder` when switching hosts. Keep all personal builds private.

Automatic checks use the stable channel by default. Choose **Notify**, **Auto-download** or **Auto-install**. Click **Check for updates** to apply the selected mode now. The installer asks for administrator approval. Quit and reopen RunnerBuilder after installation. Automatic updates target Applications, so replace any older copy you still open from Downloads.

The GitHub runner checks the universal binary, package installation and launcher self-test. A full build from a private GOG copy on Mac still needs device testing.
