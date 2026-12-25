"""Collect paired startup measurements and ELF placement evidence."""
import json
import os
from pathlib import Path
import re
import resource
import subprocess as sp
import sys
import time

from shared import load, phases, run, save, sha, work
from timing import bench, fixed, install, setup

labels=("L0","L3","B","L3b","E")
modes=("empty-c","syntax-small")
events="iTLB-load-misses,L1-icache-load-misses"
proof=phases[243]
scratch=work/"diagnostics"
cores=[1]


class NoiseWait(Exception):
    pass


def defer(_):
    raise NoiseWait


def compiler(label):
    if label in fixed:
        return fixed[label]
    row=load(proof/f"{label}-compiler.json")
    return work/row["path"]


def elf_layout(path):
    headers=run("readelf","-hW","-lW",path,text=True,capture_output=True).stdout
    sections=run("readelf","-SW",path,text=True,capture_output=True).stdout
    phoff=int(re.search(r"Start of program headers:\s+(\d+)",headers)[1])
    count=int(re.search(r"Number of program headers:\s+(\d+)",headers)[1])
    segments=[]
    for line in headers.splitlines():
        m=re.match(r"^\s*(\S+)\s+((?:0x[0-9a-f]+\s+){5})(.*?)\s+(0x[0-9a-f]+|0)\s*$",line)
        if m:
            offset,virt,phys,filesz,memsz=[int(value,16) for value in m[2].split()]
            segments.append({"name":m[1],"offset":offset,"vaddr":virt,"paddr":phys,
                             "filesz":filesz,"memsz":memsz,"flags":"".join(m[3].split()),
                             "align":int(m[4],16)})
    if len(segments)!=count:
        raise ValueError(f"Cannot decode all {count} program headers for {path.name}")
    points={}
    for line in sections.splitlines():
        m=re.match(r"^\s*\[\s*\d+\]\s+(\S+)\s+\S+\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)",line)
        if m and (m[1] in (".text",".eh_frame",".eh_frame_hdr") or m[1].startswith((".bolt",".text."))):
            addr,offset,size=[int(piece,16) for piece in m.groups()[1:]]
            points[m[1]]={"vaddr":addr,"offset":offset,"size":size,
                 "relative_to_text":None,"load_indices":[i for i,p in enumerate(segments)
                      if p["name"]=="LOAD" and p["vaddr"]<=addr and addr+size<=p["vaddr"]+p["memsz"]]}
    for section in points.values():
        section["relative_to_text"]=section["vaddr"]-points[".text"]["vaddr"]
    table_loads=[i for i,p in enumerate(segments)
                 if p["name"]=="LOAD" and p["offset"]<=phoff and phoff+56*count<=p["offset"]+p["filesz"]]
    return {"e_phoff":phoff,"e_phnum":count,"phdr_containing_loads":table_loads,
            "headers":segments,"sections":points,"sha256":sha(path)},headers+"\n"+sections


def layout():
    result={}
    for label in ("L3","B","L3b"):
        result[label],raw=elf_layout(compiler(label))
        (proof/f"245-{label}-layout-readelf.txt").write_text(
            "\n".join(line.rstrip() for line in raw.splitlines())+"\n")
    reference=result["L3"]["headers"]
    for label in ("B","L3b"):
        result[label]["new_loads"]=[i for i,row in enumerate(result[label]["headers"])
                                   if row["name"]=="LOAD" and not any(
            orig["name"]=="LOAD" and orig["vaddr"]==row["vaddr"] for orig in reference)]
    save(proof/"245-B-L3b-layout.json",result)


def measure_block(label,mode,count):
    path=scratch/("empty.c" if mode=="empty-c" else "small.c")
    target=["-c",str(path),"-o",str(scratch/"empty.o")] if mode=="empty-c" else ["-fsyntax-only",str(path)]
    argv=[str(bench.loader),"--inhibit-cache","--library-path",bench.runtime,str(compiler(label)),
          "--no-default-config","-x","c",*target]
    os.sched_setaffinity(0,set(cores))
    prior=resource.getrusage(resource.RUSAGE_CHILDREN)
    started=time.perf_counter()
    with (scratch/"clang-error.log").open("wb") as err:
        for _ in range(count):
            sp.run(argv,env=bench.env,stdout=sp.DEVNULL,stderr=err,check=True)
    elapsed=time.perf_counter()-started
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    v={key:getattr(after,"ru_"+key)-getattr(prior,"ru_"+key)
       for key in ("utime","stime","minflt","majflt")}
    return {**v,"seconds":elapsed,"invocations":count}


def perf_probe():
    if not Path("/usr/bin/perf").is_file():
        return False,"perf unavailable"
    probe=sp.run(["perf","stat","-e",events,"--","true"],capture_output=True,text=True)
    return probe.returncode==0,probe.stderr


def block(label,mode,hardware,path):
    if not hardware:
        # Pin only the child so the supervisor can take consistent idle samples.
        cmd=[sys.executable,__file__,"block",label,mode,"100"]
        return json.loads(run(*cmd,text=True,capture_output=True).stdout)
    stat=path.with_suffix(".perf")
    cmd=["perf","stat","-x",";","-o",stat,"-e",events,"--",
         sys.executable,__file__,"block",label,mode,"100"]
    row=json.loads(run(*cmd,text=True,capture_output=True).stdout)
    row["perf"]={parts[2]:int(parts[0]) for line in stat.read_text().splitlines()
                 if len(parts:=line.split(";"))>=3 and parts[0].isdigit() and parts[2] in events.split(",")}
    row["perf_raw"]=stat.read_text()
    return row


def startup():
    setup(243)
    scratch.mkdir(exist_ok=True)
    (scratch/"empty.c").write_text("")
    (scratch/"small.c").write_text("static int twice(int x) { return x+x; }\nint f(int y) { return twice(y)+1; }\n")
    identities={}
    for label in labels:
        path=compiler(label)
        if label in fixed:
            identities[label]=bench.verified(label,path)
        else:
            identities[label]=install(label,path,load(proof/f"{label}-compiler.json")["sha256"])
    bench.noise_wait=defer
    results=[]
    hardware,perf_note=perf_probe()
    calibration=bench.admit_benchmark(cores,"245-startup")
    for idx in range(10):
        file=proof/"245-startup"/f"block-{idx:02}.json"
        if file.is_file():
            receipt=load(file)
            if receipt["identities"]!=identities:
                raise ValueError("Startup checkpoint compiler identity changed")
            results.extend(receipt["rows"])
            continue
        before=bench.phase_environment(cores)
        busy,gfirst=bench.idle_window(cores)
        if gfirst or not bench.quiet(cores,before,before,busy,busy):
            save(file.with_name(f"rejected-{time.time_ns()}.json"),{"before":before,"busy":busy,"glibc":gfirst})
            raise NoiseWait
        initial=bench.glibc_ticks()
        order=labels[idx%len(labels):]+labels[:idx%len(labels)]
        rows=[]
        for mode in modes[::(-1 if idx%2 else 1)]:
            for label in order:
                row=block(label,mode,hardware,scratch/f"{label}-{mode}.json")
                rows.append({**row,"label":label,"mode":mode})
        busy_after,glast=bench.idle_window(cores)
        after=bench.phase_environment(cores)
        glibc=bench.glibc_on_cores(initial,bench.glibc_ticks(),cores)
        receipt={"identities":identities,"calibration":calibration,"rows":rows,"before":before,"after":after,
                 "busy_before":busy,"busy_after":busy_after,"glibc":glibc+glast}
        if receipt["glibc"] or not bench.quiet(cores,before,after,busy,busy_after):
            save(file.with_name(f"rejected-{time.time_ns()}.json"),receipt)
            raise NoiseWait
        save(file,receipt)
        results.extend(rows)
    summary={}
    for label in labels:
        summary[label]={}
        for mode in modes:
            selected=[row for row in results if (row["label"],row["mode"])==(label,mode)]
            totals={key:sum(row[key] for row in selected)
                    for key in ("utime","stime","seconds","minflt","majflt","invocations")}
            totals["cpu_s"]=totals["utime"]+totals["stime"]
            totals["perf"]={event:sum(row["perf"][event] for row in selected)
                            for event in events.split(",")
                            if all(event in row.get("perf",{}) for row in selected)}
            summary[label][mode]=totals
    save(proof/"245-startup.json",{"stats":summary,"identities":identities,
         "perf_note":perf_note,"scope":"Warm launches, CPU 1, same loader and library path. "
         "CPU and faults count compiler children. Perf includes the batch process if available."})


if __name__=="__main__":
    mode=sys.argv[1]
    try:
        if mode=="block":
            print(json.dumps(measure_block(*sys.argv[2:4],int(sys.argv[4]))))
        else:
            {"layout":layout,"startup":startup}[mode]()
    except NoiseWait:
        sys.exit(75)
