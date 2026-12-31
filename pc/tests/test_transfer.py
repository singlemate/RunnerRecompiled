"""Transfer regression tests with synthetic files and scripted device replies."""
import io
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import device


class Peer:
    def __init__(self, replies):
        self.replies = io.BytesIO(replies)
        self.wire = bytearray()

    def recv(self, size):
        return self.replies.read(size)

    def sendall(self, data):
        self.wire.extend(data)


class TransferTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sample"
        self.data = b"123456789"
        self.path.write_bytes(self.data)
        self.cache = sqlite3.connect(":memory:")
        self.addCleanup(self.cache.close)
        self.header = device.modified_utf8("Engine/sample") + struct.pack(">q", len(self.data))
        self.crc = struct.pack(">I", zlib.crc32(self.data))

    def transfer(self, version=b"RRX3", replies=b"\x01\x01\x01"):
        peer = Peer(replies)
        size = len(self.data)
        files = [(str(self.path), "Engine/sample", size)]
        device.transfer_files(peer, version, files, size, self.cache)
        self.assertEqual(peer.wire[:13], version + b"T" + struct.pack(">q", size))
        return peer.wire[13:]

    def test_equivalent_game_paths_reuse_crc(self):
        root = self.path.parent
        (root / "Engine").mkdir()
        self.path.rename(root / "Engine" / "sample")
        for path, replies, command in [
            (root, bytes([1, 1, 1]), b"S"),
            (root / "Engine" / "..", bytes([0, 1]), b"C"),
        ]:
            peer = Peer(replies)
            device.transfer_files(peer, b"RRX3", device.game_files(str(path)), len(self.data), self.cache)
            self.assertEqual(peer.wire[13:14], command)

    def test_stream_skip_and_same_size_change(self):
        with patch("builtins.open", wraps=open) as reads:
            self.assertEqual(self.transfer(), b"S" + self.header + self.data + self.crc + b"E")
            self.assertEqual(reads.call_count, 1)
            self.assertEqual(self.transfer(replies=b"\x00\x01"), b"C" + self.header + self.crc + b"E")
            self.assertEqual(reads.call_count, 1)
        other = self.path.with_suffix(".new")
        other.write_bytes(self.data[::-1])
        other.replace(self.path)
        self.assertEqual(self.transfer()[:1], b"S")

    def test_interrupted_file_is_not_cached(self):
        with self.assertRaises(ConnectionError):
            self.transfer(replies=b"\x01")
        self.assertEqual(self.transfer()[:1], b"S")

    def test_legacy_protocols(self):
        self.assertEqual(self.transfer(b"RRX2"), b"C" + self.header + self.crc + self.data + b"E")
        self.assertEqual(self.transfer(b"RRX1"), b"F" + self.header + self.data + b"E")


if __name__ == "__main__":
    unittest.main()
