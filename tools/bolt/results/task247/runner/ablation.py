"""Replay one BOLT option combination on the same stored input."""
import re
import sys
from shared import load, old, phases, prior, run, save, sha, work
from gate_status import CorrectnessGate, worker
from timing import bench, install, rows_for, setup

import e5

def options(label):
    base=list(e5.helper.OPTIONS)
    if label in ("A","D"):
        base=[opt.replace("-reorder-functions=cdsort","-reorder-functions=hfsort+") for opt in base]
    if label in ("B","D"):
        base+=["-icf=1"]
    if label=="E":
        base+=["-icf=safe"]
    if label=="C":
        base+=["-use-gnu-stack"]
    return base

def stack_headers(program_headers):
    lines=[line.strip() for line in program_headers.splitlines()
           if line.split()[:1]==["GNU_STACK"]]
    flags=["".join(line.split()[6:-1]) for line in lines]
    return {"headers":lines,"flags":flags,"pass":flags==["RW"]}


def stack_check(label, directory, paths):
    records={role:stack_headers(run("readelf","-lW",path,text=True,capture_output=True).stdout)
             for role,path in paths.items()}
    save(directory/f"{label}-stack.json",records)
    failed=[role for role,row in records.items() if not row["pass"]]
    if failed:
        raise CorrectnessGate(f"{label} PT_GNU_STACK gate requires one non-executable RW stack: "
                           + ", ".join(failed))
    print(f"{label} PT_GNU_STACK gate passed for {', '.join(records)}",flush=True)


def accelerator_checks(path,label,directory):
    stack_check(label,directory,{"clang":path})
    try:
        e5.accel_gate(path,label)
    except RuntimeError as error:
        proof=directory/f"{label}-phdr.json"
        if proof.is_file() and any(not row["rewrite"]["status"] and row["phdr"]["status"]==1
                                   and "ELF_PHDR_FAIL " in row["phdr"]["output"]
                                   and "Errno " not in row["phdr"]["output"]
                                   for row in load(proof)):
            raise CorrectnessGate(str(error)) from error
        raise
    stack_check(label,directory,{"clang":path,**{
        role:e5.exp/f"{label}-{role}.accel" for role in ("legacy","fixed")}})


def guarded_rewrite(opts,label,*inputs):
    try:
        return e5.rewrite(opts,label,*inputs)
    except e5.helper.GateError as error:
        raise CorrectnessGate(str(error)) from error
    except RuntimeError as error:
        log=e5.evidence/f"{label}-bolt.log"
        if "llvm-bolt failed" in str(error) and log.is_file():
            stale=next((line for line in log.read_text().splitlines()
                        if re.search(r"BOLT-ERROR: .*stale.*threshold",line,re.I)),None)
            if stale:
                raise CorrectnessGate(stale) from error
        raise


def rewrite(label):
    proofs=load(prior/"preserved.json")
    for name in ("L3-clang-with-relocs","E3-clang.fdata"):
        if not (old/"preserved"/name).is_file() or sha(old/"preserved"/name)!=proofs[name]["sha256"]:
            raise CorrectnessGate(f"Frozen input identity differs: {name}")
    evidence=phases[243]
    e5.exp=work/"ablation"
    e5.exp.mkdir(exist_ok=True)
    e5.evidence=evidence
    e5.save=lambda name,data: save(evidence/name,data)
    path,record=guarded_rewrite(options(label),label)
    raw=(evidence/f"{label}-bolt.log").read_text()
    section_text=run("readelf","-SW",path,text=True,capture_output=True).stdout
    (evidence/f"{label}-sections.txt").write_text("\n".join(line.rstrip() for line in section_text.splitlines())+"\n")
    sections={}
    for line in section_text.splitlines():
        match=re.match(r"^\s*\[\s*\d+\]\s+(\.[^\s]+)\s+\S+\s+[0-9a-fA-F]+\s+[0-9a-fA-F]+\s+([0-9a-fA-F]+)",line)
        if match:
            sections[match[1]]=int(match[2],16)
    icf=re.search(r"ICF folded (\d+) out of (\d+) functions",raw)
    originals={"prestrip_sha256":sha(e5.exp/"E.prestrip")} if label=="E" else {}
    save(evidence/f"{label}-compiler.json",{"path":str(path.relative_to(work)),"sha256":record["elf_sha256"],
         "bytes":record["bytes"],"sections":sections,"icf_count":int(icf[1]) if icf else 0,
         "old_text":next((line for line in raw.splitlines() if "--use-old-text failed" in line or
                         "using original .text for new code" in line),None),"options":options(label),
         "stale":record["counts"],**originals})
    accelerator_checks(path,label,evidence)
    # The stripped compiler and textual evidence are needed by later phases.
    suffixes=("-legacy.accel","-fixed.accel") if label=="E" else (".prestrip","-legacy.accel","-fixed.accel")
    for suffix in suffixes:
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
                raise CorrectnessGate(f"Input checksum mismatch: {suite}/{row['id']}")
            old=bench.compile_one(row,1,"L3",hash_output=True)["object_sha256"]
            new=bench.compile_one(row,1,label,hash_output=True)["object_sha256"]
            checked.append({"suite":suite,"input":row["id"],"L3":old,label:new})
            if old!=new:
                save(evidence/f"{label}-objects.json",{"status":"FAIL","tu":checked})
                raise CorrectnessGate(f"Object bytes differ for {label}, {suite}/{row['id']}")
    save(evidence/f"{label}-objects.json",{"status":"PASS","tu":checked,"count":len(checked)})

if __name__=="__main__":
    sys.exit(worker({"rewrite":rewrite,"objects":objects}[sys.argv[1]],sys.argv[2]))
