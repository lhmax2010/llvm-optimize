"""Select a bounded LLVM TU panel by D BOLT branch-record weight."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import json
import re
from acquire import WORK, OUT, write_json

ROOT=WORK.parent
F=ROOT/"archive/keep-196/profiles/D-clang.fdata"
G4=ROOT/"archive/task228/local/D"
PREFIX="/home/abuild/rpmbuild/BUILD/llvm-22.1.8/"
MUST={"ASTContext.cpp","SemaTemplateDeduction.cpp","SelectionDAGBuilder.cpp","SelectionDAGISel.cpp"}

def normalize(raw):
    sym=raw.rsplit(";",1)[-1]
    sym=re.sub(r"/[0-9]+$","",sym)
    sym=re.sub(r"\.llvm\.[0-9]+$","",sym)
    return sym

def read_profiles():
    weights=Counter()
    original=defaultdict(set)
    total=0
    with F.open() as stream:
        for row in stream:
            tokens=row.split()
            if len(tokens)!=8 or not tokens[-1].isdecimal():
                continue
            count=int(tokens[-1])
            total+=count
            if tokens[0]=="1":
                key=normalize(tokens[1])
                weights[key]+=count
                original[key].add(tokens[1])
    return weights,original,total

def read_tu(path):
    with gzip.open(path,"rt") as stream:
        row=json.load(stream)
    source=row.get("pgo_source") or row["source"]
    return source.removeprefix(PREFIX),row.get("outcomes",{})

def main():
    weights,original,total=read_profiles()
    owners=defaultdict(set)
    commands=json.loads((G4/"actual-g4-plan.json").read_text())
    replay={row["source"].removeprefix(PREFIX):row for row in commands}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for filename,outcomes in pool.map(read_tu,sorted((G4/"tu").glob("*.json.gz"))):
            if filename not in replay or not filename.endswith(".cpp"):
                continue
            for name in outcomes:
                key=normalize(name)
                if key in weights:
                    owners[key].add(filename)
    # Only one-TU joins are counted. Normalized duplicate symbol aliases may still
    # aggregate multiple profile records and are listed explicitly.
    functions=defaultdict(set)
    for key,paths in owners.items():
        if len(paths)==1:
            functions[next(iter(paths))].add(key)
    special=sorted(path for path in replay if path.rsplit("/",1)[-1] in MUST)
    if len(special)!=4:
        raise ValueError("Required hot LLVM TUs not found exactly once")
    ranked=sorted(functions,key=lambda f:(-sum(weights[key] for key in functions[f]),f))
    chosen=list(dict.fromkeys(special+ranked))[:60]
    selected=sum(weights[key] for p in chosen for key in functions[p])
    write_json("tu-selection.json",{"denominator_all_branch_record_weight":total,
        "unique_join_total_weight":sum(weights[key] for key,paths in owners.items() if len(paths)==1),
        "selected_weight":selected,"selected_share":selected/total,"selected_count":len(chosen),
        "method":"Source-side BOLT fdata count joined to recorded G4 IR function names; unique TU "
                 "owners only. Branch-record weight is a proxy for samples and differs from BOLT "
                 "assigned sample totals. The private stale function list was unavailable.",
        "selected":[{"source":p,"weight":sum(weights[key] for key in functions[p]),
                     "joined_names":len(functions[p]),"g4_index":replay[p]["index"],
                     "forced":p in special} for p in chosen]})
    with (OUT/"tu-weighted-functions.tsv").open("w",newline="") as stream:
        writer=csv.writer(stream,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
        writer.writerow(("source","normalized_function","branch_weight","alias_count"))
        for path in chosen:
            for key in sorted(functions[path],key=lambda k:-weights[k]):
                writer.writerow((path,key,weights[key],len(original[key])))

if __name__=="__main__":
    main()
