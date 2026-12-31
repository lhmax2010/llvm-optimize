import m_log as g2_log,os
"""Compile selected packaged sources with fixed GCC and compare version-script exports."""
import csv
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shlex
import subprocess as sp

from acquire import DATA, OUT, WORK, digest, git
import probe
from d_probe import compiler, run, OVERLAYS

HERE = DATA/"m/symbols-release"
GROUPS = ("R","S1","L1F5","L2F5","L1F5opt","L2F5opt")
REFS = {"R":"base","S1":"S1","L1F5":"refs/verify/g5-l1","L1F5opt":"refs/verify/g5-opt","L2F5opt":"refs/verify/g5-l2opt","L2F5":"refs/verify/g5-l2"}
for group in GROUPS[1:]:
    OVERLAYS[group]=DATA/("e/release-headers" if group=="S1" else "m/headers")/group
ARCH = "x86_64-tizen-linux-gnu"
VERSION_MAP="libstdc++-v3/config/abi/pre/gnu.ver"
SOURCE = re.compile(r"(?P<full>[^\s'\"]*libstdc\+\+-v3/src/(?P<rel>[^\s'\"]+\.cc))(?=\s|$)")
INCLUDE = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]',re.M)

def prepare():
    HERE.mkdir(exist_ok=True)
    if not (HERE/"libstdc++-v3/src").exists():
        cmd=["git","-C",DATA/"gcc","archive","S0","libstdc++-v3/src","libstdc++-v3/libsupc++","libgcc"]
        with sp.Popen(cmd, stdout=sp.PIPE) as src:
            sp.run(["tar","-x","-C",HERE],stdin=src.stdout,check=True)
            src.stdout.close()
            assert src.wait()==0
    generated=HERE/"generated"
    (generated/"bits").mkdir(parents=True,exist_ok=True)
    config=(DATA/"R/root"/probe.PREFIX/ARCH/"bits/c++config.h").read_text()
    macros=["_DARWIN_USE_64_BIT_INODE","_FILE_OFFSET_BITS","_LARGE_FILES"]
    keys=[name for name in macros if re.search(r"^#define _GLIBCXX"+name+r"\b",config,re.M)]
    lines=[re.search(r"^#define _GLIBCXX"+name+r"(.*)$",config,re.M)[1] for name in keys]
    (generated/"bits/largefile-config.h").write_text("".join(f"#define {name}{value}\n" for name,value in zip(keys,lines)))
    (generated/"bits/compatibility.h").write_text(git("show","S0:libstdc++-v3/config/abi/compatibility.h"))
    tzdata=(HERE/"libstdc++-v3/src/c++20/tzdata.zi").read_text()
    (generated/"tzdata.zi.h").write_text('static const char tzdata_chars[] = R"__libstdcxx__(\n'+tzdata+')__libstdcxx__";\n')
    (OUT/"m-generated-headers.json").write_text(json.dumps({
        "recipes":{"bits/largefile-config.h":"S0 include/Makefile.am:1351-1356, R configured c++config.h",
                   "bits/compatibility.h":"S0 config/abi/compatibility.h",
                   "tzdata.zi.h":"S0 src/c++20/Makefile.am:44-48"},
        "largefile_defines":keys,
        "sha256":{x.relative_to(generated).as_posix():digest(x) for x in generated.rglob("*") if x.is_file()},
    },indent=2)+"\n")
    for key,value in REFS.items():
        (HERE/f"{key}.ver").write_text(git("show",f"{value}:{VERSION_MAP}"))
        (HERE/key).mkdir(exist_ok=True)

def shape(log):
    rows = {}
    for number,line in enumerate(log.open(errors="replace"),1):
        if "libtool: compile:" not in line or " -fPIC " not in line:
            continue
        if match := SOURCE.search(line):
            name=match["rel"]
            rows.setdefault(name, (number, line.split("libtool: compile:",1)[1].strip(),match["full"]))
    return rows

def source_flags(entry,name):
    _, raw, src=entry
    args=shlex.split(raw)[1:]
    inside=[]
    skip=False
    for token in args:
        if skip:
            skip=False
            continue
        if token in ("-o","-isystem"):
            skip=True
            continue
        if token in (src,"-c","-I.") or token.startswith(("-B","-L","-I","-nostdinc++")):
            continue
        if token.startswith("-frandom-seed="):
            token=f"-frandom-seed={Path(name).stem}.lo"
        inside.append(token)
    include_root="/"+probe.PREFIX
    needs_generated = {"filesystem/dir.cc","filesystem/ops.cc","c++17/fs_dir.cc","c++17/fs_ops.cc",
                       "c++20/tzdb.cc","c++98/compatibility.cc"}
    return ["-nostdinc++", *(["-I/test/generated"] if name in needs_generated else []),
            "-I"+include_root+"/"+ARCH,"-I"+include_root,"-I"+include_root+"/backward",
            "-I/test/libgcc","-I/test/libstdc++-v3/libsupc++",
            "-I/test/libstdc++-v3/src/"+str(Path(name).parent),*inside]

def sym(path,dynamic=False):
    found=set()
    for row in sp.check_output(["readelf","-W","--dyn-syms" if dynamic else "--syms",path],text=True).splitlines():
        cols=row.split()
        if (len(cols)>=8 and cols[0].endswith(":") and cols[6]!="UND"
                and cols[4] in ("GLOBAL","WEAK","UNIQUE") and cols[5] in ("DEFAULT","PROTECTED")):
            found.add(cols[7])
    return found

def process(case):
    group,name,entry,is_packaged = case
    output=f"{group}/{name.replace('/','_')}.o"
    args=[*source_flags(entry,name),"-c","/test/libstdc++-v3/src/"+name,"-o",output]
    dest=HERE/output
    receipt=HERE/group/(Path(output).name+".json")
    if receipt.exists() and dest.is_file():
        recorded=json.loads(receipt.read_text())
        if recorded["argv"]==args:
            return recorded
    outcome=compiler(group,args,HERE,timeout=145)
    row={"group":group,"source":name,"flag_log_line":entry[0],"reference_packaged":is_packaged,
         "argv":args,"rc":outcome["rc"],"stderr":""}
    if outcome["rc"]==0:
        row["symbols"]=sorted(sym(dest))
        row["object_sha256"]=digest(dest)
    receipt.write_text(json.dumps(row,indent=2)+"\n")
    return row

def exports(group, names):
    # The actual Tizen ld evaluates both mangled wildcard and demangled extern "C++" rules.
    assembly=HERE/f"{group}-names.S"
    # Aliases containing @ already carry an explicit .symver assignment.
    annotated={name for name in names if "@" in name}
    dummies=names-annotated
    assert all(re.fullmatch(r"[\w.$]+",name) for name in dummies),sorted(dummies)
    assembly.write_text(".text\n"+ "".join(f".globl {name}\n{name}:\n.byte 0\n" for name in sorted(dummies)))
    built=compiler("R",["-c",assembly.name,"-o",f"{group}-names.o"],HERE)
    assert built["rc"]==0,built
    ld=run(["/usr/bin/ld","-shared",f"--version-script={group}.ver",f"{group}-names.o",
            "-o",f"{group}-versioned.so"],HERE)
    assert ld["rc"]==0,ld
    return sym(HERE/f"{group}-versioned.so",True)|annotated

def main():
    prepare()
    reference=shape(WORK/"logs/rbs-gcc-20261214.053025.txt")
    s0=reference

    changed=set()
    changed_all=set()
    for tip, target in (("S0",changed),("refs/verify/g5-l2",changed_all)):
        for path in git("diff","--name-only","base.."+tip,"--","libstdc++-v3/include").splitlines():
            name=path.removeprefix("libstdc++-v3/include/").removeprefix("std/")
            target.add(name)
    common=HERE/"libstdc++-v3/src"
    cases={}
    for path in sorted(common.rglob("*.cc")):
        name=path.relative_to(common).as_posix()
        reads=set(INCLUDE.findall(path.read_text(errors="replace")))
        if path.name.endswith("-inst.cc") or reads & (changed|changed_all):
            cases[name] = {"explicit":path.name.endswith("-inst.cc"),
                           "changed_direct_includes":sorted(reads & (changed|changed_all))}
    chosen={}
    for name in cases:
        entry=reference.get(name) or s0.get(name)
        if entry is None:
            folder=str(Path(name).parent)
            entry=next((row for known,row in reference.items() if str(Path(known).parent)==folder),None)
        if entry is None:
            continue
        chosen[name]=entry
    outputs=[]
    job_list=[(group,name,entry,name in reference or name in s0)
              for name,entry in chosen.items() for group in GROUPS]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i in range(0,len(job_list),4):
            probe.admit()
            outputs.extend(pool.map(process,job_list[i:i+4]))
            if i%30==0:
                print(f"objects {i+2}/{len(job_list)}",flush=True)
    success={name for name in cases if all(any(row["group"]==group and row["source"]==name and row["rc"]==0
                for row in outputs) for group in GROUPS)}
    union={group:set().union(*(set(row["symbols"]) for row in outputs if row["group"]==group
                     and row["source"] in success and row["reference_packaged"])) for group in GROUPS}
    exported={group:exports(group,names) for group,names in union.items()}
    result={}
    for group in GROUPS[1:]:
        result[group]={"object_names_added":sorted(union[group]-union["R"]),
                       "object_names_removed":sorted(union["R"]-union[group]),
                       "exports_added":sorted(exported[group]-exported["R"]),
                       "exports_removed":sorted(exported["R"]-exported[group])}
    method_pass=all(not row["exports_added"] and not row["exports_removed"] for row in result.values())
    failed=[{k:row[k] for k in ("group","source","rc","stderr","reference_packaged")} for row in outputs if row["rc"]]
    for row in failed:
        row["stderr"]=row["stderr"][:1800]
    (OUT/"m-symbols.json").write_text(json.dumps({
        "selected":len(cases),"comparably_compiled":len(success),"matched_packaged":len({n for n in success if n in reference}),
        "methods":"Same R GCC, version script evaluated by packaged ld. Assembled symbol inventory excludes linker-internal and hidden object symbols.",
        "status":"PASS" if method_pass and len(success)==len(cases) else "FAILED",
        "calibration_reference":"The same GNU ld plus recorded compile argv method reproduced all seven S2 ELF export entries in d-symbols.json",
        "cases":cases,"failed":failed,"missing":sorted(set(cases)-set(chosen)),
        "delta":result},indent=2)+"\n")
    with (OUT/"m-symbol-compile.tsv").open("w",newline="") as file:
        writer=csv.writer(file,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
        writer.writerow(["group","source","packaged","reference_log_line","rc","object_sha256","argv"])
        writer.writerows([row["group"],row["source"],row["reference_packaged"],row["flag_log_line"],
                          row["rc"],row.get("object_sha256",""),shlex.join(row["argv"])] for row in outputs)
    print(f"selected={len(cases)} successful={len(success)} zero_export_changes={method_pass}",flush=True)

if __name__=="__main__":
    main()
