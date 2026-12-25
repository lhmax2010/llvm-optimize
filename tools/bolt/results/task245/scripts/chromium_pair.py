"""Persist the parallelism and retry policy for matching Chromium measurements."""
from datetime import datetime, timezone
import re

from shared import chromium_job_memory, chromium_jobs, gib, host, load, phases, save

evidence=phases[245]
pair_path=evidence/"chromium-pair.json"
primary="B"
sequence=("G",primary,primary,"G")


def stamp(pair,index,variant):
    return f"p{pair['generation']:02d}j{pair['jobs']}-{index:02d}-{variant}"


def link_memory_failure(lines):
    """Recognize a linker terminated by memory exhaustion, from the failing Ninja edge."""
    output="\n".join(lines)
    failed=list(re.finditer(r"(?m)^FAILED:",output))
    if failed:
        output=output[failed[-1].start():]
    else:
        last_link=list(re.finditer(r"(?m)^\[\d+/\d+\].*\b(?:SOLINK|LINK)\b",output))
        if not last_link:
            return False
        output=output[last_link[-1].start():]
    linker=r"\b(?:ld\.lld|lld|linker|link_wrapper\.py)\b"
    memory=r"out of memory|cannot allocate memory|std::bad_alloc|(?:was )?killed|signal (?:9|SIGKILL)"
    return bool(re.search(linker,output,re.I) and re.search(memory,output,re.I))


def resized(pair,jobs,reason):
    return {**pair,"jobs":jobs,"generation":pair["generation"]+1,
            "history":[*pair["history"],{"jobs":pair["jobs"],"generation":pair["generation"],
                                        "reason":reason}]}


def run_pair(step,publish,state):
    pair=load(pair_path) if pair_path.is_file() else None
    for index,variant in enumerate(sequence,1):
        row=None
        if pair is not None:
            serial=stamp(pair,index,variant)
            row=state.get(f"chromium-{serial}",{})
            if row.get("status")=="PASS":
                continue
            if row.get("status")=="FAIL":
                if (row.get("link_memory_failure") and not pair["link_memory_retry_used"]
                        and pair["jobs"]>2):
                    pair=resized(pair,pair["jobs"]-1,"Link failed for lack of memory")
                    pair["link_memory_retry_used"]=True
                    save(pair_path,pair)
                    publish()
                    return run_pair(step,publish,state)
                return False
            retry=row.get("retry_at")
            if row.get("status")=="WAIT" and retry and datetime.now(timezone.utc).timestamp()<retry:
                return None
        jobs=chromium_jobs(host()["memory_max"])
        if jobs==0:
            if state.get("chromium-memory",{}).get("status")!="WAIT":
                # Record the same admission data as any other queued step.
                return step("chromium-memory",245,"full.py",(),space=88,min_gib=3,
                            probe_only=True)
            return None
        state.pop("chromium-memory",None)
        if pair is None:
            pair={"protocol":2,"jobs":jobs,"generation":1,"link_memory_retry_used":False,"history":[]}
            save(pair_path,pair)
        elif jobs<pair["jobs"]:
            pair=resized(pair,jobs,"Available memory fell below the selected parallelism")
            save(pair_path,pair)
            publish()
            return run_pair(step,publish,state)
        serial=stamp(pair,index,variant)
        result=step(f"chromium-{serial}",245,"full.py",(variant,serial,str(pair["jobs"])),
                    space=88,min_gib=pair["jobs"]*chromium_job_memory/gib,
                    defer_code=75,failure_receipt=evidence/f"full-{serial}-failure.json")
        if result is not True:
            if result is False and state[f"chromium-{serial}"].get("link_memory_failure") and pair["jobs"]>2 and not pair["link_memory_retry_used"]:
                pair=resized(pair,pair["jobs"]-1,"Link failed for lack of memory")
                pair["link_memory_retry_used"]=True
                save(pair_path,pair)
                publish()
                return run_pair(step,publish,state)
            return result
    return True
