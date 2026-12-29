"""Regenerate only the private TableGen headers needed by two measured TUs."""
import json
import re
import shlex
import shutil
import subprocess as sp
from pathlib import Path
from acquire import OUT, write_json, digest
from prepare_replay import G4, HERE, SYSROOT, CANONICAL
from probe import admit
from replay import launcher

def main():
    generated=HERE/"build-pgo"
    base=CANONICAL+"/build-pgo/"
    launch=launcher("R")
    bind=[]
    for name,path in (("llvm-tblgen",SYSROOT/"usr/bin/llvm-tblgen"),
                      ("clang-tblgen",HERE/"release-generated/usr/bin/clang-tblgen")):
        (generated/"bin").mkdir(exist_ok=True)
        (generated/"bin"/name).touch()
        bind.extend(("--ro-bind",path,base+"bin/"+name))
    rows=[]
    for line in (G4/"generator-topology.txt").read_text().splitlines():
        prefix=f"cd {base}lib/Target/ARM && "
        if not (line.startswith(prefix) and "bin/llvm-tblgen" in line or " -gen-clang-opencl-builtins " in line):
            continue
        words=shlex.split(line)
        if words[:1]!=["cd"] or words[2:3]!=["&&"]: continue
        cwd=words[1]
        args=words[3:]
        if "&&" in args: args=args[:args.index("&&")]
        output_arg=args[args.index("-o")+1]
        output=(generated/cwd.removeprefix(base)/output_arg) if not output_arg.startswith(base) else generated/output_arg.removeprefix(base)
        if not output.resolve().is_relative_to(generated) or not output.name.endswith(".inc"):
            raise ValueError("Unapproved generator output")
        output.parent.mkdir(parents=True,exist_ok=True)
        admit()
        sp.run([*launch[:-2],*bind,"--chdir",cwd,*args],check=True,timeout=150)
        rows.append({"cwd":cwd,"argv":args,"path":str(output.relative_to(generated)),"sha256":digest(output)})
    write_json("private-generated-headers.json",rows)
    history=generated/"artifacts/before-private-headers"
    history.mkdir(exist_ok=True)
    for file in (generated/"artifacts").glob("*.json"):
        row=json.loads(file.read_text())
        if row["exit"] and row["source"].rsplit("/",1)[-1] in ("ARMBaseInstrInfo.cpp","SemaLookup.cpp"):
            file.replace(history/file.name)
            log=file.with_suffix(".log")
            if log.is_file():
                log.replace(history/log.name)

if __name__=="__main__":
    main()
