# Direct offline installer import feasibility (issue 6)

The current Android importer accepts a GOG installation folder or a ZIP.
The 16 GiB recommendation is free internal space after the source has been
saved. Import keeps a separate game copy. Compilation requires additional
space for toolchain files, generated sources, objects and caches.

[innoextract](https://constexpr.org/innoextract/) supports Inno Setup based
GOG releases and has been ported to Android. Compatibility with the exact
Mirror's Edge offline installer has not been tested.

## Prototype plan

1. Test the installer EXE and all companion BIN parts with innoextract on
   desktop. Compare Binaries, Engine and TdGame against the existing validated
   GOG installation. Check language selection and whether GOG post-install
   operations are required. Do not execute installer code on Android.
2. Build the extractor and dependencies for ARM64 with the Android NDK.
   Review the redistribution notices. Bundle the tool with the APK.
3. Pick one source folder through the Storage Access Framework. Check for
   missing parts. Use seekable file descriptors where possible. If staging
   is needed, include that extra copy in the free-space calculation.
4. Extract to a private staging directory. Reject absolute paths, traversal,
   links, duplicates and unexpected roots. Enforce size limits. Use the same
   binary validation and import completion checks as folder import. Keep the
   previous installation and saves intact on interruption or validation failure.

Test missing volumes, cancellation, low space, non-English installs and a
full offline launch after dependency setup before advertising support.
