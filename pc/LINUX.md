# RunnerBuilder for Linux x86_64

Use the Linux archive on a 64-bit Intel or AMD PC with Python 3.10+, Tk, shared LLVM and 16 GiB free. The APK targets Android ARM64. Wine, Java and Android Studio are unnecessary.

## Ubuntu 24.04

```sh
sudo apt install python3 python3-tk libllvm18 ca-certificates
tar -xzf RunnerBuilder-0.3.7-linux-x86_64.tar.gz
cd RunnerBuilder-0.3.7-linux-x86_64
./RunnerBuilder
```

On other distributions install the corresponding Tk and LLVM shared library packages. Use a filesystem that allows executing programs. Run the builder as your normal user.

1. Choose your installed GOG game directory, including Binaries/MirrorsEdge.exe, Engine and TdGame. A copy from Windows or a Wine prefix works. Preserve filename case. An offline installer alone is insufficient.
2. Select the destination. The folder option produces RunnerRecompiled-pc-personal.apk and MirrorsEdge-GOG.zip. For USB enable Android debugging, allow access on the phone and ensure your Linux account has USB permissions. For Wi-Fi enter the connection address and, on first use, the separate pairing address and code.
3. Review the [Android SDK terms](https://developer.android.com/studio/terms), accept them and press **Build**. The first run downloads selected Linux NDK tools and Microsoft and NVIDIA redistributables. Device mode also downloads ADB.
4. For manual installation copy the APK and ZIP to your device, install the APK and choose the ZIP in the app. For a failed device installation use **Install report** to view the local report or **Install on the device…** to retry from the output directory.

Keep the APK, ZIP and signing key private. The key and cached build live in ~/.local/share/RunnerBuilder (or $XDG_DATA_HOME/RunnerBuilder). To update a Windows-built installation, copy your original personal-key.json or personal-key.p12 there before the first build. Back up the key.

## Terminal

The window uses your system locale and defaults to English. For English build output run the following after accepting the terms.

```sh
./RunnerBuilder --lang en --game "/path/to/Mirror's Edge" --out "$HOME/RunnerOutput" --accept-android-terms
```

Add --device for USB, or --device --connect IP:PORT for a paired Wi-Fi device. Use --jobs 4 to limit parallelism. Run ./RunnerBuilder --help for all options.

## Packaging from the repository

```sh
python3 -I pc/tools/builder-gui/make_linux.py --shell RunnerRecompiled-shell.apk --notices THIRD-PARTY-NOTICES.txt --out build
```

Use the public shell and corresponding notices from the same release. The archive excludes the game, private keys and build cache.
