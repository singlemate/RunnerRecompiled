"""Create the mobile variant without changing desktop shell identifiers."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent
ANDROID = HERE.parent
APP = "org.mirrorsedge.research"
MOBILE = APP + ".mobile"


def run(*args):
    subprocess.run(args, check=True)


def build(a, temp, desktop=False):
    version = json.loads((ANDROID.parent/("version-builder.json" if desktop else "version-pc.json")).read_text(encoding="utf-8"))
    manifest = (ANDROID/"AndroidManifest.xml").read_text(encoding="utf-8")
    manifest = manifest.replace(APP+".logs", MOBILE+".logs")
    manifest = manifest.replace("Runner Recompiled", "RunnerBuilder "+version["versionName"]+(" Preview" if a.preview else ""))
    manifest = manifest.replace('android:debuggable="true"', 'android:debuggable="false"')
    manifest = manifest.replace('android:minSdkVersion="26"', 'android:minSdkVersion="29"')
    manifest = manifest.replace("<application ", """
    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES"/>
    <uses-permission android:name="android.permission.UPDATE_PACKAGES_WITHOUT_USER_ACTION"/>
    <application """).replace("</application>", """
    <receiver android:name=".UpdateReceiver" android:exported="false"/>
    </application>""")
    game = manifest.index('android:name=".PcGameActivity"')
    end = manifest.index("/>", game)
    manifest = manifest[:game]+manifest[game:end].replace('exported="true"', 'exported="false"')+manifest[end:]
    if desktop:
        manifest = (ANDROID/"AndroidManifest.xml").read_text(encoding="utf-8").replace(
            'android:debuggable="true"', 'android:debuggable="false"').replace(
            'android:minSdkVersion="26"', 'android:minSdkVersion="29"')
    xml = temp/"AndroidManifest.xml"
    xml.write_text(manifest, encoding="utf-8")
    sources = []
    for path in (ANDROID/"src").rglob("*.java"):
        if not desktop and path.name in ("LogsProvider.java", "PcSetup.java"):
            src = path.read_text(encoding="utf-8")
            path = temp/path.name
            for suffix in (".logs", ".receive"):
                src = src.replace(APP+suffix, MOBILE+suffix)
            path.write_text(src, encoding="utf-8")
        sources.append(path)
    classes = temp/"classes"
    run(a.java, "-jar", a.ecj, "-8", "-proc:none", "-nowarn", "-encoding", "UTF-8",
        "-classpath", a.android_jar, "-d", classes, *sources)
    with zipfile.ZipFile(temp/"app.jar", "w") as jar:
        for path in classes.rglob("*.class"):
            jar.write(path, path.relative_to(classes).as_posix())
    run(a.java, "-cp", a.build_tools/"lib/d8.jar", "com.android.tools.r8.D8",
        "--min-api", "29", "--lib", a.android_jar, "--output", temp/"dex.zip", temp/"app.jar")
    aapt = a.build_tools/"aapt2"
    run(aapt, "compile", "--dir", ANDROID/"res", "-o", temp/"res.zip")
    run(aapt, "link", temp/"res.zip", "-I", a.android_jar, "--manifest", xml,
        "--min-sdk-version", "29", "--target-sdk-version", "35",
        "--version-code", str(version["versionCode"]), "--version-name", version["versionName"],
        "--rename-manifest-package", APP if desktop else MOBILE, "-o", temp/"base.apk", "-A", ANDROID/"assets")
    if desktop:
        sys.path.insert(0, str(ANDROID.parent/"pc/tools"))
        import apk_pack
        entries = apk_pack._entries(temp/"base.apk") + apk_pack._entries(temp/"dex.zip")
        entries += [e for e in apk_pack._entries(a.shell) if e[0].startswith("lib/") and not e[0].endswith("/libmepc.so")]
        a.desktop_shell_out.write_bytes(b"".join(apk_pack._write_zip(entries)))
        return
    if a.compiler_apk:
        sys.path.insert(0, str(ANDROID.parent/"packaging"))
        import bootstrap
        bootstrap.package(a, temp)
        return
    run(sys.executable, "-I", HERE/"package.py", "--tools", a.tools, "--ndk", a.ndk,
        "--shell", a.shell, "--base", temp/"base.apk", "--dex", temp/"dex.zip",
        "--key", a.key, "--out", a.out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    for option in ("ecj", "android-jar", "build-tools", "shell"):
        parser.add_argument("--"+option, type=Path, required=True)
    for option in ("tools", "ndk", "key", "out"):
        parser.add_argument("--"+option, type=Path)
    parser.add_argument("--desktop-only", action="store_true", help="Build just the Windows template without mobile signing keys")
    parser.add_argument("--desktop-shell-out", type=Path)
    parser.add_argument("--compiler-apk", type=Path, help="Reuse pinned public toolchain instead of local tools and NDK")
    parser.add_argument("--preview", action="store_true", help="Isolate CI builds from the signed release")
    args = parser.parse_args()
    if args.preview:
        MOBILE += ".preview"
        if not args.compiler_apk:
            parser.error("--preview needs --compiler-apk")
    if args.desktop_only and not args.desktop_shell_out:
        parser.error("--desktop-only needs --desktop-shell-out")
    if not args.desktop_only and not (args.key and args.out and (args.compiler_apk or (args.tools and args.ndk))):
        parser.error("mobile builds need --tools, --ndk, --key, --out")
    with zipfile.ZipFile(args.shell) as shell:
        dxvk = shell.read("lib/arm64-v8a/libdxvk_d3d9.so")
        if not all(marker in dxvk for marker in (b"graphics-profile.log", b"ME_PC_WARMUP", b"ME_PC_PROLOGUE", b"Draw stats ")):
            parser.error("Rebuild DXVK with the profile, warmup, prologue and draw patches")
        glue = shell.read("lib/arm64-v8a/libmepcjni.so")
        for method in ("nativeSwipe", "nativeFrames"):
            if ("Java_org_mirrorsedge_research_PcGameActivity_" + method).encode() not in glue:
                parser.error("Rebuild the Android JNI shell first (missing " + method + ")")
    if args.desktop_shell_out:
        with tempfile.TemporaryDirectory() as directory:
            build(args, Path(directory), desktop=True)
    if args.desktop_only:
        sys.exit(0)
    with tempfile.TemporaryDirectory() as directory:
        build(args, Path(directory))
