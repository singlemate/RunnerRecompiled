"""Create the mobile variant without changing desktop shell identifiers."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ANDROID = HERE.parent
APP = "org.mirrorsedge.research"
MOBILE = APP + ".mobile"


def run(*args):
    subprocess.run(args, check=True)


def build(a, temp):
    version = json.loads((ANDROID.parent/"version-pc.json").read_text())
    manifest = (ANDROID/"AndroidManifest.xml").read_text(encoding="utf-8")
    manifest = manifest.replace(APP+".logs", MOBILE+".logs")
    manifest = manifest.replace("Mirror's Edge (PC)", "RunnerBuilder "+version["versionName"])
    manifest = manifest.replace('android:debuggable="true"', 'android:debuggable="false"')
    manifest = manifest.replace('android:minSdkVersion="26"', 'android:minSdkVersion="29"')
    game = manifest.index('android:name=".PcGameActivity"')
    end = manifest.index("/>", game)
    manifest = manifest[:game]+manifest[game:end].replace('exported="true"', 'exported="false"')+manifest[end:]
    xml = temp/"AndroidManifest.xml"
    xml.write_text(manifest, encoding="utf-8")
    sources = []
    for path in (ANDROID/"src").rglob("*.java"):
        if path.name in ("LogsProvider.java", "PcSetup.java"):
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
        "--min-api", "26", "--lib", a.android_jar, "--output", temp/"dex.zip", temp/"app.jar")
    aapt = a.build_tools/"aapt2"
    run(aapt, "compile", "--dir", ANDROID/"res", "-o", temp/"res.zip")
    run(aapt, "link", temp/"res.zip", "-I", a.android_jar, "--manifest", xml,
        "--min-sdk-version", "29", "--target-sdk-version", "35",
        "--version-code", str(version["versionCode"]), "--version-name", version["versionName"],
        "--rename-manifest-package", MOBILE, "-o", temp/"base.apk", "-A", ANDROID/"assets")
    run(sys.executable, "-I", HERE/"package.py", "--tools", a.tools, "--ndk", a.ndk,
        "--shell", a.shell, "--base", temp/"base.apk", "--dex", temp/"dex.zip",
        "--key", a.key, "--out", a.out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    for option in ("ecj", "android-jar", "build-tools", "tools", "ndk", "shell", "key", "out"):
        parser.add_argument("--"+option, type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        build(args, Path(directory))
