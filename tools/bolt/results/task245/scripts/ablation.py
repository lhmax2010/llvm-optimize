"""Replay one BOLT option combination on the same stored input."""
import re
import sys
from shared import load, old, phases, prior, run, save, sha, work
from timing import bench, install, rows_for, setup

import e5

def options(label):
    base=list(e5.helper.OPTIONS)
    if label in ("A","D"):
        base=[opt.replace("-reorder-functions=cdsort","-reorder-functions=hfsort+") for opt in base]
    if label in ("B","D"):
        base+=["-icf=1"]
    if label=="C":
        base+=["-use-gnu-stack"]
    return base

def rewrite(label):
    proofs=load(prior/"preserved.json")
    for name in ("L3-clang-with-relocs","E3-clang.fdata"):
        if not (old/"preserved"/name).is_file() or sha(old/"preserved"/name)!=proofs[name]["sha256"]:
            raise ValueError(f"Frozen input changed: {name}")
    evidence=phases[243]
    e5.exp=work/"ablation"
    e5.exp.mkdir(exist_ok=True)
    e5.evidence=evidence
    e5.save=lambda name,data: save(evidence/name,data)
    path,record=e5.rewrite(options(label),label)
    raw=(evidence/f"{label}-bolt.log").read_text()
    section_text=run("readelf","-SW",path,text=True,capture_output=True).stdout
    (evidence/f"{label}-sections.txt").write_text("\n".join(line.rstrip() for line in section_text.splitlines())+"\n")
    sections={}
    for line in section_text.splitlines():
        match=re.match(r"^\s*\[\s*\d+\]\s+(\.(?:text|bolt\.org\.[^\s]+))\s+\S+\s+[0-9a-fA-F]+\s+[0-9a-fA-F]+\s+([0-9a-fA-F]+)",line)
        if match:
            sections[match[1]]=int(match[2],16)
    icf=re.search(r"ICF folded (\d+) out of (\d+) functions",raw)
    save(evidence/f"{label}-compiler.json",{"path":str(path.relative_to(work)),"sha256":record["elf_sha256"],
         "bytes":record["bytes"],"sections":sections,"icf_count":int(icf[1]) if icf else 0,
         "old_text":next((line for line in raw.splitlines() if "--use-old-text failed" in line or
                         "using original .text for new code" in line),None),"options":options(label),
         "stale":record["counts"]})
    e5.accel_gate(path,label)
    # The stripped compiler and textual evidence are needed by later phases.
    for suffix in (".prestrip","-legacy.accel","-fixed.accel"):
        try:
            (e5.exp/(label+suffix)).unlink(missing_ok=True)
        except OSError as error:
            print(f"Cleanup warning: {error}",flush=True)

def objects(label):
    evidence=setup(243)
    proof=load(evidence/f"{label}-compiler.json")
    install(label,work/proof["path"],proof["sha256"])
    bench.verified("L3",bench.compilers["L3"])
    checked=[]
    for suite in ("chromium","tizen30"):
        for row in rows_for(suite):
            if sha(row["path"])!=row["sha256"]:
                raise ValueError(f"Input checksum mismatch: {suite}/{row['id']}")
            old=bench.compile_one(row,1,"L3",hash_output=True)["object_sha256"]
            new=bench.compile_one(row,1,label,hash_output=True)["object_sha256"]
            checked.append({"suite":suite,"input":row["id"],"L3":old,label:new})
            if old!=new:
                save(evidence/f"{label}-objects.json",{"status":"FAIL","tu":checked})
                raise ValueError(f"Object bytes differ for {label}, {suite}/{row['id']}")
    save(evidence/f"{label}-objects.json",{"status":"PASS","tu":checked,"count":len(checked)})

if __name__=="__main__":
    {"rewrite":rewrite,"objects":objects}[sys.argv[1]](sys.argv[2])
