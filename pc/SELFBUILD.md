# Building the PC version for Android from your own copy

This repository holds no game code and no game files. `pc/tools/selfbuild.py` turns **your own GOG copy** of Mirror's Edge into a private runtime on your own PC.

**RunnerRuntime.rr and the build folder contain code derived from your copy of the game. Keep them to yourself: do not publish or share them.**

The program described in [BUILDER.md](BUILDER.md) does all of this for you. This page is the manual way.

## What you need

- A Windows 10/11 x64 PC with about 2 GB free for the build. It took about 10 minutes on a 20-thread CPU with 32 GB of RAM; expect longer on fewer cores.
- **Mirror's Edge from GOG**, installed. Other releases will not work: the build checks the SHA-256 of `MirrorsEdge.exe`, and Steam, EA and retail executables differ or are protected.
- **Microsoft Visual C++ 2005 (x86)** `msvcr80.dll` and `msvcp80.dll`, builds 8.0.50727.9680 or 8.0.50727.6195, in `WinSxS` or in a folder given with `--crt`.
- **PhysX 2.8.0** `PhysXCore.dll` and `PhysXCooking.dll` as NVIDIA PhysX System Software 9.23.1019 installs them, or in a folder given with `--physx`.
- Python 3.10 or newer.
- [llvm-mingw](https://github.com/mstorsjo/llvm-mingw/releases) (ucrt, x86_64): its `bin` folder with `libLLVM-*.dll`.
- Android NDK r30.
- `RunnerBuilder.apk`: the signed Android app built from this revision.

## Build

From the root of this repository:

```
python -I pc/tools/selfbuild.py --game "C:/GOG Games/Mirror's Edge" --shell RunnerBuilder.apk ^
    --toolchain path/to/llvm-mingw --ndk path/to/android-ndk --workspace selfbuild
```

Keep the two outputs together. With an authorized ADB device connected, run

```
python -I pc/tools/device.py --game "C:/GOG Games/Mirror's Edge" --apk selfbuild/RunnerBuilder.apk --home selfbuild
```

See [save migration](BUILDER.md#save-migration) before first launch.
