# RunnerBuilder for macOS (experimental)

## Быстрый старт

1. Распакуйте весь архив на Mac. Понадобятся [Homebrew](https://brew.sh/), интернет и установленная Windows-версия игры из GOG. Можно скопировать папку с ПК. Оставьте 16 ГБ свободного места после установки инструментов.
2. Откройте `RunnerBuilder.command` двойным щелчком. Если файл потерял права на запуск, откройте Terminal в распакованной папке и выполните `bash RunnerBuilder.command`.
3. Укажите папку с `Binaries`, `Engine` и `TdGame`, затем папку результата. Выберите **APK + ZIP** или **ADB**. Для ADB подключите одно устройство с отладкой по USB и подтвердите подключение на нём.
4. Подтвердите установку недостающих инструментов через Homebrew. Оставьте Terminal открытым до завершения сборки. В режиме **APK + ZIP** перенесите оба файла на Android, установите APK и выберите ZIP при первом запуске.
5. Сохраните ключ из `~/Library/Application Support/RunnerBuilder/` для обновлений. При переходе с Windows до первой сборки перенесите сюда свой `personal-key.json` или `personal-key.p12`. Не публикуйте ключ, APK и ZIP.

## Quick start

Extract the entire macOS archive. Install [Homebrew](https://brew.sh/) and double-click **RunnerBuilder.command**. If the execute bit was lost, run `bash RunnerBuilder.command` in the extracted folder. Choose your installed Windows GOG game directory (copied from a PC is fine) and the destination. Offline installer EXEs are unsupported. Allow 16 GiB free after installing tools.

Choose **APK + ZIP** for manual installation or **ADB** for a single connected and authorized Android device. Approve missing tools in the prompt and leave Terminal open. For manual installation, copy both files to Android, install the APK and select the ZIP in the app. Keep the output and signing key private. To update a Windows-built APK, copy your original personal-key.json or personal-key.p12 into `~/Library/Application Support/RunnerBuilder/` before your first build.

## Command line

The launcher uses Python 3.10+, [LLVM](https://formulae.brew.sh/formula/llvm) and the [Android NDK](https://formulae.brew.sh/cask/android-ndk). For manual setup run the following in the extracted package.

```bash
brew install python llvm
brew install --cask android-ndk
python3 -I -X utf8 -u pc/tools/builder.py --game "/path/to/GOG game" \
  --out "$HOME/RunnerOutput" --home "$HOME/Library/Application Support/RunnerBuilder" --lang en
```

Set `LLVM_PREFIX` to an LLVM installation with lib/libLLVM.dylib and `ANDROID_NDK_HOME` to the NDK root to override defaults. Use a Python and LLVM of the same host architecture. For device installation, install `brew install --cask android-platform-tools` and add `--device`. For wireless debugging use `--connect IP:PORT` after pairing. Use `--jobs 4` to limit parallel work.

## Packaging from the repository

The repository excludes APKs. Use an existing public Android shell and the matching third-party notices. Generate the shell as described in pc/BUILDER.md.

```bash
python3 -I pc/tools/builder-gui/make_macos.py --shell RunnerRecompiled-shell.apk --notices THIRD-PARTY-NOTICES.txt
```

The archive is written to `build/`. This preview has not been validated end to end on Mac hardware.
