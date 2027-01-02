"""Copy checked build artifacts to the maintainer's existing draft inside Actions."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from ship import REPO, ROOT, api, build_run, packages, prepare, require, staged_sizes


def stage():
    sha = os.environ["GITHUB_SHA"]
    run_id = build_run(sha, int(os.environ["BUILD_ID"]))
    endpoint = f"/releases/{int(os.environ['DRAFT_ID'])}"
    info = json.loads((ROOT/"version-builder.json").read_bytes())
    version = info["versionName"]
    tag = "builder-" + version

    def draft():
        item = api(endpoint)
        require(item["draft"] and item["tag_name"] == tag and item["target_commitish"] == sha
                and api("/commits/main")["sha"] == sha, "Expected current main and matching draft")
        return item

    draft()
    with tempfile.TemporaryDirectory() as work:
        source = Path(work)/"artifacts"
        out = Path(work)/"checked"
        out.mkdir()
        subprocess.run(["gh", "run", "download", str(run_id), "-R", REPO,
                        "--pattern", "test-*", "--dir", source], check=True)
        hashes = prepare(source, out, info)
        current = draft()
        existing = {a["name"] for a in current["assets"]}
        staged_sizes_subset = {k: v for k, v in hashes.items() if k in existing}
        staged_sizes(current, staged_sizes_subset)
        pending = [out/name for name in packages(version) if name not in existing]
        if pending:
            subprocess.run(["gh", "release", "upload", tag, "-R", REPO, *pending], check=True)
        staged_sizes(draft(), hashes)


if __name__ == "__main__":
    stage()
