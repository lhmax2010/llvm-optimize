"""Task 245 phase ordering and explicit dependencies."""
import time

from chromium_pair import primary, run_pair
from icf_choice import comparative_variants, compare, decision_path, suites
from shared import phases, load


def run(step,publish,state):
    def chain(name,phase,script,args=(),**resources):
        return step(name,phase,script,args,wait=False,**resources)

    def bolt(label):
        result=chain(f"bolt-{label}",243,"ablation.py",("rewrite",label),space=4,min_gib=17)
        if result is not True:
            return result
        return chain(f"object-{label}",243,"ablation.py",("objects",label),space=1)

    def benches(tag,variants):
        for suite in suites:
            args=("--defer-on-noise","243",suite,*variants[suite])
            result=chain(f"{tag}-{suite}",243,"timing.py",args,defer_code=75)
            if result is not True:
                return result
        return True

    while True:
        candidate=bolt(primary)
        if candidate is False:
            return False
        comparison=None
        if candidate is True:
            b_timing=benches("primary-B",{suite:variants[:-1]
                            for suite,variants in comparative_variants.items()})
            if b_timing is False:
                return False
            if b_timing is True:
                comparison=bolt("E")
                if comparison is False:
                    return False
                if comparison is True:
                    comparison=benches("safe-E",comparative_variants)
                    if comparison is False:
                        return False

        choice=None
        if comparison is True:
            if not decision_path.is_file():
                compare()
                publish()
            choice=load(decision_path)
            if choice["status"]=="OWNER_DECISION_REQUIRED":
                proof=chain("all-icf-address-samples",243,"icf_addresses.py",space=4,min_gib=17)
                if proof is False:
                    return False

        if candidate is True:
            chromium=run_pair(chain,publish,state)
            if chromium is False:
                return False
        else:
            chromium=None

        if choice is not None and choice.get("label"):
            best=choice["label"]
            workload=chain("qb-workload",244,"workload.py",heavy=False,min_gib=4)
            if workload is False:
                return False
            corpus=None
            if workload is True:
                corpus=chain("E6-corpus",244,"corpus_e6.py",space=56,min_gib=6,
                             preptime=21600,ceiling=6)
                if corpus is False:
                    return False
            e6=None
            if corpus is True:
                for name,space,min_gib in (("g1",4,14),("g2-g3",10,8),("g4-g5",34,14),("g6-g7",14,17)):
                    e6=chain(f"E6-{name}",244,"train_e6.py",(name,best,"@jobs"),space=space,min_gib=min_gib)
                    if e6 is False:
                        return False
                    if e6 is None:
                        break
                if e6 is True:
                    holdouts=load(phases[244]/"heldout-inputs.json")
                    for suite in ("chromium","tizen30","tizen177",*holdouts):
                        bases=("G","L3b") if suite=="chromium" else ("L0","L3b")
                        variants=tuple(dict.fromkeys((*bases,"L3",primary,best,"L6")))
                        e6=chain(f"E6-{suite}",244,"timing.py",("244",suite,*variants))
                        if e6 is False:
                            return False
                        if e6 is None:
                            break

            # The remaining ablations are independent of the B/E choice.
            others=None
            for label in "ACD":
                others=bolt(label)
                if others is False:
                    return False
                if others is None:
                    break
            if others is True:
                others=benches("ablation",{suite:(variants[0],"L3","L3b",*"ABCDE")
                                            for suite,variants in comparative_variants.items()})
                if others is False:
                    return False
            if all(result is True for result in (chromium,e6,others)):
                return True
        else:
            # Workload review is independent and does not bind the E6 training options.
            workload=chain("qb-workload",244,"workload.py",heavy=False,min_gib=4)
            if workload is False:
                return False

        now=time.time()
        scheduled=[row["retry_at"]-now for row in state.values()
                   if row.get("status")=="WAIT" and row.get("retry_at",0)>now]
        time.sleep(min([600,*scheduled]))
