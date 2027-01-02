"""Publish a verified build from the maintainer's checkout. Keys never go to Actions."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from check_release import ANDROID_CERT, ROOT, assets, digest, packages, update_identity
from publish import make_feed, metadata, sign_metadata
from readme import linux_packages
from release_notes import render_notes

REPO = "singlemate/RunnerRecompiled"
API = f"repos/{REPO}"
WORKFLOW = ".github/workflows/build-all.yml"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def api(path, method="GET", **fields):
    cmd = ["gh", "api", API + path, "--method", method, "-H", "X-GitHub-Api-Version: 2026-03-10"]
    if fields:
        cmd.extend(["--input", "-"])
    return json.loads(subprocess.check_output(cmd, input=json.dumps(fields).encode() if fields else None))


def build_run(sha, run_id):
    if not run_id:
        run = api("/actions/workflows/build-all.yml/dispatches", "POST", ref="main")
        run_id = int(run["workflow_run_id"])
        print(run["html_url"], flush=True)
        subprocess.run(["gh", "run", "watch", str(run_id), "-R", REPO, "--exit-status",
                        "--interval", "20"], check=True)
    run = api(f"/actions/runs/{run_id}")
    require(run["head_sha"] == sha and run["path"] == WORKFLOW
            and run["head_repository"]["full_name"] == REPO
            and run["event"] in ("push", "workflow_dispatch")
            and run["conclusion"] == "success", "Expected a successful build of this exact commit")
    return run_id


def manifest(files, hashes):
    return "".join(f"{hashes[n]}  {n}\n" for n in files)


def prepare(src, out, info):
    version = info["versionName"]
    hashes = {}
    files = packages(version)
    for name in files:
        paths = list(src.glob("test-*/" + name))
        require(len(paths) == 1 and not paths[0].is_symlink() and paths[0].is_file()
                and 0 < paths[0].stat().st_size <= 1024**3, f"Missing or invalid artifact: {name}")
        target = out / name
        shutil.copyfile(paths[0], target)
        hashes[name] = digest(target)
    sums = (src/"test-checksums"/"SHA256SUMS.txt").read_text(encoding="ascii")
    require(sums == manifest(files, hashes), "Build checksums mismatch")
    for platform in ("android", "windows"):
        data = metadata(out/assets(version)[platform], platform)
        require(data["buildId"] == update_identity.identity() and
                all(data[k] == info[k] for k in ("versionName", "versionCode")), "Build metadata mismatch")
    apk = out/assets(version)["android"]
    verify_pin(apk.name, hashes[apk.name])
    subprocess.run([sys.executable, "-I", ROOT/"android/builder/check_apk.py", apk], check=True)
    return hashes


def verify_pin(name, actual):
    expected = (ROOT/"packaging"/(name + ".sha256")).read_text(encoding="ascii").strip()
    require(actual == expected, "APK differs from the signed release input")


def verify_apk(apk, info):
    tools = Path(os.environ["RUNNER_BUILD_TOOLS"])
    java = Path(os.environ["JAVA_HOME"])/"bin"/"java" if "JAVA_HOME" in os.environ else "java"
    cert = subprocess.check_output([java, "-jar", tools/"lib/apksigner.jar", "verify",
                                    "--print-certs", apk], text=True)
    require("Signer #1 certificate SHA-256 digest: " + ANDROID_CERT in cert.splitlines(),
            "Wrong Android signing certificate")
    manifest = subprocess.check_output([tools/"aapt2", "dump", "badging", apk]).decode("utf-8")
    package = next((line for line in manifest.splitlines() if line.startswith("package:")), "")
    for key, value in (("name", "org.mirrorsedge.research.mobile"),
                       ("versionCode", info["versionCode"]), ("versionName", info["versionName"])):
        require(f" {key}='{value}'" in package, f"Unexpected Android {key}")
    subprocess.run([tools/"zipalign", "-c", "-P", "16", "4", apk], check=True)


def sign(out, hashes, info, channel, tag, sizes=None):
    pem = Path(os.environ["RUNNER_UPDATE_KEY"])
    version = info["versionName"]
    names = assets(version)
    # All desktop installers already contain this exact signed APK.
    verify_pin(names["android"], hashes[names["android"]])
    ssl = os.getenv("OPENSSL", "openssl")
    for platform, name in names.items():
        if sizes is None:
            make_feed(out/name, platform, channel, tag, pem, out, ssl, version)
        else:
            local = dict(info, buildId=update_identity.identity())
            sign_metadata(local, name, sizes[name], hashes[name], platform, channel, tag,
                          pem, out, ssl, version)
        feed = out/f"{platform}-{channel}.json"
        envelope = json.loads(feed.read_bytes())
        payload = base64.b64decode(envelope["data"])
        signature = out/"verify.sig"
        signature.write_bytes(base64.b64decode(envelope["signature"]))
        subprocess.run([ssl, "dgst", "-sha256", "-verify", ROOT/"updates/update-public.pem",
                        "-signature", signature], input=payload, check=True)
        item = json.loads(payload)
        require(item["sha256"] == hashes[name] and item["buildId"] == update_identity.identity()
                and item["versionCode"] == info["versionCode"], f"Wrong signed metadata: {name}")
        hashes[feed.name] = digest(feed)
    for name, files in [("SHA256SUMS.txt", packages(version)),
                        (f"SHA256SUMS-linux-{version}-1.txt", linux_packages(version))]:
        path = out/name
        path.write_bytes(manifest(files, hashes).encode("ascii"))
        hashes[name] = digest(path)


def missing(draft, hashes):
    require(draft["draft"], "Cannot modify an already published release")
    remaining = set(hashes)
    for asset in draft["assets"]:
        name = asset["name"]
        require(name in remaining and asset["state"] == "uploaded"
                and asset.get("digest") == "sha256:" + hashes[name], f"Conflicting draft asset: {name}")
        remaining.remove(name)
    return sorted(remaining)


def ensure_draft(info, sha, channel, run_id, notes, draft):
    tag = "builder-" + info["versionName"]
    preview = channel == "prerelease"
    if not draft:
        draft = api("/releases", "POST", tag_name=tag, target_commitish=sha, draft=True,
                    prerelease=preview, name=f"RunnerBuilder {info['versionName']} · {channel}",
                    body=notes + f"\n\n[Verified build](https://github.com/{REPO}/actions/runs/{run_id})")
    require(draft["draft"] and draft["target_commitish"] == sha and draft["tag_name"] == tag
            and draft["prerelease"] == preview, "Wrong draft revision or channel")
    return draft


def publish(out, hashes, info, sha, channel, run_id, notes, draft):
    tag = "builder-" + info["versionName"]
    preview = channel == "prerelease"
    draft = ensure_draft(info, sha, channel, run_id, notes, draft)
    endpoint = f"/releases/{draft['id']}"

    def check_target(r):
        require(r["tag_name"] == tag and r["target_commitish"] == sha
                and r["prerelease"] == preview, "Wrong draft revision or channel")
        return missing(r, hashes)

    names = check_target(draft)
    if names:
        subprocess.run(["gh", "release", "upload", tag, "-R", REPO,
                        *(out/n for n in names)], check=True)
    full = api(endpoint)
    require(not check_target(full), "Incomplete draft")
    require(api("/commits/main")["sha"] == sha, "Main changed during upload. Draft left unpublished.")
    body = render_notes(dict(full, draft=False))
    require("<!-- runner-downloads:start -->" in body, "Missing release downloads")
    result = api(endpoint, "PATCH", body=body, draft=False, make_latest="false" if preview else "true")
    require(not result["draft"], "Draft was not published")
    print(result["html_url"])


def preflight(sha, info, channel):
    require(api("/commits/main")["sha"] == sha, "Check out the current main commit first")
    version = info["versionName"]
    tag = "builder-" + version
    require(not any(r["ref"] == "refs/tags/" + tag for r in api("/git/matching-refs/tags/" + tag)),
            "Tag already exists. Increment the version before publishing")
    release = api("/releases/latest")
    previous = release["tag_name"].removeprefix("builder-")
    require(tuple(map(int, version.split("."))) > tuple(map(int, previous.split("."))),
            "Version must be newer than the stable release")
    feeds = api("/contents?ref=runner-updates")
    for entry in feeds:
        if entry["name"] not in {f"{p}-{channel}.json" for p in assets(version)}:
            continue
        data = api("/contents/" + entry["name"] + "?ref=runner-updates")
        envelope = json.loads(base64.b64decode(data["content"]))
        old = json.loads(base64.b64decode(envelope["data"]))
        require(info["versionCode"] > old["versionCode"], "Increment versionCode before publishing")
    pages = json.loads(subprocess.check_output(["gh", "api", "--paginate", "--slurp",
                                                API + "/releases?per_page=100"]))
    matches = [r for page in pages for r in page if r["tag_name"] == tag]
    require(not matches or (len(matches) == 1 and matches[0]["draft"]), "Release already exists")
    return matches[0] if matches else None


def read_checksums(folder, version):
    files = packages(version)
    sums = (folder/"SHA256SUMS.txt").read_bytes()
    hashes = {}
    for line in sums.decode("ascii").splitlines():
        value, _, name = line.partition("  ")
        require(name in files and re.fullmatch("[0-9a-f]{64}", value), "Unexpected checksum")
        hashes[name] = value
    require(set(hashes) == set(files) and sums == manifest(files, hashes).encode("ascii"),
            "Incomplete or repeated package checksum")
    verify_pin(assets(version)["android"], hashes[assets(version)["android"]])
    return hashes


def staged_sizes(draft, hashes):
    require(draft["draft"], "Expected an unpublished draft")
    sizes = {}
    for item in draft["assets"]:
        name = item["name"]
        if name not in hashes:
            continue  # publish() also checks any existing feeds and checksum files.
        require(name not in sizes and item["state"] == "uploaded"
                and item.get("digest") == "sha256:" + hashes[name]
                and 0 < item["size"] <= 1024**3, f"Invalid staged asset: {name}")
        sizes[name] = item["size"]
    require(sizes.keys() == hashes.keys(), "Incomplete staged packages")
    return sizes


def stage_packages(sha, run_id, draft, hashes):
    endpoint = f"/releases/{draft['id']}"
    if not set(hashes).issubset(a["name"] for a in draft["assets"]):
        job = api("/actions/workflows/stage.yml/dispatches", "POST", ref="main",
                  inputs=dict(build_id=str(run_id), draft_id=str(draft["id"])))
        print(job["html_url"], flush=True)
        subprocess.run(["gh", "run", "watch", str(job["workflow_run_id"]), "-R", REPO,
                        "--exit-status", "--interval", "10"], check=True)
    full = api(endpoint)
    require(full["target_commitish"] == sha and full["tag_name"] == draft["tag_name"]
            and full["prerelease"] == draft["prerelease"], "Draft changed during staging")
    return full, staged_sizes(full, hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", choices=["stable", "prerelease"])
    parser.add_argument("--run-id", type=int, help="Reuse a successful build of this exact commit")
    parser.add_argument("--notes", type=Path, help="UTF-8 Markdown release notes")
    parser.add_argument("--dry-run", action="store_true", help="Verify CI packages without signing or publishing")
    parser.add_argument("--full-local", action="store_true", help="Download and verify all binaries locally")
    args = parser.parse_args()
    if args.notes:
        args.notes = args.notes.resolve()
    os.chdir(ROOT)
    info = json.loads((ROOT/"version-builder.json").read_text(encoding="utf-8"))
    require(re.fullmatch(r"\d+\.\d+\.\d+", info["versionName"]), "Invalid release version")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    require(not subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"]),
            "Commit tracked changes before building")
    notes = args.notes.read_text(encoding="utf-8-sig") if args.notes else info["notes"]
    if args.full_local or args.dry_run:
        require(os.getenv("RUNNER_BUILD_TOOLS"), "Set RUNNER_BUILD_TOOLS to the Android build-tools directory")
    if not args.dry_run:
        require(os.getenv("RUNNER_UPDATE_KEY") and Path(os.environ["RUNNER_UPDATE_KEY"]).is_file(),
                "Set RUNNER_UPDATE_KEY to the local feed key path")
        preflight(sha, info, args.channel)
    run_id = build_run(sha, args.run_id)
    with tempfile.TemporaryDirectory() as work:
        src = Path(work)/"artifacts"
        out = Path(work)/"public"
        out.mkdir()
        sizes = None
        if args.full_local or args.dry_run:
            subprocess.run(["gh", "run", "download", str(run_id), "-R", REPO,
                            "--pattern", "test-*", "--dir", src], check=True)
            hashes = prepare(src, out, info)
            verify_apk(out/assets(info["versionName"])["android"], info)
            if args.dry_run:
                print("Verified 10 CI packages. No keys used or release created.")
                return
        else:
            subprocess.run(["gh", "run", "download", str(run_id), "-R", REPO,
                            "--name", "test-checksums", "--dir", src], check=True)
            hashes = read_checksums(src, info["versionName"])
            draft = ensure_draft(info, sha, args.channel, run_id, notes, preflight(sha, info, args.channel))
            draft, sizes = stage_packages(sha, run_id, draft, hashes)
        sign(out, hashes, info, args.channel, "builder-" + info["versionName"], sizes)
        current = preflight(sha, info, args.channel)
        if sizes is not None:
            require(current and current["id"] == draft["id"], "Staged draft changed")
        publish(out, hashes, info, sha, args.channel, run_id, notes, current)


if __name__ == "__main__":
    main()
