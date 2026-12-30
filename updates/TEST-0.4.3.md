# Update test from build 21 to build 22

Both clients used the pre-release channel with automatic installation enabled.
Local copies of the 0.4.2 clients used a loopback feed and asset endpoint.
The Android test package permitted HTTP only for that address through USB
port forwarding. The Windows test used an isolated settings directory.
The 0.4.3 artifacts contain the regular GitHub URLs. The GitHub workflow
and public release delivery were outside this test.

## Android 16 on Lenovo TB322FC

Installed 0.4.2 over 0.4.1-test and ran Build game once. After enabling
installation from this source, the test client fetched the signed feed
and APK and installed 0.4.3 without a second prompt. Android reported
the mobile package itself as the installer. The installed APK matched
the signed SHA-256. We reopened the launcher manually. Play was ready
immediately. The prologue checkpoint loaded and the save file hash was
unchanged. Automatic installation and the temporary source permission
were turned off after testing.

## Windows

The test client fetched the signed feed and EXE, kept the 0.4.2 backup,
replaced the executable and restarted with the 0.4.3 window. The
installed EXE matched the signed SHA-256. The test process was closed.

## Artifact SHA-256

- RunnerBuilder-0.4.3.apk  9c47ec1ccad39020880bbb27761d413ace06639dafbeeef85bf2d8aab6b07125
- RunnerBuilder.exe  39829757d10ab29b5adbacee92c8c5cbbda4c0d16b6cb3bc64b98543f007d354
