"""Pack or restore an already signed public APK using the pinned compiler APK as a base."""
import argparse
import gzip
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

BASE = "RunnerBuilder-0.5.3.apk"
SHA256 = "2b5043a00f15e15ecfe50362929eae094196fca7170a2dd6a1493671464280c7"
HERE = Path(__file__).resolve().parent


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["pack", "restore"])
    parser.add_argument("base", type=Path)
    parser.add_argument("apk", type=Path)
    args = parser.parse_args()
    if digest(args.base) != SHA256:
        raise ValueError("Wrong base APK")
    patch = HERE / (args.apk.stem + ".patch.gz")
    checksum = HERE / (args.apk.name + ".sha256")
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / BASE
        shutil.copyfile(args.base, source)
        if args.action == "pack":
            if args.apk.name == BASE:
                raise ValueError("Expected a newer APK")
            shutil.copyfile(args.apk, Path(work) / args.apk.name)
            diff = subprocess.run(["git", "diff", "--no-index", "--binary", "--", BASE, args.apk.name],
                                  cwd=work, stdout=subprocess.PIPE)
            if diff.returncode != 1 or b"GIT binary patch" not in diff.stdout:
                raise ValueError("Expected a Git binary patch")
            # Only keep the forward delta. Apply in place in the isolated work directory.
            data = diff.stdout.split(b"\n\n", 1)[0] + b"\n\n"
            data = data.replace(b"b/" + args.apk.name.encode(), b"b/" + BASE.encode(), 1)
            expected = digest(args.apk)
        else:
            data = gzip.decompress(patch.read_bytes())
            expected = checksum.read_text("ascii").strip()
        subprocess.run(["git", "apply", "--no-index", "-"], cwd=work, input=data, check=True)
        if digest(source) != expected:
            raise ValueError("Signed package SHA-256 mismatch")
        if args.action == "pack":
            patch.write_bytes(gzip.compress(data, mtime=0))
            checksum.write_text(expected + "\n", encoding="ascii", newline="\n")
        else:
            shutil.copyfile(source, args.apk)
        print(expected, args.apk.name)


if __name__ == "__main__":
    main()
