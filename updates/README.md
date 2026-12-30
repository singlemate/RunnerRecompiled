# RunnerBuilder updates

Build 21 (0.4.2) is the first updater-aware build. Install it manually once.
For standalone Android, install over the existing mobile APK, keep the import
and tap **Build game** once. The Windows application is portable. Keep it
in a writable directory and replace the old EXE while it is closed.

## Client behaviour

Both clients start on the pre-release channel in this test build. In
**Updates** turn off **Pre-release channel** for stable builds. Each
platform and channel has an independent signed JSON envelope. The clients
check on launch and download by default. Installation is opt-in. The
manual check ignores skipped versions. A missing feed is normal until
the corresponding channel has a release.

- Android uses DownloadManager with unmetered Wi-Fi requested by default.
  Android manages retry and resume. Installation runs from the foreground
  launcher after import and build work is idle. Android may require the
  user to allow this source or confirm the installation. Package name,
  version code and signing certificate are checked before committing
  a PackageInstaller session. The personal package built by Windows keeps
  its original signing key and uses the existing PC rebuild path.
- Windows resumes a partial download when the server supports Range.
  Keep the launcher open during downloads. A later check reuses partial
  data. After any active build or device transfer finishes, a helper next
  to the EXE verifies the signed candidate and replaces the EXE, keeping
  a .previous copy. It waits up to 45 seconds for the new window and
  payload verification. A failed startup restores the backup and disables
  unattended installation. The feed signature authenticates the EXE via
  its SHA-256 digest. It does not provide an Authenticode certificate.

## Publishing

1. Merge the reviewed workflow and publishing scripts into the default
   branch. Use a protected GitHub environment named **runner-updates**.
   Configure **RUNNER_UPDATE_KEY** with the separate RSA signing key in
   PEM format. The matching public modulus is in android/assets/update-key.txt.
   Keep the private key out of source, logs and release assets. Back it up
   securely. Losing it requires a manual client upgrade.
2. Keep versionCode monotonically increasing for each platform. Synchronize
   version-builder.json with BuilderForm and version-pc.json with the mobile
   build. For an incompatible compiler or object format change bump CACHE
   in pc/tools/update_identity.py. A different cache namespace triggers a
   fresh build without deleting the user's import. Within the same namespace
   the existing content-based module cache is reused. Java/UI-only changes
   preserve the mobile runtime identity.
3. Build the Android package with android/builder/build.py and pass
   --desktop-shell-out to also generate a clean PC shell. Use that shell
   with pc/tools/builder-gui/make_exe.py. Check the APK with check_apk.py,
   apksigner and zipalign. Publish only the standalone RunnerBuilder-X.Y.Z.apk
   and/or RunnerBuilder.exe in a GitHub release tagged builder-X.Y.Z.
   Never attach a personal APK. Verify the binaries before approving signing.
4. The release workflow checks GitHub asset digests, reads each binary's
   embedded metadata, signs the exact JSON bytes with RSA-SHA256 and pushes
   only feed files to the runner-updates branch. It rejects lower codes and
   different binaries with the same code. For a release created by a workflow
   token, or assets added after publication, run **Publish signed update
   feeds** manually with the tag after all uploads finish.
5. Check the correct feed under runner-updates, then test from an older
   updater-aware build. Test skipping and a manual check, an interrupted
   transfer and an update with a build in progress. Do not reuse the code
   of a published release when rebuilding.

## Local validation

Use Python 3.11+ and OpenSSL. Run from the repository root with a local
output directory. No upload is involved.

```text
python updates/publish.py RunnerBuilder-0.4.2.apk android prerelease builder-0.4.2 PRIVATE_PEM feeds
python updates/publish.py RunnerBuilder.exe windows prerelease builder-0.4.2 PRIVATE_PEM feeds
```

The OPENSSL environment variable can specify the executable. The Java
test in pc/tests/SignedUpdateTest.java takes the public modulus, Android
feed and build identity. Compile it with SignedUpdate.java on a JDK 11+.
The Windows test in pc/tests/UpdatesTest.cs takes the Windows feed,
EXE and Android feed. Compile it with the same references and update-key
and build-id resources as make_exe.py, selecting /main:UpdatesTest.
It runs restart and rollback checks on disposable files.
