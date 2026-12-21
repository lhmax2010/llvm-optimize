"""Extend the 15 E3 training inputs to 40, without sharing holdout sources."""
import collections
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys

from common import free, old, prior, read, run, save, sha, work, workspace

reference = workspace / "archive/task237/local"
tree = work / "chromium"
rev = "93b0402cf7960845e1696727c4f23e8eee712a6f"


def main():
    if not tree.exists():
        run("git","clone","--shared","--no-checkout","--no-tags",old/"chromium",tree)
    if not (tree/"build/config/BUILDCONFIG.gn").is_file():
        run("git","-C",tree,"checkout","--detach",rev)
        if not (tree/"build/config/BUILDCONFIG.gn").is_file():
            run("git","-C",tree,"sparse-checkout","disable")
    assert run("git","-C",tree,"rev-parse","HEAD",capture_output=True,text=True).stdout.strip()==rev
    (work/"inputs").mkdir(exist_ok=True)
    if not (work/"sysroot").exists():
        (work/"sysroot").symlink_to(reference/"sysroot")
    shutil.copyfile(reference/"root-exec.sh",work/"root-exec.sh")
    gn = read(reference,"gn-argv.json")
    with (work/"chromium-gn.log").open("wb") as log:
        run("bash","root-exec.sh","/usr/bin/env",
            *(f"{key}={value}" for key,value in gn["exported"].items()),
            *gn["argv"],cwd=work,stdout=log,stderr=-2)
    os.chdir(work)
    spec=importlib.util.spec_from_file_location("chromium_237",reference/"chromium-set.py")
    rules=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rules)
    baseline=read(prior,"chromium-training-inputs.json")
    held=read(reference,"chromium-inputs.json")
    excluded={x["source"] for x in baseline+held}
    assert len(excluded)==55
    selected=[]
    for row in baseline:
        expected=Path(row["path"])
        dest=work/"inputs"/(row["id"]+".ii")
        if not dest.exists():
            os.link(expected,dest)
        if sha(dest)!=row["sha256"]:
            raise ValueError("The E3 training input changed")
        selected.append({**row,"pre_flags":row["pre_argv"],"command":row["original"]})
    db=json.loads(rules.text(rules.ninja+["-t","compdb","-x","cxx"]))
    worker=workspace/"archive/task236/local/1260642/x86_64/chromium.txt"
    built=set(re.findall(r"\] \[\d+/52103\] CXX (\S+)",worker.read_text()))
    for family,prefix,count in (("blink","third_party/blink/",15),("v8","v8/",3),
                                ("base","base/",4),("skia","third_party/skia/",3)):
        choices={}
        for row in db:
            name=row["file"].removeprefix("../")
            if (name in excluded or not name.startswith(prefix) or row["output"] not in built
                    or not (tree/name).is_file() or not name.endswith((".cc",".cpp",".cxx"))
                    or re.search(r"(?:unittests?|fuzzer|browsertest|perftest|/test/|/tests/)",name)
                    or not re.search(r"/clang\+\+\s",row["command"])):
                continue
            choices.setdefault(name,row)
        ordered=sorted(choices,key=lambda key:((tree/key).stat().st_size,key))
        if len(ordered)<5*count:
            raise ValueError(f"Insufficient candidates for {family}: {len(ordered)}")
        for i in range(count):
            index=round((len(ordered)-1)*(.55+.445*i/(count-1)))
            name=ordered[index]
            row=choices[name]
            row.update(id=f"train241-{family}-{i:02d}",source=name,source_bytes=(tree/name).stat().st_size,
                       component=family,language="c++")
            row["pre_flags"]=rules.args_for(row)
            selected.append(row)
    assert len(selected)==len({r["source"] for r in selected})==40
    assert not {x["source"] for x in selected}&{x["source"] for x in held}
    (work/"chromium-picked.json").write_text(json.dumps(selected,indent=2)+"\n")
    sys.argv=[sys.argv[0]]
    rules.main()
    rows=read(work,"chromium-inputs.json")
    assert len(rows)==40 and not {x["sha256"] for x in rows}&{x["sha256"] for x in held}
    assert all(sha(row["path"])==row["sha256"] for row in rows)
    for row in baseline:
        new=next(x for x in rows if x["id"]==row["id"])
        assert (new["source"],new["sha256"],new["flags"])==(row["source"],row["sha256"],row["flags"])
    save("L4-chromium-inputs.json",rows)
    save("corpus-check.json",{"previous_inputs":15,"added_inputs":25,"holdout":40,
         "total":len(rows),"components":dict(collections.Counter(x["component"] for x in rows))})
    before=free()
    warnings=[]
    try:
        output=tree/rules.output
        if output.resolve().parent!=tree or not output.name.startswith("out.chrome."):
            raise ValueError(f"Unexpected GN output: {output}")
        shutil.rmtree(output)
        run("git","-C",tree,"sparse-checkout","set","packaging")
    except (OSError,ValueError,sp.SubprocessError) as err:
        warnings.append(str(err))
    save("corpus-cleanup.json",{"before":before,"after":free(),"warnings":warnings})


if __name__=="__main__":
    main()
