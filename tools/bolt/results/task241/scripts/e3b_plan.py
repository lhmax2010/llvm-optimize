"""Drive the two training-corpus experiments after the E5 measurements."""
import functools
from pathlib import Path
import shutil

from common import evidence, floor, free, gib, read, save, sha, work


def clean_variant(label):
    train = work/"training"/label
    g2 = read(evidence,f"{label}-G2-G3.json")["profdata"]
    g6 = read(evidence,f"{label}-G6.json")["fdata"]
    if sha(train/"E3-clang.profdata")!=g2["sha256"] or sha(train/"E3-clang.fdata")!=g6["sha256"]:
        raise ValueError(f"{label} merged profile changed before scratch cleanup")
    before=free()
    warnings=[]
    build=work/"llvm-source"/f"build-{label.lower()}"
    for path in (build/"CMakeFiles",build/"lib",build/"lib64",build/"tools",build/"projects",
                 build/"bin",build/"lto.cache"):
        if path.is_dir() and not path.is_symlink():
            try:
                shutil.rmtree(path)
            except OSError as error:
                warnings.append(str(error))
    for scope, suffix in (("ir","profraw"),("bolt","fdata")):
        for sample in (train/scope).glob(f"*/*.{suffix}"):
            if sample.is_file() and not sample.is_symlink():
                try:
                    sample.unlink()
                except OSError as error:
                    warnings.append(str(error))
    save(f"{label}-cleanup.json",{"before":before,"after":free(),"warnings":warnings})


def run_e3b(stage,publish):
    # The controller may already be running while the E3b stages are being
    # prepared. Use the checked-in renderer's latest report fields.
    from pipeline import render
    live=stage.__globals__
    live["render"]=functools.partial(render,live["state"])
    scores=read(evidence,"benchmark-scores.json")
    effect=scores["variants"]["L3b"]["pairs"]["chromium-single"]["L3b/L3"]
    layout=read(evidence,"L3b-rewrite.json")
    size_reduction=1-layout["bytes"]/layout["L3_bytes"]
    also_e5=effect["ci95"][1]<1.0 or size_reduction>0
    save("E3b-policy.json",{"also_e5_options":also_e5,"E5_effect":effect,
                           "E5_size_reduction":size_reduction,
                           "L4":{"Tizen":23,"Chromium":40},
                           "L5":{"Tizen":46,"Chromium":40,"weighting":"each frozen Tizen TU compiled twice sequentially"}})
    publish()
    if not stage("chromium-training-40","corpus.py",[],memory=8,disk=34,light=True):
        return
    if not stage("e3b-g1","train-variant.py",["common","g1","--jobs","@jobs"],memory=16,disk=32):
        return
    for label in ("L4","L5"):
        for name,minimum,work_disk in (("g2-g3",10,8),("g4-g5",16,32),("g6-g7",16,12)):
            if not stage(f"{label}-{name}","train-variant.py",[label,name,"--jobs","@jobs"],
                         memory=minimum,disk=work_disk):
                return
        variants=[label]
        if also_e5:
            if not stage(f"{label}-E5","train-variant.py",[label,"e5"],memory=16,disk=4):
                return
            variants.append(label+"b")
        clean_variant(label)
        publish()
        for variant in variants:
            for suite,mode,unit in (("chromium","single","chromium-single"),
                                    ("chromium","multi","chromium-dual"),
                                    ("tizen30","single","tizen30"),
                                    ("tizen177","multi","tizen177")):
                if not stage(f"{variant}-{unit}","measure.py",[suite,mode,variant],memory=10,disk=1):
                    return
            if not stage(f"{variant}-score","measure.py",["score"],memory=6,light=True):
                return
    choice=read(evidence,"benchmark-scores.json")["recommended"]
    available=free()
    gate=floor+128*gib
    if not choice:
        reason="没有同时满足候选门禁和 Tizen 退化上限的编译器，整包对比未启动"
    elif available < gate:
        reason=f"整包对比要求 {gate:,} B，实测 {available:,} B，仍差 {gate-available:,} B"
    else:
        from full_plan import run_full
        return run_full(stage,publish,choice)
    save("full-build-admission.json",{"candidate":choice,"free":available,"required":gate,"reason":reason})
    publish()
