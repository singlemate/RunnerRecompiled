"""Builds RunnerBuilder.exe: the window (RunnerBuilder.cs) with the project sources embedded.

  python -I pc/tools/builder-gui/make_exe.py --shell RunnerRecompiled-shell.apk --out build

The payload has no game code or data: the build scripts, the runtime sources and the published app
without game code (it holds DXVK with the patches in pc/dxvk and adrenotools), so the exe can be shared. Leave out
--turnip for a public build: the Turnip package is someone else's build. --licenses LABEL=FILE ...
puts the licence texts into the exe and into THIRD-PARTY-NOTICES.txt next to it.
"""
import argparse
import hashlib
import os
import subprocess
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CSC = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
TREES = ("pc/runtime", "pc/shatter")
FILES = ("android/builder/runner.py", "pc/dxvk/THIRD-PARTY.md", "LICENSE")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shell", required=True, help="RunnerRecompiled-shell.apk (apk_pack.py --make-shell)")
    ap.add_argument("--turnip")
    ap.add_argument("--licenses", nargs="*", default=[], metavar="LABEL=FILE")
    ap.add_argument("--out", required=True)
    ap.add_argument("--keep-payload", action="store_true", help="leave payload.zip next to the exe (tests)")
    args = ap.parse_args()
    with zipfile.ZipFile(args.shell) as shell:
        if any(name.endswith("/libmepc.so") or name.startswith("assets/pcdeps/") for name in shell.namelist()):
            ap.error("--shell must not contain personal game code or runtime DLLs")
        libs = "lib/arm64-v8a/"
        if libs + "librrpython.so" not in shell.namelist():
            ap.error("use the signed universal Android builder")
        for lib in ("libdxvk_d3d9.so", "libmepcjni.so"):
            if libs + lib not in shell.namelist() or b"dxvk_android_d3d9_limited_features" not in shell.read(libs + lib):
                ap.error("rebuild the desktop shell with Mali support: " + lib)
        dxvk = shell.read("lib/arm64-v8a/libdxvk_d3d9.so")
        if not all(marker in dxvk for marker in (b"graphics-profile.log", b"ME_PC_WARMUP", b"ME_PC_PROLOGUE", b"Draw stats ")):
            ap.error("Rebuild DXVK with the profile, warmup, prologue and draw patches")
        glue = shell.read(libs + "libmepcjni.so")
        if not all(("Java_org_mirrorsedge_research_PcGameActivity_" + method).encode() in glue
                   for method in ("nativeSwipe", "nativeFrames")):
            ap.error("Rebuild the Android shell with swipe and frame monitoring support")
    os.makedirs(args.out, exist_ok=True)
    import sys
    sys.path.insert(0, os.path.join(REPO, "pc", "tools"))
    import update_identity
    identity = os.path.join(args.out, "build-id")
    with open(identity, "w", encoding="ascii") as f:
        f.write(update_identity.identity())
    import json
    metadata = os.path.join(args.out, "update-info")
    with open(os.path.join(REPO, "version-builder.json"), encoding="utf-8") as f:
        version = json.load(f)
    with open(os.path.join(HERE, "RunnerBuilder.cs"), encoding="utf-8") as source:
        ui = source.read()
    if (f'VersionCode = {version["versionCode"]};' not in ui or
            f'VersionName = "{version["versionName"]}";' not in ui or
            f'AssemblyVersion("{version["versionName"]}.0")' not in ui):
        ap.error("RunnerBuilder.cs and version-builder.json disagree")
    version["buildId"] = update_identity.identity()
    with open(metadata, "wb") as f:
        f.write(b"RUNNER-METADATA-1:" + json.dumps(version, separators=(",", ":")).encode() + b"\n")
    payload = os.path.join(args.out, "payload.zip")
    notices = ""
    for label, name in (("Shatter", "LICENSE"), ("RunnerRecompiled port by prasys", "PORT-LICENSE"),
                        ("sse2neon", "NEON-LICENSE")):
        args.licenses.append(label + "=" + os.path.join(REPO, "pc", "shatter", name))
    for item in args.licenses:
        label, path = item.split("=", 1)
        with open(path, encoding="utf-8") as f:
            notices += f"===== {label} =====\n\n{f.read().strip()}\n\n"
    if notices:
        with open(os.path.join(args.out, "THIRD-PARTY-NOTICES.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write(notices)
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        tools = os.path.join(REPO, "pc", "tools")
        for name in sorted(os.listdir(tools)):
            if name.endswith(".py"):
                z.write(os.path.join(tools, name), f"pc/tools/{name}")
        for tree in TREES:
            for base, _, names in os.walk(os.path.join(REPO, *tree.split("/"))):
                for name in names:
                    path = os.path.join(base, name)
                    z.write(path, os.path.relpath(path, REPO).replace(os.sep, "/"))
        for name in sorted(os.listdir(os.path.join(HERE, "i18n"))):
            z.write(os.path.join(HERE, "i18n", name), f"pc/tools/builder-gui/i18n/{name}")
        for name in FILES:
            path = os.path.join(REPO, *name.split("/"))
            if os.path.isfile(path):
                z.write(path, name)
        if notices:
            z.writestr("prebuilt/THIRD-PARTY-NOTICES.txt", notices)
        z.write(args.shell, "prebuilt/RunnerRecompiled-shell.apk")
        if args.turnip:
            z.write(args.turnip, f"prebuilt/{os.path.basename(args.turnip)}")
    with zipfile.ZipFile(payload, "a", zipfile.ZIP_DEFLATED) as z:
        manifest = "".join(f"{hashlib.sha256(z.read(name)).hexdigest()} {name}\n" for name in sorted(z.namelist()))
        z.writestr("payload.sha256", manifest)
    exe = os.path.join(args.out, "RunnerBuilder.exe")
    subprocess.run([CSC, "/nologo", "/target:winexe", "/optimize+", "/codepage:65001", f"/out:{exe}",
                    f"/win32icon:{os.path.join(HERE, 'runner.ico')}",
                    f"/resource:{payload},payload.zip", f"/resource:{identity},build-id",
                    f"/resource:{metadata},version-builder.json",
                    *[f"/resource:{os.path.join(HERE, 'i18n', n)},i18n_{n[:-4]}" for n in sorted(os.listdir(os.path.join(HERE, "i18n")))],
                    "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
                    "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
                    "/r:System.Web.Extensions.dll",
                    "/resource:" + os.path.join(REPO,"android","assets","update-key.txt") + ",update-key",
                    os.path.join(HERE, "Updates.cs"), os.path.join(HERE, "RunnerBuilder.cs")], check=True)
    if not args.keep_payload:
        os.remove(payload)
    print(f"{exe}: {os.path.getsize(exe) / 2 ** 20:.1f} MB")


if __name__ == "__main__":
    main()
