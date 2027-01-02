"""Desktop import of the same offline GOG release as GogInstaller.java."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
import ntpath
import platform
import sys

BASE = "setup_mirrors_edge_1.01_jpfix_(41238)"
PARTS = (
    (".exe", 1415808, "6d93d5708af603ba71f2c02b25f65879179808ed5849e0e696a83151b47eac3c"),
    ("-1.bin", 4293558782, "18d822ebd70d6bf8bc39e3806259e0c77e1ec6e5cd1cccc9705d30150a803f82"),
    ("-2.bin", 4294967294, "265e1fd9c9e71d02bd0915aef0ec86044fe28231cba5473fc1d0595b6f88031b"),
    ("-3.bin", 847316843, "d0d9e56a38c127ffc29fc0dc94fac751897ea44ade662eebf253d2885c24301b"),
)
OUTPUT = 11480445440
TOOL = "innoextract-windows-amd64.exe"
URL = "https://github.com/crazy-max/innoextract/releases/download/v1.14.0/" + TOOL
DIGEST = "55e81ef845bdfe5bf15117528b22a382d4eea35260bddd39f1f29d38e1559c37"


def ensure_tool(home, download):
    name, digest = TOOL, DIGEST
    if sys.platform == "linux":
        name = "innoextract-linux-amd64"
        digest = "342d46b2c445648b22f7fe53446454de0368cbccf7495c5dfb5720c6579dc2bb"
    elif sys.platform == "darwin":
        if platform.machine() != "arm64":
            tool = shutil.which("innoextract")
            if not tool:
                raise OSError("Install innoextract with Homebrew for Intel macOS")
            return Path(tool)
        name = "innoextract-darwin-arm64"
        digest = "bf713551f1a9c24129b48bf3d735faae34bf7f6dd7c674ffe44876cbba258b53"
    tools = Path(home) / "tools"
    tools.mkdir(parents=True, exist_ok=True)
    tool = tools / name
    if not tool.is_file() or hashlib.sha256(tool.read_bytes()).hexdigest() != digest:
        with tempfile.TemporaryDirectory(dir=tools) as temp:
            path = Path(temp) / name
            download(URL.removesuffix(TOOL) + name, str(path), "sha256", digest)
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise OSError("innoextract SHA-256")
            if sys.platform != "win32":
                path.chmod(0o755)
            path.replace(tool)
    return tool


def verify_game(game):
    count = size = 0
    for p in game.rglob("*"):
        if p.is_symlink() or (hasattr(p, "is_junction") and p.is_junction()):
            raise OSError("GOG 41238: " + p.name)
        if p.is_file():
            count += 1
            size += p.stat().st_size
    if count != 4237 or size != OUTPUT or not (game / "Binaries/MirrorsEdge.exe").is_file() or not (
            game / "TdGame/CookedPC").is_dir() or not (game / "Engine").is_dir():
        raise OSError(f"GOG 41238: {count}/4237, {size}/{OUTPUT} B")


def unpack_zip(archive, game, reserve):
    # Accept a game root or one enclosing folder, including ZIP64.
    with zipfile.ZipFile(archive) as z:
        entries = [(p, p.filename.replace("\\", "/").split("/")) for p in z.infolist() if not p.is_dir()]
        roots = [parts[:-2] for _, parts in entries if parts[-2:] == ["Binaries", "MirrorsEdge.exe"]]
        if len(roots) != 1:
            raise OSError("ZIP: Binaries/MirrorsEdge.exe")
        root = roots[0]
        files = []
        size = 0
        for info, parts in entries:
            if parts[:len(root)] != root:
                continue
            path = parts[len(root):]
            if not path or path[0] not in ("Binaries", "Engine", "TdGame"):
                continue
            if any(not s or s.endswith((".", " ")) or ":" in s or
                   getattr(ntpath, "isreserved", lambda _: False)(s) for s in path):
                raise OSError("ZIP: " + info.filename)
            size += info.file_size
            files.append((info, game.joinpath(*path)))
        if size + reserve + (1 << 30) > shutil.disk_usage(game).free:
            raise OSError(f"ZIP: {game} >= {(size + reserve + (2 << 30) - 1) >> 30} GiB")
        for info, dest in files:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)


@contextmanager
def source(folder, home, download, stage, reserve=0):
    root = Path(folder).absolute()
    if root.is_file() and root.suffix.lower() == ".zip":
        stage("GOG · ZIP")
        Path(home).mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="gog-zip-", dir=home) as tmp:
            try:
                unpack_zip(root, Path(tmp), reserve)
            except (zipfile.BadZipFile, RuntimeError) as e:
                raise OSError(f"ZIP: {e}") from e
            yield tmp
        return
    if (root / "Binaries/MirrorsEdge.exe").is_file() or not (root / (BASE + ".exe")).is_file():
        yield str(root)
        return
    for suffix, size, _ in PARTS:
        part = root / (BASE + suffix)
        if not part.is_file() or part.stat().st_size != size:
            raise OSError(f"GOG 41238: {part.name} ({size} B)")
    home = Path(home).absolute()
    home.mkdir(parents=True, exist_ok=True)
    required = sum(size for _, size, _ in PARTS) + OUTPUT + (1 << 30) + reserve
    if shutil.disk_usage(home).free < required:
        raise OSError(f"GOG 41238: {home} >= {(required + (1 << 30) - 1) >> 30} GiB")
    # Keep only verified snapshots in the extractor working directory.
    with tempfile.TemporaryDirectory(prefix="gog-41238-", dir=home) as tmp:
        inputs = Path(tmp)
        for i, (suffix, size, digest) in enumerate(PARTS, 1):
            stage(f"GOG 41238 · SHA-256 ({i}/4)")
            name = BASE + suffix
            h = hashlib.sha256()
            with (root / name).open("rb") as src, (inputs / name).open("xb") as dst:
                for block in iter(lambda: src.read(1 << 20), b""):
                    if dst.tell() + len(block) > size:
                        raise OSError("GOG 41238: " + name)
                    h.update(block)
                    dst.write(block)
            if h.hexdigest() != digest:
                raise OSError("GOG 41238 SHA-256: " + name)
        stage("GOG 41238 · innoextract")
        tool = ensure_tool(home, download)
        game = inputs / "game"
        subprocess.run([str(tool), "--extract", "--silent", "--exclude-temp", "--language", "en-US",
                        "--include", "Binaries", "--include", "Engine", "--include", "TdGame",
                        "--output-dir", str(game), str(inputs / (BASE + ".exe"))], cwd=inputs, check=True)
        verify_game(game)
        for suffix, _, _ in PARTS:
            (inputs / (BASE + suffix)).unlink()
        yield str(game)
