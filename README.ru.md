<p align="center">
  <img src=".github/banner.svg" alt="RunnerRecompiled: Mirror's Edge (GOG PC) on native Android ARM64" width="100%">
</p>

# RunnerRecompiled

[English](README.md) · **Русский** · **[Сообщить об ошибке](https://github.com/singlemate/RunnerRecompiled/issues/new?template=bug_report.yml)** · [Все обращения](https://github.com/singlemate/RunnerRecompiled/issues)

Запускайте **Mirror’s Edge (2009)** на Android без эмулятора. RunnerBuilder перекомпилирует вашу копию игры из **GOG для ПК** прямо на телефоне, планшете или компьютере. Игровые файлы в комплект не входят.

**Android 10 и новее · ARM64 · [драйвер с Vulkan 1.3](pc/dxvk/README.md)**

[Скачать](#скачать) · [Быстрый старт](#быстрый-старт) · [Устройства и FPS](#устройства-и-fps) · [Обновления](#обновления) · [Помощь](#помощь) · [Планы](#планы) · [Разработчикам](#разработчикам)

## Скачать

<!-- downloads:start -->

**Стабильная версия RunnerBuilder 0.6.0** · [Описание релиза](https://github.com/singlemate/RunnerRecompiled/releases/tag/builder-0.6.0)

| Где собирать | Скачать | Установка |
|---|---|---|
| Android 10+ ARM64 | **[APK для Android](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0.apk)** | [Без компьютера](#на-android-без-компьютера) |
| Windows x64 | **[RunnerBuilder.exe](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder.exe)** | [Инструкция](#на-компьютере) |
| macOS 12+ · Intel и Apple Silicon | **[DMG](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-macOS.dmg)** | [Перенос в «Программы»](pc/MACOS.md) |
| Linux x86_64 | [DEB](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder_0.6.0-1_amd64.deb) · [RPM](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder-0.6.0-1.x86_64.rpm) · [Arch](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder-0.6.0-1-x86_64.pkg.tar.zst) · [AppImage](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-x86_64.AppImage) · [TAR.XZ](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-x86_64.tar.xz) | [Команды установки](#linux-x86_64) |

<details>
<summary>Другие форматы для Mac и контрольные суммы SHA-256</summary>

Для обновления macOS используется [установщик PKG](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-macOS.pkg). Также доступен [ZIP с приложением](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-macOS.zip).

[Контрольные суммы релиза](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/SHA256SUMS.txt) · [Дополнительные суммы для Linux](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/SHA256SUMS-linux-0.6.0-1.txt)

</details>

<!-- downloads:end -->

### Переход на 0.6.0

<details>
<summary>Единый APK и перенос сохранений в сборке 33</summary>

Все девять пакетов для компьютера используют один APK. У отдельного Android-приложения 0.5.4 совпадают имя пакета и сертификат подписи. Перед обновлением сделайте резервную копию. Старые персональные APK и `.mobile.preview` хранят данные отдельно.

1. Закройте старую игру и оставьте её установленной. Освободите место для второй копии. Выберите исходные файлы GOG, разблокируйте устройство и разрешите отладку.
2. При подключении по ADB компьютер соберёт и передаст игровую библиотеку. Оставьте `RunnerRuntime.rr` рядом с `RunnerBuilder.apk` для повторной установки. Подтверждайте импорт только при совпадении всех 16 символов кода с журналом своего компьютера.
3. Если доступен пункт **Перенести сохранение Runner.dat**, отметьте его. Иначе до начала новой игры выберите **Файлы → Импортировать Runner.dat** и укажите резервную копию. Уже имеющееся сохранение останется на месте. Проверьте прогресс перед удалением старой версии.
4. Без ADB перенесите APK и `MirrorsEdge-GOG.zip` на устройство и выполните сборку на Android.

[Перенос сохранений](pc/BUILDER.md#save-migration) · [Linux](pc/LINUX.md) · [macOS](pc/MACOS.md)

</details>

## Быстрый старт

Для первой сборки нужен интернет. Заранее проверьте поддержку Vulkan 1.3 именно драйвером GPU. Версия системного загрузчика Vulkan может быть выше. В таблице указано, сколько места должно остаться **после копирования исходных файлов** на устройство для сборки.

| Исходные файлы | На Android | На компьютере |
|---|---:|---:|
| Папка игры с `Binaries`, `Engine` и `TdGame` | 16 ГиБ | 16 ГиБ |
| ZIP этой папки | 16 ГиБ | 28 ГиБ |
| [Офлайн-установщик GOG 41238](android/builder/GOG-INSTALLERS.md) с EXE и тремя BIN в одной папке | 21 ГиБ | 37 ГиБ |

### На Android без компьютера

1. Установите APK и выберите папку, ZIP или установщик GOG. Termux и Winlator не нужны.
2. Нажмите **Собрать игру** и оставьте приложение открытым. RunnerBuilder скачает компоненты Microsoft и NVIDIA и соберёт игру на устройстве.
3. После завершения нажмите **Вернуться → Играть**.

| Завершение сборки на Android в версии 0.4.0 | Сенсорное управление и монитор производительности (Adreno 830) |
|---|---|
| ![Кнопка возврата в меню](.github/screens/build.png) | ![Крыши и виртуальные стики](.github/screens/rooftops.png) |

### На компьютере

Все версии для компьютера используют тот же подписанный APK, что и Android. Если у вас остался персональный APK, сохраните его ключ подписи и [перенесите прогресс](#переход-на-060).

1. Запустите RunnerBuilder. В Windows возможны предупреждения о неподписанном EXE. На Mac откройте DMG, перенесите приложение в «Программы», извлеките образ и запускайте из «Программ». Приложение не прошло нотариальное заверение Apple.
2. Выберите источник игры и папку для результата. Прочитайте условия Android SDK и разрешите загрузку инструментов.
3. Для прямой установки подключите Android по USB или Wi-Fi и разрешите отладку. Перед импортом сверьте 16 символов на экране Android с журналом своего компьютера. Для ручной установки выберите **APK + ZIP** и запустите сборку.
4. При ручной установке перенесите APK и `MirrorsEdge-GOG.zip` на Android. Установите APK, выберите архив и нажмите **Собрать игру**. После копирования ZIP оставьте 16 ГиБ свободного места.

Не публикуйте персональную сборку, игровые файлы, ключи и сохранения.

### Linux x86_64

<details>
<summary>Команды установки для пяти форматов</summary>

<!-- linux-install:start -->

**RunnerBuilder 0.6.0** · [Дополнительные суммы для Linux](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/SHA256SUMS-linux-0.6.0-1.txt) · [Подробнее](pc/LINUX.md#установка)

Выберите один формат. Выполните команды в папке загрузки. Новые ревизии пакета той же версии устанавливаются вручную.

| Система | Скачать | Установить или запустить |
|---|---|---|
| Ubuntu / Debian | [DEB](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder_0.6.0-1_amd64.deb) | `sudo apt install ./runnerbuilder_0.6.0-1_amd64.deb` |
| Fedora | [RPM](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder-0.6.0-1.x86_64.rpm) | `sudo dnf install ./runnerbuilder-0.6.0-1.x86_64.rpm` |
| Arch Linux | [Arch](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/runnerbuilder-0.6.0-1-x86_64.pkg.tar.zst) | `sudo pacman -U ./runnerbuilder-0.6.0-1-x86_64.pkg.tar.zst` |
| Один файл | [AppImage](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-x86_64.AppImage) | `chmod +x RunnerBuilder-0.6.0-1-x86_64.AppImage` затем `./RunnerBuilder-0.6.0-1-x86_64.AppImage` |
| Без установки и FUSE | [TAR.XZ](https://github.com/singlemate/RunnerRecompiled/releases/download/builder-0.6.0/RunnerBuilder-0.6.0-1-x86_64.tar.xz) | `tar -xJf RunnerBuilder-0.6.0-1-x86_64.tar.xz` затем `./RunnerBuilder-0.6.0-1-x86_64/runnerbuilder` |

Перед установкой неподписанных пакетов RPM и Arch проверьте контрольные суммы.

В переносные сборки входят Qt 6, Python и LLVM. Требуется glibc 2.36 или новее.

Если FUSE недоступен, выполните `./RunnerBuilder-0.6.0-1-x86_64.AppImage --appimage-extract-and-run`.

<!-- linux-install:end -->

После установки пакета дистрибутива запустите RunnerBuilder из меню приложений или командой `runnerbuilder` от обычного пользователя. При первой сборке программа скачает NDK. Для прямой установки также понадобится ADB.

</details>

## Обновления

По умолчанию выбран стабильный канал. На Android и Windows доступна автоматическая загрузка. Установка включается отдельно и может потребовать подтверждения. На Linux автоматическую установку поддерживает только DEB. Остальные форматы обновляйте вручную. С ранних версий 0.3.7 для Linux и macOS нужно один раз обновиться вручную.

Перед сменой пакета сохраните прогресс отдельно. В 0.6.0 выберите **Файлы → Экспортировать Runner.dat**. [Подробнее об обновлениях](updates/README.md#update-support-by-platform)

## Устройства и FPS

- **Adreno** — начните с системного драйвера. На совместимом устройстве можно сравнить его с Turnip через AdrenoTools в той же сцене и при том же разрешении.
- **Mali** — используйте системный драйвер. Для G57 попробуйте **Настройки → Графика → Mali-G57**. На других моделях начните с ограничения 30 FPS, сниженного разрешения и выключенного MSAA.

В первых трёх строках указаны средние значения за 20 минут в разных сценах, в остальных — результаты проверки совместимости. На снимке выше показан отдельный запуск.

| Устройство | GPU или чип | Результат |
|---|---|---|
| Lenovo Legion Y700 Gen 4 (TB322FC) | Adreno 830 | **55,31 FPS** · пролог, 2024×1264 |
| Redmi Note 14 Pro 4G | Mali-G57 MC2 | **27,03 FPS** · тренировка, 960×432 |
| Samsung Galaxy A34 5G (SM-A346E) | Mali-G68 MC4 | **29,87 FPS** · тренировка, 936×432, Android 16 |
| Retroid Pocket G2 | QTI SG6275P | [30 FPS на минимальных настройках](https://github.com/singlemate/RunnerRecompiled/issues/3#issuecomment-8262166613) |
| AYN Odin 2 Portal Pro | Adreno 740 | [Проверены выбор языка и неуязвимость](https://github.com/singlemate/RunnerRecompiled/issues/4#issuecomment-8263043828) |
| Samsung Galaxy Z Fold6 | Adreno 750 | Запускается с Mesa Turnip |

<details>
<summary>Версии, графика и прошивки</summary>

На Lenovo и Redmi проверяли APK из [RunnerBuilder 0.5.0 для Windows](https://github.com/singlemate/RunnerRecompiled/releases/tag/builder-0.5.0) с системным драйвером. Оба устройства выдержали 20 минут движения и поворотов камеры без вылетов.

- **Lenovo** — Snapdragon 8 Elite, ограничение 62 FPS, MSAA 2×, анизотропная фильтрация 4×, динамические тени и свечение.
- **Redmi** — Helio G100 Ultra, профиль Mali-G57, 30 FPS, фильтрация 2×, низкая детализация, без MSAA, динамических теней и свечения. Иногда возникали подтормаживания.
- **Galaxy A34** — 30 FPS, SGSR, системный драйвер r49p1. На проверенной прошивке Android 14 драйвер сообщал Vulkan 1.1, после перехода на Android 16 — 1.3.278. [Условия эксперимента](pc/dxvk/README.md#galaxy-a34-5g)

</details>

## Возможности и ограничения

- Сенсорное управление, свайпы, редактор раскладки, монитор производительности и геймпады. На DualSense проверены вибрация и значки PlayStation.
- Звук, ролики Bink, PhysX 2.8 и экспериментальный [Shatter](SHATTER.md).
- Широкие экраны, угол обзора, ограничение FPS, FSR 1, SGSR 1, кэш графических конвейеров и энергосбережение.
- Интерфейс на восьми языках, включая русский. Приветствуются исправления переводов.

При долгой игре возможен нагрев. На Y700 частота кадров колебалась от 45 до 60 FPS. На широких экранах меню сохраняет пропорции 16:9, текст загрузки иногда обрезается. При низком разрешении подписи могут перекрываться. Замена файлов игры сбрасывает её настройки. Ещё требуют проверки Switch Pro, прицел с геймпадом, ролики на широких экранах и влияние масштабирования на нагрев.

## Помощь

**Подойдёт версия из Steam?** Поддерживаются только перечисленные варианты GOG.

**Можно перенести игру на карту памяти?** Android должен предоставить доступ на запись. Сделайте резервную копию и проверьте запуск после переноса. Нужны дополнительные тесты на реальных microSD.

**Не проходит проверка Vulkan?** Проверьте наличие обновлений прошивки. Укажите модель устройства, прошивку и версию драйвера в обращении.

**Игра вылетает или изображение искажено?** Сразу после сбоя откройте **Настройки → Поддержка → Сообщить о баге**.

**Не устанавливается APK?** Повторите установку через RunnerBuilder по USB или Wi-Fi. В Windows откройте **[Отчёт об установке](pc/BUILDER.md#installation-report)** и проверьте содержимое `install-*.txt` перед отправкой. При установке из файлового менеджера отчёт не создаётся.

На Android откройте **Настройки → Поддержка → Сообщить о баге**. Приложение откроет форму GitHub и подставит версию, модель, чип, Android, драйвер и настройки. Опишите, что произошло и как повторить ошибку. При открытии формы из README заполните данные вручную.

В сборках с кнопкой **Подготовить отчёт** проверьте выдержку и нажмите **Открыть форму**. Распознанные строки появятся в поле логов. Их можно отредактировать перед отправкой. Если записей нет, опишите проблему своими словами.

**Полный ZIP** (в 0.6.0 — **Отправить логи**) сохраняет ZIP в папку `Download/RunnerRecompiled` и открывает меню «Поделиться». Проверьте архив и прикрепите его к обращению вручную. Обращения публичны. Не прикладывайте игру, APK, ключи или сохранения.

[Сообщить об ошибке](https://github.com/singlemate/RunnerRecompiled/issues/new?template=bug_report.yml) · [Все обращения](https://github.com/singlemate/RunnerRecompiled/issues)

## Планы

Хотим проверить перенос прогресса между пакетами, полный цикл сборки на Mac, [работу с microSD](https://github.com/singlemate/RunnerRecompiled/issues/10), [импорт и управление](https://github.com/singlemate/RunnerRecompiled/issues/6) и [эффекты Shatter](https://github.com/singlemate/RunnerRecompiled/issues/1). В отчётах помогут номер сборки, характеристики устройства и шаги для воспроизведения.

## Разработчикам

RunnerBuilder заранее переводит код x86 в C и компилирует его для ARM64. Во время игры библиотека реализует функции Windows и передаёт команды Direct3D 9 в Vulkan через DXVK.

[Ручная сборка](pc/SELFBUILD.md) · [Перевод x86 в C](pc/LIFTER-DESIGN.md)

| Каталог | Назначение |
|---|---|
| `pc/tools/` | Перевод кода, сборка и RunnerBuilder |
| `pc/runtime/` | Win32, D3D9, ввод, звук и исправления Unreal Engine 3 |
| `pc/dxvk/` | Изменения DXVK Native для Android и лицензии |
| `pc/harness/` | Тестовые программы |
| `android/` | Лаунчер, настройка, игровой экран и управление |

Храните результаты сборки, сгенерированный код и данные игры локально в `work/` вне Git.

## Благодарности и лицензии

- Собственный код проекта распространяется по [лицензии MIT](LICENSE). Патчи сохраняют лицензии исходных проектов.
- [DXVK](https://github.com/doitsujin/dxvk) — zlib. [Компоненты масштабирования](pc/dxvk/THIRD-PARTY.md).
- [libadrenotools](https://github.com/bylaws/libadrenotools) — BSD 2-Clause.
- Исправления шрифтов и чёрных полос реализованы в `pc/runtime/rt_ue3.c` по материалам [Mirror’s Edge Tweaks](https://github.com/softsoundd/MirrorsEdgeTweaks) от softsoundd.

Mirror’s Edge — товарный знак Electronic Arts. RunnerRecompiled — независимый фанатский проект без участия, поддержки или спонсорства EA и DICE.
