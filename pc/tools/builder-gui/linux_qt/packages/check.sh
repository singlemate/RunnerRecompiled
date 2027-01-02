#!/bin/bash
set -eu
base=$1
"$base/AppRun" --help >/dev/null
"$base/bin/python3.11" -I -B -c '
import sys, ssl, sqlite3, lzma, pathlib, ctypes, zlib, multiprocessing
base=pathlib.Path(sys.argv[1])
assert pathlib.Path(sys.prefix).resolve()==base.resolve(), sys.prefix
sys.path.insert(0,str(base/"pc/tools"))
import builder, device, x86cfg
assert pathlib.Path(x86cfg.llvm_library("/usr/bin")).samefile(base/"lib/libLLVM-15.so.1")
dec=x86cfg.LLVMDisasm("/usr/bin")
dec.bind(b"\x90",0)
assert dec.decode(0)[0]==1
print(sys.version, ssl.OPENSSL_VERSION, x86cfg.llvm_library("/usr/bin"))
' "$base"
QT_QPA_PLATFORM=offscreen timeout 3 "$base/AppRun" || test $? = 124
