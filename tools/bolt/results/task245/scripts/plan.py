"""Schedule one eligible stage at a time from the durable receipts."""
import time

from chromium_pair import primary, run_pair
from gate_status import CorrectnessGate
from icf_choice import comparative_variants, compare, decision_path, suites
from shared import phases, load


def combined(results):
    return False if False in results else None if None in results else True


def run(step,publish,state,mark):
    def chain(name,phase,script,args=(),**resources):
        try:
            return step(name,phase,script,args,wait=False,**resources)
        except CorrectnessGate:
            raise
        except Exception as error:
            mark(name,"FAIL",f"{type(error).__name__}: {error}")
            return False

    def bolt(label):
        result=chain(f"bolt-{label}",243,"ablation.py",("rewrite",label),space=4,min_gib=17)
        if result is False:
            mark(f"object-{label}","BLOCKED",f"bolt-{label} failed")
        if result is not True:
            return result
        return chain(f"object-{label}",243,"ablation.py",("objects",label),space=1)

    def benches(tag,variants):
        results=[]
        for suite in suites:
            args=("--defer-on-noise","243",suite,*variants[suite])
            results.append(chain(f"{tag}-{suite}",243,"timing.py",args,defer_code=75))
        return combined(results)

    def prepare_e6():
        workload=chain("qb-workload",244,"workload.py",heavy=False,min_gib=4)
        if workload is False:
            mark("E6-corpus","BLOCKED","qb-workload failed")
        if workload is not True:
            return workload
        return chain("E6-corpus",244,"corpus_e6.py",space=56,min_gib=6,preptime=21600,ceiling=6)

    def generate_e6(best):
        for name,space,min_gib in (("g1",4,14),("g2-g3",10,8),("g4-g5",34,14),("g6-g7",14,17)):
            result=chain(f"E6-{name}",244,"train_e6.py",(name,best,"@jobs"),space=space,min_gib=min_gib)
            if result is False:
                mark("E6","BLOCKED",f"E6-{name} failed")
            if result is not True:
                return result
        holdouts=load(phases[244]/"heldout-inputs.json")
        results=[]
        for suite in ("chromium","tizen30","tizen177",*holdouts):
            bases=("G","L3b") if suite=="chromium" else ("L0","L3b")
            variants=tuple(dict.fromkeys((*bases,"L3",primary,best,"L6")))
            results.append(chain(f"E6-{suite}",244,"timing.py",("244",suite,*variants)))
        return combined(results)

    while True:
        b=bolt(primary)
        b_timing=b
        if b is True:
            b_timing=benches("primary-B",{suite:variants[:-1]
                             for suite,variants in comparative_variants.items()})

        e=None
        comparison=None
        samples=True
        best=None
        waiting_for_owner=False
        if b_timing is not None:
            e=bolt("E")
            if e is True and b is True:
                comparison=benches("safe-E",comparative_variants)
            elif e is False or b is False:
                comparison=False
                mark("B-E-comparison","BLOCKED","B or E could not produce a validated compiler")

        if comparison is True:
            try:
                if not decision_path.is_file():
                    compare()
                    publish()
                choice=load(decision_path)
                best=choice["label"]
                waiting_for_owner=choice["status"]=="OWNER_DECISION_REQUIRED" and best is None
            except Exception as error:
                mark("B-E-comparison","FAIL",f"{type(error).__name__}: {error}")
                comparison=False
            if waiting_for_owner:
                samples=chain("all-icf-address-samples",243,"icf_addresses.py",space=4,min_gib=17)
        elif comparison is False:
            mark("B-E-comparison","BLOCKED","B/E measurements are incomplete")

        # A resource wait or failed benchmark does not prevent preparation using the
        # separately frozen workload. Generating L6 still requires the B/E decision.
        corpus=prepare_e6()
        e6=None
        if corpus is False:
            e6=False
            mark("E6","BLOCKED","Workload or corpus preparation failed")
        elif corpus is True and best:
            e6=generate_e6(best)
            if e6 is True:
                mark("E6","PASS",f"Completed with BOLT variant {best}")
        elif comparison is False:
            e6=False
            mark("E6","BLOCKED","B/E decision unavailable")
        elif waiting_for_owner:
            mark("E6","WAIT","Owner selection of B or E is pending")

        # Queue Chromium last. An E6 failure or owner decision may leave its own
        # branch blocked while Chromium can still use the already approved B.
        chromium=None
        if e6 is not None or (waiting_for_owner and samples is not None):
            if b is False:
                chromium=False
                mark("chromium-full","BLOCKED","Validated B compiler is unavailable")
            elif b is True:
                try:
                    chromium=run_pair(chain,publish,state)
                except CorrectnessGate:
                    raise
                except Exception as error:
                    mark("chromium-full","FAIL",f"{type(error).__name__}: {error}")
                    chromium=False
                if chromium is False:
                    mark("chromium-full","BLOCKED","A Chromium build failed; see its receipt")

        others=None
        if e6 is not None or (waiting_for_owner and samples is not None):
            others=combined([bolt(label) for label in "ACD"])
            if others is True and b is True and e is True:
                others=benches("ablation",{suite:(variants[0],"L3","L3b",*"ABCDE")
                              for suite,variants in comparative_variants.items()})
            elif others is False:
                mark("ablation","BLOCKED","An individual ablation was unable to complete")

        results=(b_timing,comparison,corpus,e6,chromium,others,samples)
        if all(result is not None for result in results):
            return all(results)

        now=time.time()
        scheduled=[row["retry_at"]-now for row in state.values()
                   if row.get("status")=="WAIT" and row.get("retry_at",0)>now]
        time.sleep(min([600,*scheduled]))
