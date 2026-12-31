"""Replay selected Clang G4 commands with two independently verified RPM header trees."""
import csv
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import struct
import subprocess as sp
import time
from acquire import DATA, OUT, WORK, write_json
from prepare_replay import ROOT, G4, SOURCE, SYSROOT, HERE, CANONICAL, PREFIX
from probe import admit
from select_tus import normalize

# ELF64, x86_64. Relocated immediate fields are masked; unknown types are
# excluded along with their section's symbols rather than scored as changes.
WIDTH={0:0,1:8,2:4,3:4,4:4,9:4,10:4,11:4,12:2,13:2,14:1,15:1,16:8,
       17:8,18:8,19:4,20:4,21:4,22:4,23:4,24:8,25:8,26:4,27:8,28:8,
       29:8,30:8,31:8,32:4,33:8,34:4,35:0,36:8,37:8,38:8,41:4,42:4,43:4}
VARIANTS=("R","S2")

def codehashes(path):
    blob=path.read_bytes()
    if blob[:6]!=b"\x7fELF\x02\x01" or struct.unpack_from("<H",blob,18)[0]!=62:
        raise ValueError("Expected little-endian x86_64 ELF object")
    shoff=struct.unpack_from("<Q",blob,40)[0]
    size,count=struct.unpack_from("<HH",blob,58)
    if not count:
        count=struct.unpack_from("<Q",blob,shoff+32)[0]
    sections=[struct.unpack_from("<IIQQQQIIQQ",blob,shoff+i*size) for i in range(count)]
    exe={i:bytearray(blob[s[4]:s[4]+s[5]]) for i,s in enumerate(sections) if s[2]&4 and s[1]==1}
    unknown=set()
    for section in sections:
        if section[1] not in (4,9) or section[7] not in exe:
            continue
        target=exe[section[7]]
        for off in range(section[4],section[4]+section[5],section[9]):
            address,info=struct.unpack_from("<QQ",blob,off)
            n=WIDTH.get(info&0xffffffff)
            if n is None or address+n>len(target):
                unknown.add(section[7])
                continue
            target[address:address+n]=bytes(n)
    result=defaultdict(set)
    for section in sections:
        if section[1]!=2:continue
        names=sections[section[6]]
        for off in range(section[4],section[4]+section[5],section[9]):
            index,info,_,section_idx,start,length=struct.unpack_from("<IBBHQQ",blob,off)
            if (info&15)!=2 or not length or section_idx not in exe or section_idx in unknown:
                continue
            begin=names[4]+index
            name=blob[begin:blob.index(b"\0",begin)].decode(errors="replace")
            function=exe[section_idx][start:start+length]
            if name and len(function)==length:
                result[normalize(name)].add(hashlib.sha256(function).hexdigest())
    return {name:sorted(value) for name,value in result.items()}

def launcher(group):
    anchor=HERE/"anchor"
    gen=HERE/"build-pgo"
    anchor.mkdir(exist_ok=True)
    declared=("llvm","clang","mlgo_verify_assets","compiler-rt","lld","lldb","openmp","clang-tools-extra")
    nested=[]
    for name in declared:
        if (SOURCE/name).is_dir():
            (anchor/name).mkdir(exist_ok=True)
            nested.extend(("--ro-bind",SOURCE/name,CANONICAL+"/"+name))
    (anchor/"build-pgo").mkdir(exist_ok=True)
    return [str(x) for x in ["bwrap","--unshare-net","--die-with-parent","--ro-bind",SYSROOT,"/",
            "--ro-bind",anchor,CANONICAL,*nested,"--bind",gen,CANONICAL+"/build-pgo",
            "--ro-bind",HERE/"g4-bootstrap/usr/bin/clang-22","/usr/bin/clang-22",
            "--ro-bind",DATA/group/"root"/PREFIX,"/"+PREFIX,
            "--dev","/dev","--proc","/proc","--chdir",CANONICAL+"/build-pgo"]]

def test(job, launchers):
    group,record=job
    index=record["index"]
    stem=f"{group}-{index:05}"
    dest=HERE/"build-pgo/artifacts"
    json_file=dest/(stem+".json")
    if json_file.is_file():
        return json.loads(json_file.read_text())
    obj=dest/(stem+".o")
    log=OUT/"m-logs"/(stem+".log")
    argv=record["argv"].copy()
    argv[argv.index("-o")+1]="artifacts/"+obj.name
    argv.extend(["-ffat-lto-objects"])
    if "-ffunction-sections" not in argv:
        argv.append("-ffunction-sections")
    started=time.monotonic()
    with log.open("wb") as stderr:
        try:
            code=sp.run([*launchers[group],*argv],stdout=stderr,stderr=stderr,timeout=1200).returncode
        except sp.TimeoutExpired:
            code=124
    value={"group":group,"index":index,"source":record["source"],"seconds":round(time.monotonic()-started,3),"exit":code}
    text=log.read_text(errors="replace")
    value["warnings"]=sorted(set(re.findall(r"hash mismatch\) (.+?) Hash =",text)))
    value["out_of_date"]=len(re.findall(r"profile data may be out of date|profile data.*out of date",text,re.I))
    if code==0:
        try:
            value["code"]=codehashes(obj)
        except (OSError,ValueError,struct.error) as error:
            value["object_error"]=str(error)
    else:
        value["diagnostic"]=next((line for line in text.splitlines() if "error:" in line),text[-700:])[:400]
    json_file.write_text(json.dumps(value)+"\n")
    obj.unlink(missing_ok=True)
    return value

def summarize(rows):
    w={}
    seen={}
    with (OUT/"tu-weighted-functions.tsv").open() as stream:
        for row in csv.DictReader(stream,delimiter="\t"):
            w[(row["source"],row["normalized_function"])]=int(row["branch_weight"])
    total=0
    changed=0
    names=0
    changed_weight=0
    observed_weight=0
    out=OUT/"replay-tu.csv"
    with out.open("w",newline="") as stream:
        writer=csv.writer(stream,lineterminator="\n")
        writer.writerow(("source","R_exit","S2_exit","R_pgo_mismatch","S2_pgo_mismatch","common_machine_functions",
                         "changed_functions","appeared_or_disappeared","joined_weight","changed_weight","first_diagnostic"))
        for row in rows:
            seen[row["index"],row["group"]]=row
        for pos in sorted({key[0] for key in seen}):
            left=seen.get((pos,"R"),{})
            right=seen.get((pos,"S2"),{})
            source=(left or right)["source"].removeprefix(CANONICAL+"/")
            l,r=left.get("code",{}),right.get("code",{})
            common=l.keys() & r.keys()
            differ={name for name in common if l[name]!=r[name]}
            # Keep emitted/missing symbols separate to avoid inflating comparison.
            missing=set(l)^set(r) if l and r else set()
            mapped=sum(w.get((source,name),0) for name in common)
            delta=sum(w.get((source,name),0) for name in differ)
            total+=bool(l and r)
            changed+=len(differ)
            names+=len(common)
            changed_weight+=delta
            observed_weight+=mapped
            writer.writerow((source,left.get("exit"),right.get("exit"),len(left.get("warnings",[])),
                             len(right.get("warnings",[])),len(common),len(differ),len(missing),
                             mapped,delta,left.get("diagnostic") or right.get("diagnostic") or
                             left.get("object_error") or right.get("object_error") or ""))
    denominator=json.loads((OUT/"tu-selection.json").read_text())["denominator_all_branch_record_weight"]
    write_json("replay-summary.json",{
        "pairs_comparable":total,"common_machine_names_by_TU":names,"changed_functions_by_TU":changed,
        "scored_branch_weight":observed_weight,"changing_branch_weight":changed_weight,
        "changed_share_scored":changed_weight/observed_weight if observed_weight else None,
        "changed_share_full_D_fdata":changed_weight/denominator if observed_weight else None,
        "results":{group:{"planned":sum(r["group"]==group for r in rows),
            "successful":sum(r["group"]==group and r["exit"]==0 for r in rows),
            "mismatch_unique":len({x for r in rows if r["group"]==group for x in r["warnings"]}),
            "out_of_date":sum(r["out_of_date"] for r in rows if r["group"]==group)}
            for group in VARIANTS},
        "scope":"Fixed bootstrap, exact archived G4 compile argv plus fat ThinLTO native output; "
                "no ThinLTO inlining/import link, no BOLT execution. Relocatable fields masked."})

def main():
    launchers={group:launcher(group) for group in VARIANTS}
    plan=json.loads((G4/"actual-g4-plan.json").read_text())
    chosen=json.loads((OUT/"tu-selection.json").read_text())["selected"]
    by_id={row["index"]:row for row in plan}
    jobs=[(group,by_id[meta["g4_index"]]) for meta in chosen for group in VARIANTS]
    values=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for index in range(0,len(jobs),2):
            admit()
            values.extend(pool.map(lambda job:test(job,launchers),jobs[index:index+2]))
            summarize(values)
            print(f"{index+2}/{len(jobs)}",values[-2]["exit"],values[-1]["exit"],flush=True)

if __name__=="__main__":
    main()
