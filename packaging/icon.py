"""Use the largest PNG in the project's Windows icon."""
from pathlib import Path
import struct

ico = Path("pc/tools/builder-gui/runner.ico").read_bytes()
count = struct.unpack_from("<H", ico, 4)[0]
size, offset = struct.unpack_from("<II", ico, 6 + (count - 1) * 16 + 8)
png = ico[offset:offset + size]
assert png.startswith(b"\x89PNG") and struct.unpack_from(">II", png, 16) == (256, 256)
Path("runner.png").write_bytes(png)
