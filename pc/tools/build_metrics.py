"""Resource limits and phase timings shared by RunnerBuilder's isolated processes."""
import ctypes
import os
import sys
import time


def worker_count():
    cpus = min(61, os.cpu_count() or 1)  # Windows ProcessPoolExecutor limit.
    if sys.platform == "linux":
        try:
            cpus = min(cpus, len(os.sched_getaffinity(0)))
            with open("/proc/meminfo") as info:
                available = next(int(line.split()[1]) for line in info if line.startswith("MemAvailable:"))
            return max(1, min(cpus, available // (1 << 20) - 2))
        except (OSError, StopIteration, ValueError):
            return min(cpus, 4)
    if sys.platform == "darwin":
        import subprocess
        try:
            ram = int(subprocess.check_output(["/usr/sbin/sysctl", "-n", "hw.memsize"]))
        except (OSError, ValueError, subprocess.CalledProcessError):
            return min(cpus, 4)
        return max(1, min(cpus, ram // (1 << 30) - 3))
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
