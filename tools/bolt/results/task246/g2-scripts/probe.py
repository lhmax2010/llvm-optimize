"""Run exact-RPM ABI and container probes in private namespaces."""
from collections import defaultdict
import csv
import json
import os
import re
import shutil
import subprocess as sp
import time
from acquire import WORK, DATA, OUT, digest, write_json

PROBES=WORK/"scripts/probes"
TEST=DATA/"probes"
PREFIX="usr/lib64/gcc/x86_64-tizen-linux-gnu/14.2.0/include/c++"

def admit():
    while True:
        available=int(next(line.split()[1] for line in open("/proc/meminfo")
                           if line.startswith("MemAvailable:")))*1024
        if available>=8*1024**3:
            return available
        print(f"WAIT for memory: {available} bytes",flush=True)
        time.sleep(600)

def command(group,args,test=TEST, *,extra=(), timeout=65, bounded=False):
    root=DATA/group/"root"
    for directory in ("dev","proc","tmp","test"):
        (root/directory).mkdir(exist_ok=True)
    tmp=test/"tmp"
    tmp.mkdir(exist_ok=True)
    cmd=["bwrap","--unshare-net","--die-with-parent","--ro-bind",str(root),"/",
         "--dev","/dev","--proc","/proc","--bind",str(test),"/test",
         "--bind",str(tmp),"/tmp","--chdir","/test","--setenv","PATH","/usr/bin",
         "--setenv","LC_ALL","C",*extra,*args]
    if bounded:
        cmd=["prlimit","--as=1610612736","--core=0","--",*cmd]
    try:
        result=sp.run(cmd,text=True,capture_output=True,timeout=timeout)
        return {"rc":result.returncode,"stdout":result.stdout,"stderr":result.stderr}
    except sp.TimeoutExpired as error:
        return {"rc":124,"stdout":"","stderr":str(error)}

def compiler(group,args,test=TEST,**kwargs):
    return command(group,["/usr/bin/g++",*args],test,**kwargs)

def export_set(group):
    root=DATA/group/"root"
    elf=(root/"usr/lib64/libstdc++.so.6").resolve()
    text=sp.check_output(["readelf","-W","--dyn-syms",elf],text=True)
    versions=sp.check_output(["readelf","-W","--version-info",elf],text=True)
    definitions=versions.split("Version definition section")[-1].split("Version needs section")[0]
    defined=[]
    for line in text.splitlines():
        fields=line.split()
        if (len(fields)>=8 and fields[0].endswith(":") and fields[6]!="UND"
                and fields[4] in ("GLOBAL","WEAK","UNIQUE") and fields[5] in ("DEFAULT","PROTECTED")):
            defined.append((fields[7],fields[3],fields[4],fields[5]))
    return set(defined), set(re.findall(r"\bName: (\S+)",definitions)),digest(elf)

def symbols():
    packages=json.loads((OUT/"rpm-manifest.json").read_text())
    true_s0=any(row.get("vcs","").endswith("0d24f8c06f5fdd7a6b87b832dc3afacf07328fb4")
                for row in packages["S0"]["packages"] if row["name"]=="libstdc++")
    names={"R":"R","S0" if true_s0 else "mirror-7cc762c-not-S0":"S0","S2":"S2"}
    data={label:export_set(folder) for label,folder in names.items()}
    result={}
    baseline,versions,_=data["R"]
    for name,(rows,nodes,sha) in data.items():
        result[name]={"symbols":len(rows),"defined_versions":len(nodes),"sha256":sha,
                      "added_versions":sorted(nodes-versions),"removed_versions":sorted(versions-nodes),
                      "added":sorted(rows-baseline),"removed":sorted(baseline-rows)}
    if not true_s0:
        result["S0"]={"status":"MISSING","reason":"The public RPM VCS is 7cc762c"}
    write_json("symbol-versions.json",result)

def dwarf_layout(elf):
    text=sp.check_output(["readelf","--debug-dump=info",elf],text=True)
    nodes={}
    stack=[]
    tags=re.compile(r"^\s*<(\d+)><([0-9a-f]+)>: Abbrev Number: \d+ \((DW_TAG_\w+)\)")
    attr=re.compile(r"^\s*<[0-9a-f]+>\s+DW_AT_(\w+)\s*:\s*(.*)")
    for line in text.splitlines():
        if m:=tags.match(line):
            depth=int(m[1])
            node={"kind":m[3],"children":[]}
            nodes[m[2]]=node
            stack=stack[:depth]
            if len(stack)==depth and stack:
                stack[-1]["children"].append(node)
            stack.append(node)
        elif stack and (m:=attr.match(line)):
            stack[-1][m[1]]=m[2]
    def string(attr):
        return attr.rsplit(": ",1)[-1].strip()
    def follow(node):
        raw=node.get("type","")
        match=re.search(r"<0x([0-9a-f]+)>",raw)
        return nodes.get(match[1],{}) if match else {}
    def item(node,base=False):
        row={"size":node.get("byte_size"),"name":string(node.get("name",""))}
        if "alignment" in node:
            row["align"]=node["alignment"]
        fields=[]
        for child in node.get("children",[]):
            if child["kind"] not in ("DW_TAG_member","DW_TAG_inheritance"): continue
            ref=follow(child)
            fields.append({"name":string(child.get("name",ref.get("name",""))),
                           "offset":child.get("data_member_location"),"size":ref.get("byte_size"),
                           **({"layout":item(ref,True)} if child["kind"]=="DW_TAG_inheritance" and not base else {})})
        return {**row,"fields":fields}
    return {string(node["name"]).removeprefix("L_"):item(follow(node))
            for node in nodes.values() if node["kind"]=="DW_TAG_typedef"
            and string(node.get("name","")).startswith("L_")}

def compile_run(group,name,files,flags,layout=False):
    admit()
    target=name+".elf"
    compile=compiler(group,[*flags,*files,"-o",target])
    row={"group":group,"case":name,"flags":flags,"compile":compile}
    if compile["rc"]==0:
        row["run"]=command(group,[f"/test/{target}"])
        if layout:
            row["dwarf"]=dwarf_layout(TEST/target)
    return row

def cases():
    TEST.mkdir(exist_ok=True)
    for path in PROBES.iterdir():
        shutil.copyfile(path,TEST/path.name)
    rows=[]
    for group in ("R","S2"):
        for std in ("gnu++17","gnu++23"):
            rows.append(compile_run(group,f"layout-{group}-{std}",["layout.cpp"],
                                    [f"-std={std}","-g","-fno-eliminate-unused-debug-types"],True))
        rows.append(compile_run(group,f"capacity-{group}",["capacity.cpp"],["-std=gnu++23"]))
    rows.append(compile_run("S2","capacity-custom",["capacity.cpp"],["-std=gnu++23","-DCHECK_ALLOC"]))
    for std in ("gnu++17","gnu++20","gnu++23","gnu++2c"):
        for debug in ([],["-D_GLIBCXX_DEBUG"]):
            rows.append(compile_run("S2",f"containers-{std}-{'debug' if debug else 'release'}",["containers.cpp"],
                                    [f"-std={std}",*debug]))
    flags=["-std=gnu++23","-O1","-g","-fsanitize=address","-fno-omit-frame-pointer","-fsized-deallocation","-no-pie"]
    for left,right in (("R","S2"),("S2","R")):
        admit()
        caller=compiler(left,[*flags,"-c","mixed-caller.cpp","-o","caller.o"])
        callee=compiler(right,[*flags,"-c","mixed-callee.cpp","-o","callee.o"])
        link=compiler("S2",[*flags,"caller.o","callee.o","-o","mixed.elf"]) if caller["rc"]==callee["rc"]==0 else None
        run=command("S2",["/test/mixed.elf"],extra=("--setenv","ASAN_OPTIONS","detect_leaks=0")) if link and not link["rc"] else None
        rows.append({"case":f"mixed-{left}-{right}","caller":caller,"callee":callee,"link":link,"run":run,"flags":flags})
    write_json("probes.json",rows)

if __name__=="__main__":
    symbols()
    cases()
