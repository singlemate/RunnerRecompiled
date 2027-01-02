"""Prepare the relocatable runtime without changing LD_LIBRARY_PATH for child tools."""
from pathlib import Path
import shutil
import subprocess

app = Path("portable")
lib = app/"lib"
binary = app/"bin"
binary.mkdir()
credits = app/"licenses"
credits.mkdir()
shutil.copytree("/usr/lib/python3.11", lib/"python3.11", ignore=shutil.ignore_patterns(
    "__pycache__", "*.pyc", "EXTERNALLY-MANAGED", "sitecustomize.py", "config-3.11-*"))
shutil.copy2("/usr/bin/python3.11", binary)
system = Path("/usr/lib/x86_64-linux-gnu")
packages = {"python3.11", "libllvm15"}
for name in """libLLVM-15.so.1 libedit.so.2 libz3.so.4 libxml2.so.2 libtinfo.so.6 libbsd.so.0 libmd.so.0
libb2.so.1 libmd4c.so.0 libdouble-conversion.so.3 libproxy.so.1 libxcb-icccm.so.4 libxcb-image.so.0
libexpat.so.1 libxcb-xfixes.so.0 libnsl.so.2 libreadline.so.8 libtirpc.so.3 libxcb-render.so.0 libxcb-shape.so.0 libxcb-sync.so.1 libxcb-randr.so.0 libxcb-shm.so.0 libxcb-glx.so.0
libxcb-keysyms.so.1 libxcb-render-util.so.0 libxcb-util.so.1 libxcb-xkb.so.1 libxkbcommon-x11.so.0
libpcre2-16.so.0 libffi.so.8 libgomp.so.1 libsqlite3.so.0 libssl.so.3 libcrypto.so.3""".split():
    src = system/name
    shutil.copy2(src, lib/name)
    owner = subprocess.check_output(["dpkg-query","-S","*/"+src.resolve().name],text=True).split(":")[0]
    packages.add(owner)
for pkg in sorted(packages):
    shutil.copyfile(Path("/usr/share/doc")/pkg/"copyright", credits/(pkg+".copyright"))
for path, rpath in [(app/"RunnerBuilder", "$ORIGIN/lib"), (binary/"python3.11", "$ORIGIN/../lib")]:
    subprocess.run(["patchelf","--force-rpath","--set-rpath",rpath,str(path)],check=True)

# The shared compiler sources must stay byte-identical across all hosts.
# Resolve LLVM in the private Python distribution, without changing system Python.
with (lib/"python3.11/ctypes/util.py").open("a") as helper:
    helper.write("""
# RunnerBuilder portable Python uses the LLVM distributed with this executable.
_system_find_library = find_library
def find_library(name):
    if name == "LLVM":
        import sys
        return os.path.join(sys.prefix, "lib", "libLLVM-15.so.1")
    return _system_find_library(name)
""")
