"""Sample G4 disk admission until the weekend deadline."""
from datetime import datetime
import json
from pathlib import Path
import time
from zoneinfo import ZoneInfo

from publish import A, E, DOC, GATE, commit_push, measure, publication

DEADLINE = datetime(2026,11,30,7,0,tzinfo=ZoneInfo("America/Los_Angeles"))
LOG = A/"disk-admission.jsonl"


def sample():
    receipt=measure()
    receipt["disk_gate"]=GATE
    receipt["shortfall"]=max(0,GATE-receipt["available"])
    receipt["disk_admitted"]=receipt["shortfall"]==0
    receipt["gbs_rootless"]=False
    with LOG.open("a") as log:
        print(json.dumps(receipt),file=log,flush=True)
    print(json.dumps(receipt),flush=True)
    return receipt


def finish(row):
    with publication():
        (E/"G-disk-admission.jsonl").write_bytes(LOG.read_bytes())
        with DOC.open("a") as report:
            report.write(f"""
## 周末截止复测

{row['time']}，/home 可用 {row['available']:,} B，MemAvailable {row['mem_available']:,} B，磁盘差额 {row['shortfall']:,} B。监测每 10 分钟采样，最高、最低可用值与时间均见 JSONL。82 号构建入口仍需宿主提权，本轮未启动构建。 [全部采样](../../tools/bolt/results/task172/G-disk-admission.jsonl)
""")
        print(commit_push("docs: close weekend disk admission monitoring",DOC,E),flush=True)


def main():
    while True:
        row=sample()
        left=DEADLINE.timestamp()-time.time()
        if left<=0:
            finish(row)
            return
        time.sleep(min(600,left))


if __name__=="__main__":
    main()
