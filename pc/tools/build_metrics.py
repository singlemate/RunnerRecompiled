"""Resource limits and phase timings shared by RunnerBuilder's isolated processes."""
import ctypes
import os
import time


def worker_count():
    cpus = min(61, os.cpu_count() or 1)  # Windows ProcessPoolExecutor limit.
    if os.name != "nt":
        return cpus

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                    ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                    ("remaining_fields", ctypes.c_uint64 * 5)]

    memory = MemoryStatus()
    memory.length = ctypes.sizeof(memory)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        return min(cpus, 4)
    # Reserve 2 GiB for foreground apps and allow 1 GiB per clang/lifter worker.
    return max(1, min(cpus, memory.available // (1 << 30) - 2))


class PhaseTimer:
    def __init__(self):
        self.phase = None
        self.started = time.monotonic()

    def start(self, phase):
        now = time.monotonic()
        if self.phase:
            print(f"[time] {self.phase}: {now - self.started:.2f} s", flush=True)
        self.phase = phase
        self.started = now
