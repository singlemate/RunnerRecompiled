"""On-device compiler target selection for Android ARM64."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build_pc_runtime import android_cpu_target


class AndroidTargetTest(unittest.TestCase):
    def test_g57_phone(self):
        # Redmi Note 14 Pro 4G: atomics and lrcpc, no ilrcpc or flagm.
        self.assertEqual(android_cpu_target((1 << 8) | (1 << 15)), "armv8.2-a+rcpc")

    def test_newer_device(self):
        caps = (1 << 8) | (1 << 15) | (1 << 26) | (1 << 27)
        self.assertEqual(android_cpu_target(caps), "armv8.4-a")
        for bit in (15, 26, 27):
            self.assertNotEqual(android_cpu_target(caps & ~(1 << bit)), "armv8.4-a")

    def test_baseline(self):
        for caps in (0, 1 << 15, 1 << 8):
            self.assertEqual(android_cpu_target(caps), "armv8-a")
