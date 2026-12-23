"""Task 245 phase ordering and explicit dependencies."""
import statistics

from shared import load, phases, prior, save

def choose_bolt():
    p=phases[243]
    suites={s:load(p/f"{s}-{base}-L3-L3b-A-B-C-D/summary.json")["pairs"]
            for s,base in (("chromium","G"),("tizen177","L0"))}
    ratios={label:{suite:rows[f"{label}/L3b"]["geomean"] for suite,rows in suites.items()}
            for label in "ABCD"}
    contenders=[label for label,values in ratios.items() if all(x<=1 for x in values.values())]
    label=min(contenders,key=lambda x:statistics.geometric_mean(ratios[x].values()),default="L3b")
    save(p/"recommendation.json",{"label":label,"ratios_to_L3b":ratios,
         "method":"Require no point-estimate regression on either suite, then minimize their geometric mean. If none dominates, retain L3b."})
    return label

def run(step,publish,state):
    old_result=prior/"full-comparison.json"
    if old_result.is_file() and all(load(old_result).get(which) for which in ("G","T")):
        save(phases[245]/"chromium-reuse.json",{"status":"PASS","source":str(old_result),"result":load(old_result)})
        publish()
    else:
        for serial,variant in (("01","G"),("02","T"),("03","T"),("04","G")):
            if not step(f"chromium-{serial}-{variant}",245,"full.py",(variant,serial),space=88,min_gib=16):
                return False
            if serial in ("02","04"):
                publish()
    for label in "ABCD":
        if not step(f"bolt-{label}",243,"ablation.py",("rewrite",label),space=4,min_gib=16):
            return False
        if not step(f"object-{label}",243,"ablation.py",("objects",label),space=1):
            return False
    for suite,base in (("chromium","G"),("tizen177","L0")):
        if not step(f"ablation-{suite}",243,"timing.py",("243",suite,base,"L3","L3b",*"ABCD"),space=1):
            return False
    best=choose_bolt()
    publish()
    if not step("qb-workload",244,"workload.py",(),space=1,heavy=False,min_gib=4):
        return False
    if not step("E6-corpus",244,"corpus_e6.py",(),space=56,min_gib=6,preptime=21600,ceiling=6):
        return False
    for name,space,min_gib in (("g1",4,14),("g2-g3",10,8),("g4-g5",34,14),("g6-g7",14,16)):
        if not step(f"E6-{name}",244,"train_e6.py",(name,best,"@jobs"),space=space,min_gib=min_gib):
            return False
    suites=load(phases[244]/"heldout-inputs.json")
    for suite in ("chromium","tizen30","tizen177",*suites):
        bases=("G","L3b") if suite=="chromium" else ("L0","L3b")
        comparison=(*bases,"L6") if suite in ("chromium","tizen177") else tuple(dict.fromkeys(
            (*bases,"L3",best,"L6")))
        if not step(f"E6-{suite}",244,"timing.py",("244",suite,*comparison),space=1):
            return False
    return True
