"""Use the task 240 paired benchmark and 229 admission with task 241 candidates."""
from pathlib import Path
import fcntl
import json
import sys

from common import evidence, keep, old, read, save, sha, work

sys.path.insert(0, str(old))
import benchmark as bench

bench.evidence = evidence
bench.work = work
bench.scratch = work / "benchmark-tmp"
bench.receipt = save
for label, file in (("L0","L0-clang"), ("L3","L3-clang"), ("G","G-clang")):
    bench.compilers[label] = keep / file
    bench.fixed[label] = read(evidence,"preserved.json")[file]["sha256"]


def candidate(label):
    if label == "L3b":
        path = work / "e5/L3b.clang"
        digest = read(evidence,"L3b-rewrite.json")["elf_sha256"]
    else:
        proof = read(evidence,f"{label}-compiler.json")
        path = work / proof["path"]
        digest = proof["sha256"]
    bench.compilers[label] = path
    bench.fixed[label] = digest
    return bench.verified(label,path)


def objects(label="L3b"):
    new_sha=candidate(label)
    base_sha=bench.verified("L3",bench.compilers["L3"])
    rows = json.loads((bench.old / "chromium-inputs.json").read_text())
    tizen = json.loads(bench.tizen.read_text())["single_inputs"]
    bench.scratch.mkdir(exist_ok=True)
    mode = [("chromium",rows),("tizen30",tizen)]
    proof=[]
    for name, inputs in mode:
        for row in inputs:
            if sha(row["path"])!=row["sha256"]:
                raise ValueError(f"Input changed: {row['id']}")
            a=bench.compile_one(row,1,"L3",hash_output=True)
            b=bench.compile_one(row,1,label,hash_output=True)
            verdict={"suite":name,"input":row["id"],"before":a["object_sha256"],"after":b["object_sha256"]}
            proof.append(verdict)
            if verdict["before"]!=verdict["after"]:
                save(f"{label}-objects.json",{"status":"FAIL","compilers":{"L3":base_sha,label:new_sha},"samples":proof})
                raise RuntimeError(f"{label} produced different object bytes for {name}/{row['id']}")
    save(f"{label}-objects.json",{"status":"PASS","compilers":{"L3":base_sha,label:new_sha},"samples":proof})


def time_suite(suite, mode, label):
    candidate(label)
    variants=["G","L3",label] if suite=="chromium" else ["L0","L3",label]
    cpus=[1] if mode=="single" else [1,2] if suite=="chromium" else list(range(1,8))
    # Task 240 routes new variants through 229 admission. Apply that path
    # explicitly here because none of the candidate labels is the old L3.
    rows = (json.loads((bench.old / "chromium-inputs.json").read_text()) if suite=="chromium"
            else json.loads(bench.tizen.read_text())["inputs" if suite=="tizen177" else "single_inputs"])
    for row in rows:
        if sha(row["path"])!=row["sha256"]:
            raise ValueError(f"Input changed: {row['id']}")
    hashes={name:bench.verified(name,bench.compilers[name]) for name in variants}
    bench.scratch.mkdir(exist_ok=True)
    prefix=f"{suite}-{len(cpus)}core-{'-'.join(variants)}"
    (evidence/prefix).mkdir(exist_ok=True)
    rounds=5 if mode=="single" else 10
    results={}
    calibration=None
    for rnd in range(-1,rounds):
        i=rnd % len(variants)
        order=variants[i:]+variants[:i]
        with (work/"benchmark-disk.lock").open("a") as lease:
            fcntl.flock(lease,fcntl.LOCK_EX)
            wait=bench.noise_wait

            def wait_without_lease(begin):
                fcntl.flock(lease,fcntl.LOCK_UN)
                try:
                    wait(begin)
                finally:
                    fcntl.flock(lease,fcntl.LOCK_EX)

            bench.noise_wait=wait_without_lease
            try:
                measured, calibration=bench.run_controlled_round(rows,cpus,rnd,order,variants,hashes,prefix,calibration)
            finally:
                bench.noise_wait=wait
        for value in measured:
            if value["identities"]!=hashes or value["affinity"]!=cpus:
                raise ValueError(f"Resumed benchmark identity differs in {prefix} round {rnd}")
            results[rnd,value["variant"]]=value
        print(f"{prefix} round {rnd} complete",flush=True)
    stats,pairs=bench.summarize(results,variants,rows,rounds)
    save(f"{prefix}/summary.json",{"mode":mode,"suite":suite,"variants":variants,"stats":stats,"pairs":pairs})


def score():
    baseline={}
    original={"tizen30":1.0,"tizen177":1.0,"bytes":(keep/"L0-clang").stat().st_size}
    for suite, key in (("chromium-1core-G-L0-L3", "chromium-single"),
                       ("chromium-2core-G-L0-L3", "chromium-dual"),
                       ("tizen30-1core-L0-L3", "tizen30"),
                       ("tizen177-7core-L0-L3", "tizen177")):
        base = json.loads((old.parent/"report/tools/bolt/results/task240"/suite/"summary.json").read_text())
        key2 = "L3/G" if key.startswith("chromium") else "L3/L0"
        baseline[key] = base["pairs"][key2]["geomean"]
        if key.startswith("chromium"):
            original[key]=base["pairs"]["L0/G"]["geomean"]
    baseline["bytes"]=(keep/"L3-clang").stat().st_size
    found={"L0":original,"L3":baseline}
    for path in sorted(evidence.glob("*/summary.json")):
        doc=read(path.parent,path.name)
        *_, candidate_label=doc["variants"]
        key=f"chromium-{doc['mode']}" if doc["suite"]=="chromium" else doc["suite"]
        comparison=f"{candidate_label}/" + ("G" if doc["suite"]=="chromium" else "L0")
        found.setdefault(candidate_label,{})[key]=doc["pairs"][comparison]["geomean"]
        found[candidate_label].setdefault("pairs",{})[key]=doc["pairs"]
        p=work/"e5/L3b.clang" if candidate_label=="L3b" else work/read(evidence,f"{candidate_label}-compiler.json")["path"]
        found[candidate_label]["bytes"]=p.stat().st_size
    available={label:row for label,row in found.items() if label!="L0" and row.get("tizen177",2)<=1.01
               and isinstance(row.get("chromium-single"),float)}
    recommendation=min(available,key=lambda x:available[x]["chromium-single"],default=None)
    save("benchmark-scores.json",{"variants":found,"recommended":recommendation})


if __name__=="__main__":
    if sys.argv[1]=="objects":
        objects()
    elif sys.argv[1]=="score":
        score()
    else:
        time_suite(*sys.argv[1:])
