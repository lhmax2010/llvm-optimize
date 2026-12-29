"""Record upstream reachability, public LLVM logs, and installed-header overlay checks."""
import csv
import gzip
import json
import os
import re
import subprocess as sp
from pathlib import Path
from acquire import WORK, DATA, OUT, git, write_json, digest
from probe import PREFIX

LOGS=WORK/"logs"
ROOT=WORK.parent
REVISIONS={
    "R":"49c5060508ce8a6ed6beca375233688a6bdd9140",
    "S0":"0d24f8c06f5fdd7a6b87b832dc3afacf07328fb4",
    "S1":"b734d4ddaf286864f60b2b6b1d31d0f4ddcb9cf7",
    "S2":"090cb030967de14b272e35af9102feaae48045cc"}

def upstream():
    repo=DATA/"upstream"
    revsets={}
    refs=sp.check_output(["git","-C",repo,"for-each-ref","--format=%(refname) %(objectname)"],text=True)
    for ref,_ in (line.split() for line in refs.splitlines()):
        if ref.startswith(("refs/heads/","refs/tags/gcc-")):
            revsets[ref]=set(sp.check_output(["git","-C",repo,"rev-list",ref],text=True).splitlines())
    with (OUT/"upstream-versions.tsv").open("w",newline="") as target:
        writer=csv.writer(target,delimiter="\t")
        writer.writerow(("layer","backport","upstream","reachability","title"))
        with (OUT/"commits.tsv").open() as source:
            for row in csv.DictReader(source,delimiter="\t"):
                commit=row["upstream"]
                hits=[ref.removeprefix("refs/heads/").removeprefix("refs/tags/") for ref,values in revsets.items() if commit in values]
                writer.writerow((row["layer"],row["hash"],commit,", ".join(hits) or "UNVERIFIED",row["title"]))
    (OUT/"upstream-refs.txt").write_text(refs)

def observed():
    results={}
    lookup={"R": "20261214.053025","mixed-public-mirror":"20261227.083443",
            "S2":"20261228.051931","S2-follow-up":"20261228.234933"}
    rows=[]
    for name,stamp in lookup.items():
        path=LOGS/f"rbs-llvm-{stamp}.txt"
        if not path.is_file():
            continue
        text=path.read_text(errors="replace").splitlines()
        row={"snapshot":stamp,"url":path.with_suffix(".url").read_text().strip(),"sha256":digest(path)}
        selected={}
        for n,line in enumerate(text,1):
            for package in ("clang","gcc-c++","libstdc++","libstdc++-devel"):
                if m:=re.search(r"\bcumulate ("+re.escape(package)+r"-[0-9][^ ]*)$",line):
                    selected[package]={"line":n,"nvr":m[1]}
            if "function control flow change detected (hash mismatch)" in line:
                expr=r"warning: .*?/llvm-22\.1\.8/(.*?): function control flow change detected \(hash mismatch\) (.+?) Hash ="
                if m:=re.search(expr,line):
                    rows.append((name,n,m[1],m[2]))
            if '"manifest_sha256"' in line and '"project": "D"' in line and '"mode": "enabled"' in line:
                try:
                    obj=json.loads(line[line.index("{"):])
                    row["selection"]={"line":n,"project":obj["project"],"manifest":obj["manifest_sha256"],
                                      "pgo":obj["profdata"]["sha256"],
                                      "bolt":obj.get("bolt",{}).get("sha256")}
                except (ValueError,KeyError,AttributeError):
                    pass
            if '"counts": {"N": ' in line and '"profile_sha256":' in line:
                try:
                    obj=json.loads(line[line.index("{"):])
                    row["rewrite"]={"line":n,"counts":obj["counts"],"argv":obj["argv"],"profile":obj["profile_sha256"]}
                except (ValueError,KeyError):
                    pass
            if "BOLT_GATE_FAILED:" in line:
                row.setdefault("error",[]).append({"line":n,"text":line})
            if " unrecognized option " in line or "error: " in line:
                row.setdefault("first_compile_error",{"line":n,"text":line[:800]})
        row["packages"]=selected
        row["mismatch_lines"]=sum(e[0]==name for e in rows)
        row["mismatch_unique_names"]=len({e[3] for e in rows if e[0]==name})
        row["mismatch_flow_names_in_source"]=len({(e[2],e[3]) for e in rows if e[0]==name})
        results[name]=row
    results["QB1262237"]={"status":"MISSING","reason":"Direct URL HTTP 401; public mixed-S0 manifest has VCS 7cc762c in RPM"}
    results["QB1267836"]={"status":"MISSING","reason":"Direct URL HTTP 401; public S2 snapshots omit rewrite/bolt.log and report-stale details"}
    write_json("llvm-public-builds.json",results)
    with (OUT/"public-pgo-warnings.tsv").open("w",newline="") as stream:
        writer=csv.writer(stream,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
        writer.writerow(("build","line","source","function"))
        writer.writerows(rows)

def paths(root):
    return {str(p.relative_to(root)):p for p in root.rglob("*") if p.is_file()}

def header_check():
    left=paths(DATA/"R/root"/PREFIX)
    right=paths(DATA/"S2/root"/PREFIX)
    if not left or not right:
        raise ValueError("The RPM include trees are unavailable")
    rows={}
    for name in sorted(left.keys()|right.keys()):
        l=digest(left[name]) if name in left else None
        r=digest(right[name]) if name in right else None
        if l==r:
            continue
        rows[name]={"R":l,"S2":r}
        parent,_,base=name.rpartition("/")
        candidates=["libstdc++-v3/include/"+name,
                    "libstdc++-v3/include/std/"+name,
                    "libstdc++-v3/include/c_global/"+name,
                    "libstdc++-v3/include/c_compatibility/"+name,
                    "libstdc++-v3/libsupc++/"+base]
        for source in candidates:
            result=sp.run(["git","-C",DATA/"gcc","show","S2:"+source],capture_output=True)
            if result.returncode or r is None:
                continue
            import hashlib
            if hashlib.sha256(result.stdout).hexdigest()==r:
                rows[name]["source"]=source
                break
        if "source" not in rows[name]:
            rows[name]["unresolved"]=True
    write_json("header-overlay.json",{"R_headers":len(left),"S2_headers":len(right),
        "changed":len(rows),"literal_source_matches":sum("source" in row for row in rows.values()),
        "S0_validation":"MISSING exact VCS-pinned S0 RPM",
        "status":"SYNTHETIC_SETS_MISSING","changes":rows})

if __name__=="__main__":
    upstream()
    observed()
    header_check()
