"""Reuse task 240's build and training gates for L4 and L5."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from common import evidence, keep, old, prior, read, save, sha, work

sys.path.insert(0, str(old))
import prepare as base

# The snapshot, scripts and source come from task 240. All writes go to 241.
source = work / "llvm-source"
base.work = work
base.source = source
base.evidence = evidence
base.receipt = save

import llvm_stage as build

run_build = build.command


def build_with_diagnostics(directory, label, *argv, output=None):
    log = work / f"{directory.name}-{label}.log"
    try:
        return run_build(directory, label, *argv, output=output)
    except subprocess.CalledProcessError as error:
        if log.is_file():
            try:
                lines = log.read_text(errors="replace").splitlines()
                first_error = next((line for line in lines if "error:" in line.lower()), "")
                save(f"{directory.name}-{label}-failure.json", {
                    "argv": list(map(str, argv)), "returncode": error.returncode,
                    "log": str(log), "sha256": sha(log),
                    "first_error": first_error, "tail": lines[-80:],
                })
            except OSError as archive_error:
                print(f"Diagnostic archive warning: {archive_error}", file=sys.stderr, flush=True)
            else:
                raise RuntimeError(f"{directory.name}/{label}: {first_error or lines[-1:] or error}") from error
        raise


build.command = build_with_diagnostics
import training as flow


def initialize():
    if not source.exists():
        if not (old/"source-ready").is_file():
            raise ValueError("Missing verified LLVM source receipt")
        roots = {"build-pgo","build-l3","build-g1"}
        shutil.copytree(old/"llvm-source",source,symlinks=True,copy_function=os.link,
                        ignore=lambda directory,names: roots if Path(directory)==old/"llvm-source" else set())
    ref=source/"build-pgo/experiment-reference-compdb.json"
    if not ref.exists():
        ref.parent.mkdir(parents=True,exist_ok=True)
        os.link(keep/"product-g4-compdb.json",ref)
    for filename in ("instrumentation-runtime-ready","instrumentation-support","D-training-original.json"):
        dest=work/filename
        if not dest.exists():
            dest.symlink_to(old/filename)


def set_training_paths(label):
    flow.dw=work/"training"/label
    flow.pgo=source/f"build-{label.lower()}"
    flow.receipt=lambda name,data: save(f"{label}-{name}",data)
    flow.dw.mkdir(parents=True,exist_ok=True)
    for filename in ("projects","sysroot-ready","kernel-headers-ready"):
        dest=flow.dw/filename
        if not dest.exists():
            dest.symlink_to(old/"train"/filename)


def inputs(label):
    baseline=read(prior,"training-plan.json")[:23]
    selected=read(evidence,"L4-chromium-inputs.json")
    held=read(old.parents[1]/"task237/local","chromium-inputs.json")
    if len(baseline)!=23 or len(selected)!=40 or {row["source"] for row in held}&{row["source"] for row in selected}:
        raise ValueError("Unexpected L4 training corpus or holdout overlap")
    rows=list(baseline)
    if label=="L5":
        rows.extend({**row,"name":row["name"]+"-weight-copy-2"} for row in baseline)
    mappings={
        "--warning-suppression-mappings=../build/config/warning_suppression.txt":
        "--warning-suppression-mappings=/experiment/warning_suppression.txt",
        "--sysroot=../../../../../../":"--sysroot=/",
    }
    for row in selected:
        rows.append({"name":row["id"],"path":row["path"],"sha256":row["sha256"],
                     "flags":[mappings.get(flag,flag) for flag in row["flags"]]
                             +["-x","c++-cpp-output","-fintegrated-cc1"]})
    expected=63 if label=="L4" else 86
    if len(rows)!=expected or any(sha(row["path"])!=row["sha256"] for row in rows):
        raise ValueError(f"{label} trained input identity mismatch")
    save(f"{label}-training-plan.json",rows)
    return rows


def handoff(label, rows):
    recorded=read(evidence,f"{label}-G2-G3.json")
    expected=[(row["name"],row["sha256"]) for row in rows]
    if [(row["input"],row["input_sha256"]) for row in recorded["training"]]!=expected:
        raise ValueError(f"{label} G3 training handoff disagrees with planned weights")
    if recorded["smoke_in_merge"] or any(r["returncode"] or not r["profiles"] for r in recorded["training"]):
        raise ValueError(f"{label} G3 training did not complete correctly")
    raw=flow.dw/"E3-clang.profdata"
    actual={"bytes":raw.stat().st_size,"sha256":sha(raw)}
    if actual!=recorded["profdata"]:
        raise ValueError(f"{label} G3 profdata SHA256 changed")
    g1=read(evidence,"G1.json")
    return {"g1_compiler_sha256":g1["compiler_sha256"],
            "g2_g3_receipt_sha256":sha(evidence/f"{label}-G2-G3.json"),
            "training_count":len(rows), "chromium_inputs":40, "historical_inputs":len(rows)-40,
            "profdata":{"path":str(raw.relative_to(work)),**actual}}


def use_g1(label):
    compiler=source/"build-g1/bin/clang-22"
    proof=read(evidence,"G1.json")
    flags=read(evidence,"G1-G4-flags.json")
    if sha(compiler)!=proof["compiler_sha256"] or proof["status"]!="PASS" or flags["status"]!="PASS":
        raise ValueError(f"{label} cannot reuse the matched G1")
    save(f"{label}-G1.json",{"status":"PASS","reuse":True,"compiler_sha256":sha(compiler),
                            "flags_sha256":sha(evidence/"G1-G4-flags.json")})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("label",choices=["L4","L5","common"])
    parser.add_argument("step",choices=["g1","g2-g3","g4-g5","g6-g7","e5"])
    parser.add_argument("--jobs",type=int,default=6)
    args=parser.parse_args()
    initialize()
    if args.step=="g1":
        flow.receipt=save
        flow.build_ir(args.jobs)
        return
    label=args.label
    set_training_paths(label)
    rows=inputs(label)
    flow.pgo_handoff=lambda:handoff(label,rows)
    if args.step=="g2-g3":
        use_g1(label)
        flow.prepare_sysroots()
        flow.capture_profile(rows)
    elif args.step=="g4-g5":
        flow.build_pgo(args.jobs)
    elif args.step=="g6-g7":
        product_qualify=flow.qualify
        flow.qualify=lambda build_dir,manifest,_:product_qualify(build_dir,manifest,label)
        flow.capture_bolt(rows)
    else:
        sys.path.insert(0,str(work))
        from e5 import accel_gate, google, rewrite, safeguards
        result, record=rewrite([*google,*safeguards],label+"b",
                  flow.pgo/"experiment-clang-relocs",flow.dw/"E3-clang.fdata")
        accel_gate(result,label+"b")
        save(f"{label}b-compiler.json",{"path":str(result.relative_to(work)),
                                      "sha256":record["elf_sha256"],"bytes":record["bytes"]})


if __name__=="__main__":
    # training.py reads the original argv at import time.
    main()
