# RunnerBuilder updates

Build 21 (0.4.2) is the first updater-aware build. Install it manually once.
For standalone Android, install over the existing mobile APK, keep the import
and tap **Build game** once. The Windows application is portable. Keep it
in a writable directory and replace the old EXE while it is closed.

## Update support by platform

The [shared APK](../README.md#060-preview) uses the Android update channel. Earlier personal APKs keep separate storage.

| RunnerBuilder package | Checks for updates | Downloads automatically | Installs automatically |
|---|---|---|---|
| Linux DEB and macOS, 0.5.4–0.6.0 | At launch and on request | On by default | Opt-in with OS authorization |
| Linux RPM, Arch, AppImage and TAR.XZ, 0.5.4-2 through 0.6.0 | Notifications | Manual | Manual |
| Standalone Android APK, 0.5.2–0.6.0 | At launch | On by default, unmetered Wi-Fi by default | Opt-in. Android may still request confirmation. |
| Windows EXE, 0.5.2–0.6.0 | At launch | On by default | Opt-in, after active work finishes |
| Linux Qt 0.3.7-3 | At launch or on refresh | No | No |
| macOS 0.3.7-2 | In the background or on request | No | No |

On the [Linux and macOS](../README.md#updates) 0.3.7 previews, click the version to open the release page, then download and install the package manually. These previews look for matching packages on GitHub. Starting with 0.5.4 the Linux and macOS apps use signed feeds too. Install this first new package manually. Choose Stable or Pre-release, then Notify, Auto-download or Auto-install. Changes are saved for the next check. Downloads go to `~/Downloads/RunnerBuilder`. Linux invokes pkexec and dpkg. macOS requests administrator approval for Installer. Restart the app after installation. The macOS updater requires Python 3 and OpenSSL. A missing feed is expected until the first release on each channel.

Updating RunnerBuilder and rebuilding the game are separate steps. Keep your original import or game files. From 0.6.0 all desktop installers use the same release-signed mobile APK. See [save migration](../pc/BUILDER.md#save-migration) for older personal APKs.

## Client behaviour

RunnerBuilder 0.5.2 defaults to stable on Android and Windows. Android uses
stable when no explicit channel preference is saved, including after an upgrade.
Both apps keep an explicit user choice. To opt in to preview builds, enable
**Updates → Pre-release channel**. Each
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

### One-command release from the maintainer's computer

The 0.6.0 signed APK input is already committed as a public delta and checksum. For later versions, sign the APK locally as described in step 3 under Signed feeds after updating the version and before merging. Prepare a new version and build number with `python packaging/version.py --set X.Y.Z BUILD`, review the notes in both version files and merge the changes into `main`. Use a clean checkout of the current commit. Sign in to GitHub CLI with an account that can dispatch Actions, read artifacts and publish releases. Use Python 3.11+ and OpenSSL. Java 17+ and Android build-tools are required for full local verification. Set these local environment variables to absolute paths once.

| Variable | Local path |
|---|---|
| `RUNNER_UPDATE_KEY` | Private PEM matching `updates/update-public.pem` |
| `RUNNER_BUILD_TOOLS` | For local binary checks only, Android SDK build-tools containing `lib/apksigner.jar` and `zipalign` |
| `JAVA_HOME` and `OPENSSL` | Optional Java home and OpenSSL executable if unavailable on PATH |

Keep the Android signing key and feed key outside the repository and GitHub. From the project root, choose **one** command for the new version.

```sh
python updates/ship.py stable
python updates/ship.py prerelease
```

GitHub builds all ten packages and checks their contents, versions, APK certificate and alignment. The local command downloads only the build checksum list and checks the APK digest against the local pin. It creates a draft for the current main commit. A separate [staging job](../.github/workflows/stage.yml) copies the packages from that successful run into the existing draft. It has write access to releases and receives no signing keys.

The computer compares each GitHub asset digest with the build checksum list, checks sizes and uses the local version and runtime identity to sign the four update feeds. It uploads those feeds and two checksum files, checks all 16 digests and publishes. Keep the computer online until the release URL appears. This mode trusts GitHub Actions for binary checks. Add `--full-local` to independently download, check and upload all ten binaries from the computer.

Use `--notes FILE.md` for custom Markdown instead of the version summary. Add `--run-id ID` to reuse a successful build from the exact commit, including after an upload interruption. Use the same ID when resuming a draft. Conflicting assets and existing public releases are never overwritten. Review conflicts manually. A preview uses its own version and never becomes the latest stable download.

Run `python updates/ship.py stable --dry-run` to test the build and downloads without reading private keys, creating a tag or publishing. Dry runs still require GitHub CLI, Java and Android build-tools. The manual steps below remain available for independent checks. Publishing an empty release on the GitHub website cannot trigger local signing.

### Release checklist for all four platforms

The [README workflow](../.github/workflows/readme.yml) reads the latest stable GitHub release when a release is published or edited. It updates only the marked download and Linux command sections in both [English](../README.md) and [Russian](../README.ru.md) on `main`. Newer previews get a separate link. The temporary build 33 link disappears when the stable version reaches 0.6.0. The stable release needs an APK, EXE, DEB, matching macOS DMG/PKG/ZIP and SHA256SUMS.txt. Optional Linux formats appear when uploaded. The highest numeric packaging revision wins for each Linux format.

The same workflow updates the download table and checksum links in published RunnerBuilder releases from 0.5.4 onward, including previews. Write release notes without a download table. The first run inserts one above the notes. To position it elsewhere, move the whole block including `<!-- runner-downloads:start -->` and `<!-- runner-downloads:end -->`. Keep manual text outside these markers. Incomplete releases are skipped until the required files are available.

The workflow also checks the latest stable release every 15 minutes for files added after publication. GitHub may delay scheduled runs. Only completed uploads with recognized package names appear in the README. Unchanged links produce no commit. For an immediate check, use **Actions → Sync README and release downloads → Run workflow** on `main`. The workflow fails before writing if required files or section markers are missing. Run `python -m unittest discover -s updates -p test_readme.py` to check the generator locally.

For each new game runtime version, update RunnerBuilder for Android, Windows, Linux and macOS together. The release workflow publishes feeds from uploaded assets. It does not build the packages.

1. Use the same game runtime revision and release version for all four platforms. Record any platform-specific packaging revision separately.
2. Build the standalone Android APK, Windows EXE, Linux x86_64 packages (DEB, RPM, Arch, AppImage and TAR.XZ) and macOS DMG, installer and app ZIP. Verify each package's version, launch it on its target platform and test a personal build.
3. Test the upgrade from the previous package on each platform. Check version detection, download, installation, restart and preservation of imports, saves and signing keys. Record any manual steps.
4. Verify the release assets, checksums and applicable update feeds. If a platform is blocked, report the missing package before publishing and keep its last working download clearly labeled.

### Candidate builds

Before a new version, run `python packaging/version.py --set X.Y.Z BUILD` with a higher version and build number, then edit the release notes in both version JSON files. Run `python packaging/version.py` to check the four host versions without changing files.

Push to a release/* branch to run [build-all.yml](../.github/workflows/build-all.yml). CI verifies the locally signed APK and embeds it unchanged in the Windows EXE, five Linux packages and macOS DMG, installer and ZIP. Publication signs only the four update feeds. Never upload signing keys or private game files.

The `test-linux` artifact contains all five Linux formats and a SHA-256 manifest. The Debian 12 job rebuilds the DEB from the current Android shell, then creates the other formats from that payload. It checks both Qt language variants, unpacks each package and tests the bundled Python and LLVM in both portable formats. Only DEB is used for automatic installation. Include all five packages in the candidate directory for the combined checksum check. Publish the Linux manifest alongside the packages. Releases after 0.5.4 need all five formats before the signed feeds can advance.

Use the DMG from the `test-macos` artifact for the release candidate. The macOS job mounts it, copies the app, ejects the image and runs the copied launcher. Include the DMG in the production checksum list before publishing. Publishing a stable release or prerelease tagged `builder-*` also runs the build against the tag for verification. This second build never replaces the published assets. Disk images can have different checksums across builds.

CI restores the signed APK from the pinned 0.5.3 base and the public version-specific delta. Rebuild the signed input if the Android payload changes. The test job checks all ten files and generates the checksum list.

### Signed feeds

1. The default branch needs the workflow, updates/release.py and
   updates/update-public.pem. Keep the matching RSA private key offline.
   Only the public key and signed manifests go to GitHub.
2. Keep versionCode monotonically increasing for each platform. Synchronize
   version-builder.json with BuilderForm and version-pc.json with the mobile
   build. For an incompatible compiler or object format change bump CACHE
   in pc/tools/update_identity.py. A different cache namespace triggers a
   fresh build without deleting the user's import. Within the same namespace
   the existing content-based module cache is reused. Java/UI-only changes
   preserve the mobile runtime identity.
3. Sign locally with the existing mobile key using android/builder/build.py without --preview. Verify the app ID, version, certificate with apksigner and public contents with android/builder/check_apk.py. Never upload the key or a private runtime. Run `python packaging/signed_apk.py pack RunnerBuilder-0.5.3.apk dist/RunnerBuilder-X.Y.Z.apk`. Commit only the public patch and checksum under packaging alongside the versioned source. The build workflow restores and verifies this exact signed APK and embeds it on all desktop platforms. Regenerate the patch whenever the Android payload changes. The workflow never signs on GitHub.
4. Before publishing, run the local signing commands below and attach
   each generated JSON next to its binary in the same release draft.
   Select stable or prerelease to match the GitHub release. The workflow
   verifies signatures, downloads each asset and compares SHA-256 and size.
   It publishes the verified manifests to runner-updates, rejecting
   downgrades and replacements with unchanged version codes.
   For a release created by a workflow token, or assets added after
   publication, run **Publish signed update feeds** manually with the tag.
5. Check the correct feed under runner-updates, then test from an older
   updater-aware build. Test skipping and a manual check, an interrupted
   transfer and an update with a build in progress. Do not reuse the code
   of a published release when rebuilding.

## Local validation

Use Python 3.11+ and OpenSSL. Run from the repository root with a local
output directory. No upload is involved.

```text
python updates/publish.py dist/RunnerBuilder-0.5.4.apk android prerelease builder-0.5.4 PRIVATE_PEM dist
python updates/publish.py dist/RunnerBuilder.exe windows prerelease builder-0.5.4 PRIVATE_PEM dist
python updates/publish.py dist/runnerbuilder_0.5.4-1_amd64.deb linux prerelease builder-0.5.4 PRIVATE_PEM dist
python updates/publish.py dist/RunnerBuilder-0.5.4-1-macOS.pkg macos prerelease builder-0.5.4 PRIVATE_PEM dist
python updates/check_release.py dist --channel prerelease
```

Run the final check on Linux with Python 3.11+, dpkg-deb, OpenSSL and Android apksigner available. It verifies the production Android certificate and the four signed manifests. Attach SHA256SUMS.txt as well. The macOS DMG and ZIP are manual downloads. The macOS feed selects the PKG.

The OPENSSL environment variable can specify the executable. The Java
test in pc/tests/SignedUpdateTest.java takes the public modulus, Android
feed and build identity. Compile it with SignedUpdate.java on a JDK 11+.
The Windows test in pc/tests/UpdatesTest.cs takes the Windows feed,
EXE and Android feed. Pass `stable` as the fourth argument for stable releases. Compile it with the same references and update-key
and build-id resources as make_exe.py, selecting /main:UpdatesTest.
It runs restart and rollback checks on disposable files.
