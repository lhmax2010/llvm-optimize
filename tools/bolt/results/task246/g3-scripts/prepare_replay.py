"""Prepare exact-source generated headers and the archived G4 bootstrap driver."""
import gzip
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
from acquire import WORK, DATA, OUT, fetch, unpack, digest, write_json

ROOT=WORK.parent
PACKAGES="https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261214.053025/repos/standard/packages/"
HERE=DATA/"replay"
SOURCE=ROOT/"archive/task240/local/llvm-source"
SYSROOT=ROOT/"archive/task240/local/root"
G4=ROOT/"archive/task228/local/D"
CANONICAL="/home/abuild/rpmbuild/BUILD/llvm-22.1.8"
PREFIX="usr/lib64/gcc/x86_64-tizen-linux-gnu/14.2.0/include/c++"

def main():
    package_root=HERE/"release-generated"
    driver_root=HERE/"g4-bootstrap"
    for dst in (package_root,driver_root):
        dst.mkdir(parents=True,exist_ok=True)
    with gzip.open(DATA/"R/primary.xml.gz") as stream:
        for entry in ET.parse(stream).getroot():
            if (entry.findtext("{*}name") in ("llvm-devel","clang-devel")
                    and entry.findtext("{*}arch")=="x86_64"):
                relative=entry.find("{*}location").get("href")
                download=fetch(PACKAGES+relative,HERE/"rpms"/Path(relative).name, entry.findtext("{*}checksum"))
                unpack(download,package_root)
    clang=G4/"rpms/clang-22.1.8-3.1.x86_64.rpm"
    unpack(clang,driver_root)
    expected=json.loads((G4/"compiler.json").read_text())["sha256"]
    if digest(driver_root/"usr/bin/clang-22")!=expected:
        raise ValueError("Archived G4 driver differs from recorded executable")
    src_profile=ROOT/"archive/keep-196/profiles/D-clang.profdata"
    if digest(src_profile)!="0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b":
        raise ValueError("D profdata identity differs")
    gen=HERE/"build-pgo"
    for sub in ("include","tools/clang/include","pgo-profiles","artifacts"):
        (gen/sub).mkdir(parents=True,exist_ok=True)
    shutil.copytree(package_root/"usr/include/llvm",gen/"include/llvm",symlinks=False,dirs_exist_ok=True)
    if (package_root/"usr/include/llvm-c").is_dir():
        shutil.copytree(package_root/"usr/include/llvm-c",gen/"include/llvm-c",symlinks=False,dirs_exist_ok=True)
    for header in ("clang","clang-tidy","clang-tools-extra"):
        if (package_root/f"usr/include/{header}").is_dir():
            shutil.copytree(package_root/f"usr/include/{header}",gen/f"tools/clang/include/{header}",symlinks=False,dirs_exist_ok=True)
    shutil.copyfile(src_profile,gen/"pgo-profiles/clang.profdata")
    if not (SOURCE/"llvm/lib/CodeGen/SelectionDAG/SelectionDAGISel.cpp").is_file():
        raise ValueError("Archived source unavailable")
    write_json("replay-inputs.json",{"driver":"Clang 22.1.8-3.1 from our archived G4 thread",
        "driver_sha256":expected,"profile_sha256":digest(src_profile),
        "source":str(SOURCE.relative_to(ROOT)),"base_runtime":str(SYSROOT.relative_to(ROOT)),
        "build_namespace":CANONICAL+"/build-pgo","driver_config":"R build root /usr/bin/clang.cfg",
        "generated_headers":"Matching LLVM-revision R llvm-devel/clang-devel packages; private build-only headers may be missing",
        "historical_archive":"archive/task228/local/D/actual-g4-plan.json","historical_argv_sha256":digest(G4/"actual-g4-plan.json"),
        "qualification":"Exact archived argv and compiler, regenerated/include install substitution. Isolated cross-header comparison. The public R/S2 worker bootstrap releases differ.", "header_bind":PREFIX})
if __name__=="__main__":
    main()
