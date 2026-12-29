"""Rerun only unresolved libstdc++ tests with missing harness pieces."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import re
import shlex
from acquire import OUT, write_json
from probe import admit, compiler, command, TEST
from testsuite import TREE, options, try_one

def main():
    assay=OUT/"testsuite.tsv"
    with assay.open() as handle:
        rows=list(csv.DictReader(handle,delimiter="\t"))
    scratch=TREE/"work"
    scratch.mkdir(exist_ok=True)
    kits=("testsuite_hooks.cc","testsuite_allocator.cc")
    for group in ("R","S2"):
        for name in kits:
            admit()
            result=compiler(group,["-std=gnu++23","-I/test/util","-c","util/"+name,"-o",f"work/{group}-{name}.o"],TREE,bounded=True)
            if result["rc"]:
                raise RuntimeError(result["stderr"])

    def retest(item):
        index,row=item
        if row["status"]!="FAIL":
            return row,None
        path=row["path"]
        source=(TREE/path).read_text(errors="replace")
        reason=None
        if "dg-require-effective-target ia32" in source:
            reason="32-bit effective target required; this survey is x86_64"
        if "dg-require-cpp-feature-test __cpp_lib_stacktrace" in source:
            reason="libstdc++ backtrace configuration not available in the tested RPM set"
        if reason:
            return {**row,"status":"MISSING","classification":reason},row
        args=options(source)
        debug="dg-require-debug-mode" in source
        if debug:
            args.append("-D_GLIBCXX_DEBUG")
        negative=bool(re.search(r"dg-shouldfail|dg-do[^\n]*\bxfail\s+\*-\*-\*",source))
        follow=[a for a in args if a.startswith("-l")]
        flags=[a for a in args if a not in follow]
        binary=f"work/clar-{index}.elf"
        same=False
        result={}
        try:
            for group in ("S2","R"):
                harness=[] if debug else [f"work/{group}-{name}.o" for name in kits]
                rc,detail,phase=try_one(group,["-I/test/util","-I/test/util/ext","-I/test",*flags,path,
                                             *harness,*follow,"-o",binary],binary)
                result[group]={"code":rc,"diagnostic":detail,"phase":phase}
                if group=="S2" and (rc==0 and not negative or negative and phase=="run" and rc in (-6,134)):
                    break
            s2=result["S2"]
            if s2["code"]==0 and not negative or negative and s2["phase"]=="run" and s2["code"] in (-6,134):
                status="PASS"
                classification="expected runtime rejection" if negative else "passed after adding testsuite helpers"
            elif "R" in result and result["R"]["code"]!=0:
                status="FAIL"
                classification="same incompatibility under R (not isolated to the backport)"
            else:
                status="FAIL"
                classification="S2-only failure versus R"
            updated={**row,"status":status,"phase":s2["phase"],"diagnostic":s2["diagnostic"],
                     "argv_std_options":" ".join(args),"classification":classification}
            return updated,{"original":row,"retest":result}
        finally:
            (TREE/binary).unlink(missing_ok=True)

    verdicts=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i in range(0,len(rows),2):
            batch=list(enumerate(rows[i:i+2],i))
            if any(row["status"]=="FAIL" for _,row in batch):
                admit()
                verdicts.extend(pool.map(retest,batch))
            else:
                verdicts.extend((row,None) for _,row in batch)
    evidence=[record for _,record in verdicts if record]
    write_json("testsuite-reruns.json",evidence)
    with assay.open("w",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=rows[0].keys(),delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(row for row,_ in verdicts)
    print(Counter(row["status"] for row,_ in verdicts))

if __name__=="__main__":
    main()
