"""Check the exact D synthetic smoke argv against the new snapshot headers."""
from pathlib import Path

from prepare import receipt, run
from training import original, dw, prepare_sysroots, training_namespace, ir, cross_headers

prepare_sysroots()
row=original[0]
argv=row["d"]
c=argv.index("-c")
path=Path(argv[c+1])
include=cross_headers("armv7l")
args=["clang",next(x for x in argv if x.startswith("--target=")),"--sysroot=/experiment/sysroots/armv7l",
      "-resource-dir=/usr/lib64/clang/22",*include,"-std=c++17","-O2","-x","c++",
      "-c","/experiment/current-input","-o","/experiment/cross-preflight.o"]
run([*training_namespace(ir.name,path),*args])
(dw/"cross-preflight.o").unlink()
receipt("cross-preflight.json",{"status":"PASS","input":row["name"],"argv":args})
