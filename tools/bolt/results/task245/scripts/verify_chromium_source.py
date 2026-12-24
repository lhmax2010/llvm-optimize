"""Check local Chromium checkout recovery against the recorded task 235 trees."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from chromium_source import baseline, checkout, git, revisions, source
from shared import now, phases, report, root, run, save, work


def inspect():
    ids={"base":baseline,"timing":revisions["T"],"bundled":revisions["G"]}
    history={}
    for older,newer,diff in (("base","timing","timing.diff"),("timing","bundled","bundled-only.diff")):
        if git(source,"rev-parse",ids[newer]+"^")!=ids[older]:
            raise ValueError("Chromium timing parent differs")
        argv=("git","-C",source,"-c","core.abbrev=10","diff","--no-renames","--unified=0",ids[older],ids[newer])
        actual=run(*argv,capture_output=True).stdout
        recorded=run("git","-C",report,"show",f"HEAD:tools/bolt/results/task235/{diff}",capture_output=True).stdout
        if actual!=recorded:
            raise ValueError(f"Chromium diff differs from task 235: {diff}")
        history[diff]=hashlib.sha256(actual).hexdigest()
    doc=run("git","-C",report,"show","HEAD:tools/bolt/results/task235/spec-expansion.json",
            capture_output=True,text=True).stdout
    expected=json.loads(doc)
    checks=[]
    trees={}
    with TemporaryDirectory(prefix="source-check-",dir=work) as path:
        base=Path(path)
        for name,commit in ids.items():
            trees[name]=checkout(base/name,commit,sparse=True)
        includes=root/"archive/task235/local/source-includes"
        for row in expected["results"]:
            defines={**expected["common_macros"],**expected["variant_macros"][row["variant"]],
                     "_sourcedir":str(includes)}
            args=[arg for key,value in defines.items() for arg in ("--define",f"{key} {value}")]
            for name in ids:
                expanded=run("rpmspec","-P","--target",row["arch"],*args,
                             base/name/"packaging/chromium-efl.spec",capture_output=True).stdout
                actual=hashlib.sha256(expanded).hexdigest()
                digest=row["sha256"][name]
                if actual!=digest:
                    raise ValueError(f"Recorded spec expansion differs: {row['arch']}/{row['variant']}/{name}; {actual}")
                checks.append({"arch":row["arch"],"variant":row["variant"],"tree":name,"sha256":digest})
    save(phases[245]/"chromium-source-recovery.json",{"time":now(),"status":"PASS","commits":ids,
         "trees":trees,"archived_diff_sha256":history,"expansions":checks,"method":"exact local commits; sparse detached checkout from the explicit object store; no remote fetch"})
    print("Original revisions, archived diffs and all 27 task 235 expansions PASS",flush=True)


if __name__=="__main__":
    inspect()
