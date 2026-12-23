"""Select BOLT Safe only after comparing it with All on the measured inputs."""
from shared import load, phases, save

evidence=phases[243]
suites=("chromium","tizen177")
comparative_variants={"chromium":("G","L3","B","E"),"tizen177":("L0","L3","B","E")}
decision_path=evidence/"be-selection.json"


def decide(size_ratio,cpu_ratios):
    return all(0.99<=value<=1.01 for value in (size_ratio,*cpu_ratios))


def compare():
    records={label:load(evidence/f"{label}-compiler.json") for label in ("B","E")}
    comparison={}
    for suite, variants in comparative_variants.items():
        pairs=load(evidence/f"{suite}-{'-'.join(variants)}"/"summary.json")["pairs"]
        comparison[suite]={name:{k:pairs[name][k] for k in ("geomean","ci95")}
                           for name in ("B/L3","E/L3","E/B")}
        base=variants[0]
        comparison[suite][f"E/{base}"]={k:pairs[f"E/{base}"][k] for k in ("geomean","ci95")}
    size_ratio=records["E"]["bytes"]/records["B"]["bytes"]
    preferred=decide(size_ratio,[comparison[suite]["E/B"]["geomean"] for suite in suites])
    result={"status":"RECOMMEND_E" if preferred else "OWNER_DECISION_REQUIRED",
            "label":"E" if preferred else None,"band":[0.99,1.01],"size_E_over_B":size_ratio,
            "folded_functions":{label:row["icf_count"] for label,row in records.items()},
            "old_text":{label:row["old_text"] for label,row in records.items()},
            "comparisons":comparison}
    save(decision_path,result)
    if preferred:
        save(evidence/"recommendation.json",{"label":"E","method":"Size and both paired CPU point estimates are within 1% of B."})
    return result
