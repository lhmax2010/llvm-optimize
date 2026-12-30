"""Task 229 admission and paired TU timing using task 241's frozen runner."""
import sys

from gate_status import CorrectnessGate, worker
from shared import load, old, phases, prior, root, save, sha, work
sys.path.insert(0,str(old))
from measure import bench

compiler_home=dict(phases)
fixed={
    "G":old/"preserved/G-clang",
    "L0":old/"preserved/L0-clang",
    "L3":old/"preserved/L3-clang",
    "L3b":old/"e5/L3b.clang",
}
digests={k:load(prior/"preserved.json")[k+"-clang"]["sha256"] for k in ("G","L0","L3")}
digests["L3b"]=load(prior/"L3b-rewrite.json")["elf_sha256"]

def setup(phase):
    evidence=phases[phase]
    bench.evidence=evidence
    bench.work=work
    bench.scratch=work/"tu-scratch"
    bench.scratch.mkdir(exist_ok=True)
    bench.receipt=lambda name, doc: save(evidence/name,doc)
    for label,path in fixed.items():
        bench.compilers[label]=path
        bench.fixed[label]=digests[label]
    return evidence

def install(label, path, digest):
    bench.compilers[label]=path
    bench.fixed[label]=digest
    return bench.verified(label,path)

def rows_for(suite):
    if suite=="chromium":
        return load(bench.old/"chromium-inputs.json")
    if suite in ("tizen30","tizen177"):
        return load(bench.tizen)["single_inputs" if suite=="tizen30" else "inputs"]
    return load(phases[244]/"heldout-inputs.json")[suite]

class CalibrationDeferred(Exception):
    pass


def defer_calibration(_):
    raise CalibrationDeferred


def measured(phase,suite,variants):
    evidence=setup(phase)
    for label in variants:
        if label in fixed:
            continue
        p=compiler_home[244 if label=="L6" else 243]/f"{label}-compiler.json"
        record=load(p)
        install(label,work/record["path"],record["sha256"])
    rows=rows_for(suite)
    if any(sha(row["path"])!=row["sha256"] for row in rows):
        raise CorrectnessGate(f"{suite} held-out input identity changed")
    paths=f"{suite}-{'-'.join(variants)}"
    cpus=list(range(1,8)) if suite=="tizen177" else [1]
    rounds=10 if suite=="tizen177" else 5
    hashes={label:bench.verified(label,bench.compilers[label]) for label in variants}
    values={}
    calibration=None
    for rnd in range(-1,rounds):
        idx=rnd%len(variants)
        order=variants[idx:]+variants[:idx]
        batches,calibration=bench.run_controlled_round(rows,cpus,rnd,order,variants,hashes,paths,calibration)
        for batch in batches:
            if batch["identities"]!=hashes or batch["affinity"]!=cpus:
                raise CorrectnessGate(f"{paths} resumed with differing inputs")
            values[rnd,batch["variant"]]=batch
        print(paths,"round",rnd,"passed",flush=True)
    stats,pairs=bench.summarize(values,variants,rows,rounds)
    save(evidence/paths/"summary.json",{"suite":suite,"stats":stats,"pairs":pairs,
           "variants":variants,"rounds":rounds,"cpus":cpus,"identities":hashes})

if __name__=="__main__":
    args=sys.argv[1:]
    if args[0]=="--defer-on-noise":
        args=args[1:]
        bench.noise_wait=defer_calibration
    try:
        sys.exit(worker(measured,int(args[0]),args[1],args[2:]))
    except CalibrationDeferred:
        sys.exit(75)
