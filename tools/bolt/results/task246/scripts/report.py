"""Render task 246 evidence and status from reproducible outputs."""
from collections import Counter
from datetime import datetime, timezone
import csv
import json
import shutil
import subprocess as sp
from acquire import WORK, OUT, DATA

DOCS=WORK/"report/docs/bolt"

def load(name,default):
    p=OUT/name
    return json.loads(p.read_text()) if p.is_file() else default

def tsv(name):
    p=OUT/name
    if not p.is_file():
        return []
    with p.open(newline="") as stream:
        return list(csv.DictReader(stream,delimiter="\t"))

def service(name):
    return sp.run(["systemctl","--user","is-active","llvm-opt-task246-"+name+".service"],
                  text=True,capture_output=True).stdout.strip()

def pct(value):
    return f"{100*value:.4f}%" if value is not None else "MISSING"

def render():
    tests=tsv("testsuite.tsv")
    counts=Counter(row["status"] for row in tests)
    failures=Counter(row["classification"].split("; R: ")[0] for row in tests if row["status"]=="FAIL")
    public=load("llvm-public-builds.json",{})
    overlay=load("header-overlay.json",{})
    replay=load("replay-summary.json",{})
    selected=load("tu-selection.json",{})
    probes={r["case"]:r for r in load("probes.json",[])}
    runtime=load("mixed-old-runtime.json",{})
    layout={}
    for standard in ("gnu++17","gnu++23"):
        a,b=[probes[f"layout-{group}-{standard}"] for group in ("R","S2")]
        layout[standard]={"same_size_align":a["run"]["stdout"]==b["run"]["stdout"],
             "types":len(a["dwarf"]),"fields_differ":[k for k in a["dwarf"] if a["dwarf"][k]!=b["dwarf"].get(k)]}
    (OUT/"layout-comparison.json").write_text(json.dumps(layout,indent=2)+"\n")
    tree=sp.check_output(["git","-C",DATA/"gcc","show","S2:libstdc++-v3/include/bits/stl_tree.h"],text=True)
    key_refs=[{"line":i,"text":line.strip(),"initializer":line.lstrip().startswith(":"),
               "qualified":"._M_key_compare(" in line}
              for i,line in enumerate(tree.splitlines(),1) if "_M_key_compare(" in line]
    (OUT/"stage2-key-compare.json").write_text(json.dumps({"references":key_refs,
       "conflict_markers":[i for i,line in enumerate(tree.splitlines(),1)
                           if line.startswith(("<<<<<<<","=======",">>>>>>>"))]},indent=2)+"\n")
    upstream={}
    for row in tsv("upstream-versions.tsv"):
        reach=row["reachability"].split(", ")
        earliest=next((x for x in ("gcc-15.1.0","gcc-16.1.0","gcc-16.2.0") if x in reach),None)
        upstream.setdefault(row["layer"],Counter())[earliest or ("gcc15 branch" if "gcc15" in reach else
            "gcc16 branch" if "gcc16" in reach else row["reachability"])]+=1
    (OUT/"state.json").write_text(json.dumps({
        "heartbeat":datetime.now(timezone.utc).isoformat(),"A1_A2":"PASS",
        "A3":"PARTIAL: exact S0 unavailable",
        "A4":"PARTIAL: private QB logs unavailable",
        "B4":{"unit":service("testsuite"),"selected":813,"completed":len(tests),"counts":counts},
        "C3":{"selected":selected.get("selected_count"),"private_stale_functions":"MISSING"},
        "C4":{"unit":service("replay"),"results":replay.get("results",{}),
              "missing":["S0","S1","S2-minus-6eda59a2e16","S2-minus-P0401"]},
        "C5_C6":"UNVERIFIED: no exact S0 control or function-level stale list"},indent=2)+"\n")
    compare=[]
    group_rows=[]
    for group in ("R","S0","S1","S2","S2-minus-6eda59a2e16","S2-minus-P0401"):
        metrics=replay.get("results",{}).get(group)
        if not metrics:
            compare.append(f"| {group} | MISSING | MISSING | MISSING | MISSING | MISSING |")
            group_rows.append([group,"MISSING","","","","","","",""])
            continue
        values="基准 | 基准" if group=="R" else (
          f"{replay.get('changed_functions_by_TU','MISSING')} | {pct(replay.get('changed_share_scored'))}（可比较覆盖）/"
          f"{pct(replay.get('changed_share_full_D_fdata'))}（全 D 记录）")
        compare.append(f"| {group} | {metrics['successful']} / {metrics['planned']} | {metrics['mismatch_unique']} | {metrics['out_of_date']} | {values} |")
        group_rows.append([group,"PASS",metrics["successful"],metrics["planned"],metrics["mismatch_unique"],
                           metrics["out_of_date"],0 if group=="R" else replay["changed_functions_by_TU"],
                           0 if group=="R" else replay["changed_share_scored"],
                           0 if group=="R" else replay["changed_share_full_D_fdata"]])
    with (OUT/"replay-groups.csv").open("w",newline="") as stream:
        writer=csv.writer(stream,lineterminator="\n")
        writer.writerow(("group","status","compiled","planned","pgo_mismatch_unique","pgo_out_of_date_diagnostic",
                         "changed_functions_by_tu","changed_share_scored_branch_weight","changed_share_full_branch_weight"))
        writer.writerows(group_rows)
    values={"counts":f"{len(tests)}/813，"+ "、".join(f"{k} {v}" for k,v in counts.items()),
            "failures":"、".join(f"{k} {v}" for k,v in failures.items()) or "无",
            "upstream":json.dumps(upstream,ensure_ascii=False),
            "R":f"{public['R']['mismatch_lines']} / {public['R']['mismatch_unique_names']}",
            "S2":f"{public['S2']['mismatch_lines']} / {public['S2']['mismatch_unique_names']}",
            "overlay":f"{overlay.get('literal_source_matches')}/{overlay.get('changed')}",
            "covered":pct(selected.get('selected_share')),
            "pairs":str(replay.get("pairs_comparable","MISSING")),
            "table":"\n".join(compare),
            "phase":("测试与重放已结束。" if len(tests)==813 and replay.get("pairs_comparable")==60 else
                     f"测试套件服务 {service('testsuite')}，重放服务 {service('replay')}。")}
    text=(WORK/"scripts/report.md.in").read_text()
    for name,value in values.items():
        text=text.replace("@"+name+"@",value)
    DOCS.mkdir(parents=True,exist_ok=True)
    (DOCS/"246_gcc_cxx23_impact.md").write_text(text)
    shutil.copyfile(WORK/"scripts/hq.md.in",DOCS/"246_hq_reply_draft.md")
    shutil.copytree(WORK/"scripts",OUT/"scripts",ignore=shutil.ignore_patterns("__pycache__"),dirs_exist_ok=True)

if __name__=="__main__":
    render()
