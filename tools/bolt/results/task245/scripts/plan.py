"""Task 245 phase ordering and explicit dependencies."""
import time

from chromium_pair import primary, run_pair
from shared import phases, load, save


def run(step,publish,state):
    def chain(name,phase,script,args=(),**resources):
        return step(name,phase,script,args,wait=False,**resources)

    def bolt(label):
        result=chain(f"bolt-{label}",243,"ablation.py",("rewrite",label),space=4,min_gib=17)
        if result is not True:
            return result
        return chain(f"object-{label}",243,"ablation.py",("objects",label),space=1)

    while True:
        candidate=bolt(primary)
        if candidate is False:
            return False
        chromium=None
        if candidate is True:
            chromium=run_pair(chain,publish,state)
            if chromium is False:
                return False

        # Do independent work during Chromium resource or calibration waits.
        workload=chain("qb-workload",244,"workload.py",heavy=False,min_gib=4)
        if workload is False:
            return False
        corpus=None
        if workload is True:
            corpus=chain("E6-corpus",244,"corpus_e6.py",space=56,min_gib=6,
                         preptime=21600,ceiling=6)
            if corpus is False:
                return False

        variants=[candidate]
        for label in "ACD":
            result=bolt(label)
            if result is False:
                return False
            variants.append(result)
        ablation=None
        if all(result is True for result in variants):
            choice=phases[243]/"recommendation.json"
            if not choice.is_file():
                save(choice,{"label":primary,"method":"Primary candidate specified by the owner; comparative measurements remain separate."})
                publish()
            for suite,base in (("chromium","G"),("tizen177","L0")):
                ablation=chain(f"ablation-{suite}",243,"timing.py",("243",suite,base,"L3","L3b",*"ABCD"))
                if ablation is False:
                    return False
                if ablation is None:
                    break

        e6=None
        if corpus is True:
            for name,space,min_gib in (("g1",4,14),("g2-g3",10,8),("g4-g5",34,14),("g6-g7",14,17)):
                if name=="g6-g7" and candidate is not True:
                    e6=None
                    break
                e6=chain(f"E6-{name}",244,"train_e6.py",(name,primary,"@jobs"),space=space,min_gib=min_gib)
                if e6 is False:
                    return False
                if e6 is None:
                    break
            if e6 is True:
                suites=load(phases[244]/"heldout-inputs.json")
                for suite in ("chromium","tizen30","tizen177",*suites):
                    bases=("G","L3b") if suite=="chromium" else ("L0","L3b")
                    comparison=tuple(dict.fromkeys((*bases,"L3",primary,"L6")))
                    e6=chain(f"E6-{suite}",244,"timing.py",("244",suite,*comparison))
                    if e6 is False:
                        return False
                    if e6 is None:
                        break
        if all(result is True for result in (chromium,ablation,e6)):
            return True
        time.sleep(600)
