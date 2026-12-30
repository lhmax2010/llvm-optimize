"""Build L6 using the product-equivalent task 240 local stages and gates."""
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

from gate_status import CorrectnessGate, product_gate_line, worker
from shared import load, old, phases, prior, run, save, sha, t240, work

evidence=phases[244]
source=work/"llvm-source"
training=work/"training"
previous=t240.parent/"report/tools/bolt/results/task240"
sys.path.insert(0,str(t240))

def receipt(name,data):
    save(evidence/name,data)

def initialize():
    if not (t240/"source-ready").is_file():
        raise ValueError("The pinned LLVM source receipt is absent")
    if not source.exists():
        shutil.copytree(t240/"llvm-source",source,symlinks=True,copy_function=shutil.copy2,
                        ignore=lambda directory,names: {name for name in names if name.startswith("build-")}
                        if Path(directory)==t240/"llvm-source" else set())
    reference=source/"build-pgo/experiment-reference-compdb.json"
    if not reference.exists():
        reference.parent.mkdir(parents=True,exist_ok=True)
        frozen=old/"preserved/product-g4-compdb.json"
        proof=load(prior/"preserved.json")["product-g4-compdb.json"]
        if sha(frozen)!=proof["sha256"]:
            raise ValueError("The frozen product compile database has changed")
        shutil.copy2(frozen,reference)
    training.mkdir(exist_ok=True)
    for name in ("D-training-original.json","instrumentation-runtime-ready","instrumentation-support"):
        link=work/name
        if not link.exists():
            link.symlink_to(t240/name)
    for name in ("projects","sysroot-ready","kernel-headers-ready"):
        link=training/name
        if not link.exists():
            link.symlink_to(t240/"train"/name)

def plan_inputs():
    original=load(previous/"training-plan.json")
    extra=load(evidence/"additional-training.json")
    held=load(evidence/"heldout-inputs.json")
    if len(original)!=38 or not 6<=len(extra)<=30 or len(held)<2 or any(len(x)<10 for x in held.values()):
        raise ValueError("E6 training or holdout count differs from the agreed corpus")
    held_hash={r["source_sha256"] for rows in held.values() for r in rows}
    if any(row["source_sha256"] in held_hash for row in extra):
        raise ValueError("E6 training and holdout source digests overlap")
    for row in original+extra:
        if sha(row["path"])!=row["sha256"]:
            raise ValueError(f"Training input changed: {row['name']}")
    rows=original+extra
    if len({x["name"] for x in rows})!=len(rows):
        raise ValueError("Training identifiers collide")
    receipt("L6-training-plan.json",rows)
    return rows

def load_driver():
    import prepare
    prepare.work=work
    prepare.source=source
    prepare.evidence=evidence
    prepare.receipt=receipt
    import llvm_stage
    import e6_training_runtime as flow
    base_command=llvm_stage.command

    def checked_command(build,label,*args,**kwargs):
        try:
            return base_command(build,label,*args,**kwargs)
        except sp.CalledProcessError:
            log=work/f"{build.name}-{label}.log"
            if log.is_file():
                denial=next((line for line in log.read_text(errors="replace").splitlines()
                             if product_gate_line(label,line)),None)
                if denial:
                    raise CorrectnessGate(denial) from None
            raise

    llvm_stage.command=flow.command=checked_command
    flow.dw=training
    flow.pgo=source/"build-l6"
    return flow

def handoff(rows,flow):
    g1=load(evidence/"G1.json")
    if g1["status"]!="PASS" or sha(flow.ir/"bin/clang-22")!=g1["compiler_sha256"]:
        raise ValueError("The G1 compiler does not match its receipt")
    if load(evidence/"G1-G4-flags.json")["status"]!="PASS":
        raise ValueError("The G1 code-generation flags did not pass")
    rec=load(evidence/"G2-G3.json")
    if [(r["input"],r["input_sha256"]) for r in rec["training"]]!=[(x["name"],x["sha256"]) for x in rows]:
        raise ValueError("G2 input identities differ from the E6 training plan")
    data=training/"E3-clang.profdata"
    info={"bytes":data.stat().st_size,"sha256":sha(data)}
    if rec["smoke_in_merge"] or rec["profdata"]!=info or any(r["returncode"] or not r["profiles"] for r in rec["training"]):
        raise CorrectnessGate("G3 merged input set is invalid")
    return {"g1_compiler_sha256":g1["compiler_sha256"],"training_count":len(rows),"profdata":info}

def qualify(flow,label):
    # The paired manifest has already been validated by G6's pgo-prepare.
    from ablation import accelerator_checks, guarded_rewrite, options
    import e5
    fdata=training/"E3-clang.fdata"
    proof=load(evidence/"G6.json")
    if sha(fdata)!=proof["fdata"]["sha256"]:
        raise CorrectnessGate("G6 fdata changed before BOLT")
    e5.exp=work/"L6"
    e5.exp.mkdir(exist_ok=True)
    e5.evidence=evidence
    e5.save=receipt
    opts=options(label)
    binary,row=guarded_rewrite(opts,"L6",flow.pgo/"experiment-clang-relocs",fdata)
    accelerator_checks(binary,"L6",evidence)
    from audit247 import runtime
    runtime(flow,binary,evidence)
    baseline=old/"preserved/L3-clang"
    import re
    needed=lambda path: set(re.findall(r"\(NEEDED\).*?\[([^\]]+)\]",
                                       run("readelf","-dW",path,text=True,capture_output=True).stdout))
    if needed(binary)!=needed(baseline):
        raise CorrectnessGate("L6 introduced or removed a Clang runtime library dependency")
    receipt("L6-compiler.json",{"path":str(binary.relative_to(work)),"bytes":row["bytes"],
          "sha256":row["elf_sha256"],"options":opts,"bolt_policy":label,"stale":row["counts"],
          "needed":sorted(needed(binary))})
    for path in (e5.exp/"L6.prestrip",e5.exp/"L6-legacy.accel",e5.exp/"L6-fixed.accel"):
        try:
            path.unlink(missing_ok=True)
        except OSError as error:
            print(f"Cleanup warning: {error}",flush=True)

def main():
    mode,label,njobs=sys.argv[1:]
    initialize()
    flow=load_driver()
    rows=plan_inputs() if mode!="g1" else []
    flow.pgo_handoff=lambda:handoff(rows,flow)
    try:
        if mode=="g1":
            flow.build_ir(int(njobs))
        elif mode=="g2-g3":
            flow.prepare_sysroots()
            flow.capture_profile(rows)
        elif mode=="g4-g5":
            flow.build_pgo(int(njobs))
            from audit247 import ninja_proof
            ninja_proof(evidence)
            flow.command(flow.pgo,"runtime-targets","ninja","-j",njobs,"clang_rt.profile-x86_64","clang_rt.builtins-x86_64","omp")
        elif mode=="g6-g7":
            flow.qualify=lambda *_:qualify(flow,label)
            flow.capture_bolt(rows)
        else:
            raise ValueError(f"Unknown E6 stage: {mode}")
    except sp.CalledProcessError as error:
        candidates=sorted(work.glob("build-*.log"),key=lambda path:path.stat().st_mtime,reverse=True)
        if candidates:
            text=candidates[0].read_text(errors="replace").splitlines()
            failure=next((line for line in text if "error:" in line.lower()),str(error))
            receipt(f"{mode}-first-error.json",{"file":str(candidates[0]),"first_error":failure,"tail":text[-80:]})
            raise RuntimeError(failure) from error
        raise

if __name__=="__main__":
    sys.exit(worker(main))
