# Android offline installer import (issue 6)

Starting with 0.4.5, RunnerBuilder for Android accepts the GOG 1.01 JPfix (41238) offline release.
Save all four original files together in a selectable subfolder such as
`Downloads/Mirror` on your device.

- `setup_mirrors_edge_1.01_jpfix_(41238).exe`
- `setup_mirrors_edge_1.01_jpfix_(41238)-1.bin`
- `setup_mirrors_edge_1.01_jpfix_(41238)-2.bin`
- `setup_mirrors_edge_1.01_jpfix_(41238)-3.bin`

Leave 21 GiB free in internal storage after saving these files. Choose
**GOG installer folder** during setup and grant access to that folder.
Keep the app open and the device powered. Select **Build game** after import.
The first build still needs internet for Microsoft and NVIDIA runtime files.
Other releases can use the installed folder or ZIP import if compatible.

The importer copies only those four files into private storage and verifies
their size and SHA-256 before extraction. It runs the packaged ARM64
[innoextract](https://github.com/crazy-max/innoextract) 1.14.0 with Boost 1.92.0
from the pinned Termux packages. No Windows program runs. There is no separate
Termux or Winlator installation. The en-US installer selection includes the
multilingual game files. Only Binaries, Engine and TdGame are extracted.

The importer checks 4,237 files totaling 11,480,445,440 bytes, the game EXE
hash and ten rebased DLL hashes before replacing the game folder. Replacing
that folder removes mods inside it. The separate user directory is preserved.
Cancel or retry starts the installer import from scratch. After a forced exit,
retry with the same folder to clean up temporary files. An interrupted swap
restores the previous folder on startup if the new folder is absent.

## Testing

Compile GogInstaller.java and pc/tests/GogInstallerTest.java with javac -d
into a temporary directory. Run org.mirrorsedge.research.GogInstallerTest
from that directory for cancellation, bad input, verification and rollback tests.
Pass the original installer folder and an innoextract executable as two arguments
to include a full copy, extraction and replacement test. Allow 21 GiB free.

On Windows the full test passed and a separate comparison against the installed
copy matched every file by path and SHA-256.

On a Lenovo TB322FC updated from 0.4.3 to 0.4.5, the Android folder picker
reported the missing EXE for an incomplete set. With all four files present,
the ARM64 extractor completed and all 4,237 paths and SHA-256 values matched
both the PC reference and the previous device installation. The existing
compiled library loaded a saved checkpoint in The Edge. In 0.4.5 the launcher was
in Russian and the game menus were in English on first start after reimport.

### Language regression test

With the game stopped, back up the user TdEngine.ini and select Russian
in the launcher. In a test copy of that INI change only the timestamp at
index 0 under [IniVersion] to simulate a different BaseEngine.ini date.
Start the game with that copy. Check that the engine refreshed the timestamp,
Language=rus survived and the first menu is in Russian without restarting.
On TB322FC this reset Language to int on 0.4.5 and retained rus on 0.4.6.
The bundled GOG files do not need editing.

A clean first build, low storage and mid-extraction cancellation on Android
remain untested. Keep game data out of releases.
